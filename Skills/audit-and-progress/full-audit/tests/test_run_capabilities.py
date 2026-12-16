"""Exercise the audit runner against synthetic projects and bounded tool stubs."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

RUNNER = Path(__file__).resolve().parents[1] / "lib" / "run.sh"


def write(root, name, body=""):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


@pytest.fixture
def audit(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    commands = tmp_path / "commands"
    tools = tmp_path / "bin"
    for tool in ("ruff", "mypy", "uv", "grace", "make", "bd", "sentrux"):
        write(
            tools,
            tool,
            """#!/bin/sh
tool=${0##*/}
if [ "$tool" = uv ] && [ "$1" = run ]; then shift; tool=$1; shift; fi
printf '%s %s\n' "$tool" "$*" >> "$AUDIT_COMMANDS"
case "$tool $1" in
    'ruff check') echo 'sample.py:1:1: F821 Undefined name'; exit 1 ;;
    'ruff format') echo 'Would reformat: sample.py'; exit 1 ;;
    'bd doctor') echo "Note: 'bd doctor' is not yet supported in embedded mode." ;;
    'sentrux check') echo '0 rules checked, 0 violations' ;;
    'mypy '*)
        if [ "$AUDIT_REAL_MYPY" = 1 ]; then exec python3 -m mypy "$@"; fi
        ;;
    'pytest '*)
        if [ "$AUDIT_REAL_PYTEST" = 1 ]; then exec python3 -m pytest -p no:cacheprovider "$@"; fi
        ;;
