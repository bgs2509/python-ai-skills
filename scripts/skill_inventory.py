"""The public skill layout and its mapping in a local Git release."""

import os
import re
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path

ENTRY_PATH = re.compile(r"Skills/[^/]+/([^/]+)/SKILL\.md")
OLD_ENTRY_PATH = re.compile(r"([^/.][^/]*)/SKILL\.md")
SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REVISION = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
INSTRUCTIONS = "claude-home/CLAUDE.md"


def inventory(paths: list[str], *, historical: bool = False) -> list[tuple[str, str]]:
    entries = []
    for path in paths:
        match = ENTRY_PATH.fullmatch(path)
        if match is None and historical:
            match = OLD_ENTRY_PATH.fullmatch(path)
        if match is not None:
            entries.append((match[1], path))
    return entries


def require_inventory(
    actual: list[tuple[str, str]], expected: set[tuple[str, str]]
) -> None:
    seen = set()
    duplicates = set()
    for name, _ in actual:
        if name in seen:
            duplicates.add(name)
        seen.add(name)
    if duplicates:
        raise ValueError(f"Duplicate skill names: {sorted(duplicates)}")
    missing, extra = expected - set(actual), set(actual) - expected
    if missing or extra:
        raise ValueError(
            f"Missing skills: {sorted(missing)}; extra skills: {sorted(extra)}"
        )


def git(root: Path, *args: str) -> str:
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"}
    for key in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        env.pop(key, None)
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
    )
    if result.returncode:
        raise ValueError(
            f"Cannot verify local Git release in {root}: {result.stderr.strip()}"
        )
    return result.stdout


@dataclass(frozen=True)
class Release:
    root: Path
    revision: str
    entries: dict[str, str]

    def target(self, destination: str) -> str:
        return str(self.root / self.entries[destination])


def release(
    checkout: Path, root: Path, revision: str, *, historical: bool = False
) -> Release:
    if (
        not REVISION.fullmatch(revision)
        or git(checkout, "cat-file", "-t", revision).strip() != "commit"
    ):
        raise ValueError(f"Expected a full local Git commit: {revision}")
    paths = {}
    for line in git(checkout, "ls-tree", "-r", "-z", "--full-tree", revision).split(
        "\0"
    ):
        if line:
            metadata, path = line.split("\t", 1)
            paths[path] = metadata.split()[0]
    entries = inventory(list(paths), historical=historical)
    require_inventory(entries, set(entries))
    if not entries:
        raise ValueError(f"No public skills in release {revision}")
    mapping = {"AGENTS.md": INSTRUCTIONS}
    for name, path in entries:
        allowed_name = name.removeprefix("_") if historical else name
        if len(name) > 64 or not SKILL_NAME.fullmatch(allowed_name):
            raise ValueError(f"Invalid skill name in release {revision}: {path}")
        mapping[f"skills/{name}"] = str(Path(path).parent)
    for path in [INSTRUCTIONS, *(path for _, path in entries)]:
        if paths.get(path) not in {"100644", "100755"}:
            raise ValueError(
                f"Expected a tracked regular file in release {revision}: {path}"
            )
    return Release(root, revision, mapping)


def declared_name(path: Path) -> str:
    with path.open(encoding="utf-8") as file:
        if file.readline().strip() == "---":
            names = []
            for line in file:
                if line.strip() == "---":
                    if len(names) == 1:
                        return names[0]
                    break
                if line.startswith("name:"):
                    names.append(line.partition(":")[2].strip())
    raise ValueError(f"Expected one skill name in the frontmatter: {path}")


def current_release(root: Path) -> Release:
    if Path(git(root, "rev-parse", "--show-toplevel").strip()) != root:
        raise ValueError(f"Expected a Git checkout root: {root}")
    source = release(root, root, git(root, "rev-parse", "--verify", "HEAD").strip())
    expected = {
        (Path(destination).name, f"{relative}/SKILL.md")
        for destination, relative in source.entries.items()
        if destination != "AGENTS.md"
    }
    actual = inventory(
        [p.relative_to(root).as_posix() for p in root.glob("Skills/*/*/SKILL.md")]
    )
    require_inventory(actual, expected)
    for name, relative in actual:
        path = root / relative
        require_source_file(root, path)
        if declared_name(path) != name:
            raise ValueError(f"Skill name does not match its directory: {path}")
    require_source_file(root, root / INSTRUCTIONS)
    return source


def require_source_file(root: Path, path: Path) -> None:
    if path.resolve(strict=True) != path or not path.is_relative_to(root):
        raise ValueError(f"Linked or escaped release source: {path}")
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"Expected a regular release file: {path}")
