"""Apply one remote phase from the git-finish coordinator's approved scope.

The coordinator establishes user authority, verifies the release evidence, and
stores the immutable scope outside the checkout. This helper checks the scope
against live Git evidence and records consumption before any possible push.
"""

import argparse
import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
import subprocess
import sys
from contextlib import contextmanager
from functools import cache
from pathlib import Path
from typing import NamedTuple


PROBE = Path(__file__).resolve().parents[4] / "claude-home/scripts/git-finish-state.sh"
GIT = ("git", "--no-optional-locks", "--no-replace-objects")
OPEN_PRIVATE = os.O_NOFOLLOW | os.O_NONBLOCK
MAX_SCOPE = 64 * 1024
BASE_ACTION = "publish-base"
DELETE_ACTION = "delete-branch"
PENDING_FILES = (
    "MERGE_HEAD",
    "CHERRY_PICK_HEAD",
    "REVERT_HEAD",
    "rebase-apply",
    "rebase-merge",
    "sequencer",
)


class Hold(Exception):
    """The operation lacks exact current evidence or has already been consumed."""


class Remote(NamedTuple):
    name: str
    options: tuple[str, ...]


@cache
def _git_env_names():
    return subprocess.check_output(
        ["git", "rev-parse", "--local-env-vars"], timeout=10
    ).split()


def _run(args, cwd):
    local_names = set(map(os.fsdecode, _git_env_names()))
    env = {k: v for k, v in os.environ.items() if k not in local_names}
    env.update(GIT_NO_LAZY_FETCH="1", LC_ALL="C")
    result = subprocess.run(
        args,
        cwd=cwd,
        env=env,
        capture_output=True,
        timeout=120,
        check=False,
    )
    return subprocess.CompletedProcess(
        args, result.returncode, os.fsdecode(result.stdout), os.fsdecode(result.stderr)
    )


def _git(run, cwd, *args, allowed=(0,)):
    result = run([*GIT, *args], cwd)
    if result.returncode not in allowed:
        raise Hold(f"Git evidence unavailable (exit {result.returncode})")
    return result


def _line(value):
    return (
        isinstance(value, str) and value.splitlines() == [value] and "\0" not in value
    )


def _oid(value):
    return isinstance(value, str) and re.fullmatch(
        r"(?:[0-9a-f]{40}|[0-9a-f]{64})", value
    )


def _keys(mapping, names):
    return isinstance(mapping, dict) and mapping.keys() == set(names.split())


