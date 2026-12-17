"""Validate complete provider answers before routing or delivery."""

import base64
import binascii
import re
import sys
from pathlib import Path

from operation_io import read_file, relative, sha256
from resolve_route import names, record, require, text

FORMAT = 1
REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
REVISIONS = ("input_revision", "base_revision", "plan_revision", "change_revision")
VERDICTS = {"READY", "READY WITH FIXES", "NOT READY"}
VERDICT_TOKEN = re.compile(
    "(?:"
    + "|".join(re.escape(token) for token in sorted(VERDICTS, key=len, reverse=True))
    + r")\b",
    re.IGNORECASE,
)
USAGE_FIELDS = ("input", "cache_read", "cache_write", "output")
REVIEW_HEADINGS = (
    "## Findings",
    "### Critical",
    "### Important",
    "### Minor",
    "## Not proven by tests",
    "## Verdict",
)


def identifier(value, label) -> str:
    require(isinstance(value, str) and REF.fullmatch(value), f"Invalid {label}")
    return value


def verified_checks(
    proof: dict, authority: dict, answer_sha256: str, required: list[str]
) -> dict:
    require(
        type(proof.get("format")) is int
        and proof["format"] == FORMAT
        and proof.get("operation_ref") == authority["operation_ref"],
        "Verification is for another operation",
    )
    require(
        all(
            proof.get(key) == authority[key]
            for key in ("base_revision", "plan_revision", "change_revision")
        ),
        "Verification is stale",
    )
    require(
        proof.get("answer_sha256") == answer_sha256,
        "Verification is for a different answer",
    )
    checks = record(proof.get("checks"), "independent checks")
    require(
        set(checks) == set(required),
        "Required independent checks are incomplete",
    )
    for value in checks.values():
        identifier(value, "independent evidence reference")
    return checks


def verify_execution(proof: dict, expected: dict, simulation: bool) -> None:
    """Check a coordinator-pinned observation, never the provider's own claim."""
    execution = record(proof.get("execution"), "independent review execution")
    kinds = ("synthetic",) if simulation else ("served-model", "weights")
    require(execution.get("kind") in kinds, "Unverified review evidence kind")
    identifier(execution.get("source"), "independent execution reference")
    require(type(execution.get("attempt")) is int, "Invalid review attempt")
    require(
        execution
        == expected | {"kind": execution["kind"], "source": execution["source"]},
        "Execution proof differs from the prepared review",
    )


def decode(value: str) -> bytes:
    require(isinstance(value, str), "Proposal data is invalid")
    try:
        return base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Proposal encoding is invalid") from exc


def usage_counters(value) -> dict:
    if not isinstance(value, dict):
        return {}
    return {
        key: value[key]
        for key in USAGE_FIELDS
        if type(value.get(key)) is int and value[key] >= 0
    }


def validate_identity(answer: dict, packet: dict) -> None:
    require(
        type(answer.get("format")) is int and answer["format"] == FORMAT,
        "Unknown answer format",
    )
    require(type(answer.get("attempt")) is int, "Invalid attempt receipt")
    require(
        all(
            answer.get(key) == packet[key]
            for key in (*REVISIONS, "operation_ref", "attempt")
        ),
        "Missing or stale attempt receipt",
    )
    require(
        answer.get("observed") == packet["selection"],
        "Observed identity differs from the pinned selection",
    )


def validate_answer(answer: dict, packet: dict) -> dict:
    validate_identity(answer, packet)
    require(
        not set(answer)
        - {
            "format",
            *REVISIONS,
            "operation_ref",
            "attempt",
            "observed",
            "answer",
            "usage",
            "actions",
            "review",
        },
        "Unexpected answer fields",
    )
    text(answer.get("answer"), "final answer")
    proposals = record(answer.get("actions"), "file proposals")
    require(
        set(proposals) == {item["id"] for item in packet["actions"]},
        "File proposals differ from caller authority",
    )
    for item in packet["actions"]:
        require(
            sha256(decode(proposals[item["id"]])) == item["sha256"],
            "File proposal revision differs from authority",
        )
    return proposals


