"""Shared repo-sync core for the project-sync / projects-sync skills.

The calling skill owns the report and approval. The engine provides:

1. diagnoses a repo into a :class:`RepoStatus`,
2. classifies that status into a single state string,
3. checks the reported identity before approved Git and artifact actions,
4. discovers git repos on a remote host (for projects-sync).

All side-effecting helpers take an injectable ``run`` callable so they can be
unit-tested without touching a real shell.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from functools import cache
from pathlib import Path, PurePosixPath


class SyncError(Exception):
    """The selected repository or destination needs independent evidence."""


# --- data ------------------------------------------------------------------


@dataclass
class RepoStatus:
    path: str
    branch: str
    has_remote: bool
    dirty_files: list[str] = field(default_factory=list)
    ahead: int = 0
    behind: int = 0
    state: str = "up_to_date"
    git_dir: str = ""
    common_dir: str = ""
    head: str = ""
    origin: str = ""
    origin_fingerprint: str = ""
    remote_ref: str = ""
    tracking_ref: str = ""
    tracking_tip: str = ""

    @property
    def dirty(self) -> bool:
        return bool(self.dirty_files)


# --- subprocess runner -----------------------------------------------------

_PULL_OPTIONS_ENV = "PYTHON_AI_SKILLS_PULL_MERGE_OPTIONS"


@cache
def _git_env_names() -> list[str]:
    return subprocess.check_output(
        ["git", "rev-parse", "--local-env-vars"], text=True
    ).splitlines()


def _run(cmd: list[str], cwd: str | None = None) -> subprocess.CompletedProcess:
    """Run in the selected checkout without inherited repository overrides."""
    env = None
    if cmd[0] in {"git", "gh"}:
        env = {
            name: value
            for name, value in os.environ.items()
            if name not in _git_env_names()
        }
        if cmd[0] == "git":
            env[_PULL_OPTIONS_ENV] = "--no-overwrite-ignore"
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, check=False)
    return subprocess.CompletedProcess(
        result.args,
        result.returncode,
        os.fsdecode(result.stdout),
        os.fsdecode(result.stderr),
    )


def _git(path: str, run, *args: str, allowed=(0,)) -> str:
    result = run(["git", "--no-optional-locks", "--no-replace-objects", *args], path)
    if result.returncode not in allowed:
        raise SyncError(
            f"Git {args[0]} failed while checking {path} (exit {result.returncode})"
        )
    return result.stdout


# --- pure parsing ----------------------------------------------------------


def parse_status_porcelain(text: str) -> list[str]:
    """Return the list of changed file paths from ``git status --porcelain``."""
    if "\0" in text:
        records = iter(text.removesuffix("\0").split("\0"))
        files = []
        for record in records:
            files.append(record[3:])
            if any(code in record[:2] for code in ("R", "C")):
                files.append(next(records))
        return files
    files: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        # Porcelain v1: first 2 chars are status code, then a space, then path.
        files.append(line[3:].strip())
    return files


def parse_ahead_behind(text: str) -> tuple[int, int]:
    """Parse ``git rev-list --left-right --count @{u}...HEAD`` => (behind, ahead)."""
    parts = text.split()
    if len(parts) != 2 or not all(
        part.isascii() and part.isdecimal() for part in parts
    ):
        raise SyncError("Git did not provide two valid tracking counts")
    return (int(parts[0]), int(parts[1]))


def classify(*, has_remote: bool, dirty: bool, ahead: int, behind: int) -> str:
    """Collapse repo facts into one state. Order encodes priority."""
    if not has_remote:
        return "no_remote"
    if dirty:
        return "dirty"
    if ahead > 0 and behind > 0:
        return "diverged"
    if ahead > 0:
        return "ahead"
    if behind > 0:
        return "behind"
    return "up_to_date"


def parse_find_output(text: str) -> list[str]:
    """Turn ``find ... -name .git`` output into a sorted, de-duplicated repo list."""
    repos: set[str] = set()
    for line in text.split("\0" if "\0" in text else "\n"):
        if not line.endswith("/.git") and line != ".git":
            continue
        repos.add(line[: -len("/.git")] if line.endswith("/.git") else ".")
    return sorted(repos)


# --- diagnosis -------------------------------------------------------------


def _root(path: str, run) -> str:
    root = os.path.realpath(path)
    if _git(root, run, "rev-parse", "--show-toplevel").removesuffix("\n") != root:
        raise SyncError(f"Select the exact checkout root: {root}")
    return root


def _origin(path: str, run) -> tuple[str, str]:
    urls = [
        _git(path, run, "remote", "get-url", "--all", *flags, "origin")
        .removesuffix("\n")
        .split("\n")
        for flags in ((), ("--push",))
    ]
    names = []
    for direction in urls:
        match = (
            re.fullmatch(
                r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([\w.-]+/[\w.-]+)",
                direction[0],
                re.ASCII | re.IGNORECASE,
            )
            if len(direction) == 1
            else None
        )
        if not match:
            raise SyncError(
                "Expected one verified GitHub origin URL for each direction"
            )
        identity = match[1].lower().removesuffix(".git")
        if any(part in {"", ".", ".."} for part in identity.split("/")):
            raise SyncError("Invalid GitHub repository identity")
        names.append(identity)
    if names[0] != names[1]:
        raise SyncError("Origin fetch and push identify different GitHub repositories")
    return names[0], hashlib.sha256(json.dumps(urls).encode()).hexdigest()


def _commit_tip(path: str, run, ref: str) -> str:
    if _git(path, run, "symbolic-ref", "--quiet", "--no-recurse", ref, allowed=(0, 1)):
        raise SyncError(
            "A symbolic ref cannot identify the branch or tracking destination"
        )
    tip = _git(path, run, "show-ref", "--verify", "--hash", "--", ref).removesuffix(
        "\n"
    )
    if _git(path, run, "cat-file", "-t", tip) != "commit\n":
        raise SyncError("The exact ref does not identify a commit")
    return tip


def _tracking(status: RepoStatus, run, branch_ref: str) -> None:
    path = status.path
    info = (
        _git(
            path,
            run,
            "for-each-ref",
            "--format=%(refname)%00%(upstream:remotename)%00%(upstream:remoteref)%00%(upstream)",
            branch_ref,
        )
        .removesuffix("\n")
        .split("\0")
    )
    if (
        len(info) != 4
        or info[:2] != [branch_ref, "origin"]
        or not info[2].startswith("refs/heads/")
    ):
        raise SyncError("The branch needs a verified upstream branch on origin")
    status.remote_ref, status.tracking_ref = info[2:]
    _git(path, run, "check-ref-format", status.remote_ref)
    if not status.tracking_ref.startswith("refs/remotes/origin/"):
        raise SyncError("The upstream does not resolve to an origin tracking ref")
    status.tracking_tip = _commit_tip(path, run, status.tracking_ref)
    counts = _git(
        path,
        run,
        "rev-list",
        "--left-right",
        "--count",
        f"{status.tracking_tip}...{status.head}",
    )
    status.behind, status.ahead = parse_ahead_behind(counts)


def diagnose_repo(path: str, run=_run) -> RepoStatus:
    """Read-only inspection of one exact checkout, using cached tracking refs."""
    path = _root(path, run)
    branch_ref = _git(
        path, run, "symbolic-ref", "--quiet", "--no-recurse", "HEAD", allowed=(0, 1)
    ).removesuffix("\n")
    if not branch_ref.startswith("refs/heads/"):
        raise SyncError("Select a checkout attached to a local branch")
    branch = branch_ref.removeprefix("refs/heads/")
    entries = _git(path, run, "ls-files", "-v", "-z", "--cached").split("\0")
    hidden = {entry[0] for entry in entries if entry}
    flags = []
    if any(tag.islower() for tag in hidden):
        flags.append("assume-unchanged")
    if any(tag.upper() == "S" for tag in hidden):
        flags.append("skip-worktree")
    if flags:
        raise SyncError(f"Git index flags can hide local edits: {', '.join(flags)}")
    has_remote = "origin" in _git(path, run, "remote").split("\n")
    dirty_files = parse_status_porcelain(
        _git(
            path,
            run,
            "-c",
            "core.fsmonitor=false",
            "status",
            "--porcelain=v1",
            "-z",
            "--untracked-files=all",
            "--ignore-submodules=none",
        )
    )
    status = RepoStatus(
        path,
        branch,
        has_remote,
        dirty_files,
        git_dir=_git(path, run, "rev-parse", "--absolute-git-dir").removesuffix("\n"),
        common_dir=_git(
            path, run, "rev-parse", "--path-format=absolute", "--git-common-dir"
        ).removesuffix("\n"),
        head=_commit_tip(path, run, branch_ref),
    )
    if has_remote:
        status.origin, status.origin_fingerprint = _origin(path, run)
        _tracking(status, run, branch_ref)
    status.state = classify(
        has_remote=has_remote,
        dirty=status.dirty,
        ahead=status.ahead,
        behind=status.behind,
    )
    return status


# --- safe mechanical actions ----------------------------------------------


def verify_report(path: str, expected: dict, run=_run) -> RepoStatus:
    current = diagnose_repo(path, run)
    if status_to_dict(current) != expected:
        raise SyncError("Repository, origin, branch or report evidence changed")
    return current


def _remote_tip(status: RepoStatus, run) -> str:
    if not status.has_remote or not status.remote_ref:
        raise SyncError("No verified origin and remote ref")
    observed = _git(
        status.path,
        run,
        "ls-remote",
        "--refs",
        "--exit-code",
        "origin",
        status.remote_ref,
    )
    tip, separator, ref = observed.removesuffix("\n").partition("\t")
    if (
        not separator
        or ref != status.remote_ref
        or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", tip)
    ):
        raise SyncError("Origin did not return one exact remote ref and commit")
    return tip


def fetch(path: str, *, expected: dict, run=_run) -> subprocess.CompletedProcess:
    current = verify_report(path, expected, run)
    if not current.has_remote or not current.remote_ref:
        raise SyncError("Fetch needs a verified origin and remote ref")
    approved_refspec = f"+{current.remote_ref}:{current.tracking_ref}"
    return run(
        [
            "git",
            "fetch",
            "--no-prune",
            "--no-prune-tags",
            "--no-tags",
            "--no-recurse-submodules",
            "--no-write-fetch-head",
            "--no-auto-maintenance",
            "--refmap=",
            "origin",
            approved_refspec,
        ],
        current.path,
    )


def _preserve_untracked(path: str, base: str, target: str, run) -> None:
    # Omit exclusion rules so Git also lists ignored files and embedded repositories.
    others = _git(path, run, "ls-files", "--others", "-z")
    untracked = {PurePosixPath(name) for name in others.split("\0") if name}
    parents = {parent for name in untracked for parent in name.parents}
    root = Path(path)
    incoming = _git(
        path,
        run,
        "diff-tree",
        "-r",
        "--no-commit-id",
        "--name-only",
        "-z",
        "--no-renames",
        "--diff-filter=AMT",
        "--ignore-submodules=none",
        base,
        target,
    )
    for name in filter(None, incoming.split("\0")):
        entry = PurePosixPath(name)
        collision = (
            entry in untracked
            or entry in parents
            or not untracked.isdisjoint(entry.parents)
        )
        if not collision:
            # Include empty untracked directories within the exact path being replaced.
            local = root / entry
            if local.is_dir() and local.resolve() == local:
                collision = bool(
                    _git(
                        path,
                        run,
                        "--literal-pathspecs",
                        "ls-files",
                        "--others",
                        "--directory",
                        "-z",
                        "--",
                        name,
                    )
                )
        if collision:
            raise SyncError("Git update would overwrite an untracked or ignored path")


def fast_forward_pull(
    path: str, *, expected: dict, run=_run
) -> subprocess.CompletedProcess:
    current = verify_report(path, expected, run)
    if current.state != "behind" or _remote_tip(current, run) != current.tracking_tip:
        raise SyncError(
            "Fast-forward needs a clean, unchanged report and a verified remote tip"
        )
    current = verify_report(path, expected, run)
    _preserve_untracked(current.path, current.head, current.tracking_tip, run)
    current = verify_report(path, expected, run)
    # --config-env supports branch names containing '=' and protects paths created after preflight.
    merge_options = (
        f"--config-env=branch.{current.branch}.mergeOptions={_PULL_OPTIONS_ENV}"
    )
    return run(
        [
            "git",
            "--no-replace-objects",
            merge_options,
            "-c",
            "fetch.pruneTags=false",
            "-c",
            "remote.origin.pruneTags=false",
            "pull",
            "--ff-only",
            "--no-autostash",
            "--no-prune",
            "--no-tags",
            "--no-recurse-submodules",
            "--refmap=",
            "origin",
            current.tracking_tip,
        ],
        current.path,
    )


def push(path: str, *, expected: dict, run=_run) -> subprocess.CompletedProcess:
    current = verify_report(path, expected, run)
    if current.state != "ahead" or _remote_tip(current, run) != current.tracking_tip:
        raise SyncError(
            "Push needs a clean, unchanged report and a verified remote tip"
        )
    current = verify_report(path, expected, run)
    return run(
        [
            "git",
            "push",
            "--no-mirror",
            "--no-follow-tags",
            "--recurse-submodules=no",
            "origin",
            f"{current.head}:{current.remote_ref}",
        ],
        current.path,
    )


def create_github_remote_and_push(
    path: str, *, expected: dict, repository: str, run=_run
) -> subprocess.CompletedProcess:
    """Create the separately approved private GitHub repository and push it."""
    current = verify_report(path, expected, run)
    if current.has_remote or current.dirty:
        raise SyncError("GitHub creation needs a clean checkout without origin")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+", repository):
        raise SyncError(
            "Supply the separately approved GitHub owner and repository name"
        )
    return run(
        [
            "gh",
            "repo",
            "create",
            f"github.com/{repository}",
            "--source",
            ".",
            "--private",
            "--remote",
            "origin",
            "--push",
        ],
        current.path,
    )


def ignored_artifact(path: str, artifact: str, run=_run) -> Path:
    return _artifact_in(Path(_root(path, run)), artifact, run)


def _artifact_in(root: Path, artifact: str, run) -> Path:
    relative = Path(artifact)
    return _ignored_path(
        root, relative, (root / relative).is_dir(), run, must_exist=True
    )


def _ignored_path(
    root: Path, relative: Path, directory: bool, run, *, must_exist: bool
) -> Path:
    if relative.is_absolute() or ".." in relative.parts or relative == Path("."):
        raise SyncError("Select a repository-relative artifact path")
    candidate = root / relative
    if candidate.resolve(strict=must_exist) != candidate or ".git" in relative.parts:
        raise SyncError("Artifact paths must not traverse symlinks or Git metadata")
    ancestor = candidate
    while not ancestor.is_dir():
        ancestor = ancestor.parent
    actual_root = _git(str(ancestor), run, "rev-parse", "--show-toplevel").removesuffix(
        "\n"
    )
    if str(root) != actual_root:
        raise SyncError("Artifact path belongs to a different checkout")
    if _git(
        str(root), run, "--literal-pathspecs", "ls-files", "-z", "--", str(relative)
    ):
        raise SyncError("Tracked files must travel through Git")
    operand = f"./{relative}/" if directory else f"./{relative}"
    ignored = run(["git", "check-ignore", "--quiet", "--", operand], str(root))
    unignored = _git(
        str(root),
        run,
        "--literal-pathspecs",
        "ls-files",
        "--others",
        "--exclude-standard",
        "-z",
        "--",
        str(relative),
    )
    if ignored.returncode != 0 or unignored:
        raise SyncError("Every transferred artifact must be Git-ignored")
    if candidate.exists() and not (
        candidate.is_dir() if directory else candidate.is_file()
    ):
        raise SyncError(
            "The artifact type differs from the planned regular file or directory"
        )
    children = candidate.rglob("*") if candidate.is_dir() else ()
    for child in children:
        if (
            child.name == ".git"
            or child.is_symlink()
            or not (child.is_file() or child.is_dir())
        ):
            raise SyncError(
                "An artifact directory contains a symlink, Git metadata or special file"
            )
        if not must_exist and child.is_file() and child.stat().st_nlink != 1:
            raise SyncError("A receiving artifact has a hard-link alias")
    if not must_exist and candidate.is_file() and candidate.stat().st_nlink != 1:
        raise SyncError("A receiving artifact has a hard-link alias")
    return candidate


def _receiving_artifact(
    path: str, destination: str, name: str, mode: str, run=_run
) -> dict:
    """Resolve the actual receiving path, including rsync's directory semantics."""
    root = Path(_root(path, run))
    target = Path(destination)
    if (
        str(root) != path
        or target.resolve() != target
        or not target.is_relative_to(root)
    ):
        raise SyncError(
            "Receiving checkout and destination must be exact, canonical paths"
        )
    if Path(name).name != name or name in {"", ".", "..", ".git"}:
        raise SyncError("Receiving basename is invalid")
    if mode != "contents" and (target.is_dir() or destination.endswith("/")):
        target /= name
    if not target.parent.is_dir():
        raise SyncError("Receiving target needs an existing parent directory")
    directory = mode != "file"
    checked = _ignored_path(
        root, target.relative_to(root), directory, run, must_exist=False
    )
    return {
        "root": str(root),
        "git_dir": _git(str(root), run, "rev-parse", "--absolute-git-dir").removesuffix(
            "\n"
        ),
        "common_dir": _git(
            str(root), run, "rev-parse", "--path-format=absolute", "--git-common-dir"
        ).removesuffix("\n"),
        "target": str(checked),
        "directory": directory,
    }


