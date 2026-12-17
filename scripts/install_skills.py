#!/usr/bin/env python3
"""Reconcile Codex and explicitly selected Pi skill links in local profiles."""

import sys

if __name__ == "__main__" and not sys.flags.safe_path:
    # Keep unverified sibling modules off the default import path.
    sys.path.pop(0)

import argparse
import ctypes
import fcntl
import importlib.util
import json
import os
import re
import stat
import subprocess
import uuid
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator

if __name__ == "__main__":
    # Import the exact validator source before consulting any release evidence.
    sys.dont_write_bytecode = True
    sys.pycache_prefix = os.devnull
    module_path = Path(__file__).resolve().with_name("skill_inventory.py")
    spec = importlib.util.spec_from_file_location("skill_inventory", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load installer validator: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

from skill_inventory import (
    INSTRUCTION_SOURCES,
    REVISION,
    SKILL_NAME,
    Release,
    current_release,
    git,
    release,
)

STATE = ".skills-install"
HEAD = "head.json"
JOURNAL = "journal.json"
DIRECTORY = os.O_DIRECTORY | os.O_NOFOLLOW
RUN_ID = re.compile(r"[0-9a-f]{32}")
PI_OVERRIDE = ("AGENTS.override.md", "AGENTS.MD", "CLAUDE.md", "CLAUDE.MD")
SKILL_DESTINATION = re.compile(r"skills/_?[a-z0-9]+(?:-[a-z0-9]+)*")
SKILL_SOURCE = re.compile(r"Skills/[^/.][^/]*/([^/]+)")
RENAME_NOREPLACE = 1
RENAME = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)


def absolute(value: str | Path) -> Path:
    path = Path(value)
    if path.anchor != "/" or ".." in path.parts or path == Path("/"):
        raise ValueError(f"Expected an absolute path without parent traversal: {value}")
    return path


def identity(info: os.stat_result) -> tuple[int, int]:
    return info.st_dev, info.st_ino


@dataclass(frozen=True)
class Directory:
    path: Path
    fd: int | None
    chain: tuple[tuple[int, int], ...]

    @property
    def missing(self) -> tuple[str, ...]:
        return self.path.parts[len(self.chain) :]


def mount_id(fd: int) -> str:
    with Path(f"/proc/self/fdinfo/{fd}").open(encoding="ascii") as info:
        for line in info:
            if line.startswith("mnt_id:"):
                return line.partition(":")[2].strip()
    raise ValueError(f"Unable to verify mount of directory descriptor {fd}")


def open_child(parent: int, name: str, *, create: bool) -> int | None:
    try:
        return os.open(name, DIRECTORY, dir_fd=parent)
    except FileNotFoundError:
        if not create:
            return None
    try:
        os.mkdir(name, 0o700, dir_fd=parent)
    except FileExistsError:
        pass
    else:
        os.fsync(parent)
    return os.open(name, DIRECTORY, dir_fd=parent)


@contextmanager
def directory(path: Path, *, previous: Directory | None = None) -> Iterator[Directory]:
    """Traverse physical directories without following any symbolic link."""
    fd = os.open("/", DIRECTORY)
    chain = [identity(os.fstat(fd))]
    try:
        for index, name in enumerate(path.parts[1:], 2):
            if previous is not None:
                shared = min(len(chain), len(previous.chain))
                if tuple(chain[:shared]) != previous.chain[:shared]:
                    raise ValueError(f"Directory changed after preflight: {path}")
            part = Path(*path.parts[:index])
            try:
                child = open_child(
                    fd,
                    name,
                    create=previous is not None and index > len(previous.chain),
                )
            except OSError as error:
                raise ValueError(
                    f"Unsafe or unavailable directory {part}: {error.strerror}"
                ) from error
            if child is None:
                if previous is not None:
                    raise ValueError(f"Directory disappeared after preflight: {part}")
                break
            os.close(fd)
            fd = child
            chain.append(identity(os.fstat(fd)))
        else:
            yield Directory(path, fd, tuple(chain))
            return
        yield Directory(path, None, tuple(chain))
    finally:
        os.close(fd)


