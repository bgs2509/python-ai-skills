#!/usr/bin/env python3
"""Verify semantic findings and their file coordinates in the audited Git tree."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

SENTINEL_EMPTY = "No findings after full pass through 7 categories"
HEADING = "## AI deep code analysis"
SEVERITIES = {
    "Critical": "critical",
    "Middle": "middle",
    "Minor": "minor",
    "Open questions": "open",
}
CATEGORIES = {
    "ai-spec-conflict",
    "ai-logic-conflict",
    "ai-arch-drift",
    "ai-test-gap",
    "ai-security",
    "ai-doc-drift",
    "ai-hygiene",
}
FIELDS = {"file", "line", "severity", "check_id", "rule_id", "message"}
OBJECT_ID = r"(?:[a-f0-9]{64}|[a-f0-9]{40})"
JSON_FENCE = re.compile(r"^```json[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
HTML_COMMENT = re.compile(
    r"(?<!`)(?P<ticks>`+)(?!`).*?(?<!`)(?P=ticks)(?!`)|(?P<open><!--)"
)
BULLET = re.compile(r"^(?:[-+*]|[0-9]+[.)])\s+(.*)")
LABEL = re.compile(r"^\*\*\[([^\]]+)\]")
COORDINATE = re.compile(r"`([^`:\n]+):([0-9]+)(?:-([0-9]+))?`")


def without_comments(line: str, in_comment: bool) -> tuple[str, bool]:
    visible = []
    while line:
        if in_comment:
            _, end, line = line.partition("-->")
            if not end:
                break
        else:
            start = next(
                (token for token in HTML_COMMENT.finditer(line) if token["open"]), None
            )
            if not start:
                visible.append(line)
                break
            visible.append(line[: start.start()])
            line = line[start.end() :]
        in_comment = not in_comment
    return "".join(visible), in_comment


def prose(lines: list[str]) -> Iterator[tuple[int, str]]:
    fence = ""
    in_comment = False
    for index, line in enumerate(lines):
        match = None if in_comment else FENCE.match(line)
        if match:
            marker, info = match.groups()
            if not fence:
                fence = marker
            elif marker.startswith(fence) and not info.strip():
                fence = ""
        elif not fence and (in_comment or not line.expandtabs(4).startswith("    ")):
            html_block = in_comment or line.lstrip().startswith("<!--")
            visible, in_comment = without_comments(line, in_comment)
            if not html_block:
                yield index, visible.rstrip()


def report_parts(text: str) -> tuple[str, str]:
    lines = text.splitlines()
    sections = [(index, line) for index, line in prose(lines) if line.startswith("## ")]
    if sum(name == HEADING for _, name in sections) != 1:
        raise ValueError(f"expected exactly one '{HEADING}' heading")
    sections.append((len(lines), ""))
    preamble = "\n".join(line for _, line in prose(lines[: sections[0][0]]))
    snapshot = re.findall(rf"^\*\*Snapshot\*\*[^\n]*`({OBJECT_ID})`", preamble, re.M)
    revision = list(snapshot)
    for (start, name), (stop, _) in zip(sections, sections[1:]):
        if name == "## Context":
            context = re.sub(r"\A(?:[ \t]*\n)+", "", "\n".join(lines[start + 1 : stop]))
            revision.extend(
                re.findall(rf"^`{{3,}}\ncommit: ({OBJECT_ID})(?:\n|$)", context)
            )
        if name == HEADING:
            ai_section = re.sub(
                r"\A(?:[ \t]*\n)+", "", "\n".join(lines[start + 1 : stop])
            )
            break
    if len(revision) != 1:
        raise ValueError(
            "report must state one audited Git commit in its Context or Snapshot"
        )
    return revision[0], ai_section


def git(*args: str) -> bytes:
    result = subprocess.run(
        ["git", "--no-replace-objects", *args],
        capture_output=True,
        timeout=15,
    )
    if result.returncode:
        raise ValueError(f"cannot resolve audit evidence via git {args[0]}")
    return result.stdout


def line_count(revision: str, path: str) -> int:
    if (
        not path
        or any(part in {"", ".", ".."} for part in path.split("/"))
        or any(char in ":\\`" or ord(char) < 32 for char in path)
    ):
        raise ValueError(f"invalid repository-relative evidence path: {path!r}")
    entry = git("ls-tree", "-z", revision, "--", f":(literal){path}")
    mode, kind, object_id = (
        entry.partition(b"\t")[0].split() if entry else (b"", b"", b"")
    )
    if mode not in {b"100644", b"100755"} or kind != b"blob":
        raise ValueError(
            f"evidence is not a regular tracked file at {revision}: {path!r}"
        )
    contents = git("cat-file", "blob", object_id.decode("ascii"))
    if b"\0" in contents:
        raise ValueError(f"evidence file is binary: {path!r}")
    return contents.count(b"\n") + int(bool(contents and not contents.endswith(b"\n")))


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("finding JSON contains duplicate keys")
    return obj


def schema(item: object) -> tuple[str, str, str, int, int]:
    if not isinstance(item, dict) or not FIELDS <= item.keys() <= FIELDS | {"end_line"}:
        raise ValueError("finding has missing or unrecognized fields")
    file, severity, rule, message, category = (
        item[key] for key in ("file", "severity", "rule_id", "message", "check_id")
    )
    if any(
        not isinstance(value, str) or not value.strip()
        for value in (file, severity, rule, message, category)
    ):
        raise ValueError("finding text fields must be nonempty strings")
    if category not in CATEGORIES or severity not in SEVERITIES.values():
        raise ValueError(
            f"unsupported finding category or severity: {category!r}, {severity!r}"
        )
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", rule):
        raise ValueError(f"invalid finding rule_id: {rule!r}")
    start = item["line"]
    end = item.get("end_line", start)
    if type(start) is not int or type(end) is not int or not 1 <= start <= end:
        raise ValueError("finding must have a positive, ordered integer line range")
    return rule, severity, file, start, end


def counterparts(body: str) -> list[tuple[str, str, str, int, int]]:
    found = []
    severity = ""
    seen = set()
    for _, line in prose(body.splitlines()):
        if line.startswith("### "):
            severity = SEVERITIES.get(line[4:].strip(), "")
            if not severity or severity in seen:
                raise ValueError(f"invalid or repeated finding heading: {line!r}")
            seen.add(severity)
        bullet = BULLET.match(line)
        if not bullet:
            continue
        label = LABEL.match(bullet[1])
        position = COORDINATE.search(bullet[1])
        if not severity or not label or not position:
            raise ValueError(
                "finding bullet needs a severity heading, [rule_id], and file:line"
            )
        file, start, end = position.groups()
        found.append((label[1], severity, file, int(start), int(end or start)))
    return found


def check_empty(body: str, revision: str) -> None:
    lines = [
        line.strip().strip("_") for _, line in prose(body.splitlines()) if line.strip()
    ]
    if (
        len(lines) != 2
        or lines[0].removesuffix(".") != SENTINEL_EMPTY
        or not lines[1].startswith("Modules inspected: ")
    ):
        raise ValueError(
            "empty findings require the clean statement and inspected files"
        )
    paths = [path.strip().strip("`") for path in lines[1].split(": ", 1)[1].split(",")]
    if len(paths) < 3 or len(set(paths)) != len(paths):
        raise ValueError(
            "empty findings require at least three distinct inspected files"
        )
    for path in paths:
        if line_count(revision, path) == 0:
            raise ValueError(f"inspected file is empty: {path!r}")


def validate(text: str, expected_revision: str | None) -> list[dict[str, Any]]:
    revision, section = report_parts(text)
    if expected_revision is not None and revision != expected_revision:
        raise ValueError("report revision differs from the expected audited commit")
    git("rev-parse", "--verify", f"{revision}^{{commit}}")
    block = JSON_FENCE.match(section)
    if not block or len(JSON_FENCE.findall(section)) != 1:
        raise ValueError(
            "expected exactly one JSON fence at the start of the AI section"
        )
    data = json.loads(block[1], object_pairs_hook=unique_keys)
    if not isinstance(data, list):
        raise ValueError("finding JSON must contain a list")
    body = section[block.end() :]
    if not data:
        check_empty(body, revision)
        return []

    findings = [schema(item) for item in data]
    identifiers = [(rule, file, start, end) for rule, _, file, start, end in findings]
    if len(set(identifiers)) != len(findings):
        raise ValueError("duplicate finding for the same rule and evidence")
    lengths: dict[str, int] = {}
    for _, _, file, start, end in findings:
        if file not in lengths:
            lengths[file] = line_count(revision, file)
        if end > lengths[file]:
            raise ValueError(
                f"evidence lines {start}-{end} are outside {file!r} at {revision}"
            )
    if sorted(findings) != sorted(counterparts(body)):
        raise ValueError(
            "JSON and text findings differ in rule_id, severity, or evidence coordinates"
        )
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument(
        "--revision", help="expected full Git commit for a current audit"
    )
    args = parser.parse_args()
    try:
        findings = validate(args.report.read_text(encoding="utf-8"), args.revision)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"FAIL: {exc}")
        return 1
    print(
        f"OK: verified audited revision and semantic evidence ({len(findings)} findings)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
