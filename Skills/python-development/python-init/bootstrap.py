#!/usr/bin/env python3
"""Create the portable Python project scaffold in an existing directory."""

import argparse
import os
import sys
from pathlib import Path
from runpy import run_path
from tempfile import NamedTemporaryFile


SKILL = Path(__file__).resolve().parent
SHARED = SKILL.parents[2] / "shared"
SCANNER_CONFIG = ".pre-commit-config.yaml"
CHECKER = "tools/glossary_check.py"
COMPATIBILITY_LINK = "CLAUDE.md"
GLOSSARY = "glossary.md"
GLOSSARY_SOURCE = SHARED / "glossary_check.py"
INSTRUCTIONS = "AGENTS.md"


def resource(path: Path) -> bytes:
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"Expected a regular release resource at {path}")
    return path.read_bytes()


def project_files(args: argparse.Namespace) -> dict[str, bytes]:
    instructions = f"""# {args.name}

project_type: dev

## Description

{args.description}

## Architecture

- Type: {args.architecture}
- Framework: {args.framework}
- DB: {args.database}
- Cache: {args.cache}

## Standards

This project follows the installed python-ai-skills development standards.

## Glossary

Glossary file: `{GLOSSARY}`
"""
    changelog = """# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versioning: [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Project initialization
"""
    return {
        INSTRUCTIONS: instructions.encode("utf-8"),
        "CHANGELOG.md": changelog.encode("utf-8"),
        GLOSSARY: resource(SHARED / "glossary-section.md.template"),
        CHECKER: resource(GLOSSARY_SOURCE),
        SCANNER_CONFIG: resource(SKILL / "assets" / "pre-commit-config.yaml.template"),
    }


def preflight(
    root: Path, files: dict[str, bytes], directories: tuple[str, ...]
) -> None:
    for name in (*directories, *files):
        path = root / name
        if path.is_symlink():
            raise ValueError(f"Destination is a symbolic link: {path}")
        if path.exists() and not (
            path.is_dir() if name in directories else path.is_file()
        ):
            raise ValueError(f"Unexpected destination type: {path}")

    alias = root / COMPATIBILITY_LINK
    if alias.is_symlink() or alias.exists():
        if not alias.is_symlink() or alias.readlink() != Path(INSTRUCTIONS):
            raise ValueError(
                f"Review existing instructions before adding the compatibility link: {alias}"
            )
    checker = root / CHECKER
    if (
        not (root / SCANNER_CONFIG).exists()
        and checker.exists()
        and checker.read_bytes() != files[CHECKER]
    ):
        raise ValueError(
            f"Review the existing checker before creating the hook configuration: {checker}"
        )
    glossary = root / GLOSSARY
    if not (root / INSTRUCTIONS).exists() and glossary.is_file():
        parse_pointed_glossary = run_path(str(GLOSSARY_SOURCE))[
            "parse_pointed_glossary"
        ]
        parse_pointed_glossary(glossary.read_text(encoding="utf-8"), str(glossary))


def create_file(path: Path, data: bytes) -> None:
    # Publish a complete file exclusively, preserving any destination created after preflight.
    with NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(data)
        temp.flush()
        os.fchmod(temp.fileno(), 0o644)
        os.link(temp.name, path)


def bootstrap(root: Path, files: dict[str, bytes]) -> None:
    directories = (
        "docs",
        "docs/backlog",
        "docs/plans",
        "docs/adr",
        "docs/reports",
        "tools",
    )
    preflight(root, files, directories)
    for name in directories:
        (root / name).mkdir(exist_ok=True)
    for name, data in files.items():
        path = root / name
        if path.exists():
            print(f"Preserved {path}")
            continue
        create_file(path, data)
        print(f"Created {path}")
    alias = root / COMPATIBILITY_LINK
    if not alias.is_symlink():
        alias.symlink_to(INSTRUCTIONS)
        print(f"Created {alias}")


def single_line(value: str) -> str:
    value = value.strip()
    if len(value.splitlines()) != 1 or value.startswith("#"):
        raise argparse.ArgumentTypeError("expected a nonempty line of text")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="existing target directory")
    for field in (
        "name",
        "description",
        "architecture",
        "framework",
        "database",
        "cache",
    ):
        parser.add_argument(f"--{field}", required=True, type=single_line)
    args = parser.parse_args()
    try:
        root = args.root.resolve(strict=True)
        if not root.is_dir():
            raise ValueError(f"Expected a target directory at {root}")
        bootstrap(root, project_files(args))
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"python-init: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