def verify_directory(expected: Directory) -> None:
    with directory(expected.path) as actual:
        if actual.chain != expected.chain or actual.missing != expected.missing:
            raise ValueError(f"Directory changed during installation: {expected.path}")
        if (
            actual.fd is not None
            and expected.fd is not None
            and mount_id(actual.fd) != mount_id(expected.fd)
        ):
            raise ValueError(
                f"Directory mount changed during installation: {expected.path}"
            )


def contains(parent: Directory, child: Directory) -> bool:
    if parent.fd is not None:
        return parent.chain[-1] in child.chain
    if parent.chain[-1] not in child.chain:
        return False
    suffix = child.path.parts[child.chain.index(parent.chain[-1]) + 1 :]
    return suffix[: len(parent.missing)] == parent.missing


@dataclass(frozen=True)
class Profile:
    root: Directory
    skills: Directory
    overrides: tuple[str, ...]

    @property
    def name(self) -> str:
        return str(self.root.path)

    def parent(self, relative: str) -> Directory:
        return self.skills if relative.startswith("skills/") else self.root


def require_separate(left: tuple[Directory, ...], right: tuple[Directory, ...]) -> None:
    if any(
        contains(first, second) or contains(second, first)
        for first in left
        for second in right
    ):
        raise ValueError(
            f"Profile paths alias or overlap: {left[0].path} and {right[0].path}"
        )


@contextmanager
def profiles(
    roots: tuple[Path, ...], source: Path, *, previous: list[Profile] | None = None
) -> Iterator[list[Profile]]:
    with ExitStack() as stack:
        result = []
        source_dir = stack.enter_context(directory(source))
        target_roots = [
            stack.enter_context(
                directory(path, previous=previous[index].root if previous else None)
            )
            for index, path in enumerate(roots)
        ]
        if len(target_roots) == 2:
            first_root, second_root = target_roots
            require_separate((first_root,), (second_root,))
        if previous is not None:
            lock_roots(target_roots)
        for index, path in enumerate(roots):
            root = target_roots[index]
            if contains(root, source_dir) or contains(source_dir, root):
                raise ValueError(
                    f"Profile overlaps source checkout: {path} and {source}"
                )
            skills = stack.enter_context(
                directory(
                    path / "skills",
                    previous=previous[index].skills if previous else None,
                )
            )
            if (
                root.fd is not None
                and skills.fd is not None
                and mount_id(root.fd) != mount_id(skills.fd)
            ):
                raise ValueError(
                    f"Skills directory crosses a mount boundary: {skills.path}"
                )
            overrides = PI_OVERRIDE if index else ("AGENTS.override.md",)
            result.append(Profile(root, skills, overrides))
        if len(result) == 2:
            first, second = result
            require_separate((first.root, first.skills), (second.root, second.skills))
        yield result


def lock_roots(roots: list[Directory]) -> None:
    for root in sorted(roots, key=lambda item: item.chain[-1]):
        if root.fd is not None:
            fcntl.flock(root.fd, fcntl.LOCK_EX)
    for root in roots:
        verify_directory(root)


def node_kind(mode: int) -> str:
    if stat.S_ISLNK(mode):
        return "symlink"
    if stat.S_ISDIR(mode):
        return "directory"
    if stat.S_ISREG(mode):
        return "file"
    return "other"


def inode_properties(info: os.stat_result) -> dict:
    return {
        "identity": list(identity(info)),
        "mtime_ns": info.st_mtime_ns,
        "mode": info.st_mode,
        "uid": info.st_uid,
        "gid": info.st_gid,
    }


def observation(fd: int | None, name: str) -> dict:
    if fd is None:
        return {"type": "absent"}
    try:
        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return {"type": "absent"}
    kind = node_kind(info.st_mode)
    if kind != "symlink":
        return {"type": kind}
    target = os.readlink(name, dir_fd=fd)
    check = os.stat(name, dir_fd=fd, follow_symlinks=False)
    if identity(info) != identity(check) or info.st_ctime_ns != check.st_ctime_ns:
        raise ValueError(f"Symbolic link changed while observing {name}")
    return {
        "type": kind,
        "raw_target": target,
        "ctime_ns": info.st_ctime_ns,
        **inode_properties(info),
    }


