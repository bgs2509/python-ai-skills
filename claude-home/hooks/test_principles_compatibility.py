"""Verify the principle references used by the historical Claude hook."""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOOK = REPO / "claude-home" / "hooks" / "principles-inject.sh"

LEGACY_CONSUMERS = {
    "agents/py-test-writer.md": "principles.md",
    "agents/py-quality.md": "principles.md",
    "commands/pipeline.md": "principles.md",
    "Skills/grace/grace-plan/SKILL.md": "principles.md",
    "Skills/grace/grace-execute/SKILL.md": "principles.md",
    "Skills/grace/grace-multiagent-execute/SKILL.md": "principles.md",
    "Skills/grace/grace-reviewer/SKILL.md": "principles.md",
    "claude-home/CLAUDE.md": "principles.md",
}


def test_legacy_consumers_point_to_ssot():
    missing = [rel for rel, marker in LEGACY_CONSUMERS.items() if marker not in (REPO / rel).read_text()]
    assert missing == []


def test_hook_lists_only_existing_repo_skills():
    block = re.search(r"^SKILLS=\((.*?)^\)", HOOK.read_text(), re.S | re.M).group(1)
    names = block.split()
    assert names, "empty skill list"
    known = {file.parent.name for file in REPO.glob("Skills/*/*/SKILL.md")}
    known.update(file.stem for file in (REPO / "commands").glob("*.md"))
    known.update({"simplify", "code-review"})  # built-in Claude Code skills
    assert [name for name in names if ":" not in name and name not in known] == []
