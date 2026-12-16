"""Regression controls for portable instructions and their discovery probes."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GLOBAL = ROOT / "shared/AGENTS.md"
PROJECT = ROOT / "AGENTS.md"
REFERENCE = ROOT / "shared/instructions-reference.md"
LEGACY_MAIN = ROOT / "claude-home/CLAUDE.md"
LEGACY_REFERENCE = ROOT / "claude-home/CLAUDE-APPENDIX.md"
GLOBAL_MARKER = "<!-- shared-instructions: portable-v1 -->"
PROJECT_MARKER = "<!-- python-ai-skills: project-v1 -->"
FINAL_MARKER = "<!-- python-ai-skills: final-rule-v1 -->"
PRIMARY_LIMIT_BYTES = 28 * 1024
LINK = re.compile(r"\[[^\]\n]+\]\(([^\s)]+)\)")


def verify_instruction_markers(global_text: str, project_text: str) -> None:
    assert global_text.count(GLOBAL_MARKER) == 1, "Missing or duplicate global marker"
    assert project_text.count(PROJECT_MARKER) == 1, "Missing/duplicate project marker"
    assert project_text.strip().endswith(FINAL_MARKER), (
        "Missing final project rule marker"
    )
    assert PROJECT_MARKER not in global_text and GLOBAL_MARKER not in project_text


@pytest.mark.parametrize("profile", [".codex", ".pi/agent"])
def test_profile_link_exposes_instruction_levels(tmp_path: Path, profile: str) -> None:
    # The installer owns link creation. This fixture models discovery without a client process.
    profile_instructions = tmp_path / profile / "AGENTS.md"
    profile_instructions.parent.mkdir(parents=True)
    profile_instructions.symlink_to(GLOBAL)
    global_text = profile_instructions.read_text(encoding="utf-8")
    project_text = PROJECT.read_text(encoding="utf-8")

    assert len(global_text.encode()) + len(project_text.encode()) < PRIMARY_LIMIT_BYTES
    verify_instruction_markers(global_text, project_text)
    assert (profile_instructions.resolve().parent / REFERENCE.name).samefile(REFERENCE)


@pytest.mark.parametrize(
    ("target", "marker", "message"),
    [
        ("global", GLOBAL_MARKER, "global marker"),
        ("project", PROJECT_MARKER, "project marker"),
        ("project", FINAL_MARKER, "final project rule marker"),
    ],
)
def test_missing_marker_fails_the_probe(target: str, marker: str, message: str) -> None:
    global_text = GLOBAL.read_text(encoding="utf-8")
    project_text = PROJECT.read_text(encoding="utf-8")
    if target == "global":
        global_text = global_text.partition(marker)[0]
    else:
        project_text = project_text.partition(marker)[0]

    with pytest.raises(AssertionError, match=message):
        verify_instruction_markers(global_text, project_text)


@pytest.mark.parametrize(
    "source", [GLOBAL, PROJECT, REFERENCE, LEGACY_MAIN, LEGACY_REFERENCE]
)
def test_local_policy_links_resolve(source: Path) -> None:
    source = source.resolve()
    for link in LINK.findall(source.read_text(encoding="utf-8")):
        if "://" in link:
            continue
        path, _, anchor = link.partition("#")
        target = (source.parent / path).resolve() if path else source
        assert target.is_file(), f"{source}: {link}"
        if anchor:
            target_text = target.read_text(encoding="utf-8")
            headings = re.findall(r"^#+ (.+)$", target_text, flags=re.M)
            anchors = {
                re.sub(r"[^\w -]", "", heading).lower().replace(" ", "-")
                for heading in headings
            }
            assert anchor in anchors, f"{source}: {link}"


@pytest.mark.parametrize(
    ("source", "pointer"),
    [
        (LEGACY_MAIN, "../shared/AGENTS.md#dev-project-workflow-dev-projects-only"),
        (LEGACY_MAIN, "../shared/AGENTS.md#questions-and-numbers"),
        (LEGACY_REFERENCE, "../shared/instructions-reference.md"),
    ],
)
def test_legacy_entry_points_keep_policy_reachable(source: Path, pointer: str) -> None:
    assert pointer in LINK.findall(source.read_text(encoding="utf-8"))


def test_workflow_routes_from_the_shared_policy() -> None:
    global_text = GLOBAL.read_text(encoding="utf-8")
    project_text = PROJECT.read_text(encoding="utf-8")
    assert re.search(r"^project_type: dev$", project_text, flags=re.M)
    assert "`project_type: life`" in global_text
    for skill in ("do-autopilot", "do-feature", "do-multiagent"):
        assert f"/{skill}/SKILL.md)" in global_text
    assert "/testing/verification.md)" in global_text
    assert "risk and evidence matrix" in global_text
    normalized_global = " ".join(global_text.split())
    assert "High-risk gates require an actual user response." in normalized_global
    assert not re.search(
        r"\b(?:grace-(?:ask|plan|fix|refresh)|using-superpowers|test-driven-development|claude-glm)\b",
        global_text + project_text,
        flags=re.I,
    )


def test_local_commit_authority_preserves_effect_boundaries() -> None:
    global_text = GLOBAL.read_text(encoding="utf-8")
    project_text = PROJECT.read_text(encoding="utf-8")
    assert "N-BRANCH: off" in global_text
    assert "All configured pre-commit hooks must run" in global_text
    assert "Push code only on explicit user request." in global_text
    assert "worktree-lifecycle.md" in global_text
    policy = project_text.split("## Commit Authority\n", 1)[1].split("\n## ", 1)[0]
    assert "atomic and verified" in policy
    assert "read-only" in policy
    assert "#git-push-policy" in policy


def test_python_dependency_policy_survives_instruction_migration() -> None:
    text = GLOBAL.read_text()
    assert "production dependencies" in text
    assert "`==`" in text and "`uv.lock`" in text


def test_protected_paths_and_scanner_apply_without_client_hooks() -> None:
    policy = GLOBAL.read_text(encoding="utf-8").split("## Security\n", 1)[1]
    security = " ".join(policy.split("\n## ", 1)[0].split())
    assert "`.env*`" in security and "`credentials.*`" in security
    assert "Placeholder-only" in security and "`.env.example`" in security
    assert "scanner such as Gitleaks or detect-secrets in pre-commit and CI" in security


@pytest.mark.parametrize(
    ("skill", "rule", "evidence"),
    [
        (
            "Skills/development-workflows/adr/SKILL.md",
            "Write internal engineering documents in English",
            "## Considered Alternatives",
        ),
        (
            "Skills/business/customer-tz/SKILL.md",
            "use the explicitly requested audience and language",
            "Write for the customer in Russian.",
        ),
    ],
    ids=["internal-english-adr", "explicit-russian-customer-requirements"],
)
def test_artifact_language_matches_its_audience(
    skill: str, rule: str, evidence: str
) -> None:
    skill_text = (ROOT / skill).read_text(encoding="utf-8")
    project_text = PROJECT.read_text(encoding="utf-8")
    language = project_text.split("## Language Standards\n", 1)[1]
    language_section = language.split("\n## ", 1)[0]
    assert rule in " ".join(language_section.split())
    assert "AGENTS.md#language-standards" in skill_text
    assert evidence in skill_text