def same_link(actual: dict, expected: dict | None) -> bool:
    return bool(
        expected is not None
        and actual["type"] == expected["type"] == "symlink"
        # Renaming the link changes ctime; readlink can change atime.
        and all(
            actual[field] == expected[field]
            for field in ("identity", "raw_target", "mtime_ns", "mode", "uid", "gid")
        )
    )


@contextmanager
def private_directory(
    parent: int | None, name: str, *, create: bool = False
) -> Iterator[int | None]:
    if parent is None:
        yield None
        return
    try:
        fd = os.open(name, DIRECTORY, dir_fd=parent)
    except FileNotFoundError:
        if not create:
            yield None
            return
        os.mkdir(name, 0o700, dir_fd=parent)
        os.fsync(parent)
        fd = os.open(name, DIRECTORY, dir_fd=parent)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise ValueError(f"Installer state must be owned and private: {name}")
        if mount_id(fd) != mount_id(parent):
            raise ValueError(f"Installer state crosses a mount boundary: {name}")
        yield fd
    finally:
        os.close(fd)


def read_record(parent: int | None, name: str) -> dict | None:
    if parent is None:
        return None
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, encoding="utf-8") as file:
        info = os.fstat(file.fileno())
        if not (
            stat.S_ISREG(info.st_mode)
            and stat.S_IMODE(info.st_mode) == 0o600
            and info.st_uid == os.geteuid()
            and info.st_nlink == 1
        ):
            raise ValueError(f"Installer record must be a private regular file: {name}")
        record = json.load(file)
    if not isinstance(record, dict):
        raise ValueError(f"Invalid installer record: {name}")
    return record


def write_record(parent: int, name: str, record: dict) -> None:
    pending = f".write-{uuid.uuid4().hex}"
    fd = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=parent)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        json.dump(record, file, sort_keys=True)
        file.write("\n")
        file.flush()
        os.fsync(file.fileno())
    # State files live in a validated, private directory under the profile lock.
    os.replace(pending, name, src_dir_fd=parent, dst_dir_fd=parent)
    os.fsync(parent)


@contextmanager
def run_directory(
    root_fd: int | None, run_id: str, *, create: bool = False
) -> Iterator[int]:
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
        raise ValueError("Invalid installer transaction identifier")
    with private_directory(root_fd, STATE, create=create) as state_fd:
        with private_directory(state_fd, run_id, create=create) as fd:
            if fd is None:
                raise ValueError(f"Missing private installer transaction: {run_id}")
            yield fd


def head(profile: Profile) -> dict | None:
    with private_directory(profile.root.fd, STATE) as state_fd:
        return read_record(state_fd, HEAD)


def journal(pointer: dict, member: Profile) -> dict:
    primary = absolute(pointer["primary"])
    with directory(primary) as root:
        with run_directory(root.fd, pointer["run"]) as fd:
            record = read_record(fd, JOURNAL)
    if record is None or record.get("version") != 1 or record.get("pointer") != pointer:
        raise ValueError(f"Invalid installer journal for {member.name}")
    enrolled = record.get("profiles")
    if not (
        isinstance(enrolled, list)
        and 1 <= len(enrolled) <= 2
        and enrolled[0] == str(primary)
        and all(
            isinstance(item, str) and str(absolute(item)) == item for item in enrolled
        )
        and len(set(enrolled)) == len(enrolled)
        and member.name in enrolled
        and record.get("phase")
        in {"enrolling", "applying", "applied", "rolling_back", "rolled_back"}
    ):
        raise ValueError(f"Invalid installer journal for {member.name}")
    return record


@dataclass(frozen=True)
class Ownership:
    kind: str
    release: Release
    installed: dict[str, dict] | None = None


