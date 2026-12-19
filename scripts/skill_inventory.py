"""The public skill layout and its mapping in a local Git release."""

import sys

if __name__ == "__main__" and not sys.flags.safe_path:
    # Keep unverified sibling modules off the default import path.
    sys.path.pop(0)

import hashlib
import importlib.util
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
# The linked content, its runtime dependencies, and the checkout's startup policy.
RELEASE_INPUTS = (
    "Skills",
    "shared",
    "scripts",
    "AGENTS.md",
    "AGENTS.override.md",
    ".codex",
    ".beads/config.yaml",
    ".beads/hooks",
    ".pre-commit-config.yaml",
    "Makefile",
    "makefile",
    "GNUmakefile",
)
# A move requires one removal and one addition. Keep reviewed release changes here.
ADDED: set[tuple[str, str]] = {
    ("session-mode", "Skills/development-workflows/session-mode/SKILL.md"),
    ("v-prepare-behavioral", "Skills/business/v-prepare-behavioral/SKILL.md"),
    ("v-prepare-interview", "Skills/business/v-prepare-interview/SKILL.md"),
    ("v-validate-preparation", "Skills/business/v-validate-preparation/SKILL.md"),
}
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
        [
            "git",
            "--no-optional-locks",
            "--literal-pathspecs",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.ignorecase=false",
            "-c",
            "core.untrackedCache=false",
            "-C",
            str(root),
            *args,
        ],
        capture_output=True,
        timeout=30,
        env=env,
    )
    if result.returncode:
        raise ValueError(
            f"Cannot verify local Git release in {root}: {os.fsdecode(result.stderr).strip()}"
        )
    return os.fsdecode(result.stdout)


def git_tree(root: Path, revision: str, *paths: str) -> dict[str, tuple[str, str]]:
    entries = {}
    records = git(
        root, "ls-tree", "-r", "-t", "-z", "--full-tree", revision, "--", *paths
    )
    for record in records.split("\0")[:-1]:
        metadata, path = record.split("\t", 1)
        mode, _, object_id = metadata.split()
        entries[path] = mode, object_id
    return entries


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
    # Include trees to distinguish a missing instructions path from a directory.
    paths = {path: mode for path, (mode, _) in git_tree(checkout, revision).items()}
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
            names: list[str] = []
            for line in file:
                if line.strip() == "---":
                    if len(names) == 1:
                        return names[0]
                    break
                if line.startswith("name:"):
                    names.append(line.partition(":")[2].strip())
    raise ValueError(f"Expected one skill name in the frontmatter: {path}")


def current_release(root: Path) -> Release:
    if Path(git(root, "rev-parse", "--show-toplevel").removesuffix("\n")) != root:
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
    tree = git_tree(root, source.revision, *RELEASE_INPUTS)
    require_release_index(root, tree)
    algorithm = git(root, "rev-parse", "--show-object-format").strip()
    for relative, (mode, object_id) in tree.items():
        require_worktree_input(root / relative, mode, object_id, algorithm)
    require_no_untracked_inputs(root)
    for name, relative in actual:
        path = root / relative
        if declared_name(path) != name:
            raise ValueError(f"Skill name does not match its directory: {path}")
    return source


def require_release_index(root: Path, tree: dict[str, tuple[str, str]]) -> None:
    expected = {path: entry for path, entry in tree.items() if entry[0] != "040000"}
    index = git(root, "ls-files", "--stage", "-z", "--", *RELEASE_INPUTS)
    for record in index.split("\0")[:-1]:
        metadata, path = record.split("\t", 1)
        mode, object_id, stage = metadata.split()
        if stage != "0" or expected.pop(path, None) != (mode, object_id):
            raise ValueError(f"Staged release source differs from HEAD: {root / path}")
    if expected:
        raise ValueError(
            f"Release source missing from Git index: {root / min(expected)}"
        )


def require_worktree_input(
    path: Path, mode: str, object_id: str, algorithm: str
) -> None:
    try:
        if path.resolve(strict=True) != path:
            raise ValueError(f"Linked or escaped release source: {path}")
        actual = path.lstat().st_mode
    except (FileNotFoundError, NotADirectoryError) as error:
        raise ValueError(f"Missing release source: {path}") from error
    except RuntimeError as error:
        raise ValueError(f"Cannot resolve release source: {path}") from error
    if mode == "040000":
        if not stat.S_ISDIR(actual):
            raise ValueError(f"Expected a release directory: {path}")
        return
    if mode not in {"100644", "100755"} or not stat.S_ISREG(actual):
        raise ValueError(f"Expected a regular release file: {path}")
    if path.suffix.lower() in {".pyc", ".pyo"}:
        raise ValueError(f"Compiled Python bytecode in release source: {path}")
    executable = bool(actual & stat.S_IXUSR)
    if executable != (mode == "100755") or (not executable and actual & 0o111):
        raise ValueError(f"Release file executable mode differs from HEAD: {path}")
    # Compare raw Git blob bytes without consulting stat caches, attributes, or filters.
    content = path.read_bytes()
    digest = hashlib.new(algorithm, f"blob {len(content)}\0".encode("ascii"))
    digest.update(content)
    if digest.hexdigest() != object_id:
        raise ValueError(f"Release file content differs from HEAD: {path}")


def require_no_untracked_inputs(root: Path) -> None:
    # Git's ignore rules can hide files that a skill or an interpreter can load.
    untracked = git(root, "ls-files", "--others", "-z", "--", *RELEASE_INPUTS)
    if untracked:
        relative = untracked.partition("\0")[0]
        raise ValueError(f"Untracked release source: {root / relative}")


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
    # Contract checks consume the running inventory and the adjacent contract source.
    sys.dont_write_bytecode = True
    sys.pycache_prefix = os.devnull
    sys.modules["skill_inventory"] = sys.modules[__name__]
    module_path = Path(__file__).resolve().with_name("skill_contracts.py")
    spec = importlib.util.spec_from_file_location("skill_contracts", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load skill contract validator: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    raise SystemExit(main())
