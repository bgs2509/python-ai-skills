#!/usr/bin/env python3
"""Launch a local, offline Pi checkout with a host-owned assignment."""

import argparse
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

BWRAP = "/usr/bin/bwrap"
ASSIGNMENT_KEYS = {"role", "workspace", "state"}
ROLES = {"coordinator", "worker", "reviewer", "tester"}
SESSION_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
SANDBOX_WORKSPACE = "/workspace"
SESSION_SUBDIR = Path(
    "sessions/--workspace--"
)  # Pi's documented encoding of /workspace.


def absolute_path(raw: str) -> Path:
    path = Path(raw)
    if not path.is_absolute():
        raise ValueError("Host paths must be absolute")
    return path.resolve(strict=True)


def load_assignment(path: Path) -> tuple[str, Path, Path]:
    # The assignment itself is not mounted. Reject redirection to another file.
    if not path.is_absolute():
        raise ValueError("Assignment path must be absolute")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, encoding="utf-8") as source:
        info = os.fstat(source.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
        ):
            raise ValueError(
                "Assignment must be a private regular file owned by the launcher user"
            )
        try:
            data = json.load(source)
        except (ValueError, RecursionError):
            raise ValueError("assignment: invalid JSON") from None
    if not isinstance(data, dict) or set(data) != ASSIGNMENT_KEYS:
        raise ValueError("Expected exactly role, workspace and state in the assignment")
    role = data["role"]
    if not isinstance(role, str) or role not in ROLES:
        raise ValueError("Unrecognized role")
    if not all(isinstance(data[key], str) for key in ("workspace", "state")):
        raise ValueError("Workspace and state must be absolute paths")
    workspace, state = (absolute_path(data[key]) for key in ("workspace", "state"))
    git_dir = workspace / ".git"
    if git_dir.is_symlink() or not git_dir.is_dir():
        raise ValueError(
            "Workspace must be an independent Git checkout, not a linked worktree"
        )
    info = state.stat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise ValueError("State must be a private directory owned by the launcher user")
    return role, workspace, state


def check_mount_separation(paths: tuple[Path, ...]) -> None:
    for index, path in enumerate(paths):
        for other in paths[index + 1 :]:
            if path.is_relative_to(other) or other.is_relative_to(path):
                raise ValueError(
                    "Workspace, state, assignment and trusted inputs must not overlap"
                )


def scoped_session(state: Path, locator: str) -> str:
    directory = state / SESSION_SUBDIR
    target = Path(locator)
    session_id = locator
    if (
        target.is_absolute()
        and target.suffix == ".jsonl"
        and target.parent
        in (
            directory,
            Path("/profile") / SESSION_SUBDIR,
        )
    ):
        session_id = target.stem.rsplit("_", 1)[-1]
    if not SESSION_ID.fullmatch(session_id):
        raise ValueError(
            "Orca restore requires a full Pi session UUID or its assigned transcript path"
        )
    if directory.resolve() != directory:
        raise ValueError(
            "Session directory must not redirect outside the profile or to another path"
        )
    matches = list(directory.glob(f"*_{session_id}.jsonl"))
    if len(matches) != 1 or matches[0].is_symlink() or not matches[0].is_file():
        raise ValueError("No unique regular session file in the assigned profile")
    if target.is_absolute() and matches[0].name != target.name:
        raise ValueError(
            "Requested transcript does not match the assigned session file"
        )
    with matches[0].open(encoding="utf-8") as session:
        header = json.loads(session.readline(8192))
    if (
        not isinstance(header, dict)
        or header.get("type") != "session"
        or header.get("id") != session_id
        or header.get("cwd") != SANDBOX_WORKSPACE
    ):
        raise ValueError(
            "Session header does not match the assigned workspace and requested ID"
        )
    return str(Path("/profile") / SESSION_SUBDIR / matches[0].name)