def receipt(profile: Profile, pointer: dict | None) -> Ownership | None:
    visited = set()
    while pointer is not None:
        key = (pointer["primary"], pointer["run"])
        if key in visited:
            raise ValueError(f"Cyclic installer receipt for {profile.name}")
        visited.add(key)
        previous = journal(pointer, profile)
        if previous["phase"] == "rolled_back":
            pointer = previous["previous"][profile.name]
            continue
        if previous["phase"] != "applied":
            raise ValueError(
                f"Pending installation for {profile.name}; run recover with its original profiles"
            )
        if previous["directories"][profile.name] != profile_identity(profile):
            raise ValueError(
                f"Profile directory differs from its installation receipt: {profile.name}"
            )
        return verified_receipt(previous, profile.name)
    return None


def recorded_source(record: dict) -> Release:
    source = record["source"]
    entries, revision = source["entries"], source["revision"]
    root = absolute(source["root"])
    if not (
        isinstance(revision, str)
        and REVISION.fullmatch(revision)
        and isinstance(entries, dict)
        and entries.get("AGENTS.md") in INSTRUCTION_SOURCES
        and len(entries) > 1
    ):
        raise ValueError(f"Invalid recorded release for {root}")
    for relative, source_path in entries.items():
        if relative != "AGENTS.md":
            source_match = SKILL_SOURCE.fullmatch(source_path)
            if (
                source_match is None
                or not SKILL_DESTINATION.fullmatch(relative)
                or not SKILL_NAME.fullmatch(source_match[1])
                or relative != f"skills/{source_match[1]}"
            ):
                raise ValueError(
                    f"Invalid managed path in installation receipt: {relative}"
                )
    return Release(root, revision, entries)


def verified_receipt(record: dict, profile: str) -> Ownership:
    prior = recorded_source(record)
    installed = record["installed"][profile]
    if not isinstance(installed, dict) or prior.entries.keys() != installed.keys():
        raise ValueError(f"Invalid installation receipt for {profile}")
    for relative, link in installed.items():
        if not recorded_link(link, prior.target(relative)):
            raise ValueError(
                f"Invalid managed link in installation receipt: {relative}"
            )
    return Ownership("private-receipt", prior, installed)


def recorded_link(link: dict | None, target: str) -> bool:
    return (
        isinstance(link, dict)
        and link.get("type") == "symlink"
        and link.get("raw_target") == target
        and isinstance(link.get("identity"), list)
        and len(link["identity"]) == 2
        and all(isinstance(value, int) and value >= 0 for value in link["identity"])
        and all(
            isinstance(link.get(field), int)
            for field in ("ctime_ns", "mtime_ns", "mode", "uid", "gid")
        )
    )


def ownership(relative: str, observed: dict, prior: Ownership | None) -> dict | None:
    if prior is None or observed["type"] != "symlink":
        return None
    old = prior.release
    if relative not in old.entries or observed["raw_target"] != old.target(relative):
        return None
    if prior.installed is not None and not same_link(
        observed, prior.installed[relative]
    ):
        return None
    return {
        "type": prior.kind,
        "release_root": str(old.root),
        "release_revision": old.revision,
        "managed_source": old.entries[relative],
    }


def operation(
    relative: str, profile: Profile, wanted: str | None, prior: Ownership | None
) -> dict:
    parent = profile.parent(relative)
    name = Path(relative).name
    try:
        observed = observation(parent.fd, name)
    except (OSError, ValueError) as error:
        raise ValueError(f"{parent.path / name}: {error}") from error
    proof = ownership(relative, observed, prior)
    recorded = (
        prior is not None
        and prior.installed is not None
        and relative in prior.installed
    )
    if proof is None and (recorded or observed["type"] != "absent"):
        action = "conflict"
    elif observed["type"] == "absent":
        action = "create" if wanted else "absent"
    elif wanted == observed["raw_target"]:
        action = "keep"
    else:
        action = "replace" if wanted else "retire"
    return {
        "profile": profile.name,
        "relative": relative,
        "destination": str(parent.path / name),
        "observed": observed,
        "desired_target": wanted,
        "ownership": proof,
        "action": action,
        "reversal": {"create": "remove", "retire": "restore", "replace": "restore"}.get(
            action
        ),
    }


