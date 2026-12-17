#!/usr/bin/env python3
"""Record run ownership and inspect Git evidence without changing refs or worktrees."""

import argparse
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from fcntl import flock, LOCK_EX
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Iterator

STATES = ("assigned", "released")
OUTCOMES = ("deleted", "already_absent", "kept", "blocked")
OPERATIONS = (
    "MERGE_HEAD",
    "CHERRY_PICK_HEAD",
    "REVERT_HEAD",
    "REBASE_HEAD",
    "rebase-apply",
    "rebase-merge",
    "sequencer",
    "BISECT_START",
)


@dataclass
class Entry:
    task: str
    target: str
    tip: str
    state: str
    worktree: str = ""
    integration: dict[str, str] | None = None
    outcome: str = ""
    reason: str = ""


def git(
    repo: Path, *args: str, ok: tuple[int, ...] = (0,)
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [
            "git",
            "--no-optional-locks",
            "--no-replace-objects",
            "-c",
            "core.fsmonitor=false",
            "-C",
            str(repo),
            *args,
        ],
        env=git_environment(),
        capture_output=True,
        timeout=60,
    )
    stderr = os.fsdecode(result.stderr)
    if result.returncode not in ok:
        diagnostic = stderr.strip() or f"exit {result.returncode}"
        raise ValueError(f"git {args[0]}: {diagnostic}")
    return subprocess.CompletedProcess(
        result.args, result.returncode, os.fsdecode(result.stdout), stderr
    )


def rev_parse_path(repo: Path, *args: str) -> Path:
    return Path(git(repo, "rev-parse", *args).stdout.removesuffix("\n"))