def verdict_declaration(line: str) -> bool:
    line = re.sub(r"^(?:(?:[>#*+-]|[0-9]+[.)])[ \t]*)+", "", line.lstrip())
    line = line.lstrip("*_` ")
    label = re.match(
        r"(?:final[*_`]*\s+[*_`]*)?verdict[*_` \t]*[:–—-]", line, re.IGNORECASE
    )
    value = line[label.end() :] if label else line
    value = value.lstrip("*_` \t\"'“‘«([")
    token = VERDICT_TOKEN.match(value)
    if token is None:
        return False
    suffix = value[token.end() :].lstrip("*_` \t\"'”’»)]")
    return bool(label or not suffix or re.match(r"[.,:;!?—–(\[]|-(?:\s|$)", suffix))


def validate_findings(verdict: str, findings: list[str]) -> None:
    require(
        verdict != "READY WITH FIXES" or findings,
        "READY WITH FIXES requires at least one finding",
    )
    for finding in findings:
        location, _, details = finding.partition(" | Evidence: ")
        evidence, _, details = details.partition(" | Impact: ")
        impact, _, check = details.partition(" | Next check: ")
        file, _, line = location.rpartition(":")
        require(
            re.fullmatch(r"[1-9][0-9]*", line)
            and file.isprintable()
            and "\\" not in file
            and all(part.strip() for part in (file, evidence, impact, check))
            and len(finding.splitlines()) == 1,
            "A finding requires file:line, evidence, impact and next check",
        )
        relative(file)


def validate_review(answer: dict, packet: dict) -> None:
    if packet["operation"] != "review":
        require("review" not in answer, "Unexpected review")
        return
    review = record(answer.get("review"), "final review")
    require(
        set(review) == {"verdict", "findings", "unproven", "coverage"},
        "Incomplete final review",
    )
    verdict = text(review["verdict"], "terminal verdict")
    require(verdict in VERDICTS, "Invalid terminal verdict")
    findings = names(review["findings"], "findings")
    unproven = names(review["unproven"], "unproven requirements")
    require(
        verdict != "READY" or not (findings or unproven),
        "READY contradicts findings or unproven requirements",
    )
    body = [answer["answer"], *findings, *unproven]
    require(
        not any(
            verdict_declaration(line) for part in body for line in part.splitlines()
        ),
        "Conflicting verdicts",
    )
    validate_findings(verdict, findings)
    covered = names(review["coverage"], "change coverage")
    require(len(covered) == len(set(covered)), "Duplicate change coverage")
    require(
        set(covered) == set(packet["review_paths"]),
        "Incomplete or stale review coverage",
    )


def text_review(raw: str) -> str:
    """Check the final Markdown answer used by the legacy review role."""
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    require(lines and lines[0] == REVIEW_HEADINGS[0], "Review findings are missing")
    verdict = lines[-1]
    require(
        verdict in VERDICTS and not any(map(verdict_declaration, lines[:-1])),
        "Invalid or conflicting terminal verdict",
    )
    require(
        len(lines) > 2 and lines[-2] == REVIEW_HEADINGS[-1],
        "Missing terminal verdict heading",
    )
    headings = [line for line in lines if line.startswith("#")]
    require(tuple(headings) == REVIEW_HEADINGS, "Review sections are incomplete")
    require(lines[1] == REVIEW_HEADINGS[1], "Unexpected text before finding severities")
    findings: list[str] = []
    for start, end in zip(REVIEW_HEADINGS[1:], REVIEW_HEADINGS[2:]):
        section = lines[lines.index(start) + 1 : lines.index(end)]
        require(section, "A review section is empty")
        if section == ["none"]:
            continue
        require("none" not in section, "A nonempty review section contains 'none'")
        require(
            verdict != "READY", "READY contradicts findings or unproven requirements"
        )
        if start != "## Not proven by tests":
            findings.extend(re.sub(r"^[-*+] ", "", line) for line in section)
    validate_findings(verdict, findings)
    return verdict


if __name__ == "__main__":
    try:
        print(text_review(read_file(Path(sys.argv[1]).absolute()).decode()))
    except (OSError, ValueError) as error:
        print(f"Invalid final review: {error}", file=sys.stderr)
        sys.exit(1)