def change_set(
    selected: list[Profile], source: Release, previous: Release | None
) -> tuple[dict, dict]:
    pointers = {profile.name: head(profile) for profile in selected}
    operations = []
    for profile in selected:
        prior = receipt(profile, pointers[profile.name])
        if prior is None and previous is not None:
            prior = Ownership("verified-previous-release", previous)
        targets = set(source.entries)
        if prior is not None:
            targets.update(prior.release.entries)
        for relative in sorted(targets | set(profile.overrides)):
            wanted = source.target(relative) if relative in source.entries else None
            operations.append(operation(relative, profile, wanted, prior))
    plan = {
        "source": {
            "root": str(source.root),
            "revision": source.revision,
            "entries": source.entries,
        },
        "profiles": [profile.name for profile in selected],
        "operations": operations,
    }
    return plan, pointers


def require_clear(plan: dict) -> None:
    conflicts = [
        f"{op['destination']} ({op['observed']['type']})"
        for op in plan["operations"]
        if op["action"] == "conflict"
    ]
    if conflicts:
        raise ValueError(
            "Unmanaged or ambiguous destinations:\n  " + "\n  ".join(conflicts)
        )


def pending_operations(plan: dict) -> list[dict]:
    return [op for op in plan["operations"] if op["reversal"] is not None]


def needs_receipt(plan: dict) -> bool:
    return any(
        op["action"] == "keep"
        and op["ownership"]["type"] == "verified-previous-release"
        for op in plan["operations"]
    )


def require_native_move() -> Callable[[int, bytes, int, bytes, int], int]:
    if RENAME is None or not hasattr(os, "O_PATH"):
        raise ValueError("This installer requires Linux no-replace rename support")
    return RENAME


def move(source_fd: int, source: str, dest_fd: int, dest: str) -> None:
    rename = require_native_move()
    if rename(
        source_fd, os.fsencode(source), dest_fd, os.fsencode(dest), RENAME_NOREPLACE
    ):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), dest)
    os.fsync(source_fd)
    if dest_fd != source_fd:
        os.fsync(dest_fd)


def take(
    parent: Directory,
    name: str,
    work: int,
    slot: str,
    expected: dict,
    *,
    prepared: bool,
) -> None:
    """Move a verified symlink aside and retain any unexpected intervening file."""
    verify_directory(parent)
    assert parent.fd is not None
    try:
        pinned = os.open(name, os.O_PATH | os.O_NOFOLLOW, dir_fd=parent.fd)
    except FileNotFoundError as error:
        raise ValueError("Destination disappeared before the move") from error
    try:
        actual = observation(parent.fd, name)
        if not (
            same_link(actual, expected)
            and list(identity(os.fstat(pinned))) == expected["identity"]
            and (prepared or actual == expected)
        ):
            raise ValueError("Destination changed before the move")
        move(parent.fd, name, work, slot)
        if not same_link(observation(work, slot), expected):
            put_back_foreign(parent, name, work, slot)
    finally:
        os.close(pinned)


def put_back_foreign(parent: Directory, name: str, work: int, slot: str) -> None:
    assert parent.fd is not None
    verify_directory(parent)
    try:
        move(work, slot, parent.fd, name)
    except FileExistsError as error:
        retained = Path(os.readlink(f"/proc/self/fd/{work}")) / slot
        raise ValueError(
            f"Destination was changed again; intervening entry retained at {retained}"
        ) from error
    raise ValueError("Intervening entry restored; destination remains unresolved")


def prepare(work: int, slot: int, target: str) -> dict:
    staged = f"new-{slot}"
    os.symlink(target, staged, dir_fd=work)
    # Keep the new inode alive even if another writer deletes the published name.
    # A same-target replacement can then never acquire its recorded identity.
    os.link(
        staged,
        f"witness-{slot}",
        src_dir_fd=work,
        dst_dir_fd=work,
        follow_symlinks=False,
    )
    os.fsync(work)
    return observation(work, staged)


def publish(parent: Directory, op: dict, work: int, slot: int) -> None:
    verify_directory(parent)
    assert parent.fd is not None
    name = Path(op["relative"]).name
    if op["observed"]["type"] == "symlink":
        take(parent, name, work, f"old-{slot}", op["observed"], prepared=False)
    if op["after"] is not None:
        staged = f"new-{slot}"
        if not same_link(observation(work, staged), op["after"]):
            raise ValueError("Prepared link changed before publication")
        verify_directory(parent)
        move(work, staged, parent.fd, name)
    elif observation(parent.fd, name)["type"] != "absent":
        raise ValueError("Another writer populated the retired destination")


