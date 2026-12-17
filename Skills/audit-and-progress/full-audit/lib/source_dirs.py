#!/usr/bin/env python3
"""Print source directories, audit capabilities, or vulture arguments."""

from __future__ import annotations

import os
import re
import stat
import subprocess
import sys
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from glob import has_magic
from pathlib import Path

# Top-level dirs the __init__.py probe never reports as source.
EXCLUDE = frozenset({".venv", "tests", "docs", "data", "_output", "scripts"})
# pyproject keys that declare source paths, tried in order.
KEYS = (
    ("tool", "mypy", "files"),
    ("tool", "coverage", "run", "source"),
    ("tool", "interrogate", "paths"),
    ("tool", "vulture", "paths"),
)
# Fallback threshold when the project has no [tool.vulture] of its own.
VULTURE_MIN_CONFIDENCE = "80"
GRACE_DOCS = ("knowledge-graph.xml", "development-plan.xml", "verification-plan.xml")
MYPY_IGNORED = {"__pycache__", "node_modules", "site-packages"}
PYTHON_SUFFIXES = {".py", ".pyi"}


def config_value(cfg: object, key: tuple[str, ...]) -> object:
    for part in key:
        cfg = cfg.get(part) if isinstance(cfg, dict) else None
    return cfg


def _declared(cfg: dict, key: tuple[str, ...]) -> list[str] | None:
    value = config_value(cfg, key)
    if isinstance(value, str):  # mypy also accepts a comma-separated string
        return [p.strip() for p in value.split(",")]
    if value is None:
        return None
    if not isinstance(value, list):
        return []
    return [p for p in value if isinstance(p, str)]


def _pyproject(root: Path) -> dict:
    try:
        return tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def project_path(root: Path, name: str) -> Path | None:
    if not name.strip() or any(
        char in ":\\" or ord(char) < 32 or ord(char) == 127 for char in name
    ):
        return None
    path = Path(name)
    if path.is_absolute():
        if not path.is_relative_to(root):
            return None
        path = path.relative_to(root)
    if ".." in path.parts or path.as_posix().startswith(("-", "@")):
        return None
    return path


def project_matches(
    path: Path, parts: tuple[str, ...], links: set[Path] | None = None
) -> Iterator[Path]:
    """Expand a project glob without following symbolic links."""
    if path.is_symlink():
        if links is not None:
            links.add(path)
        return
    if not parts:
        yield path
    elif path.is_dir():
        part, rest = parts[0], parts[1:]
        if part == "**":
            yield from project_matches(path, rest, links)
        if not has_magic(part):
            yield from project_matches(path / part, rest, links)
        else:
            for child in path.iterdir():
                if child.name.startswith(".") and not part.startswith("."):
                    continue
                if fnmatchcase(child.name, part):
                    yield from project_matches(
                        child, parts if part == "**" else rest, links
                    )
    elif parts == ("**",) and path.is_file():
        yield path


def derive(root: Path) -> list[str]:
    """Return source dirs relative to root: src/, declared paths, or top-level packages."""
    root = root.resolve()
    if (root / "src").is_dir() and not (root / "src").is_symlink():
        return ["src"]
    cfg = _pyproject(root)
    for key in KEYS:
        found = [
            path.as_posix()
            for name in _declared(cfg, key) or []
            if (path := project_path(root, name)) is not None
            and not has_magic(path.as_posix())
            and any(
                candidate.is_dir() for candidate in project_matches(root, path.parts)
            )
        ]
        if found:
            return found
    return sorted(
        d.name
        for d in root.iterdir()
        if not d.is_symlink()
        and d.is_dir()
        and d.name not in EXCLUDE
        and project_path(root, d.name) is not None
        and (d / "__init__.py").is_file()
    )


def vulture_args(root: Path, dirs: list[str]) -> list[str]:
    """Return vulture CLI args; CLI options override [tool.vulture], so pass none it sets."""
    section = _pyproject(root).get("tool", {}).get("vulture")
    if not isinstance(section, dict):
        return [*dirs, "--min-confidence", VULTURE_MIN_CONFIDENCE]
    return [] if section.get("paths") else list(dirs)


