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
INSTRUCTIONS = "shared/AGENTS.md"
LEGACY_INSTRUCTIONS = "claude-home/CLAUDE.md"
INSTRUCTION_SOURCES = (INSTRUCTIONS, LEGACY_INSTRUCTIONS)
AUDITED_MANIFEST = Path("scripts/skill_inventory_a47f2cb.txt")
# A move requires one removal and one addition. Keep reviewed release changes here.
ADDED: set[tuple[str, str]] = set()
REMOVED: set[tuple[str, str]] = {
    ("docworkflow", "Skills/development-workflows/docworkflow/SKILL.md"),
    ("grace-ask", "Skills/grace/grace-ask/SKILL.md"),
    ("grace-cli", "Skills/grace/grace-cli/SKILL.md"),
    ("grace-execute", "Skills/grace/grace-execute/SKILL.md"),
    ("grace-explainer", "Skills/grace/grace-explainer/SKILL.md"),
    ("grace-fix", "Skills/grace/grace-fix/SKILL.md"),
    ("grace-init", "Skills/grace/grace-init/SKILL.md"),
    ("grace-multiagent-execute", "Skills/grace/grace-multiagent-execute/SKILL.md"),
    ("grace-plan", "Skills/grace/grace-plan/SKILL.md"),
    ("grace-refactor", "Skills/grace/grace-refactor/SKILL.md"),
    ("grace-refresh", "Skills/grace/grace-refresh/SKILL.md"),
    ("grace-reviewer", "Skills/grace/grace-reviewer/SKILL.md"),
    ("grace-setup-subagents", "Skills/grace/grace-setup-subagents/SKILL.md"),
    ("grace-status", "Skills/grace/grace-status/SKILL.md"),
    ("grace-verification", "Skills/grace/grace-verification/SKILL.md"),
}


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


def audited_inventory(manifest: Path) -> set[tuple[str, str]]:
    baseline = set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        name, separator, path = line.partition("\t")
        if not separator or inventory([path]) != [(name, path)]:
            raise ValueError(f"Invalid audited inventory line in {manifest}: {line}")
        baseline.add((name, path))
    if not REMOVED <= baseline or ADDED & baseline:
        raise ValueError(f"Invalid reviewed delta for audited inventory: {manifest}")
    return (baseline - REMOVED) | ADDED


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
    # Include trees to distinguish a missing instructions path from a directory.
    for line in git(
        checkout, "ls-tree", "-r", "-t", "-z", "--full-tree", revision
    ).split("\0"):
        if line:
            metadata, path = line.split("\t", 1)
            paths[path] = metadata.split()[0]
    entries = inventory(list(paths), historical=historical)
    require_inventory(entries, set(entries))
    if not entries:
        raise ValueError(f"No public skills in release {revision}")
    instructions = INSTRUCTIONS
    if historical and instructions not in paths:
        instructions = LEGACY_INSTRUCTIONS
    mapping = {"AGENTS.md": instructions}
    for name, path in entries:
        allowed_name = name.removeprefix("_") if historical else name
        if len(name) > 64 or not SKILL_NAME.fullmatch(allowed_name):
            raise ValueError(f"Invalid skill name in release {revision}: {path}")
        mapping[f"skills/{name}"] = str(Path(path).parent)
    for path in [instructions, *(path for _, path in entries)]:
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


def main() -> int:
    """Check procedure contracts without installing or launching any skill."""
    import argparse
    import json

    from skill_contracts import validate_contracts

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="source checkout or installed profile root",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="write the JSON dependency report to stdout",
    )
    args = parser.parse_args()
    try:
        report = validate_contracts(args.root)
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    if args.report:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"Validated {len(report['skills'])} skill contracts and {len(report['edges'])} dependencies"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