def witness_matches(work: int, name: str, expected: dict) -> bool:
    try:
        info = os.stat(name, dir_fd=work, follow_symlinks=False)
    except FileNotFoundError:
        return False
    # The witness shares the published inode. Reading its target would update
    # the access time of the destination even when we decline to move it.
    return stat.S_ISLNK(info.st_mode) and all(
        expected[key] == value for key, value in inode_properties(info).items()
    )


def reverse(parent: Directory, op: dict, work: int, slot: int) -> None:
    verify_directory(parent)
    assert parent.fd is not None
    name = Path(op["relative"]).name
    before, after = op["observed"], op["after"]
    old_slot, new_slot = f"old-{slot}", f"new-{slot}"
    if after is not None and not witness_matches(work, f"witness-{slot}", after):
        raise ValueError(
            "Published link changed or its witness is unavailable in the private journal"
        )
    old, staged = observation(work, old_slot), observation(work, new_slot)
    for parked, saved, position in ((old, before, old_slot), (staged, after, new_slot)):
        if parked["type"] != "absent" and not same_link(parked, saved):
            put_back_foreign(parent, name, work, position)
    current = observation(parent.fd, name)
    original = current == before or same_link(current, before)
    if (
        original
        and old["type"] == "absent"
        and (after is None or same_link(staged, after))
    ):
        return
    if same_link(current, after) and staged["type"] == "absent":
        take(parent, name, work, new_slot, after, prepared=True)
    elif current["type"] != "absent":
        raise ValueError("Destination differs from the recorded postcondition")
    elif after is not None and not same_link(staged, after):
        raise ValueError("Published link was removed by another writer")
    if before["type"] != "absent":
        if not same_link(old, before):
            raise ValueError("Original link is unavailable in the private journal")
        verify_directory(parent)
        move(work, old_slot, parent.fd, name)


def run_directories(
    selected: list[Profile], pointer: dict, stack: ExitStack, *, create: bool
) -> dict[str, int]:
    return {
        profile.name: stack.enter_context(
            run_directory(profile.root.fd, pointer["run"], create=create)
        )
        for profile in selected
    }


def profile_identity(profile: Profile) -> dict:
    return {
        "root": [list(item) for item in profile.root.chain],
        "skills": [list(item) for item in profile.skills.chain],
    }


def publish_head(profile: Profile, pointer: dict, expected: dict | None) -> None:
    verify_directory(profile.root)
    with private_directory(profile.root.fd, STATE) as state_fd:
        if state_fd is None or read_record(state_fd, HEAD) != expected:
            raise ValueError(f"Private installer head changed: {profile.name}")
        write_record(state_fd, HEAD, pointer)


def update_phase(work: int, record: dict, phase: str) -> None:
    record["phase"] = phase
    write_record(work, JOURNAL, record)


def confirm_install(
    selected: list[Profile], operations: list[dict]
) -> dict[str, dict[str, dict]]:
    installed: dict[str, dict[str, dict]] = {}
    members = {profile.name: profile for profile in selected}
    for profile in selected:
        verify_directory(profile.root)
        verify_directory(profile.skills)
        installed[profile.name] = {}
    for op in operations:
        profile = members[op["profile"]]
        relative = op["relative"]
        actual = observation(profile.parent(relative).fd, Path(relative).name)
        if op["desired_target"] is None:
            matches = actual["type"] == "absent"
        else:
            matches = same_link(actual, op.get("after", op["observed"]))
            installed[profile.name][relative] = actual
        if not matches:
            raise ValueError(
                f"{op['destination']} changed after publication; run recover with the same profiles"
            )
    return installed


