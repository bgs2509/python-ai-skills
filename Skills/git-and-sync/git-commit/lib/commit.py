"""Seal one approved staged group, then commit it with the repository's hooks."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path


class CommitHold(Exception):
    """The selected group cannot safely advance."""


class Checkout:
    def __init__(self, path: str):
        self.path = Path(path).resolve(strict=True)
        local_names = subprocess.check_output(
            ["git", "rev-parse", "--local-env-vars"],
            text=True,
        ).splitlines()
        self.env = {
            name: value for name, value in os.environ.items() if name not in local_names
        }
        if self.fact("rev-parse", "--show-toplevel") != str(self.path):
            raise CommitHold("Select the exact checkout root")

    def git(self, *args: str, message: bytes | None = None):
        configs = () if args[0] == "commit" else ("-c", "core.fsmonitor=false")
        return subprocess.run(
            ["git", "--no-optional-locks", "--no-replace-objects", *configs, *args],
            cwd=self.path,
            env=self.env,
            input=message,
            capture_output=True,
            check=False,
        )

    def read(self, *args: str, missing: int | None = None) -> bytes:
        result = self.git(*args)
        if result.returncode == missing:
            return b""
        if result.returncode:
            raise CommitHold(
                f"git {args[0]} failed: {os.fsdecode(result.stderr).strip()}"
            )
        return result.stdout

    def fact(self, *args: str, missing: int | None = None) -> str:
        return os.fsdecode(self.read(*args, missing=missing)).removesuffix("\n")


RAW = (
    "--raw",
    "--no-abbrev",
    "--no-renames",
    "--ignore-submodules=none",
    "--no-ext-diff",
    "-z",
)
IN_PROGRESS = (
    "MERGE_HEAD",
    "CHERRY_PICK_HEAD",
    "REVERT_HEAD",
    "REBASE_HEAD",
    "rebase-apply",
    "rebase-merge",
    "sequencer",
    "BISECT_START",
)


def staged_seal(checkout: Checkout, selected: list[str]) -> dict:
    head = checkout.fact("rev-parse", "--verify", "--quiet", "HEAD", missing=1)
    if (
        head
        and checkout.fact("show-ref", "--verify", "--hash", "--", "HEAD", missing=128)
        != head
    ):
        raise CommitHold("Git HEAD is ambiguous")
    branch = checkout.fact("symbolic-ref", "--quiet", "--no-recurse", "HEAD", missing=1)
    if branch and (
        not branch.startswith("refs/heads/")
        or checkout.fact("symbolic-ref", "--quiet", "--no-recurse", branch, missing=1)
    ):
        raise CommitHold("Git HEAD requires a direct local branch")
    for operation in IN_PROGRESS:
        path = Path(
            checkout.fact(
                "rev-parse", "--path-format=absolute", "--git-path", operation
            )
        )
        if path.exists():
            raise CommitHold(
                f"Resolve the in-progress Git operation at {operation} before committing"
            )
    if checkout.read("ls-files", "--unmerged", "-z"):
        raise CommitHold("Resolve unmerged index entries before committing")
    raw = checkout.read("diff", "--cached", *RAW, "--")
    # Disabling rename detection includes both original and target paths.
    paths = sorted(os.fsdecode(path) for path in raw.split(b"\0")[1::2])
    if not paths or paths != sorted(selected):
        raise CommitHold("Staged paths must exactly match the approved group")
    return {
        "root": str(checkout.path),
        "git_dir": checkout.fact("rev-parse", "--absolute-git-dir"),
        "hooks": checkout.fact(
            "rev-parse", "--path-format=absolute", "--git-path", "hooks"
        ),
        "head": head,
        "branch": branch,
        "paths": paths,
        "staged_sha256": hashlib.sha256(raw).hexdigest(),
    }


def apply_commit(checkout: Checkout, payload: dict) -> int:
    seal = payload["seal"]
    paths = seal["paths"]
    message = payload["message"]
    if not isinstance(message, str) or not message.strip() or "\0" in message:
        raise CommitHold("Supply the approved commit message")
    if staged_seal(checkout, paths) != seal:
        raise CommitHold("Checkout or staged contents changed since approval")
    result = checkout.git("commit", "-F", "-", message=message.encode())
    sys.stderr.buffer.write(result.stdout + result.stderr)
    if result.returncode:
        return result.returncode
    commit = checkout.fact("show-ref", "--verify", "--hash", "--", "HEAD")
    after_branch = checkout.fact(
        "symbolic-ref", "--quiet", "--no-recurse", "HEAD", missing=1
    )
    old_head = seal["head"]
    if old_head:
        actual = checkout.read("diff", *RAW, old_head, commit, "--")
    else:
        actual = checkout.read(
            "diff-tree", "--root", "--no-commit-id", "-r", *RAW, commit
        )
    parents = checkout.fact("show", "-s", "--format=%P", commit).split()
    if (
        after_branch != seal["branch"]
        or parents != ([old_head] if old_head else [])
        or hashlib.sha256(actual).hexdigest() != seal["staged_sha256"]
    ):
        raise CommitHold(
            f"Commit {commit} exists with unexpected effects; inspect before continuing"
        )
    print(json.dumps({"commit": commit, "paths": paths}))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    seal = actions.add_parser(
        "seal", help="compare literal staged paths with the approved group"
    )
    seal.add_argument("root")
    seal.add_argument("paths", nargs="+")
    apply = actions.add_parser(
        "apply", help="read the approved seal and message as JSON on stdin"
    )
    apply.add_argument("root")
    args = parser.parse_args()
    try:
        checkout = Checkout(args.root)
        if args.action == "apply":
            return apply_commit(checkout, json.load(sys.stdin))
        print(json.dumps(staged_seal(checkout, args.paths)))
        return 0
    except (
        CommitHold,
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        TypeError,
    ) as error:
        print(f"Commit held: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
