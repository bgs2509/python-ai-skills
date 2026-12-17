"""Semantic evidence is checked against the revision recorded in a report."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

LIB = Path(__file__).resolve().parents[1] / "lib"
HEADING = "## AI deep code analysis"
EMPTY_SCOPE = (
    "No findings after full pass through 7 categories.\n"
    "Modules inspected: src/demo.py, docs/design.md, Makefile"
)
FINDING = {
    "file": "src/demo.py",
    "line": 2,
    "severity": "middle",
    "check_id": "ai-test-gap",
    "rule_id": "R1",
    "message": "A test misses the return value.",
}
COUNTERPART = "### Middle\n- **[R1]** Evidence from `src/demo.py:2` — details."


@pytest.fixture
def snapshot(tmp_path):
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src/demo.py").write_text("# example\nreturn_value = 1\n")
    (repo / "docs").mkdir()
    (repo / "docs/design.md").write_text("Design\n")
    (repo / "Makefile").write_text("test:\n")
    (repo / "link.py").symlink_to("/tmp/outside.py")

    def git(*args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.org",
                *args,
            ],
            cwd=repo,
            text=True,
            timeout=10,
        ).strip()

    git("init", "--quiet")
    git("add", ".")
    git("commit", "--quiet", "-m", "Audited revision")
    revision = git("rev-parse", "HEAD")
    (repo / "src/demo.py").write_text("Changed in the next revision.\n")
    git("commit", "--quiet", "-am", "Change following the audit")
    return repo, revision, git("rev-parse", "HEAD")


def section(data, body):
    return f"{HEADING}\n\n```json\n{data}\n```\n\n{body}\n"


def check(snapshot, content, *, expected=None):
    root, revision, _ = snapshot
    report = root / "report.md"
    report.write_text(
        f"# Audit\n\n**Snapshot** · 15 December 2026 · `main` · `{revision}`\n\n{content}"
    )
    args = ["--revision", expected] if expected else []
    return subprocess.run(
        [sys.executable, str(LIB / "check_ai_section.py"), str(report), *args],
        cwd=root,
        text=True,
        capture_output=True,
        timeout=10,
    )


def test_historical_shape_uses_audited_git_revision(snapshot):
    content = section(json.dumps([FINDING]), COUNTERPART)
    assert check(snapshot, content).returncode == 0
    assert check(snapshot, content, expected=snapshot[2]).returncode == 1


@pytest.mark.parametrize(
    ("data", "body"),
    [
        ("", COUNTERPART),
        ("[broken", COUNTERPART),
        ("[]", COUNTERPART),
        ("[]", EMPTY_SCOPE.replace("Makefile", "missing.py")),
        ("[]", EMPTY_SCOPE.replace("Makefile", "src/demo.py")),
        ("[]", EMPTY_SCOPE.replace("Makefile", "link.py")),
        ("[]", EMPTY_SCOPE + "\n" + COUNTERPART),
        ("[]", "<!--\n" + EMPTY_SCOPE + "\n-->"),
        ("[]", "```markdown\n" + EMPTY_SCOPE + "\n```"),
        ("[]", "    " + EMPTY_SCOPE.replace("\n", "\n    ")),
        ("true", COUNTERPART),
        ("[12]", COUNTERPART),
        (json.dumps([FINDING]), ""),
        (json.dumps([FINDING, FINDING]), COUNTERPART),
        (json.dumps([FINDING]), COUNTERPART.replace("### Middle", "### Critical")),
        (json.dumps([FINDING]), COUNTERPART.replace(":2", ":1")),
        (json.dumps([FINDING]), COUNTERPART + "\n- **[R2]** `src/demo.py:1`"),
        (json.dumps([FINDING]), "```markdown\n" + COUNTERPART + "\n```"),
        (json.dumps([FINDING]), "<!--\n" + COUNTERPART + "\n-->"),
        (
            json.dumps([FINDING]),
            COUNTERPART.replace("`src/demo.py:2`", "<!-- `src/demo.py:2` -->"),
        ),
        (
            json.dumps([FINDING]),
            COUNTERPART.replace("### Middle", "<!-- ### Middle -->"),
        ),
    ],
)
def test_broken_semantic_report_fails(snapshot, data, body):
    assert check(snapshot, section(data, body)).returncode == 1


@pytest.mark.parametrize(
    "change",
    [
        {"line": True},
        {"line": 3},
        {"end_line": 1},
        {"end_line": 3},
        {"file": "../src/demo.py"},
        {"file": "src/../Makefile"},
        {"file": "/src/demo.py"},
        {"file": "src//demo.py"},
        {"file": "link.py", "line": 1},
        {"file": "src", "line": 1},
        {"check_id": "ai-made-up"},
        {"severity": "warning"},
        {"message": " "},
    ],
)
def test_invalid_finding_schema_fails(snapshot, change):
    finding = {**FINDING, **change}
    assert check(snapshot, section(json.dumps([finding]), COUNTERPART)).returncode == 1


def test_explicit_empty_scope_is_supported(snapshot):
    content = section("[]", EMPTY_SCOPE)
    assert check(snapshot, content).returncode == 0


def test_commented_semantic_heading_does_not_create_section(snapshot):
    content = "<!--\n" + section("[]", EMPTY_SCOPE) + "-->\n"
    assert check(snapshot, content).returncode == 1


def test_visible_evidence_survives_surrounding_comment_and_code(snapshot):
    supporting_code = "```markdown\n<!--\n```\n\n    <!--\n\n"
    content = section(
        json.dumps([FINDING]),
        "<!-- note for editors -->\n"
        + supporting_code
        + COUNTERPART
        + " `<!--` remains literal. <!-- inline note -->",
    )
    assert check(snapshot, content).returncode == 0


def test_valid_inclusive_range_matches_text(snapshot):
    finding = {**FINDING, "line": 1, "end_line": 2}
    body = COUNTERPART.replace(":2", ":1-2")
    assert check(snapshot, section(json.dumps([finding]), body)).returncode == 0


def test_aggregation_requires_a_matching_expected_revision(snapshot):
    root, audited, changed = snapshot
    assert check(snapshot, section(json.dumps([FINDING]), COUNTERPART)).returncode == 0
    saved = (root / "report.md").read_bytes()
    out = root / "findings.jsonl"
    command = [
        sys.executable,
        str(LIB / "aggregate_findings.py"),
        "--excerpts",
        str(root / "excerpts"),
        "--out",
        str(out),
        "--ai-report",
        str(root / "report.md"),
    ]

    def aggregate(*args):
        return subprocess.run(
            [*command, *args], cwd=root, text=True, capture_output=True, timeout=10
        )

    assert aggregate().returncode != 0
    stale = aggregate("--revision", changed)
    assert stale.returncode == 1
    assert "report revision differs" in stale.stderr
    assert not out.exists()
    accepted = aggregate("--revision", audited)
    assert accepted.returncode == 0, accepted.stderr
    assert json.loads(out.read_text())["rule_id"] == FINDING["rule_id"]
    assert (root / "report.md").read_bytes() == saved


def test_renderer_preserves_revision_and_missing_evidence(snapshot):
    root, revision, _ = snapshot
    excerpts = root / "excerpts"
    excerpts.mkdir()
    (excerpts / "00-context.txt").write_text(
        f"commit: {revision}\nbranch: main\ndirty:\n?? notes-```.md\n"
    )
    results = root / "results.jsonl"
    rule_check = {
        "id": "20-sentrux-rules",
        "name": "architecture rules",
        "status": "SKIPPED",
        "exit": 0,
        "metric": "no architecture rules",
    }
    results.write_text(json.dumps(rule_check))
    rendered = subprocess.check_output(
        [sys.executable, str(LIB / "render.py"), str(results)],
        cwd=root,
        text=True,
        timeout=10,
    )
    assert (
        "| 20-sentrux-rules | architecture rules | — SKIPPED | no architecture rules |"
        in rendered
    )
    assert "0/1 pass" in rendered
    assert "## Context\n````\n" in rendered
    report = root / "rendered.md"
    report.write_text(rendered + "\n" + section("[]", EMPTY_SCOPE))
    status = subprocess.run(
        [
            sys.executable,
            str(LIB / "check_ai_section.py"),
            str(report),
            "--revision",
            revision,
        ],
        cwd=root,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert status.returncode == 0, status.stdout + status.stderr