def run_install(selected: list[Profile], plan: dict, pointers: dict) -> int:
    pointer = {"primary": selected[0].name, "run": uuid.uuid4().hex}
    changes = pending_operations(plan)
    record = {
        "version": 1,
        "pointer": pointer,
        "source": plan["source"],
        "profiles": plan["profiles"],
        "directories": {
            profile.name: profile_identity(profile) for profile in selected
        },
        "previous": pointers,
        "changes": changes,
    }
    with ExitStack() as stack:
        work = run_directories(selected, pointer, stack, create=True)
        primary_fd = work[selected[0].name]
        update_phase(primary_fd, record, "enrolling")
        for profile in selected:
            publish_head(profile, pointer, pointers[profile.name])
        for slot, op in enumerate(changes):
            target = op["desired_target"]
            op["after"] = (
                prepare(work[op["profile"]], slot, target)
                if target is not None
                else None
            )
        update_phase(primary_fd, record, "applying")
        members = {profile.name: profile for profile in selected}
        for slot, op in enumerate(changes):
            try:
                publish(
                    members[op["profile"]].parent(op["relative"]),
                    op,
                    work[op["profile"]],
                    slot,
                )
            except (OSError, ValueError) as error:
                raise ValueError(
                    f"{op['destination']}: {error}; run recover with the same profiles"
                ) from error
        record["installed"] = confirm_install(selected, plan["operations"])
        update_phase(primary_fd, record, "applied")
    return len(changes)


def require_scope_unchanged(initial: list[Profile], selected: list[Profile]) -> None:
    for before, after in zip(initial, selected, strict=True):
        for old, new in ((before.root, after.root), (before.skills, after.skills)):
            if old.chain != new.chain[: len(old.chain)] or (
                old.fd is not None and new.fd is None
            ):
                raise ValueError(f"Directory changed after preflight: {old.path}")


def install(roots: tuple[Path, ...], source: Release, previous: Release | None) -> int:
    with profiles(roots, source.root) as initial:
        plan, pointers = change_set(initial, source, previous)
        require_clear(plan)
        writes = bool(pending_operations(plan)) or needs_receipt(plan)
        if writes:
            require_native_move()
        with profiles(roots, source.root, previous=initial) as selected:
            require_scope_unchanged(initial, selected)
            rechecked, latest = change_set(selected, source, previous)
            require_clear(rechecked)
            if plan != rechecked or pointers != latest:
                raise ValueError(
                    "Installation observations changed after preflight; run preview again"
                )
            return run_install(selected, rechecked, latest) if writes else 0


def verify_rollback(record: dict, selected: list[Profile]) -> None:
    if record["profiles"] != [profile.name for profile in selected]:
        raise ValueError(
            f"Rollback requires the original profiles: {record['profiles']}"
        )
    enrolling = record["phase"] == "enrolling"
    for profile in selected:
        verify_directory(profile.skills)
        if record["directories"][profile.name] != profile_identity(profile):
            raise ValueError(
                f"Profile directory changed; rollback pending: {profile.name}"
            )
        if not enrolling and head(profile) != record["pointer"]:
            raise ValueError(
                f"Profile has another installation; rollback pending: {profile.name}"
            )
    if not enrolling:
        verify_changes(record)


def verify_changes(record: dict) -> None:
    source = recorded_source(record)
    seen = set()
    for op in record["changes"]:
        relative, profile = op["relative"], op["profile"]
        key = (profile, relative)
        if (
            (relative != "AGENTS.md" and not SKILL_DESTINATION.fullmatch(relative))
            or profile not in record["profiles"]
            or key in seen
            or str(Path(profile) / relative) != op["destination"]
        ):
            raise ValueError(f"Invalid managed rollback destination: {relative}")
        seen.add(key)
        before, after = op["observed"], op["after"]
        if before != {"type": "absent"}:
            proof = op["ownership"]
            source_path = proof["managed_source"]
            root = absolute(proof["release_root"])
            name = Path(relative).name
            allowed = (
                source_path in INSTRUCTION_SOURCES
                if relative == "AGENTS.md"
                else (
                    source_path == name
                    or (
                        (match := SKILL_SOURCE.fullmatch(source_path)) is not None
                        and match[1] == name
                    )
                )
            )
            if not (allowed and recorded_link(before, str(root / source_path))):
                raise ValueError(f"Invalid recorded prior link: {op['destination']}")
        if relative in source.entries:
            if not recorded_link(after, source.target(relative)):
                raise ValueError(
                    f"Invalid recorded installed link: {op['destination']}"
                )
        elif after is not None or before == {"type": "absent"}:
            raise ValueError(f"Invalid recorded retirement: {op['destination']}")