def _receiver_command(engine: str, digest: str, *args: str) -> str:
    check = f'test "$(sha256sum -- {shlex.quote(engine)} | cut -d " " -f 1)" = {digest}'
    return f"{check} && exec {shlex.join(['python3', '-B', engine, *args])}"


def _receiver_digest(receipt: dict) -> str:
    return hashlib.sha256(json.dumps(receipt, sort_keys=True).encode()).hexdigest()


def _start_receiver(receipt: dict, expected: str, server_args: list[str]) -> None:
    args = server_args[1:] if server_args[:1] == ["--"] else server_args
    target = receipt["target"]
    destinations = {target, f"{target}/"} if receipt["directory"] else {target}
    if (
        _receiver_digest(receipt) != expected
        or args[:1] != ["--server"]
        or "--sender" in args
        or args[-2:-1] != ["."]
        or args[-1] not in destinations
    ):
        raise SyncError(
            "Receiving evidence or rsync destination changed after verification"
        )
    os.execvp("rsync", ["rsync", *args])


def _sending_artifact(path: str, artifact: str, run) -> tuple[Path, dict]:
    root = _root(path, run)
    source = _artifact_in(Path(root), artifact, run)
    mode = (
        ("contents" if artifact.endswith("/") else "directory")
        if source.is_dir()
        else "file"
    )
    return source, {
        "root": root,
        "git_dir": os.path.realpath(
            _git(root, run, "rev-parse", "--absolute-git-dir").removesuffix("\n")
        ),
        "common_dir": os.path.realpath(
            _git(
                root, run, "rev-parse", "--path-format=absolute", "--git-common-dir"
            ).removesuffix("\n"),
        ),
        "artifact": artifact,
        "path": str(source),
        "mode": mode,
    }


