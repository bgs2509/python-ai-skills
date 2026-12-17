"""Exercise the repository Git wrapper and preserved Git template offline."""

import json
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

from shared.test_glossary_check import (
    CHECKER,
    GLOSSARY_MD,
    REPO,
    fixture_committed as fixture_committed,
    fixture_home as fixture_home,
    make_project,
    sh,
)

TEMPLATE_HOOK = REPO / "claude-home" / "git-template" / "pre-commit"


def run_template_hook(home, root, *, checker=None, framework=False, missing_tool=None):
    tools = home / "test-bin"
    tools.mkdir()
    binaries = ("bash", "git", "python3", "gitleaks")
    if framework:
        binaries += ("pre-commit",)
    for binary in binaries:
        if binary == missing_tool:
            continue
        executable = shutil.which(binary)
        if executable is None:
            pytest.skip(f"{binary} is required for this Git hook test")
        (tools / binary).symlink_to(executable)
    env = {"PATH": str(tools), "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1"}
    if checker is not None:
        env["PYTHON_AI_SKILLS_GLOSSARY_CHECK"] = str(checker)
    return subprocess.run(
        ["bash", str(TEMPLATE_HOOK)],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=root,
        env=env,
    )


def test_bootstrap_hook_refuses_a_commit_with_a_new_forbidden_form(home, committed):
    (committed / "notes.md").write_text(
        "Старая фича в тексте.\nВторая строка.\nНовый репорт добавлен.\n"
    )
    sh(committed, "add", "notes.md")
    result = run_template_hook(home, committed, checker=CHECKER)
    assert result.returncode == 1
    assert (
        "notes.md:3: «репорт» → «отчёт»" in result.stdout
        and "glossary check failed" in result.stderr
    )


def test_bootstrap_hook_lets_a_clean_commit_through(home, committed):
    (committed / "notes.md").write_text(
        "Старая фича в тексте.\nВторая строка изменена.\n"
    )
    sh(committed, "add", "notes.md")
    assert run_template_hook(home, committed, checker=CHECKER).returncode == 0


def test_bootstrap_hook_accepts_a_neutral_checker_without_a_claude_profile(
    home, committed
):
    (committed / "notes.md").write_text("Новый репорт добавлен.\n")
    sh(committed, "add", "notes.md")
    result = run_template_hook(home, committed, checker=CHECKER)
    assert result.returncode == 1 and "notes.md:1: «репорт» → «отчёт»" in result.stdout
    assert not (home / ".claude").exists()


def test_bootstrap_hook_reports_a_missing_baseline_scanner(home, committed):
    result = run_template_hook(
        home, committed, checker=CHECKER, missing_tool="gitleaks"
    )
    assert result.returncode == 1 and "install gitleaks" in result.stderr