def _json_object(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise Hold("Duplicate key in delivery scope")
    return record


def _release(scope):
    release = scope["release"]
    if (
        not _keys(release, "base_tip verification cleanup")
        or release["base_tip"] != scope["base_tip"]
        or not all(
            _line(release[key]) and release[key].strip()
            for key in ("verification", "cleanup")
        )
    ):
        raise Hold(
            "Release evidence must bind verification and cleanup to the exact base tip"
        )
    if not _line(scope["finish_authority"]) or not scope["finish_authority"].strip():
        raise Hold("Missing authority from the original git-finish request")


def _target(scope, action):
    ref, tip = scope["remote_ref"], scope["remote_tip"]
    if not _line(ref) or not ref.startswith("refs/heads/"):
        raise Hold("Expected an exact remote branch ref")
    if tip is not None and (not _oid(tip) or len(tip) != len(scope["base_tip"])):
        raise Hold("Expected a full observed remote tip")
    authority = scope["deletion_authority"]
    if action == BASE_ACTION:
        if ref != scope["base_ref"] or authority is not None:
            raise Hold("Publication requires the exact base ref and its own authority")
        return
    if ref == scope["base_ref"] or tip is None or "--keep-branch" in scope["flags"]:
        raise Hold(
            "Remote deletion requires an approved non-base branch and must respect --keep-branch"
        )
    if (
        not _keys(authority, "common_dir origin_fingerprint ref tip approval")
        or not _line(authority["approval"])
        or not authority["approval"].strip()
        or (
            authority["common_dir"],
            authority["origin_fingerprint"],
            authority["ref"],
            authority["tip"],
        )
        != (scope["common_dir"], scope["origin_fingerprint"], ref, tip)
    ):
        raise Hold(
            "Separate deletion approval does not match the repository, endpoint, ref and tip"
        )


def _scope(raw, action):
    scope = json.loads(raw, object_pairs_hook=_json_object)
    if (
        not _keys(
            scope,
            "action checkout common_dir base_ref base_tip origin_fingerprint flags "
            "remote_ref remote_tip release finish_authority deletion_authority",
        )
        or scope["action"] != action
    ):
        raise Hold("Delivery scope does not match the requested phase")
    if not all(
        _line(scope[key]) and Path(scope[key]).is_absolute()
        for key in ("checkout", "common_dir")
    ):
        raise Hold("Expected exact absolute checkout and common Git directory paths")
    base = scope["base_ref"]
    if (
        not _line(base)
        or not base.startswith("refs/heads/")
        or not _oid(scope["base_tip"])
    ):
        raise Hold("Expected a full local branch ref and commit")
    fingerprint = scope["origin_fingerprint"]
    if not _oid(fingerprint) or len(fingerprint) != 64:
        raise Hold("Expected the approved origin fingerprint")
    flags = scope["flags"]
    if not isinstance(flags, list) or any(
        flag not in ("--no-push", "--keep-branch") for flag in flags
    ):
        raise Hold("Use the original remote and cleanup flags")
    if "--no-push" in flags:
        raise Hold("The original invocation skips remote changes")
    _release(scope)
    _target(scope, action)
    return scope


def _private(fd, *, directory=False):
    info = os.fstat(fd)
    valid = (
        stat.S_ISDIR(info.st_mode)
        if directory
        else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    )
    if not valid or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise Hold("Use an owner-only scope directory and regular files with one link")


@contextmanager
def _scope_file(path):
    if not path.is_absolute() or path.parent.resolve() != path.parent:
        raise Hold(
            "Use an absolute scope path in an existing private directory without symlinks"
        )
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | OPEN_PRIVATE)
    try:
        _private(directory, directory=True)
        with os.fdopen(
            os.open(path.name, os.O_RDONLY | OPEN_PRIVATE, dir_fd=directory), "rb"
        ) as stream:
            _private(stream.fileno())
            raw = stream.read(MAX_SCOPE + 1)
        if len(raw) > MAX_SCOPE:
            raise Hold("Delivery scope exceeds its size limit")
        yield directory, raw
    finally:
        os.close(directory)


@contextmanager
def _consume(directory, name, digest):
    marker = f"{name}.started"
    data = f"{digest}\n".encode("ascii")
    try:
        fd = os.open(
            marker,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY | OPEN_PRIVATE,
            0o600,
            dir_fd=directory,
        )
    except FileExistsError:
        with os.fdopen(
            os.open(marker, os.O_RDONLY | OPEN_PRIVATE, dir_fd=directory), "rb"
        ) as stream:
            _private(stream.fileno())
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if stream.read(len(data) + 1) != data:
                raise Hold("Existing attempt marker does not bind this delivery scope")
            yield True
    else:
        with os.fdopen(fd, "wb") as stream:
            _private(stream.fileno())
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            os.fsync(directory)
            yield False


def _local_probe(scope, run, observed=None):
    checkout = scope["checkout"]
    args = [
        "bash",
        str(PROBE),
        checkout,
        "--without-issues",
        "--base",
        scope["base_ref"],
        *scope["flags"],
    ]
    if observed is not None:
        args += [
            "--expected-tip",
            scope["base_tip"],
            "--remote-tip",
            observed,
            "--expected-origin",
            scope["origin_fingerprint"],
        ]
    result = run(args, checkout)
    report, separator, _ = result.stdout.partition("\n--- log\n")
    fields = dict(line.split("=", 1) for line in report.splitlines() if "=" in line)
    expected = dict(
        mode="base",
        branch=scope["base_ref"][11:],
        remote="yes",
        repo_root=checkout,
        common_dir=scope["common_dir"],
        base_tip=scope["base_tip"],
        branch_tip=scope["base_tip"],
        origin_fingerprint=scope["origin_fingerprint"],
        base_push="pending",
    )
    if (
        result.returncode
        or not separator
        or "error" in fields
        or any(fields.get(key) != value for key, value in expected.items())
    ):
        raise Hold("Checkout, verified base or effective origin changed")
    return fields