def rsync_artifacts(
    path: str,
    artifact: str,
    dest_host: str,
    dest_path: str,
    *,
    destination_root: str,
    destination_engine: str,
    expected_receiver: dict | None = None,
    dry_run: bool = False,
    run=_run,
) -> tuple[subprocess.CompletedProcess, dict]:
    """Transfer an ignored path only within a checked sender and receiver scope."""
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_.-]*", dest_host
    ) or not dest_path.startswith("/"):
        raise SyncError(
            "Select a configured destination host and absolute artifact path"
        )
    if (
        not Path(destination_root).is_absolute()
        or not Path(destination_engine).is_absolute()
    ):
        raise SyncError(
            "Select an absolute receiving checkout and its versioned engine"
        )
    source, sender = _sending_artifact(path, artifact, run)
    digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    destination = {
        "host": dest_host,
        "root": destination_root,
        "path": dest_path,
        "engine": destination_engine,
        "engine_sha256": digest,
    }
    if not dry_run and (
        not isinstance(expected_receiver, dict)
        or expected_receiver.get("sender") != sender
        or expected_receiver.get("destination") != destination
    ):
        raise SyncError(
            "Sending checkout or destination request differs from the approved preview"
        )
    mode = sender["mode"]
    receiver_args = (destination_root, dest_path, source.name, mode)
    probe = _receiver_command(
        destination_engine, digest, "artifact-target", *receiver_args
    )
    observed = run(["ssh", "-o", "BatchMode=yes", "--", dest_host, probe], None)
    if observed.returncode:
        raise SyncError(
            "Receiving scope is unverified or contains an unsafe destination"
        )
    try:
        receipt = json.loads(observed.stdout)
    except ValueError as error:
        raise SyncError("Receiving checkout did not provide a valid receipt") from error
    original = Path(dest_path)
    targets = {str(original)}
    if mode != "contents":
        targets.add(str(original / source.name))
    if (
        not isinstance(receipt, dict)
        or receipt.get("root") != destination_root
        or receipt.get("directory") is not (mode != "file")
        or not receipt.get("git_dir")
        or not receipt.get("common_dir")
        or not isinstance(receipt.get("target"), str)
        or receipt["target"] not in targets
        or not Path(receipt["target"]).is_relative_to(destination_root)
    ):
        raise SyncError("Receiving checkout evidence is incomplete")
    approval = {**receipt, "sender": sender, "destination": destination}
    if not dry_run and approval != expected_receiver:
        raise SyncError(
            "Receiving checkout or destination differs from the approved preview"
        )
    if _sending_artifact(path, artifact, run) != (source, sender):
        raise SyncError("Sending path changed while verifying the receiving scope")
    server = _receiver_command(
        destination_engine,
        digest,
        "artifact-receive",
        *receiver_args,
        _receiver_digest(receipt),
        "--",
    )
    flags = [
        "-az",
        "--no-secluded-args",
        "--no-old-args",
        "--no-links",
        "--no-devices",
        "--no-specials",
        "--rsh=ssh -o BatchMode=yes",
        f"--rsync-path={server}",
    ]
    if dry_run:
        flags.extend(["--dry-run", "--itemize-changes"])
    suffix = "/" if receipt["directory"] else ""
    result = run(
        [
            "rsync",
            *flags,
            "--",
            f"{source}{suffix}",
            f"{dest_host}:{receipt['target']}{suffix}",
        ],
        None,
    )
    return result, approval