esac
""",
        ).chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{tools}:{os.defpath}",
        "AUDIT_COMMANDS": str(commands),
    }

    def run(*flags, history=False, quick=True, real_pytest=False, real_mypy=False):
        trend_flags = [] if history else ["--no-trends"]
        quick_flags = ["--quick"] if quick else []
        result = subprocess.run(
            ["bash", str(RUNNER), *quick_flags, *trend_flags, *flags],
            cwd=root,
            env={
                **env,
                "AUDIT_REAL_PYTEST": str(int(real_pytest)),
                "AUDIT_REAL_MYPY": str(int(real_mypy)),
            },
            capture_output=True,
            text=True,
            timeout=30,
        )
        results = root / ".full_audit_tmp/results.jsonl"
        rows = {
            row["id"]: row for row in map(json.loads, results.read_text().splitlines())
        }
        return (
            result,
            rows,
            commands.read_text().splitlines() if commands.exists() else [],
        )

    return root, run


def test_segmented_skill_collection_has_distinct_evidence(audit):
    root, run = audit
    write(root, "Skills/topic/example/SKILL.md")
    requirements = write(root, "docs/requirements.xml")
    technology = write(root, "docs/technology.xml")
    write(root, "docs/superpowers/specs/demo-discovery.md")
    write(root, "docs/superpowers/specs/demo-design.md")
    for xml in (requirements, technology):
        os.utime(xml, (100, 100))
    write(root, ".pre-commit-config.yaml", "# entry: python3 scripts/md_to_xml.py\n")
    write(root, "Makefile", "test:\n\t@true\n\t@true\n")
    (root / ".beads").mkdir()

    result, rows, commands = run()

    assert result.returncode == 1
    assert commands.count("make test") == 1
    assert rows["06-pytest-unit"]["status"] == "PASS"
    assert "make test" in rows["06-pytest-unit"]["name"]
    assert rows["01-ruff-check"]["status"] == rows["02-ruff-format"]["status"] == "FAIL"
    assert rows["03-mypy"]["status"] == "SKIPPED"
    assert "target" in rows["03-mypy"]["metric"]
    assert rows["08-grace-lint"]["status"] == "SKIPPED"
    assert not any(command.startswith(("grace ", "mypy ")) for command in commands)
    assert rows["10-ssot-drift"]["status"] == "SKIPPED"
    assert rows["13-bd-doctor"]["status"] == "SKIPPED"
    assert rows["20-sentrux-rules"]["status"] == "SKIPPED"
    assert "no architecture rules" in rows["20-sentrux-rules"]["metric"]


def test_conventional_package_uses_actual_unit_target(audit):
    root, run = audit
    write(root, "pyproject.toml")
    write(root, "example/__init__.py")
    write(root, "tests/unit/test_example.py")

    _, rows, commands = run()

    assert any(command.startswith("mypy example ") for command in commands)
    assert any(command.startswith("pytest tests/unit ") for command in commands)
    assert (
        rows["08-grace-lint"]["status"] == rows["12-contracts"]["status"] == "SKIPPED"
    )


def test_mypy_configured_glob_failure_reaches_audit_history(audit):
    pytest.importorskip("mypy")
    root, run = audit
    write(root, "pyproject.toml", '[tool.mypy]\nfiles = ["src/*.py"]\n')
    write(root, "src/example.py", 'value: int = "wrong"\n')

    _, rows, commands = run(history=True, real_mypy=True)

    assert rows["03-mypy"]["status"] == "FAIL"
    assert rows["03-mypy"]["exit"] == 1
    assert "mypy src/example.py --no-error-summary" in commands
    excerpt = (root / ".full_audit_tmp/excerpts/03-mypy.txt").read_text()
    assert "src/example.py:1: error: Incompatible types in assignment" in excerpt
    history = root / "docs/reports/.audit-history.jsonl"
    findings = list(map(json.loads, history.read_text().splitlines()))
    assert any(
        (item.get("check_id"), item.get("file"), item.get("rule_id"))
        == ("03-mypy", "src/example.py", "assignment")
        for item in findings
    )


def test_mypy_configured_glob_without_matches_is_skipped(audit):
    root, run = audit
    write(root, "pyproject.toml", '[tool.mypy]\nfiles = ["src/missing*.py"]\n')
    write(root, "src/example.py", 'value: int = "wrong"\n')

    _, rows, commands = run()

    assert rows["03-mypy"]["status"] == "SKIPPED"
    assert "no project-owned type-check target" == rows["03-mypy"]["metric"]
    assert not any(command.startswith("mypy ") for command in commands)


def mypy_evidence(root):
    results = root / ".full_audit_tmp/results.jsonl"
    excerpt = (results.parent / "excerpts/03-mypy.txt").read_text()
    history = root / "docs/reports/.audit-history.jsonl"
    findings = [
        item
        for item in map(json.loads, history.read_text().splitlines())
        if item.get("check_id") == "03-mypy"
    ]
    report = subprocess.run(
        [sys.executable, str(RUNNER.with_name("render.py")), str(results)],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return excerpt, [(item["file"], item["rule_id"]) for item in findings], report


@pytest.mark.parametrize("declared", [False, True])
def test_mypy_keeps_real_sources_when_src_contains_an_empty_link(audit, declared):
    pytest.importorskip("mypy")
    root, run = audit
    if declared:
        write(root, "pyproject.toml", '[tool.mypy]\nfiles = ["src"]\nexclude = "  "\n')
    write(root, "src/example.py", 'value: int = "wrong"\n')
    (root / "assets/empty").mkdir(parents=True)
    (root / "src/empty-assets").symlink_to("../assets/empty", target_is_directory=True)

    _, rows, commands = run(history=True, real_mypy=True)

    assert rows["03-mypy"]["status"] == "FAIL"
    assert rows["03-mypy"]["exit"] == 1
    assert "mypy src/example.py --no-error-summary" in commands
    excerpt, findings, report = mypy_evidence(root)
    assert "src/example.py:1: error: Incompatible types in assignment" in excerpt
    assert findings == [("src/example.py", "assignment")]
    assert "| 03-mypy | mypy (1 targets) | ✗ FAIL |" in report.stdout


def test_mypy_fallback_respects_excludes_and_preserves_explicit_file(audit):
    pytest.importorskip("mypy")
    root, run = audit
    write(
        root,
        "pyproject.toml",
        '[tool.mypy]\nfiles = ["src", "src/nested/chosen.py"]\nexclude = "^src/nested/"\n',
    )
    write(root, "src/main.py", 'value: int = "wrong"\n')
    write(root, "src/nested/chosen.py", 'chosen: int = "explicit"\n')
    write(root, "src/nested/omitted.py", 'ignored: int = "excluded"\n')
    external = write(root.parent, "external/outside.py", "external: int = []\n")
    (root / "src/link").symlink_to(external.parent, target_is_directory=True)

    _, rows, commands = run(history=True, real_mypy=True)

    assert rows["03-mypy"]["status"] == "FAIL"
    assert "mypy src/main.py src/nested/chosen.py --no-error-summary" in commands
    excerpt, findings, report = mypy_evidence(root)
    assert "outside.py" not in excerpt
    assert "omitted.py" not in excerpt
    assert sorted(findings) == [
        ("src/main.py", "assignment"),
        ("src/nested/chosen.py", "assignment"),
    ]
    assert "| 03-mypy | mypy (2 targets) | ✗ FAIL |" in report.stdout


def test_mypy_deduplicates_an_explicit_file_covered_by_directory_with_excludes(audit):
    pytest.importorskip("mypy")
    root, run = audit
    write(
        root,
        "pyproject.toml",
        '[tool.mypy]\nfiles = ["src", "src/one.py"]\nexclude = "nested"\n',
    )
    write(root, "src/one.py", 'value: int = "wrong"\n')
    write(root, "src/nested/omitted.py", 'ignored: int = "excluded"\n')

    _, rows, commands = run(history=True, real_mypy=True)

    assert rows["03-mypy"]["status"] == "FAIL"
    assert "mypy src --no-error-summary" in commands
    excerpt, findings, _ = mypy_evidence(root)
    assert "Duplicate module" not in excerpt
    assert findings == [("src/one.py", "assignment")]


def test_mypy_link_only_selection_is_explicitly_incomplete(audit):
    root, run = audit
    (root / "src").mkdir()
    external = write(root.parent, "external/outside.py", "external: int = []\n")
    (root / "src/external.py").symlink_to(external)

    _, rows, commands = run(history=True, real_mypy=True)

    assert rows["03-mypy"]["status"] == "FAIL"
    assert not any(command.startswith("mypy ") for command in commands)
    excerpt, findings, report = mypy_evidence(root)
    assert "incomplete" in excerpt
    assert any(rule == "audit-incomplete" for _, rule in findings)
    assert "mypy (incomplete target selection)" in report.stdout


def test_mypy_incomplete_inventory_still_journals_available_diagnostics(audit):
    pytest.importorskip("mypy")
    root, run = audit
    write(root, "src/example.py", 'value: int = "wrong"\n')
    unreadable = write(root, "src/unreadable/hide.py", "unreadable: int = []\n").parent
    unreadable.chmod(0)
    try:
        if os.access(unreadable, os.R_OK | os.X_OK):
            pytest.skip("test process can read mode-000 directories")
        _, rows, commands = run(history=True, real_mypy=True)
    finally:
        unreadable.chmod(0o700)

    assert rows["03-mypy"]["status"] == "FAIL"
    assert "mypy src/example.py --no-error-summary" in commands
    excerpt, findings, report = mypy_evidence(root)
    assert "incomplete" in excerpt and "unreadable" in excerpt
    assert ("src/example.py", "assignment") in findings
    assert any(rule == "audit-incomplete" for _, rule in findings)
    assert "mypy (incomplete target selection)" in report.stdout


def test_mypy_does_not_guess_gitignore_exclusions_during_fallback(audit):
    pytest.importorskip("mypy")
    root, run = audit
    write(
        root,
        "pyproject.toml",
        '[tool.mypy]\nfiles = ["src", "explicit.py"]\nexclude_gitignore = true\n',
    )
    write(root, ".gitignore", "src/ignored.py\n")
    write(root, "src/ignored.py", "ignored: int = []\n")
    write(root, "explicit.py", 'value: int = "wrong"\n')
    (root / "assets").mkdir()
    (root / "src/link").symlink_to("../assets", target_is_directory=True)

    _, rows, commands = run(history=True, real_mypy=True)

    assert rows["03-mypy"]["status"] == "FAIL"
    assert "mypy explicit.py --no-error-summary" in commands
    excerpt, findings, _ = mypy_evidence(root)
    assert "exclude_gitignore prevents verification" in excerpt
    assert "ignored.py" not in excerpt
    assert ("explicit.py", "assignment") in findings
    assert any(rule == "audit-incomplete" for _, rule in findings)


def test_mixed_pytest_collects_smoke_and_units_once(audit):
    root, run = audit
    write(root, "pyproject.toml")
    write(root, "tests/unit/test_unit.py", "def test_unit():\n    assert True\n")
    write(root, "tests/test_smoke.py", "def test_smoke():\n    assert False\n")
    write(root, "tests/integration/test_api.py", "def test_api():\n    assert True\n")

    _, rows, commands = run(quick=False, real_pytest=True)

    assert rows["06-pytest-unit"]["status"] == "FAIL"
    assert rows["07-pytest-int"]["status"] == "PASS"
    assert [command for command in commands if command.startswith("pytest ")] == [
        "pytest tests --ignore=tests/integration -q",
        "pytest tests/integration -q",
    ]
    excerpts = root / ".full_audit_tmp/excerpts"
    assert "1 failed, 1 passed" in (excerpts / "06-pytest-unit.txt").read_text()
    assert "1 passed" in (excerpts / "07-pytest-int.txt").read_text()


def test_failed_pytest_output_is_preserved_in_excerpts_and_report(audit):
    root, run = audit
    write(root, "pyproject.toml")
    for path, name in (
        ("tests/test_unit.py", "test_unit"),
        ("tests/integration/test_api.py", "test_api"),
    ):
        write(
            root,
            path,
            f"def {name}():\n"
            "    print('first diagnostic line')\n"
            "    print('```')\n"
            "    print(chr(10).join(str(i) for i in range(60)))\n"
            "    assert False\n",
        )

    _, rows, _ = run(quick=False, real_pytest=True)

    assert rows["06-pytest-unit"]["status"] == "FAIL"
    assert rows["07-pytest-int"]["status"] == "WARN"
    temp = root / ".full_audit_tmp"
    for check_id in ("06-pytest-unit", "07-pytest-int"):
        assert (
            "first diagnostic line" in (temp / f"excerpts/{check_id}.txt").read_text()
        )
    report = subprocess.run(
        [
            sys.executable,
            str(RUNNER.with_name("render.py")),
            str(temp / "results.jsonl"),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert report.returncode == 1
    assert report.stdout.count("first diagnostic line\n```\n") == 2
    assert report.stdout.count("\n````\n") == 4


def test_segmented_collection_types_owned_scripts_only(audit):
    root, run = audit
    write(root, "Skills/topic/example/SKILL.md")
    write(root, "Makefile", "test:\n\t@true\n")
    write(root, "scripts/install_skills.py")
    write(root, "scripts/skill_inventory.py")
    write(root, "scripts/test_install_skills.py")
    subprocess.run(["git", "init", "--quiet"], cwd=root, check=True, timeout=10)
    subprocess.run(["git", "add", "."], cwd=root, check=True, timeout=10)
    write(root, "scripts/scratch.py")

    _, rows, commands = run()

    assert (
        "mypy scripts/install_skills.py scripts/skill_inventory.py --no-error-summary"
        in commands
    )
    assert rows["03-mypy"]["status"] == "PASS"


def test_grace_fixture_and_empty_architecture_diagnostic(audit):
    root, run = audit
    write(root, "src/demo.py", "# START_MODULE_CONTRACT\n# END_MODULE_CONTRACT\n")
    write(
        root,
        "docs/knowledge-graph.xml",
        '<KnowledgeGraph><Module path="src/demo.py"/></KnowledgeGraph>',
    )
    write(root, "docs/development-plan.xml", "<DevelopmentPlan/>")
    write(root, "docs/verification-plan.xml", "<VerificationPlan/>")
    write(root, ".sentrux/rules.toml", "[rules]\n")

    _, rows, commands = run()

    assert any(command.startswith("grace lint ") for command in commands)
    assert rows["08-grace-lint"]["status"] == "PASS"
    assert rows["10-ssot-drift"]["status"] == rows["12-contracts"]["status"] == "PASS"
    assert rows["20-sentrux-rules"]["status"] != "PASS"


def test_active_spec_generation_reports_stale_xml(audit):
    root, run = audit
    xml = write(root, "docs/requirements.xml")
    os.utime(xml, (100, 100))
    write(root, "docs/superpowers/specs/demo-discovery.md")
    write(
        root,
        ".pre-commit-config.yaml",
        "repos:\n  - repo: local\n    hooks:\n"
        "      - id: regenerate-specs\n        entry: python3 scripts/md_to_xml.py\n"
        "        language: system\n",
    )
    write(root, "scripts/md_to_xml.py")

    _, rows, _ = run()

    assert rows["10-ssot-drift"]["status"] == "FAIL"


def test_governed_project_reports_contract_and_graph_failures(audit):
    root, run = audit
    write(root, "src/demo.py", "sample = True\n")
    write(
        root,
        "docs/knowledge-graph.xml",
        '<KnowledgeGraph><Module path="src/missing.py"/></KnowledgeGraph>',
    )

    _, rows, _ = run()

    assert rows["10-ssot-drift"]["status"] == rows["12-contracts"]["status"] == "FAIL"


@pytest.mark.parametrize(
    ("artifact", "with_source"),
    [
        ("development-plan.xml", True),
        ("verification-plan.xml", True),
        ("knowledge-graph.xml", False),
    ],
)
def test_governance_without_ssot_target(audit, artifact, with_source):
    root, run = audit
    write(root, f"docs/{artifact}")
    write(root, "docs/requirements.xml")
    if with_source:
        write(root, "src/demo.py")

    _, rows, _ = run()

    assert rows["08-grace-lint"]["status"] == "PASS"
    assert rows["10-ssot-drift"]["status"] == "SKIPPED"


def test_governed_spec_pair_without_a_graph_still_reports_drift(audit):
    root, run = audit
    write(root, "docs/development-plan.xml")
    xml = write(root, "docs/technology.xml")
    os.utime(xml, (100, 100))
    write(root, "docs/superpowers/specs/demo-design.md")

    _, rows, _ = run()

    assert rows["10-ssot-drift"]["status"] == "FAIL"


def test_empty_collection_names_missing_targets(audit):
    root, run = audit
    write(root, "Makefile", ".PHONY: build\nbuild:\n\t@true\n")
    write(root, "src/README.md")

    _, rows, commands = run()

    assert not any(
        command.startswith(("pytest ", "make test", "mypy ", "grace "))
        for command in commands
    )
    assert rows["03-mypy"]["status"] == rows["06-pytest-unit"]["status"] == "SKIPPED"
    assert (
        rows["08-grace-lint"]["status"] == rows["10-ssot-drift"]["status"] == "SKIPPED"
    )
    assert (
        rows["11-block-anchors"]["status"]
        == rows["12-contracts"]["status"]
        == "SKIPPED"
    )
    assert rows["19-pins"]["status"] == "SKIPPED"


def test_fresh_cli_history_ignores_prior_semantic_report(audit):
    root, run = audit
    old_report = write(
        root,
        "docs/reports/2026-01-01-audit.md",
        "## AI deep code analysis\n\n```json\n"
        '[{"file":"past.py","line":1,"severity":"middle","check_id":"ai-test-gap",'
        '"rule_id":"old","message":"Finding from a prior audit"}]\n```\n',
    )
    saved = old_report.read_bytes()

    run(history=True)

    history = root / "docs/reports/.audit-history.jsonl"
    findings = list(map(json.loads, history.read_text().splitlines()))
    assert any(finding.get("check_id") == "01-ruff-check" for finding in findings)
    assert all(finding.get("check_id") != "ai-test-gap" for finding in findings)
    assert old_report.read_bytes() == saved