def _clean(scope, run):
    cwd = scope["checkout"]
    git_dir = Path(
        _git(run, cwd, "rev-parse", "--absolute-git-dir").stdout.removesuffix("\n")
    )
    if any(os.path.lexists(git_dir / name) for name in PENDING_FILES):
        raise Hold("The verified base checkout has an integration in progress")
    entries = _git(run, cwd, "ls-files", "-v", "-z", "--cached").stdout.split("\0")
    if any(entry and (entry[0].islower() or entry[0] == "S") for entry in entries):
        raise Hold("Git index flags can hide local changes")
    if _git(
        run,
        cwd,
        "-c",
        "core.fsmonitor=false",
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
        "--ignore-submodules=none",
    ).stdout:
        raise Hold("The verified base index and worktree must be clean")


def _endpoint(scope, run):
    cwd = scope["checkout"]
    fetch, push = (
        _git(
            run, cwd, "remote", "get-url", "--all", *flags, "origin"
        ).stdout.removesuffix("\n")
        for flags in ((), ("--push",))
    )
    if not _line(fetch) or not _line(push):
        raise Hold("Expected one effective origin URL in each direction")
    if (
        hashlib.sha256(os.fsencode(fetch) + b"\0" + os.fsencode(push)).hexdigest()
        != scope["origin_fingerprint"]
    ):
        raise Hold("Effective origin URLs changed")
    resolved = _git(run, cwd, "ls-remote", "--get-url", "--", push).stdout
    if resolved != push + "\n":
        raise Hold("The effective push endpoint would be rewritten during observation")
    return push


def _bind_endpoint(scope, endpoint, run):
    # Exact locator rewrite takes precedence over shorter URL patterns. An explicit
    # pushurl disables pushInsteadOf. Git applies insteadOf once to the locator.
    name = f"git-finish-{secrets.token_hex(16)}"
    locator = f"./{name}"
    options = (
        "-c",
        f"remote.{name}.url={locator}",
        "-c",
        f"remote.{name}.pushurl={locator}",
        "-c",
        f"url.{endpoint}.insteadOf={locator}",
    )
    # remote get-url requires a persistent remote. The verbose listing also
    # displays remotes defined only by command-scoped configuration.
    listing = _git(run, scope["checkout"], *options, "remote", "--verbose").stdout
    prefix = f"{name}\t"
    selected = [row for row in listing.split("\n") if row.startswith(prefix)]
    expected = [f"{prefix}{endpoint} (fetch)", f"{prefix}{endpoint} (push)"]
    if selected != expected:
        raise Hold(
            "Git could not bind one verified endpoint for observation and transfer"
        )
    return Remote(name, options)


def _check_local(scope, run, observed=None):
    fields = _local_probe(scope, run, observed)
    _clean(scope, run)
    ref, cwd = scope["remote_ref"], scope["checkout"]
    _git(run, cwd, "check-ref-format", ref)
    if scope["action"] == DELETE_ACTION:
        if fields.get("remote_delete") != "approval-required":
            raise Hold("The original invocation skips remote branch deletion")
        ref_present = (
            _git(
                run, cwd, "show-ref", "--verify", "--quiet", "--", ref, allowed=(0, 1)
            ).returncode
            == 0
        )
        symbolic = (
            _git(
                run, cwd, "symbolic-ref", "--quiet", "--no-recurse", ref, allowed=(0, 1)
            ).returncode
            == 0
        )
        worktrees = _git(
            run, cwd, "worktree", "list", "--porcelain", "-z"
        ).stdout.split("\0")
        if ref_present or symbolic or f"branch {ref}" in worktrees:
            raise Hold("The selected local branch or worktree still needs cleanup")
    return fields, _endpoint(scope, run)


def _observe(scope, remote, run):
    ref = scope["remote_ref"]
    result = _git(
        run,
        scope["checkout"],
        *remote.options,
        "ls-remote",
        "--refs",
        "--exit-code",
        "--",
        remote.name,
        ref,
        allowed=(0, 2),
    )
    if result.returncode == 2 and not result.stdout:
        return None
    tip, separator, actual_ref = result.stdout.removesuffix("\n").partition("\t")
    if (
        result.returncode
        or not separator
        or actual_ref != ref
        or not _oid(tip)
        or len(tip) != len(scope["base_tip"])
    ):
        raise Hold("Push endpoint did not return one exact remote ref and commit")
    return tip