def launch_command(args: argparse.Namespace) -> list[str]:
    assignment = Path(args.assignment)
    role, workspace, state = load_assignment(assignment)
    if args.orca and Path.cwd().resolve() != workspace:
        raise ValueError("Orca working directory does not match the assignment")
    session = scoped_session(state, args.session) if args.session is not None else None
    node = absolute_path(args.node)
    packages = absolute_path(args.pi_packages)
    instructions = absolute_path(args.instructions)
    assignment = assignment.resolve()
    if any(path.is_relative_to("/usr") for path in (workspace, state, assignment)):
        raise ValueError(
            "Workspace, assignment and state must be outside the system mount"
        )
    check_mount_separation((workspace, state, assignment, packages, instructions, node))
    if not node.is_file() or not os.access(node, os.X_OK):
        raise ValueError("Node must be an executable file")
    pi_entry = (packages / ".bin/pi").resolve(strict=True)
    if (
        not pi_entry.is_relative_to(packages)
        or not pi_entry.is_file()
        or not instructions.is_file()
    ):
        raise ValueError("Pi executable or shared instructions invalid")
    destination = state / "AGENTS.override.md"
    if destination.is_symlink() or (destination.exists() and not destination.is_file()):
        raise ValueError("Invalid instructions mount point in profile state")
    command = [
        BWRAP,
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--new-session",
        "--die-with-parent",
        "--clearenv",
        "--setenv",
        "PATH",
        "/runtime/bin:/usr/bin:/bin",
        "--setenv",
        "HOME",
        "/profile",
        "--setenv",
        "PI_CODING_AGENT_DIR",
        "/profile",
        "--setenv",
        "TERM",
        "xterm-256color",
        "--ro-bind",
        "/usr",
        "/usr",
        "--dev",
        "/dev",
        "--proc",
        "/proc",
        "--tmpfs",
        "/tmp",
        "--ro-bind",
        str(node),
        "/runtime/bin/node",
        "--ro-bind",
        str(packages),
        "/runtime/packages",
        "--bind",
        str(state),
        "/profile",
        "--ro-bind",
        str(instructions),
        "/profile/AGENTS.override.md",
        "--bind"
        if role in ("worker", "coordinator")
        and not getattr(args, "confirm_only", False)
        else "--ro-bind",
        str(workspace),
        SANDBOX_WORKSPACE,
        "--chdir",
        SANDBOX_WORKSPACE,
    ]
    for name in ("bin", "lib", "lib64", "sbin"):
        if Path(f"/usr/{name}").is_dir():
            command.extend(("--symlink", f"usr/{name}", f"/{name}"))
    command.extend(
        (
            "--",
            "/runtime/bin/node",
            "/runtime/packages/.bin/pi",
            "--no-extensions",
            "--no-mcp",
            "--no-skills",
            "--no-prompt-templates",
        )
    )
    if getattr(args, "confirm_only", False):
        if role != "coordinator" or not args.rpc or not session:
            raise ValueError(
                "Confirmation requires an assigned coordinator session in RPC mode"
            )
        command.append("--no-tools")
    if args.rpc:
        command.extend(("--mode", "rpc"))
    if args.resume:
        command.append("--continue")
    if session:
        command.extend(("--session", session))
    return command


def split_orca_args(argv: list[str]) -> tuple[list[str], bool, list[str]]:
    if "--" not in argv:
        return argv, False, []
    boundary = argv.index("--")
    return argv[:boundary], True, argv[boundary + 1 :]


def assignment_revision(path: Path) -> tuple[int, int, int]:
    info = path.lstat()
    return info.st_dev, info.st_ino, info.st_ctime_ns


def checkout_assignment(root: Path, cwd: Path):
    """Resolve authority only from the host grant bound to this exact checkout."""
    if cwd.parent != root / "workspaces" or not re.fullmatch(
        r"[A-Za-z0-9_-]+", cwd.name
    ):
        raise ValueError("no assignment for checkout")
    grant = root / "grants" / f"{cwd.name}.json"
    if not grant.exists():
        raise ValueError("missing worker assignment")
    revision = assignment_revision(grant)
    role, workspace, state = load_assignment(grant)
    if (workspace, state) != (cwd, root / "roles" / cwd.name) or assignment_revision(
        grant
    ) != revision:
        raise ValueError("crossed worker assignment")
    return grant, revision, role


def run_assigned(command: list[str], path: Path, revision: tuple[int, int, int]) -> int:
    """Fence the whole Bubblewrap process when the host withdraws or replaces its grant."""
    if assignment_revision(path) != revision:
        raise ValueError("Assignment changed during launch")
    with subprocess.Popen(command) as sandbox:
        try:
            while True:
                try:
                    return sandbox.wait(timeout=0.2)
                except subprocess.TimeoutExpired:
                    if assignment_revision(path) != revision:
                        raise ValueError("Running assignment changed; stopping Pi")
        finally:
            if sandbox.poll() is None:
                sandbox.kill()
                sandbox.wait()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("assignment", "node", "pi-packages", "instructions"):
        parser.add_argument(f"--{option}", required=True)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--rpc", action="store_true")
    # A trusted Orca command override ends with `--`. Never forward UI-supplied flags.
    prefix, separator, suffix = split_orca_args(sys.argv[1:])
    args = parser.parse_args(prefix)
    args.orca = separator
    args.session = None
    try:
        if args.orca and args.resume:
            raise ValueError("Orca restore must select a specific session")
        if suffix:
            if len(suffix) != 2 or suffix[0] != "--session":
                raise ValueError(
                    "Orca may only pass --session with an assigned session locator"
                )
            args.session = suffix[1]
        path = Path(args.assignment)
        revision = assignment_revision(path)
        command = launch_command(args)
        code = run_assigned(command, path, revision)
        sys.exit(code if code >= 0 else 128 - code)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Pi launch refused: {error}\n")


if __name__ == "__main__":
    main()
