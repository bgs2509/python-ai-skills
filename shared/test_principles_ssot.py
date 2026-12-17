"""Guard for the single source of truth of the code principles (bd python-ai-skills-5io).

Skills/python-development/code-quality/principles.md is the only place a principle is defined. Before it
existed the list was restated in seven files and the copies diverged (a KISS
violation was a "blocker" in one and "critical" in another). This guard fails when
a definition reappears elsewhere or a consumer stops pointing to the file.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SSOT = REPO / "Skills/python-development/code-quality/principles.md"

NAMES = (
    r"SSoT / DRY|KISS|YAGNI|DRY|SSoT|SOTA|SoC|CoC|SRP|OCP|LSP|ISP|DIP|LoD|Fail Fast|Security|Testability"
    r"|Explicit > Implicit|Composition > Inheritance"
)
DEFINITION = re.compile(
    rf"\*\*({NAMES})\*\*\s*[—–-]"  # "**KISS** — ..."
    # Numbered table row "| 2 | **KISS** | ..."; the number column keeps NFR category
    # tables ("| **Security** | Authentication, ...") from matching.
    rf"|^\|\s*\d+\s*\|\s*\*\*({NAMES})\*\*\s*\|"
    rf"|\b(KISS|SRP)\s*\(\s*(≤|<=|<|>)"  # "KISS (≤50 lines ..."
    rf"|\|\s*(≤|<=|<|>)[^|\n]*\|\s*({NAMES})\s*\|",  # "| Function length | ≤ 50 lines | KISS |"
    re.M,
)
# Historical records and research are not maintained instructions.
SKIP_DIRS = {
    "docs",
    "reports",
    "research_notes",
    ".beads",
    ".claude",
    ".codex",
    ".git",
    ".worktrees",
}
SKIP_FILES = {"CHANGELOG.md"}

# Consumer file -> text that proves it is wired to the SSoT.
CONSUMERS = {
    "shared/AGENTS.md": "principles.md",
    "Skills/python-development/code-quality/SKILL.md": "principles.md",
    "Skills/python-development/testing/SKILL.md": "principles.md",
    "Skills/decision-support/best-research/SKILL.md": "principles.md",
    "Skills/audit-and-progress/audit-loop/SKILL.md": "principles.md",
    "Skills/audit-and-progress/audit-loop/reference/codex-prompt.md": "${PRINCIPLES}",
    "Skills/development-workflows/do-autopilot/SKILL.md": "principles.md",
    "Skills/development-workflows/do-feature/SKILL.md": "principles.md",
    "Skills/development-workflows/do-feature/reference.md": "principles.md",
    "Skills/development-workflows/do-feature/reviewer-prompt.md": "{PRINCIPLES}",
}


def maintained_markdown(root):
    paths = sorted([*root.rglob("*.md"), *root.rglob("*.md.template")])
    for path in paths:
        rel = path.relative_to(root)
        if (
            rel.parts[0] in SKIP_DIRS
            or rel.name in SKIP_FILES
            or rel == SSOT.relative_to(REPO)
        ):
            continue
        yield rel, path


@pytest.mark.parametrize(
    "line",
    [
        "1. **KISS** — simplest code",
        "**SSoT / DRY** — every fact has one home",
        "**Security** - no secrets",
        "**Explicit > Implicit** — type hints",
        "**Composition > Inheritance** – is-a only",
        "| 2 | **YAGNI** | only what is needed |",
        "| 17 | **Testability** | injected |",
        "KISS (≤50 lines)",
        "| Function length | ≤ 50 lines | KISS |",
    ],
)
def test_definition_pattern_catches_restatements(line):
    assert DEFINITION.search(line)


def test_nfr_category_table_is_not_a_definition():
    assert not DEFINITION.search(
        "| **Security** | Authentication, authorization, encryption |"
    )


def test_every_principle_label_in_ssot_is_guarded():
    labels = re.findall(r"^\d+\.\s+\*\*(.+?)\*\*", SSOT.read_text(), re.M)
    assert len(labels) == 17
    assert [x for x in labels if not re.fullmatch(NAMES, x)] == []


def test_ssot_file_stays_short_enough_to_inject():
    assert len(SSOT.read_text().splitlines()) <= 70


def test_codex_prompt_body_has_no_backticks():
    # audit-loop passes the prompt through an unquoted heredoc so ${N} and
    # ${PRINCIPLES} expand; a backtick in the body would run as a command.
    text = (
        REPO / "Skills/audit-and-progress/audit-loop/reference/codex-prompt.md"
    ).read_text()
    body = text.split("```", 2)[1]
    assert "`" not in body and "$(" not in body


def test_ssot_file_exists_and_puts_kiss_yagni_first():
    text = SSOT.read_text()
    found = [m.group(1) for m in re.finditer(rf"\*\*({NAMES})\*\*", text)]
    assert found[:2] == ["KISS", "YAGNI"]


def principle_restatements(root):
    return [
        f"{rel}:{text.count(chr(10), 0, match.start()) + 1}: {match.group(0)}"
        for rel, path in maintained_markdown(root)
        for text in [path.read_text(encoding="utf-8", errors="ignore")]
        for match in DEFINITION.finditer(text)
    ]


def test_no_principle_definition_outside_ssot():
    hits = principle_restatements(REPO)
    assert hits == [], (
        f"principle restated outside {SSOT.relative_to(REPO)}:\n" + "\n".join(hits)
    )


def test_guard_rejects_duplicate_outside_allowed_source(tmp_path):
    canonical = tmp_path / SSOT.relative_to(REPO)
    canonical.parent.mkdir(parents=True)
    canonical.write_text(SSOT.read_text(encoding="utf-8"), encoding="utf-8")
    duplicate = tmp_path / "other-skill" / "SKILL.md"
    duplicate.parent.mkdir()
    duplicate.write_text("# Skill\n\n1. **KISS** — simplest code\n", encoding="utf-8")
    assert principle_restatements(tmp_path) == ["other-skill/SKILL.md:3: **KISS** —"]


def test_every_consumer_points_to_ssot():
    missing = [
        rel
        for rel, marker in CONSUMERS.items()
        if marker not in (REPO / rel).read_text()
    ]
    assert missing == []