def rollback_changes(
    record: dict, selected: list[Profile], work: dict[str, int]
) -> int:
    members = {profile.name: profile for profile in selected}
    changes = record["changes"]
    primary = work[selected[0].name]
    update_phase(primary, record, "rolling_back")
    conflicts = []
    for slot in reversed(range(len(changes))):
        op = changes[slot]
        relative = op["relative"]
        profile = members[op["profile"]]
        parent = profile.parent(relative)
        try:
            reverse(parent, op, work[profile.name], slot)
        except (OSError, ValueError) as error:
            conflicts.append(f"{parent.path / Path(relative).name}: {error}")
    if conflicts:
        raise ValueError("Rollback pending:\n  " + "\n  ".join(conflicts))
    update_phase(primary, record, "rolled_back")
    return len(changes)


def rollback(
    roots: tuple[Path, ...], source: Path, *, pending_only: bool = False
) -> int:
    with profiles(roots, source) as selected:
        lock_roots([profile.root for profile in selected])
        pointer = head(selected[0])
        if pointer is None:
            return 0
        record = journal(pointer, selected[0])
        phase = record["phase"]
        if phase == "rolled_back" or (pending_only and phase == "applied"):
            return 0
        if phase != "applied" and not pending_only:
            raise ValueError(
                "An installation is pending; run recover with the original profiles"
            )
        verify_rollback(record, selected)
        with ExitStack() as stack:
            work = run_directories(selected, pointer, stack, create=False)
            if phase == "enrolling":
                update_phase(work[selected[0].name], record, "rolled_back")
                return 0
            require_native_move()
            return rollback_changes(record, selected, work)


def previous_release(checkout: Path, root: Path, revision: str) -> Release:
    previous = release(checkout, root, revision, historical=True)
    with directory(root) as old:
        if old.fd is not None:
            if (
                Path(git(root, "rev-parse", "--show-toplevel").removesuffix("\n"))
                != root
            ):
                raise ValueError(f"Previous root is not the Git checkout root: {root}")
            git(root, "merge-base", "--is-ancestor", revision, "HEAD")
    return previous


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("preview", "apply", "recover", "rollback"))
    parser.add_argument(
        "--codex-home",
        type=absolute,
        help="Codex profile (default: CODEX_HOME or ~/.codex)",
    )
    parser.add_argument(
        "--pi-home", type=absolute, help="absolute Pi profile to include explicitly"
    )
    parser.add_argument(
        "--previous-root",
        type=absolute,
        help="exact previously installed checkout root",
    )
    parser.add_argument(
        "--previous-revision",
        help="full locally available Git commit for that checkout",
    )
    args = parser.parse_args(argv)
    checkout = Path(__file__).resolve().parents[1]
    try:
        codex = args.codex_home or absolute(
            os.environ.get("CODEX_HOME") or Path.home() / ".codex"
        )
        roots = (codex, args.pi_home) if args.pi_home else (codex,)
        if bool(args.previous_root) != bool(args.previous_revision):
            raise ValueError("Supply both --previous-root and --previous-revision")
        if args.command in {"recover", "rollback"}:
            if args.previous_root:
                raise ValueError(
                    f"{args.command.capitalize()} uses the private journal for previous-release evidence"
                )
            recovering = args.command == "recover"
            count = rollback(roots, checkout, pending_only=recovering)
            action = "Recovery" if recovering else "Rollback"
            print(f"{action} completed for {count} recorded paths.")
            return 0
        source = current_release(checkout)
        previous = None
        if args.previous_root:
            previous = previous_release(
                checkout, args.previous_root, args.previous_revision
            )
        if args.command == "preview":
            with profiles(roots, checkout) as selected:
                plan, _ = change_set(selected, source, previous)
            print(json.dumps(plan, indent=2))
            require_clear(plan)
        else:
            print(f"Applied {install(roots, source, previous)} destination changes.")
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as error:
        print(f"Installation error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