# --- remote discovery (projects-sync) --------------------------------------


def discover_remote_repos(host: str, root: str, run=_run) -> list[str]:
    """List git repos under ``root`` on ``host`` via ssh + find."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", host):
        raise SyncError("Select a configured SSH host name")
    if root != "$HOME" and not root.startswith("/"):
        raise SyncError("Select an absolute remote discovery root")
    directory = '"$HOME"' if root == "$HOME" else shlex.quote(root)
    remote_cmd = f"find {directory} -type d -name .git -prune -print0"
    res = run(["ssh", "-o", "BatchMode=yes", "--", host, remote_cmd], None)
    if res.returncode:
        raise SyncError(f"Remote discovery failed (exit {res.returncode})")
    return parse_find_output(res.stdout)


# --- CLI (deterministic, low-token entry point for the skills) -------------


def status_to_dict(st: RepoStatus) -> dict:
    """Serialize a RepoStatus to a plain dict (adds the derived ``dirty`` flag)."""
    d = asdict(st)
    d["dirty"] = st.dirty
    return d


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sync", description="repo-sync core")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_diag = sub.add_parser("diagnose", help="diagnose one local repo -> JSON")
    p_diag.add_argument("path")

    p_disc = sub.add_parser("discover", help="list git repos on a remote host -> JSON")
    p_disc.add_argument("host")
    p_disc.add_argument("root", nargs="?", default="$HOME")

    p_verify = sub.add_parser(
        "verify-remote",
        help="verify the report on stdin, then observe its exact origin ref",
    )
    p_verify.add_argument("path")

    p_artifact = sub.add_parser(
        "artifact", help="verify a repository-relative transfer source is ignored"
    )
    p_artifact.add_argument("path")
    p_artifact.add_argument("artifact")

    for action in ("artifact-target", "artifact-receive"):
        receiver = sub.add_parser(
            action, help="verify an exact receiving checkout and artifact destination"
        )
        receiver.add_argument("path")
        receiver.add_argument("destination_path")
        receiver.add_argument("name")
        receiver.add_argument("mode", choices=("file", "directory", "contents"))
        if action == "artifact-receive":
            receiver.add_argument("expected")
            receiver.add_argument("server_args", nargs=argparse.REMAINDER)

    approved_git_actions = {"fetch": fetch, "pull": fast_forward_pull, "push": push}
    for action in approved_git_actions:
        sub.add_parser(
            action, help=f"{action} with the approved report on stdin"
        ).add_argument("path")
    p_create = sub.add_parser(
        "create", help="create the approved private GitHub repo with report on stdin"
    )
    p_create.add_argument("path")
    p_create.add_argument("repository", metavar="owner/name")

    p_transfer = sub.add_parser(
        "transfer", help="revalidate and transfer an approved ignored artifact"
    )
    p_transfer.add_argument("path")
    p_transfer.add_argument("artifact")
    p_transfer.add_argument("destination_host")
    p_transfer.add_argument("destination_path")
    p_transfer.add_argument("--destination-root", required=True)
    p_transfer.add_argument("--destination-engine", required=True)
    p_transfer.add_argument("--dry-run", action="store_true")

    ns = parser.parse_args(argv)
    try:
        if ns.cmd == "diagnose":
            report = status_to_dict(diagnose_repo(ns.path))
        elif ns.cmd == "discover":
            report = discover_remote_repos(ns.host, ns.root)
        elif ns.cmd == "verify-remote":
            current = verify_report(ns.path, json.load(sys.stdin))
            report = {
                "origin": current.origin,
                "ref": current.remote_ref,
                "tip": _remote_tip(current, _run),
            }
            verify_report(ns.path, status_to_dict(current))
        elif ns.cmd == "artifact":
            source = ignored_artifact(ns.path, ns.artifact)
            report = {"path": str(source), "classification": "ignored"}
        elif ns.cmd in {"artifact-target", "artifact-receive"}:
            report = _receiving_artifact(ns.path, ns.destination_path, ns.name, ns.mode)
            if ns.cmd == "artifact-receive":
                _start_receiver(report, ns.expected, ns.server_args)
        elif ns.cmd in approved_git_actions:
            result = approved_git_actions[ns.cmd](
                ns.path, expected=json.load(sys.stdin)
            )
            return report_action(ns.cmd, result)
        elif ns.cmd == "create":
            result = create_github_remote_and_push(
                ns.path, expected=json.load(sys.stdin), repository=ns.repository
            )
            return report_action(ns.cmd, result)
        else:
            result, receipt = rsync_artifacts(
                ns.path,
                ns.artifact,
                ns.destination_host,
                ns.destination_path,
                destination_root=ns.destination_root,
                destination_engine=ns.destination_engine,
                expected_receiver=None if ns.dry_run else json.load(sys.stdin),
                dry_run=ns.dry_run,
            )
            return report_action(ns.cmd, result, ns.dry_run, receipt)
    except (
        SyncError,
        ValueError,
        OSError,
        RuntimeError,
        subprocess.SubprocessError,
    ) as error:
        stream = sys.stderr if ns.cmd == "artifact-receive" else sys.stdout
        print(
            json.dumps(
                {
                    "path": getattr(ns, "path", None),
                    "state": "blocked",
                    "error": str(error),
                }
            ),
            file=stream,
        )
        return 2
    print(json.dumps(report))
    return 0


def report_action(
    action: str,
    result: subprocess.CompletedProcess,
    preview: bool = False,
    receiver: dict | None = None,
) -> int:
    # Transport diagnostics may include configuration and authentication details.
    report = {"action": action, "exit_code": result.returncode}
    if preview and not result.returncode:
        report["dry_run"] = result.stdout.splitlines()
        report["receiver"] = receiver
    print(json.dumps(report))
    return result.returncode


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