def _require_fast_forward(scope, run):
    previous = scope["remote_tip"]
    if scope["action"] != BASE_ACTION or previous is None:
        return
    cwd = scope["checkout"]
    grafts = _git(
        run, cwd, "rev-parse", "--path-format=absolute", "--git-path", "info/grafts"
    ).stdout.removesuffix("\n")
    if not Path(grafts).is_absolute() or os.path.lexists(grafts):
        raise Hold("Base fast-forward proof requires verified history without grafts")
    result = run(
        [
            "env",
            f"GIT_GRAFT_FILE={os.devnull}",
            *GIT,
            "merge-base",
            "--is-ancestor",
            previous,
            scope["base_tip"],
        ],
        cwd,
    )
    if result.returncode:
        raise Hold(
            "The observed remote commit must be a proven ancestor of the verified base"
        )


def _push(scope, remote, run):
    ref = scope["remote_ref"]
    lease = f"--force-with-lease={ref}:{scope['remote_tip'] or ''}"
    source = scope["base_tip"] if scope["action"] == BASE_ACTION else ""
    args = [
        *GIT,
        *remote.options,
        "push",
        "--no-mirror",
        "--no-follow-tags",
        "--recurse-submodules=no",
        lease,
        "--",
        remote.name,
        f"{source}:{ref}",
    ]
    return run(args, scope["checkout"]).returncode


def _deliver(scope, receipt, run, remote, previous):
    intended = scope["base_tip"] if scope["action"] == BASE_ACTION else None
    observed = receipt["remote_tip"] = _observe(scope, remote, run)
    if observed != intended:
        if previous:
            raise Hold(
                "An earlier attempt consumed this scope and the effect is unverified"
            )
        if observed != scope["remote_tip"]:
            raise Hold("The approved remote ref or tip changed")
        _check_local(scope, run)
        _require_fast_forward(scope, run)
        receipt["transport_exit"] = _push(scope, remote, run)
        _check_local(scope, run)
        observed = receipt["remote_tip"] = _observe(scope, remote, run)
        if receipt["transport_exit"] != 0:
            raise Hold("Git rejected the remote write")
        if observed != intended:
            raise Hold(
                "The independently observed remote result differs from the intended effect"
            )
    fields, _ = _check_local(scope, run, observed)
    if scope["action"] == BASE_ACTION:
        if fields.get("publication") not in {"verified", "remote-matches"}:
            raise Hold("Publication evidence could not be reconciled")
        receipt["tracking_tip"] = fields["tracking_tip"]
        receipt["outcome"] = fields["publication"]
    else:
        receipt["outcome"] = (
            "deleted" if "transport_exit" in receipt else "already-absent"
        )


def main(argv=None, *, run=_run):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=(BASE_ACTION, DELETE_ACTION))
    parser.add_argument("scope", type=Path)
    args = parser.parse_args(argv)
    receipt = {"action": args.action, "outcome": "hold"}
    try:
        with _scope_file(args.scope) as (directory, raw):
            scope = _scope(raw, args.action)
            digest = hashlib.sha256(raw).hexdigest()
            receipt.update(
                scope_sha256=digest,
                remote_ref=scope["remote_ref"],
                base_tip=scope["base_tip"],
                origin_fingerprint=scope["origin_fingerprint"],
            )
            if (
                _git(
                    run,
                    str(args.scope.parent),
                    "rev-parse",
                    "--git-dir",
                    allowed=(0, 128),
                ).returncode
                == 0
            ):
                raise Hold(
                    "Keep the scope and attempt marker outside Git checkouts and metadata"
                )
            _, endpoint = _check_local(scope, run)
            remote = _bind_endpoint(scope, endpoint, run)
            with _consume(directory, args.scope.name, digest) as previous:
                _deliver(scope, receipt, run, remote, previous)
    except Hold as exc:
        receipt["reason"] = str(exc)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        # Git and filesystem diagnostics can contain transport or private path details.
        receipt["reason"] = (
            "Delivery evidence or transport unavailable; reconcile before any further effect"
        )
    print(json.dumps(receipt))
    return 2 if receipt["outcome"] == "hold" else 0


if __name__ == "__main__":
    sys.exit(main())