@cache
def git_environment() -> dict[str, str]:
    result = subprocess.run(
        ["git", "rev-parse", "--local-env-vars"],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    local_names = set(result.stdout.splitlines())
    return {
        name: value for name, value in os.environ.items() if name not in local_names
    }


def validate_run(run: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", run):
        raise ValueError(f"Invalid run identifier: {run!r}")
    return run


def validate_ref(repo: Path, ref: str) -> str:
    if not ref.startswith("refs/heads/"):
        raise ValueError(f"Expected a full local branch ref: {ref!r}")
    git(repo, "check-ref-format", ref)
    return ref


def commit_id(repo: Path, value: str) -> str:
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", value):
        raise ValueError(f"Expected a full commit ID: {value!r}")
    return git(repo, "rev-parse", "--verify", f"{value}^{{commit}}").stdout.strip()


def branch_refs(repo: Path) -> dict[str, tuple[str, str]]:
    output = git(
        repo,
        "for-each-ref",
        "--format=%(refname)%00%(objectname)%00%(symref)",
        "refs/heads/",
    ).stdout
    rows = (line.split("\0") for line in output.split("\n") if line)
    return {ref: (tip, target) for ref, tip, target in rows}


def load_run(path: Path) -> dict[str, Entry]:
    validate_run(path.stem)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload["run"] != path.stem or not isinstance(payload["entries"], dict):
            raise ValueError("unexpected run identifier or entries")
        entries = {ref: Entry(**data) for ref, data in payload["entries"].items()}
        for ref, entry in entries.items():
            if not ref.startswith("refs/heads/") or entry.state not in STATES:
                raise ValueError(f"invalid entry for {ref!r}")
            if not all(
                isinstance(value, str)
                for value in (
                    entry.task,
                    entry.target,
                    entry.tip,
                    entry.worktree,
                    entry.outcome,
                    entry.reason,
                )
            ):
                raise ValueError(f"invalid entry fields for {ref!r}")
            if not entry.task or not entry.target.startswith("refs/heads/"):
                raise ValueError(f"invalid task or target for {ref!r}")
            if entry.worktree and not Path(entry.worktree).is_absolute():
                raise ValueError(f"worktree path is relative for {ref!r}")
            if entry.integration is not None and (
                not isinstance(entry.integration, dict)
                or set(entry.integration) != {"source", "destination", "method"}
                or not all(
                    isinstance(value, str) for value in entry.integration.values()
                )
            ):
                raise ValueError(f"invalid integration for {ref!r}")
            if entry.outcome and (entry.outcome not in OUTCOMES or not entry.reason):
                raise ValueError(f"invalid outcome for {ref!r}")
        return entries
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{path.name}: {error}") from error


def load_runs(directory: Path) -> tuple[dict[str, dict[str, Entry]], list[str]]:
    runs, errors = {}, []
    for path in sorted(directory.glob("*.json")):
        try:
            runs[path.stem] = load_run(path)
        except ValueError as error:
            errors.append(str(error))
    return runs, errors


@contextmanager
def edit_run(path: Path) -> Iterator[dict[str, Entry]]:
    path.parent.mkdir(mode=0o700, exist_ok=True)
    with (path.parent / ".lock").open("a", encoding="utf-8") as lock:
        flock(lock, LOCK_EX)
        entries = load_run(path) if path.exists() else {}
        yield entries
        data = {
            "run": path.stem,
            "entries": {ref: asdict(entry) for ref, entry in entries.items()},
        }
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as pending:
            temp_path = Path(pending.name)
            try:
                pending.write(json.dumps(data, sort_keys=True) + "\n")
                pending.flush()
                os.fsync(pending.fileno())
                temp_path.replace(path)
            finally:
                temp_path.unlink(missing_ok=True)


def worktree_entries(repo: Path) -> list[dict[str, str]]:
    output = git(repo, "worktree", "list", "--porcelain", "-z").stdout
    return [
        dict(
            (field.partition(" ")[0], field.partition(" ")[2])
            for field in entry.split("\0")
        )
        for entry in output.strip("\0").split("\0\0")
        if entry
    ]


def changes_in(repo: Path) -> list[str]:
    status = git(
        repo,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=normal",
        "--ignored=matching",
        "--ignore-submodules=none",
    ).stdout
    categories = set()
    fields = iter(status.split("\0"))
    for field in filter(None, fields):
        code = field[:2]
        categories.add({"??": "untracked", "!!": "ignored"}.get(code, "tracked"))
        if "R" in code or "C" in code:
            next(fields, None)
    return sorted(categories)


def index_flags(repo: Path) -> list[str]:
    entries = git(repo, "ls-files", "-v", "-z", "--cached").stdout.split("\0")
    flags = set()
    for entry in filter(None, entries):
        tag = entry[0]
        if tag.islower():
            flags.add("assume-unchanged")
        if tag.upper() == "S":
            flags.add("skip-worktree")
    return sorted(flags)


def inspect_worktrees(
    repo: Path, common: Path
) -> tuple[dict[str, list[dict]], dict[str, dict]]:
    current = rev_parse_path(repo, "--show-toplevel").resolve()
    trees = defaultdict(list)
    paths_by_name = {}
    for index, fields in enumerate(worktree_entries(repo)):
        path = Path(fields["worktree"])
        ref = fields.get("branch")
        row = {
            "path": str(path),
            "ref": ref,
            "primary": index == 0,
            "current": path.resolve() == current,
            "locked": "locked" in fields,
            "prunable": "prunable" in fields,
            "changes": [],
            "index_flags": [],
            "operations": [],
            "errors": [],
        }
        paths_by_name[str(path)] = row
        if ref:
            trees[ref].append(row)
        try:
            tree_root = rev_parse_path(path, "--show-toplevel")
            tree_common = rev_parse_path(
                path, "--path-format=absolute", "--git-common-dir"
            )
            tree_ref = (
                git(
                    path, "symbolic-ref", "--quiet", "HEAD", ok=(0, 1)
                ).stdout.removesuffix("\n")
                or None
            )
            if (
                tree_root.resolve() != path.resolve()
                or tree_common != common
                or tree_ref != ref
            ):
                raise ValueError("worktree checkout differs from its Git registration")
            row["changes"] = changes_in(path)
            row["index_flags"] = index_flags(path)
            row["operations"] = [
                marker
                for marker in OPERATIONS
                if rev_parse_path(
                    path, "--path-format=absolute", "--git-path", marker
                ).exists()
            ]
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            row["errors"].append(str(error))
    return trees, paths_by_name


def base_relation(repo: Path, tip: str, base: str) -> str:
    if git(repo, "merge-base", "--is-ancestor", tip, base, ok=(0, 1)).returncode == 0:
        return "merged"
    if git(repo, "rev-list", "--merges", "-n", "1", f"{base}..{tip}").stdout:
        return "unmatched"
    changes = git(repo, "cherry", base, tip).stdout.splitlines()
    return (
        "equivalent"
        if changes and all(line.startswith("- ") for line in changes)
        else "unmatched"
    )


def inspect(repo: Path, directory: Path, args: argparse.Namespace) -> dict:
    local_refs = branch_refs(repo)
    base = validate_ref(repo, args.base)
    if base not in local_refs:
        raise ValueError(f"Base branch {base} is absent")
    base_tip, base_target = local_refs[base]
    if base_target:
        raise ValueError(f"Base branch is a symbolic ref to {base_target!r}")
    runs, inventory_errors = load_runs(directory)
    if args.run is not None and validate_run(args.run) not in runs:
        detail = "; ".join(inventory_errors) or "inventory does not exist"
        raise ValueError(f"Run {args.run!r}: {detail}")
    recorded = runs.get(args.run, {})
    trees, paths = inspect_worktrees(repo, directory.parent)
    owners = defaultdict(list)
    for run, entries in runs.items():
        for ref, entry in entries.items():
            owners[ref].append({"run": run, **asdict(entry)})
    refs = recorded if args.run is not None else set(local_refs) | set(trees)
    branches = []
    for ref in sorted(refs):
        tip, symbolic_target = local_refs.get(ref, (None, ""))
        record = recorded.get(ref)
        errors: list[str] = []
        relation, integration_on_base = "unknown", None
        try:
            if symbolic_target:
                raise ValueError(f"Branch is a symbolic ref to {symbolic_target!r}")
            relation = base_relation(repo, tip, base_tip) if tip else "absent"
            if record and record.integration:
                dest = commit_id(repo, record.integration["destination"])
                integration_on_base = (
                    git(
                        repo, "merge-base", "--is-ancestor", dest, base_tip, ok=(0, 1)
                    ).returncode
                    == 0
                )
        except (ValueError, subprocess.TimeoutExpired) as error:
            errors.append(str(error))
        branches.append(
            {
                "ref": ref,
                "tip": tip,
                "relation": relation,
                "owners": owners[ref],
                "record": asdict(record) if record else None,
                "worktrees": trees.get(ref, []),
                "recorded_worktree": paths.get(record.worktree) if record else None,
                "recorded_path_exists": bool(record and path_exists(record.worktree)),
                "integration_on_base": integration_on_base,
                "tip_changed": bool(tip and record and tip != record.tip),
                "errors": errors,
            }
        )
    return {
        "repository": str(repo),
        "base": base,
        "base_tip": base_tip,
        "branches": branches,
        "unassociated_worktrees": [row for row in paths.values() if row["ref"] is None],
        "inventory_errors": inventory_errors,
    }


def path_exists(path: str) -> bool:
    return bool(path and os.path.lexists(path))


def update_assignment(repo: Path, args: argparse.Namespace, entry: Entry) -> None:
    if args.state and not args.tip:
        raise ValueError("Assignment changes require the observed --tip")
    if args.tip:
        tip = commit_id(repo, args.tip)
        actual, symbolic_target = branch_refs(repo).get(args.ref, ("", ""))
        if symbolic_target:
            raise ValueError(f"Branch is a symbolic ref to {symbolic_target!r}")
        if tip != actual:
            raise ValueError(f"Branch tip differs from --tip: {args.ref}")
        if tip != entry.tip and entry.state == "released" and args.state is None:
            raise ValueError(
                f"Changed tip requires explicit assignment or release: {args.ref}"
            )
        if tip != entry.tip or args.state == "assigned":
            entry.integration, entry.outcome, entry.reason = None, "", ""
        entry.tip = tip
    if args.state:
        entry.state = args.state
    if args.worktree:
        if not args.tip:
            raise ValueError("Worktree registration requires the observed --tip")
        path = str(Path(args.worktree).resolve())
        if not any(
            tree.get("branch") == args.ref and tree["worktree"] == path
            for tree in worktree_entries(repo)
        ):
            raise ValueError(f"Worktree is not registered for {args.ref}: {path}")
        entry.worktree = path


def record(repo: Path, directory: Path, args: argparse.Namespace) -> dict:
    ref = validate_ref(repo, args.ref)
    with edit_run(directory / f"{validate_run(args.run)}.json") as entries:
        entry = entries.get(ref)
        if entry is None:
            if not all((args.task, args.target, args.tip, args.state)):
                raise ValueError(
                    "Initial registration requires --task, --target, --tip and --state"
                )
            entry = Entry(
                args.task, validate_ref(repo, args.target), args.tip, args.state
            )
            entries[ref] = entry
        elif args.task not in (None, entry.task) or args.target not in (
            None,
            entry.target,
        ):
            raise ValueError("The registered task and target cannot be changed")
        update_assignment(repo, args, entry)
        if args.accepted_source or args.destination or args.method:
            if not all((args.tip, args.accepted_source, args.destination, args.method)):
                raise ValueError(
                    "Integration requires --tip, --accepted-source, --destination and --method"
                )
            source = commit_id(repo, args.accepted_source)
            destination = commit_id(repo, args.destination)
            if entry.tip != source or entry.state != "released":
                raise ValueError(
                    "Integration must use the recorded released source tip"
                )
            if (
                args.method == "merge"
                and git(
                    repo,
                    "merge-base",
                    "--is-ancestor",
                    source,
                    destination,
                    ok=(0, 1),
                ).returncode
            ):
                raise ValueError(
                    "Merge destination does not contain the accepted source commit"
                )
            target, symbolic_target = branch_refs(repo).get(entry.target, ("", ""))
            if symbolic_target:
                raise ValueError(
                    f"Recorded target is a symbolic ref to {symbolic_target!r}"
                )
            if (
                not target
                or git(
                    repo, "merge-base", "--is-ancestor", destination, target, ok=(0, 1)
                ).returncode
            ):
                raise ValueError(
                    "Destination commit has not reached the recorded target"
                )
            entry.integration = {
                "source": source,
                "destination": destination,
                "method": args.method,
            }
        if args.outcome or args.reason:
            if not args.outcome or not args.reason:
                raise ValueError("Cleanup results require --outcome and --reason")
            if args.outcome in ("deleted", "already_absent") and (
                ref in branch_refs(repo)
                or any(
                    tree.get("branch") == ref
                    or (entry.worktree and tree["worktree"] == entry.worktree)
                    for tree in worktree_entries(repo)
                )
                or path_exists(entry.worktree)
            ):
                raise ValueError("Branch or worktree is still present")
            entry.outcome, entry.reason = args.outcome, args.reason
    return {"run": args.run, "ref": ref, **asdict(entry)}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo", required=True, type=Path, help="repository or linked checkout path"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("runs", help="list repository-local run inventories")
    query = commands.add_parser("inspect", help="inspect local branches and worktrees")
    query.add_argument(
        "--base", required=True, help="full target ref under refs/heads/"
    )
    query.add_argument(
        "--run",
        help="limit branches to this run while checking all inventories for owners",
    )
    update = commands.add_parser("record", help="register or update a run entry")
    update.add_argument("--run", required=True)
    update.add_argument("--ref", required=True)
    for field in (
        "task",
        "target",
        "tip",
        "worktree",
        "accepted-source",
        "destination",
        "method",
        "reason",
    ):
        update.add_argument(f"--{field}")
    update.add_argument("--state", choices=STATES)
    update.add_argument("--outcome", choices=OUTCOMES)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo = args.repo.resolve()
    try:
        directory = (
            rev_parse_path(repo, "--path-format=absolute", "--git-common-dir")
            / "worktree-runs"
        )
        if args.command == "inspect":
            result = inspect(repo, directory, args)
        elif args.command == "record":
            result = record(repo, directory, args)
        else:
            runs, errors = load_runs(directory)
            result = {
                "runs": {
                    run: {ref: asdict(entry) for ref, entry in entries.items()}
                    for run, entries in runs.items()
                },
                "inventory_errors": errors,
            }
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