def test_bootstrap_hook_reports_a_missing_framework(home, committed):
    (committed / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")
    result = run_template_hook(home, committed, checker=CHECKER)
    assert (
        result.returncode == 1 and "install the pre-commit executable" in result.stderr
    )


def test_bootstrap_hook_reports_missing_glossary_coverage(home, committed):
    result = run_template_hook(home, committed)
    assert (
        result.returncode == 1
        and "configure the repository glossary-check hook" in result.stderr
    )


def test_bootstrap_hook_runs_gitleaks_for_a_project_without_a_glossary(home, tmp_path):
    root = make_project(tmp_path, {"AGENTS.md": "# Project\n"})
    sh(root, "add", "AGENTS.md")
    assert run_template_hook(home, root).returncode == 0


def test_bootstrap_hook_requires_the_configured_glossary_check(home, committed):
    (committed / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")
    result = run_template_hook(home, committed, framework=True)
    assert (
        result.returncode == 1
        and "No hook with id \u0060glossary-check\u0060"
        in result.stdout + result.stderr
    )


def test_bootstrap_hook_runs_the_configured_glossary_check(home, committed):
    shutil.copy2(CHECKER, committed / "glossary_check.py")
    (committed / ".pre-commit-config.yaml").write_text(
        """repos:
- repo: local
  hooks:
    - id: glossary-check
      name: Glossary
      entry: python3 glossary_check.py --staged
      language: system
      pass_filenames: false
      always_run: true
""",
        encoding="utf-8",
    )
    (committed / "notes.md").write_text("Новый репорт добавлен.\n")
    sh(committed, "add", "notes.md")
    result = run_template_hook(home, committed, framework=True)
    assert (
        result.returncode == 1
        and "notes.md:1: «репорт» → «отчёт»" in result.stdout + result.stderr
    )


def test_bootstrap_hook_reports_staged_glossary_before_delegating(home, committed):
    (committed / ".pre-commit-config.yaml").write_text(
        "invalid configuration\n", encoding="utf-8"
    )
    (committed / "notes.md").write_text("Новый репорт добавлен.\n", encoding="utf-8")
    sh(committed, "add", "notes.md")

    result = run_template_hook(home, committed, checker=CHECKER, framework=True)

    assert result.returncode == 1
    assert "notes.md:1: «репорт» → «отчёт»" in result.stdout
    assert "glossary check failed" in result.stderr
    assert "InvalidConfigError" not in result.stdout + result.stderr


def test_repository_config_declares_the_glossary_check():
    config = (REPO / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "id: glossary-check" in config
    assert "entry: python3 shared/glossary_check.py --staged" in config


@pytest.mark.parametrize(
    ("staged_text", "missing_tool", "invalid_contract", "expected_failure"),
    [
        ("Test content.\n", None, False, None),
        ("synthetic credential", None, False, "leaks found: 1"),
        ("Новый репорт добавлен.\n", None, False, "fixture.txt:1: «репорт» → «отчёт»"),
        ("Test content.\n", "pre-commit", False, "install the pre-commit executable"),
        (None, "gitleaks", False, "Executable `gitleaks` not found"),
        (None, None, True, "Invalid operation class"),
    ],
    ids=[
        "clean",
        "synthetic-credential",
        "glossary",
        "missing-framework",
        "missing-scanner",
        "contract-only",
    ],
)
def test_beads_hook_enforces_checkout_quality_gate(
    home, tmp_path, staged_text, missing_tool, invalid_contract, expected_failure
):
    root = make_project(tmp_path, {"AGENTS.md": GLOSSARY_MD}, git=False)
    sh(root, "init", "-q", "--template=")
    fixture_hooks = root / ".fixture-hooks"
    fixture_hooks.mkdir()
    initial_hook = fixture_hooks / "pre-commit"
    initial_hook.write_text(
        f"#!/bin/sh\nexec python3 {shlex.quote(str(CHECKER))} --staged\n",
        encoding="utf-8",
    )
    initial_hook.chmod(0o755)
    skill = Path("Skills/audit-and-progress/progress-watch")
    contract = skill / "contract.json"
    for relative in (
        Path(".beads/hooks/pre-commit"),
        Path(".pre-commit-config.yaml"),
        CHECKER.relative_to(REPO),
        Path("scripts/skill_inventory.py"),
        Path("scripts/skill_contracts.py"),
        skill / "SKILL.md",
        skill / "scripts/monitor.py",
        contract,
    ):
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / relative, destination)
    sh(root, "add", "AGENTS.md", str(skill))
    sh(root, "-c", "core.hooksPath=.fixture-hooks", "commit", "-m", "test glossary")
    if invalid_contract:
        path = root / contract
        metadata = json.loads(path.read_text(encoding="utf-8"))
        metadata["operation"] = "invalid"
        path.write_text(json.dumps(metadata), encoding="utf-8")
        sh(root, "add", str(contract))

    tools = tmp_path / "bin"
    tools.mkdir()
    for command in ("sh", "git", "python3", "pre-commit", "gitleaks"):
        if command == missing_tool or (
            missing_tool == "pre-commit" and command == "gitleaks"
        ):
            continue
        executable = shutil.which(command)
        if executable is None:
            pytest.skip(f"{command} is required for this Git hook integration test")
        (tools / command).symlink_to(executable)

    if staged_text is not None:
        (root / "fixture.txt").write_text(
            "gh" + "p_" + ("ABCD1234" * 5)[:36] + "\n"
            if staged_text == "synthetic credential"
            else staged_text,
            encoding="utf-8",
        )
        sh(root, "add", "fixture.txt")
    result = subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=.beads/hooks",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-m",
            "test",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        cwd=root,
        env={"PATH": str(tools), "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1"},
    )
    if expected_failure is None:
        assert result.returncode == 0, result.stdout + result.stderr
    else:
        assert result.returncode != 0
        assert expected_failure in result.stdout + result.stderr
