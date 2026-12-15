"""Private state, file-scoped delivery and an offline execution boundary."""

import hashlib
import json
import os
import resource
import signal
import stat
import subprocess
import sys
import sysconfig
import tempfile
import time
from collections.abc import Callable
from contextlib import ExitStack, contextmanager
from pathlib import Path, PurePosixPath

from resolve_route import require

DIRECTORY = os.O_DIRECTORY | os.O_NOFOLLOW
REGULAR = os.O_NOFOLLOW | os.O_NONBLOCK
BWRAP = "/usr/bin/bwrap"
MAX_METADATA = 1024 * 1024
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM)


class LaunchFailed(Exception):
    """The sandbox executable did not start."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encode(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()


def absolute(value: str) -> Path:
    path = Path(value)
    require(
        path.is_absolute() and ".." not in path.parts, "Expected an absolute local path"
    )
    return path


def relative(value: str) -> PurePosixPath:
    path = PurePosixPath(value)
    require(
        not path.is_absolute()
        and ".." not in path.parts
        and str(path) == value
        and path.name,
        "Expected a normal workspace-relative path",
    )
    return path


@contextmanager
def directory(root: Path, parts=()):
    fd = os.open("/", DIRECTORY)
    try:
        for part in (*root.parts[1:], *parts):
            child = os.open(part, DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def read_at(parent: int, name: str, limit: int) -> bytes:
    with os.fdopen(os.open(name, REGULAR, dir_fd=parent), "rb") as source:
        metadata = os.fstat(source.fileno())
        require(stat.S_ISREG(metadata.st_mode), "Expected a regular file")
        require(metadata.st_size <= limit, "File exceeds its byte limit")
        data = source.read(limit + 1)
    require(len(data) <= limit, "File exceeds its byte limit")
    return data


def read_file(path: Path, limit: int = MAX_METADATA) -> bytes:
    absolute(str(path))
    with directory(path.parent) as parent:
        return read_at(parent, path.name, limit)


def private_directory(path: Path) -> None:
    with directory(path) as fd:
        metadata = os.fstat(fd)
        require(
            metadata.st_uid == os.geteuid() and metadata.st_mode & 0o077 == 0,
            "Operation state must be in a private directory owned by the caller",
        )


def save_state(path: Path, state: dict) -> None:
    data = encode(state)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as copy:
        temporary = Path(copy.name)
        try:
            copy.write(data)
            copy.flush()
            os.fsync(copy.fileno())
            os.replace(temporary, path)
            with directory(path.parent) as parent:
                os.fsync(parent)
        finally:
            temporary.unlink(missing_ok=True)


def probe(parent: int, name: str, limit: int) -> str | None:
    try:
        return sha256(read_at(parent, name, limit))
    except FileNotFoundError:
        return None


def create(parent: int, name: str, data: bytes, check_budget) -> None:
    """Publish a complete file exclusively, with no named staging file."""
    fd = os.open(".", os.O_TMPFILE | os.O_RDWR, mode=0o600, dir_fd=parent)
    with os.fdopen(fd, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(fd)
        check_budget()
        os.link(f"/proc/self/fd/{fd}", name, dst_dir_fd=parent, follow_symlinks=True)
        os.fsync(parent)


def set_limits(limit: int) -> None:
    resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def capsule(sync: int, descriptors: list[tuple[int, str]], answer: int) -> list[str]:
    multiarch = sysconfig.get_config_var("MULTIARCH")
    libraries = f"/usr/lib/{multiarch}"
    stdlib = sysconfig.get_path("stdlib")
    python = str(Path(sys.executable).resolve())
    command = [
        BWRAP,
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--sync-fd",
        str(sync),
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
    ]
    for path in (libraries, "/usr/lib64", stdlib):
        command.extend(["--ro-bind", path, path])
    command.extend(
        [
            "--ro-bind",
            python,
            "/usr/bin/python3",
            "--bind-fd",
            str(answer),
            "/answer.json",
        ]
    )
    for fd, path in descriptors:
        command.extend(["--ro-bind-data", str(fd), path])
    return command + ["--", "/usr/bin/python3", "-I", "-S", "-B", "/provider.py"]


@contextmanager
def memory_file(data: bytes):
    with os.fdopen(os.memfd_create("operation-input"), "w+b") as file:
        file.write(data)
        file.seek(0)
        yield file


def wait_child(
    child: subprocess.Popen, deadline: float, interrupted: list[int]
) -> str | int:
    while not interrupted and time.monotonic() < deadline:
        try:
            return child.wait(timeout=min(0.05, max(0, deadline - time.monotonic())))
        except subprocess.TimeoutExpired:
            continue
    return "interrupted" if interrupted else "timeout"


def execute(
    folder: Path,
    operation_lock: int,
    provider: bytes,
    inputs: list[bytes],
    packet: bytes,
    deadline: float,
    limit: int,
    interrupted: list[int],
    on_start: Callable[[], None],
) -> str | int:
    with ExitStack() as stack:
        try:
            provider_file = stack.enter_context(memory_file(provider))
            descriptors = [(provider_file.fileno(), "/provider.py")]
            for index, data in enumerate(inputs):
                source = stack.enter_context(memory_file(data))
                descriptors.append((source.fileno(), f"/inputs/{index}"))
            stdin = stack.enter_context(memory_file(packet))
            answer = stack.enter_context(
                (folder / "answer.json").open("xb", buffering=0)
            )
            diagnostics = stack.enter_context(
                (folder / "diagnostics").open("xb", buffering=0)
            )
            command = capsule(operation_lock, descriptors, answer.fileno())
            require(
                time.monotonic() < deadline and not interrupted,
                "Launch budget ended before process start",
            )
            child = subprocess.Popen(
                command,
                stdin=stdin,
                stdout=diagnostics,
                stderr=subprocess.STDOUT,
                env={},
                cwd="/",
                pass_fds=(
                    operation_lock,
                    answer.fileno(),
                    *(fd for fd, _ in descriptors),
                ),
                preexec_fn=lambda: set_limits(limit),
            )
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            reason = error.strerror if isinstance(error, OSError) else str(error)
            raise LaunchFailed(reason or "Sandbox launch failed") from error
        try:
            on_start()
            return wait_child(child, deadline, interrupted)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=2)
            os.fsync(answer.fileno())