def collection_scripts(root: Path) -> list[str]:
    result = subprocess.run(
        ["git", "ls-files", "-z", "--", ":(glob)scripts/*.py"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=10,
    )
    paths = (
        [root / name for name in result.stdout.split("\0") if name]
        if result.returncode == 0
        else list(root.glob("scripts/*.py"))
    )
    return sorted(
        path.relative_to(root).as_posix()
        for path in paths
        if path.is_file()
        and not path.is_symlink()
        and not (path.match("test_*.py") or path.match("*_test.py"))
    )


def mypy_discovers(name: str) -> bool:
    return not name.startswith(".") and name not in MYPY_IGNORED


def mypy_excludes(root: Path, cfg: dict) -> tuple[list[re.Pattern[str]], str]:
    mypy_config = config_value(cfg, ("tool", "mypy"))
    if any((root / name).is_file() for name in ("mypy.ini", ".mypy.ini")) or (
        not isinstance(mypy_config, dict) and (root / "setup.cfg").is_file()
    ):
        return [], "discovery exclusions are set by another mypy configuration"
    value = config_value(cfg, ("tool", "mypy", "exclude"))
    expressions = [value] if isinstance(value, str) else [] if value is None else value
    if not isinstance(expressions, list) or not all(
        isinstance(expr, str) for expr in expressions
    ):
        return [], "mypy exclude patterns could not be verified"
    try:
        excludes = [re.compile(expr.strip()) for expr in expressions if expr.strip()]
    except re.error:
        return [], "mypy exclude patterns could not be verified"
    reason = (
        "mypy exclude_gitignore prevents verification of file discovery"
        if config_value(cfg, ("tool", "mypy", "exclude_gitignore"))
        else ""
    )
    return excludes, reason


def mypy_entry_order(path: Path) -> tuple[bool, int, str]:
    # Mypy prefers packages and stubs to implementation files of the same name.
    priority = {".pyi": 0, ".py": 1}
    return path.stem != "__init__", priority.get(path.suffix, -1), path.name


@dataclass
class MypyInventory:
    root: Path
    excludes: list[re.Pattern[str]]
    issues: set[str] = field(default_factory=set)
    links: set[Path] = field(default_factory=set)

    def problem(self, path: Path, reason: str) -> None:
        self.issues.add(f"{path.relative_to(self.root).as_posix()!r}: {reason}")

    def mode(self, path: Path) -> int | None:
        try:
            return path.lstat().st_mode
        except FileNotFoundError:
            return None
        except OSError:
            self.problem(path, "cannot inspect target")
            return None

    def readable_python(self, path: Path, mode: int) -> bool:
        if stat.S_ISREG(mode) and os.access(path, os.R_OK):
            return True
        self.problem(path, "Python source is unreadable or is not a regular file")
        return False

    def directory(self, path: Path) -> tuple[set[Path], bool]:
        """Return owned sources and whether mypy can traverse the directory itself."""
        try:
            children = sorted(path.iterdir(), key=mypy_entry_order)
        except OSError:
            self.problem(path, "cannot list source directory")
            return set(), False
        files: set[Path] = set()
        seen: set[str] = set()
        native = path.suffix not in PYTHON_SUFFIXES
        for child in children:
            if not mypy_discovers(child.name):
                continue
            mode = self.mode(child)
            if mode is None:
                self.problem(child, "cannot inspect target")
                native = False
                continue
            relative = child.relative_to(self.root).as_posix()
            if stat.S_ISLNK(mode):
                # Only trust an exclusion that applies whether the link points to a file or directory.
                if all(
                    any(pattern.search(name) for pattern in self.excludes)
                    for name in (relative, relative + "/")
                ):
                    continue
                self.links.add(child)
                native = False
                continue
            directory = stat.S_ISDIR(mode)
            if not directory and child.suffix not in PYTHON_SUFFIXES:
                continue
            excluded_name = relative + ("/" if directory else "")
            if any(pattern.search(excluded_name) for pattern in self.excludes):
                continue
            if project_path(self.root, relative) is None:
                self.problem(child, "unsafe source path")
                native = False
            elif directory:
                nested, safe = self.directory(child)
                files.update(nested)
                native &= safe
                if nested:
                    seen.add(child.name)
            elif child.stem not in seen:
                if self.readable_python(child, mode):
                    files.add(child)
                    seen.add(child.stem)
                else:
                    native = False
        return files, native

    def expand(self, names: list[str]) -> set[Path]:
        matches: set[Path] = set()
        for name in names:
            if not name.strip():
                continue
            path = project_path(self.root, name)
            if path is None:
                self.issues.add(f"{name!r}: unsafe or out-of-project target")
                continue
            try:
                for candidate in project_matches(self.root, path.parts, self.links):
                    if project_path(self.root, str(candidate)) is None:
                        self.problem(candidate, "unsafe target path")
                    elif not name.endswith("/") or candidate.is_dir():
                        matches.add(candidate)
            except OSError:
                self.problem(self.root / path, "cannot expand target")
        return matches


def mypy_selection(
    root: Path, dirs: list[str], collection: bool
) -> tuple[list[str], list[str]]:
    root = root.resolve()
    cfg = _pyproject(root)
    excludes, uncertainty = mypy_excludes(root, cfg)
    inventory = MypyInventory(root, excludes)
    configured = config_value(cfg, KEYS[0])
    if configured is not None and not (
        isinstance(configured, str)
        or isinstance(configured, list)
        and all(isinstance(item, str) for item in configured)
    ):
        inventory.issues.add("unsupported [tool.mypy].files value")
    declared = _declared(cfg, KEYS[0])
    if declared is None:
        candidates = collection_scripts(root) if collection else dirs
    else:
        candidates = [name.strip() for name in declared]
    directories: list[tuple[Path, set[Path]]] = []
    files: set[Path] = set()
    for path in sorted(inventory.expand(candidates)):
        mode = inventory.mode(path)
        if mode is None:
            continue
        if stat.S_ISDIR(mode):
            owned, native = inventory.directory(path)
            if native and owned:
                directories.append((path, owned))
            elif not native and uncertainty:
                inventory.problem(path, uncertainty)
            else:
                files.update(owned)
        elif path.suffix in PYTHON_SUFFIXES and inventory.readable_python(path, mode):
            files.add(path)

    targets: set[Path] = set()
    covered: set[Path] = set()
    for directory, owned in directories:
        overlap = owned & covered
        if not overlap:
            targets.add(directory)
            covered.update(owned)
        elif uncertainty:
            inventory.problem(directory, uncertainty)
        else:
            files.update(owned - covered)
    if uncertainty and files & covered:
        inventory.issues.add(uncertainty)
    targets.update(files - covered)
    if not targets and inventory.links:
        inventory.issues.add(
            "symbolic links were excluded and no regular sources were selected"
        )
    return sorted(path.relative_to(root).as_posix() for path in targets), sorted(
        inventory.issues
    )


def test_files(directory: Path) -> Iterator[Path]:
    for pattern in ("test_*.py", "*_test.py"):
        yield from (path for path in directory.rglob(pattern) if path.is_file())


def manages_spec_xml(root: Path) -> bool:
    config = root / ".pre-commit-config.yaml"
    if not config.is_file():
        return False
    return bool(
        re.search(
            r"^[ \t]*(?:-[ \t]*)?(?:entry|args):[^\n#]*\bmd_to_xml\.py\b",
            config.read_text(encoding="utf-8"),
            re.M,
        )
    )


def spec_xml_pairs(root: Path) -> Iterator[tuple[str, Path, list[Path]]]:
    docs = root / "docs"
    for kind, filename in (
        ("discovery", "requirements.xml"),
        ("design", "technology.xml"),
    ):
        xml = docs / filename
        if xml.is_file():
            # Applications with existing spec/XML pairs still use this historical directory.
            specs = [
                path
                for path in (docs / "superpowers/specs").glob(f"*-{kind}.md")
                if path.is_file()
            ]
            if specs:
                yield kind, xml, specs


def capabilities(root: Path) -> list[str]:
    """Describe checks this repository supplies, independently of installed tools."""
    collection = any(root.glob("Skills/*/*/SKILL.md"))
    dirs = derive(root)
    lines = [f"source\t{path}" for path in dirs]
    mypy, problems = mypy_selection(root, dirs, collection)
    lines.extend(f"mypy\t{path}" for path in mypy)
    lines.extend(f"mypy-incomplete\t{problem}" for problem in problems)
    makefile = root / "Makefile"
    if (
        collection
        and makefile.is_file()
        and re.search(r"^test[ \t]*:", makefile.read_text(encoding="utf-8"), re.M)
    ):
        lines.append("make-test")
    else:
        tests = root / "tests"
        groups = {path.relative_to(tests).parts[0] for path in test_files(tests)}
        non_integration = groups - {"integration"}
        if non_integration == {"unit"}:
            lines.append("pytest-unit")
        elif non_integration:
            lines.append("pytest")
        if "integration" in groups:
            lines.append("pytest-integration")

    docs = root / "docs"
    governed = any((docs / path).is_file() for path in GRACE_DOCS)
    if governed:
        lines.append("grace")
    graph_target = (docs / "knowledge-graph.xml").is_file() and any(
        path.split("/", 1)[0] != "tests" for path in dirs
    )
    if graph_target or (
        (governed or manages_spec_xml(root)) and any(spec_xml_pairs(root))
    ):
        lines.append("ssot")
    return lines


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--vulture"]:
        lines = vulture_args(Path.cwd(), argv[1:])
    elif argv == ["--capabilities"]:
        lines = capabilities(Path.cwd())
    else:
        lines = derive(Path.cwd())
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
