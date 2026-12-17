#!/usr/bin/env python3
"""Bind one complete audit answer to a round and a clean Git snapshot."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

SEVERITIES = {"critical", "medium", "minor"}
CATEGORIES = {"bug", "regression", "principle", "test", "contract"}
FINDING_FIELDS = {
    "id",
    "severity",
    "module_id",
    "file",
    "line",
    "category",
    "kind",
    "description",
    "evidence",
    "repeated",
}
OID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ARTIFACTS = "docs/audit-loop"
SOURCE_PATHS = (":/", f":(top,exclude){ARTIFACTS}")


def unique_object(items: list[tuple]) -> dict:
    data = dict(items)
    if len(data) != len(items):
        raise ValueError("Duplicate JSON key in the round answer")
    return data


def parse(raw: str) -> dict:
    data = json.loads(raw, object_pairs_hook=unique_object)
    if not isinstance(data, dict):
        raise ValueError("The final answer must be a JSON object")
    return data


def nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def positive_integer(value: object) -> bool:
    return type(value) is int and value > 0


def valid_path(value: object) -> bool:
    return (
        isinstance(value, str)
        and all(part not in {"", ".", "..", ".git"} for part in value.split("/"))
        and all(character.isprintable() and character != "\\" for character in value)
        and bool(value.strip())
    )


def validate_finding(finding: dict) -> None:
    if not isinstance(finding, dict) or set(finding) != FINDING_FIELDS:
        raise ValueError("Invalid finding fields")
    for key in ("description", "evidence", "id", "kind", "category", "severity"):
        if not nonempty(finding[key]):
            raise ValueError(f"Invalid finding {key}")
    rules = {
        "id": SLUG.fullmatch(finding["id"]),
        "kind": SLUG.fullmatch(finding["kind"]),
        "category": finding["category"] in CATEGORIES,
        "severity": finding["severity"] in SEVERITIES,
        "module_id": finding["module_id"] is None or nonempty(finding["module_id"]),
        "file": valid_path(finding["file"]),
        "line": finding["line"] is None or positive_integer(finding["line"]),
        "repeated": type(finding["repeated"]) is bool,
    }
    for key, valid in rules.items():
        if not valid:
            raise ValueError(f"Invalid finding {key}")


def validate(data: dict) -> None:
    if set(data) != {"round", "revision", "tree", "summary", "findings"}:
        raise ValueError("Invalid round answer fields")
    if not positive_integer(data["round"]):
        raise ValueError("Invalid round number")
    for key in ("revision", "tree"):
        if not isinstance(data[key], str) or not OID.fullmatch(data[key]):
            raise ValueError(f"Invalid {key} object ID")
    findings = data["findings"]
    if not isinstance(findings, list):
        raise ValueError("Invalid findings array")
    for finding in findings:
        validate_finding(finding)
    if len({finding["id"] for finding in findings}) != len(findings):
        raise ValueError("Duplicate finding id")
    counts = Counter(finding["severity"] for finding in findings)
    summary = data["summary"]
    if (
        not isinstance(summary, dict)
        or any(type(value) is not int for value in summary.values())
        or summary != {severity: counts[severity] for severity in SEVERITIES}
    ):
        raise ValueError("Invalid summary: counts must match the findings by severity")


def fingerprint(module_id: str | None, category: str, kind: str) -> str:
    return hashlib.sha1(f"{module_id}|{category}|{kind}".encode()).hexdigest()[:8]


def git(*args: str) -> str:
    env = {
        key: value for key, value in os.environ.items() if not key.startswith("GIT_")
    }
    output = subprocess.check_output(
        [
            "git",
            "--no-optional-locks",
            "--no-replace-objects",
            "-c",
            "core.fsmonitor=false",
            *args,
        ],
        env=env,
        timeout=30,
    )
    return os.fsdecode(output).removesuffix("\n")


def snapshot() -> dict[str, str]:
    local_names = set(git("rev-parse", "--local-env-vars").splitlines())
    if local_names.intersection(os.environ):
        raise ValueError(
            "Repository-local Git environment variables must be unset for the audit"
        )
    if Path(git("rev-parse", "--show-toplevel")).resolve() != Path.cwd():
        raise ValueError("Run the audit from the Git checkout root")
    revision = git("rev-parse", "--verify", "HEAD^{commit}")
    entries = git("ls-files", "-v", "-z", "--cached", "--", *SOURCE_PATHS).split("\0")
    if any(entry and (entry[0].islower() or entry[0] == "S") for entry in entries):
        raise ValueError(
            "Git index flags can hide source edits: assume-unchanged or skip-worktree"
        )
    if git(
        "status",
        "--porcelain",
        "--untracked-files=no",
        "--ignore-submodules=none",
        "--",
        *SOURCE_PATHS,
    ):
        raise ValueError("Tracked working tree or index differs from HEAD")
    if revision != git("rev-parse", "--verify", "HEAD^{commit}"):
        raise ValueError("The Git revision changed during snapshot inspection")
    return {
        "revision": revision,
        "tree": git("rev-parse", "--verify", f"{revision}^{{tree}}"),
    }


def write_report(path: Path, data: dict) -> None:
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as report:
        temporary = Path(report.name)
        try:
            json.dump(data, report, indent=2)
            report.write("\n")
            report.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def accept(answer: Path, report: Path, expected: dict) -> dict:
    if answer.is_symlink() or not answer.is_file():
        raise ValueError("The final answer file is missing or not a regular file")
    if report.exists() and answer.samefile(report):
        raise ValueError("The final answer and report must be separate files")
    data = parse(answer.read_text(encoding="utf-8"))
    validate(data)
    for key, value in expected.items():
        if data[key] != value:
            raise ValueError(
                f"The final answer has a different {key} than the launched audit"
            )
    current = snapshot()
    if any(expected[key] != value for key, value in current.items()):
        raise ValueError(
            "The Git revision or tree changed after the audit was launched"
        )
    findings = data["findings"]
    if findings:
        tracked = set(
            git("ls-tree", "-r", "--name-only", "-z", current["tree"]).split("\0")
        )
        for finding in findings:
            file = finding["file"]
            if file not in tracked or file.startswith(f"{ARTIFACTS}/"):
                raise ValueError("A finding file is outside the pinned source tree")
            finding["fingerprint"] = fingerprint(
                finding["module_id"], finding["category"], finding["kind"]
            )
    write_report(report, data)
    return {"ok": True, "summary": data["summary"], "count": len(data["findings"])}


def prompt_version(preview: bool) -> int:
    prompt = Path(__file__).resolve().parents[1] / "reference/codex-prompt.md"
    versions = re.findall(
        r"^<!-- audit-loop-prompt-version: ([1-9][0-9]*) -->$",
        prompt.read_text(encoding="utf-8"),
        re.M,
    )
    if len(versions) != 1:
        raise ValueError("The installed audit prompt must declare exactly one version")
    version = int(versions[0])

    state = Path(ARTIFACTS) / "state.json"
    if not preview and state.exists():
        saved = parse(state.read_text(encoding="utf-8")).get("prompt_version")
        if type(saved) is not int or saved != version:
            raise ValueError(
                f"Cycle prompt version {saved!r} differs from installed version {version}"
            )

    config = Path(ARTIFACTS) / "config.toml"
    if config.exists():
        prompt_config = tomllib.loads(config.read_text(encoding="utf-8")).get(
            "prompt", {}
        )
        if not isinstance(prompt_config, dict):
            raise ValueError("Project prompt version assertion must be in a TOML table")
        saved = prompt_config.get("codex_prompt_version", version)
        if type(saved) is not int or saved != version:
            raise ValueError(
                f"Project prompt version {saved!r} differs from installed version {version}"
            )
    return version


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "snapshot", help="Print the Git revision and tree for the prompt"
    )
    version = commands.add_parser(
        "prompt-version", help="Check the installed prompt version"
    )
    version.add_argument(
        "--preview", action="store_true", help="Ignore ordinary cycle state"
    )
    result = commands.add_parser(
        "accept", help="Validate a final answer and write the round report"
    )
    result.add_argument("answer", type=Path)
    result.add_argument("report", type=Path)
    result.add_argument("--round", type=int, required=True)
    result.add_argument("--revision", required=True)
    result.add_argument("--tree", required=True)
    args = parser.parse_args()
    try:
        if args.command == "snapshot":
            output = snapshot()
        elif args.command == "prompt-version":
            output = prompt_version(args.preview)
        else:
            expected = {
                key: getattr(args, key) for key in ("round", "revision", "tree")
            }
            output = accept(args.answer, args.report, expected)
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
