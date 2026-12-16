"""Tests for advisory glossary hooks and compatibility wiring."""

import json
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

import glossary
from shared import glossary_check
from shared.test_glossary_check import (
    ASSET,
    CHECKER,
    FORMS_BODY,
    GLOSSARY_MD,
    fixture_committed as fixture_committed,
    fixture_home as fixture_home,
    journal,
    make_project,
    sh,
)

HOOK = Path(__file__).resolve().parent / "glossary.py"
REPO = HOOK.parents[2]


def run_mode(mode, payload, home, cwd=None):
    return subprocess.run(
        ["python3", str(HOOK), mode],
        input=payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False),
        capture_output=True,
        text=True,
        timeout=30,
        cwd=cwd,
        env={"PATH": "/usr/bin:/bin", "HOME": str(home)},
    )


def memo(home, root, prompt="привет", **extra):
    return run_mode("memo", {"hook_event_name": "UserPromptSubmit", "prompt": prompt, "cwd": str(root), **extra}, home)


def context_of(result, event):
    assert result.returncode == 0 and result.stderr == ""
    out = json.loads(result.stdout)
    assert "decision" not in out and out["hookSpecificOutput"]["hookEventName"] == event
    return out["hookSpecificOutput"]["additionalContext"]


def silent(result):
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


def groups_section(count, prefix="термин"):
    return "".join(f"- «{prefix}{i}» → **канон{i}** — определение {i}\n" for i in range(count))


def test_memo_sends_the_whole_section_of_a_small_glossary(home, tmp_path):
    root = make_project(tmp_path, {"AGENTS.md": GLOSSARY_MD + "\n## Другое\n\nSTAYS-OUT\n"})
    context = context_of(memo(home, root), "UserPromptSubmit")
    assert "- «фича» → **признак** — столбец данных" in context and "STAYS-OUT" not in context
    assert str(root / "AGENTS.md") in context and "only the canonical terms" in context


def test_memo_resolves_a_subdirectory_to_the_project_root(home, tmp_path):
    root = make_project(tmp_path, {"AGENTS.md": GLOSSARY_MD, "sub/x.txt": "x"})
    assert "«фича»" in context_of(memo(home, root / "sub"), "UserPromptSubmit")


def test_memo_reads_claude_md_when_it_is_the_instruction_file(home, tmp_path):
    root = make_project(tmp_path, {"CLAUDE.md": GLOSSARY_MD})
    assert "«фича»" in context_of(memo(home, root), "UserPromptSubmit")


def test_memo_of_a_pointed_glossary_sends_only_the_touched_groups_in_file_order(home, tmp_path):
    root = make_project(tmp_path, {
        "AGENTS.md": "## Glossary\n\nGlossary file: `glossary.md`\n",
        "glossary.md": "## Glossary\n\n" + groups_section(30),
    })
    context = context_of(memo(home, root, prompt="что значит канон7 и термин3?"), "UserPromptSubmit")
    sent = [line for line in context.splitlines() if line.startswith("- ")]
    assert sent == ["- «термин3» → **канон3** — определение 3", "- «термин7» → **канон7** — определение 7"]
    assert "2 of 30 groups" in context


def test_memo_of_a_pointed_glossary_with_nothing_touched_sends_the_pointer(home, tmp_path):
    root = make_project(tmp_path, {
        "AGENTS.md": "## Glossary\n\nGlossary file: `glossary.md`\n",
        "glossary.md": "## Glossary\n\n" + groups_section(30),
    })
    context = context_of(memo(home, root, prompt="совсем другая тема"), "UserPromptSubmit")
    assert "30 groups" in context and "- «" not in context and "glossary.md" in context


@pytest.mark.parametrize(
    "section",
    [groups_section(201), "".join(f"- «т{i}» → **к{i}** — {'д' * 100}\n" for i in range(80))],
    ids=["201 lines", "over 8,000 characters"],
)
def test_memo_of_an_oversized_section_falls_back_to_the_pointer(home, tmp_path, section):
    root = make_project(tmp_path, {"AGENTS.md": "## Glossary\n\n" + section})
    context = context_of(memo(home, root, prompt="совсем другая тема"), "UserPromptSubmit")
    assert "groups," in context and "- «" not in context


def test_memo_caps_the_touched_groups_at_the_character_limit(home, tmp_path):
    section = "".join(f"- «слово» → **канон{i}** — {'д' * 200}\n" for i in range(60))
    root = make_project(tmp_path, {"AGENTS.md": "## Glossary\n\nGlossary file: `g.md`\n", "g.md": "## Glossary\n\n" + section})
    context = context_of(memo(home, root, prompt="слово"), "UserPromptSubmit")
    assert len(context) <= glossary.MEMO_MAX_CHARS + 400 and "groups touched" in context


@pytest.mark.parametrize("payload", ["", "not json", "[]", "42"])
def test_memo_malformed_input_is_silent(home, tmp_path, payload):
    root = make_project(tmp_path, {"AGENTS.md": GLOSSARY_MD})
    silent(run_mode("memo", payload, home, cwd=root))


def test_memo_without_a_glossary_is_silent_and_writes_no_journal(home, tmp_path):
    root = make_project(tmp_path, {"AGENTS.md": "# P\n\nno glossary\n"})
    silent(memo(home, root))
    assert not journal(home).exists()


def test_memo_without_git_or_instruction_file_is_silent(home, tmp_path):
    silent(memo(home, make_project(tmp_path, {}, git=False)))


def test_memo_with_a_broken_pointer_is_silent_and_journals_the_error(home, tmp_path):
    root = make_project(tmp_path, {"AGENTS.md": "## Glossary\n\nGlossary file: `absent.md`\n"})
    silent(memo(home, root))
    record = json.loads(journal(home).read_text().splitlines()[-1])
    assert (record["hook"], record["mode"]) == ("glossary", "memo") and "unreadable" in record["error"]


def test_unknown_mode_is_a_usage_error(home):
    result = run_mode("bogus", {}, home)
    assert result.returncode == 2 and "usage" in result.stderr


LONG_RU = "Это сообщение написано по-русски, чтобы строка считалась русской. "


def stop(home, root, message, **extra):
    return run_mode("stop", {"hook_event_name": "Stop", "last_assistant_message": message, "cwd": str(root), **extra}, home)


@pytest.fixture
def project(tmp_path):
    return make_project(tmp_path, {"AGENTS.md": "## Glossary\n\n" + FORMS_BODY})


def test_stop_asks_for_one_line_per_forbidden_form_without_blocking(home, project):
    context = context_of(stop(home, project, LONG_RU + "Нужна кросс-валидация и ещё одна фича."), "Stop")
    assert "«кросс-валидация» → «перекрёстная проверка»" in context and "«фича» → «признак»" in context
    assert "Поправка к термину: «<form>» → «<canonical>»" in context and "ALREADY READ" in context


def test_stop_lists_each_distinct_form_once_in_order_of_first_occurrence(home, project):
    context = context_of(stop(home, project, LONG_RU + "Фича, потом репорт, потом снова фича.\nИ ещё одна фича."), "Stop")
    listed = context.split("project glossary: ", 1)[1].split(".\n", 1)[0]
    assert listed == "«фича» → «признак», «репорт» → «отчёт»"


def test_stop_is_silent_when_the_message_uses_canonical_terms_only(home, project):
    silent(stop(home, project, LONG_RU + "Здесь только признак и отчёт."))


def test_stop_is_silent_when_a_stop_hook_is_already_continuing(home, project):
    silent(stop(home, project, LONG_RU + "Фича.", stop_hook_active=True))


@pytest.mark.parametrize("payload", ["", "not json", "[]", "42"])
def test_stop_malformed_input_is_silent(home, project, payload):
    silent(run_mode("stop", payload, home, cwd=project))


def test_stop_without_a_glossary_is_silent_and_writes_no_journal(home, tmp_path):
    root = make_project(tmp_path, {"AGENTS.md": "# P\n\nplain\n"})
    silent(stop(home, root, LONG_RU + "Фича."))
    assert not journal(home).exists()


def test_stop_journals_the_findings_under_the_glossary_hook_name(home, project):
    stop(home, project, LONG_RU + "Фича и репорт.")
    record = json.loads(journal(home).read_text().splitlines()[-1])
    assert (record["hook"], record["mode"], record["cwd"]) == ("glossary", "stop", str(project))
    assert record["findings"] == [["фича", "признак"], ["репорт", "отчёт"]]
    assert record["glossary"] == str(project / "AGENTS.md") and record["ts"].endswith("+00:00")


def test_stop_still_answers_when_the_journal_cannot_be_written(home, project):
    (home / ".local").write_text("a file where the state directory should be")
    result = stop(home, project, LONG_RU + "Фича.")
    assert result.returncode == 0 and "glossary: cannot write journal" in result.stderr
    context = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
    assert "«фича» → «признак»" in context


def test_stop_with_a_broken_pointer_is_silent(home, tmp_path):
    root = make_project(tmp_path, {"AGENTS.md": "## Glossary\n\nGlossary file: `absent.md`\n"})
    silent(stop(home, root, LONG_RU + "Фича."))


def test_stop_reports_the_latin_form_the_coined_term_hook_leaves_out(home, tmp_path):
    root = make_project(tmp_path, {"AGENTS.md": "## Glossary\n\n- «drift-guard» → **сверка отрисовки**\n"})
    context = context_of(stop(home, root, LONG_RU + "Проверка drift-guard здесь."), "Stop")
    assert "«drift-guard» → «сверка отрисовки»" in context


def test_settings_template_wires_both_modes():
    hooks = json.loads((REPO / "claude-home" / "settings.json.template").read_text(encoding="utf-8"))["hooks"]
    commands = {event: [h["command"] for group in groups for h in group["hooks"]] for event, groups in hooks.items()}
    assert "python3 '{{CLAUDE_HOME}}/hooks/glossary.py' stop" in commands["Stop"]
    assert "python3 '{{CLAUDE_HOME}}/hooks/glossary.py' memo" in commands["UserPromptSubmit"]


TEMPLATE_HOOK = REPO / "claude-home" / "git-template" / "pre-commit"


def run_template_hook(home, root, *, checker=None, legacy=True, framework=False, missing_tool=None):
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
    elif legacy:
        (home / ".claude" / "hooks").mkdir(parents=True)
        (home / ".claude" / "hooks" / "glossary.py").symlink_to(HOOK)
    return subprocess.run(
        ["bash", str(TEMPLATE_HOOK)],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=root,
        env=env,
    )


def test_bootstrap_hook_refuses_a_commit_with_a_new_forbidden_form(home, committed):
    (committed / "notes.md").write_text("Старая фича в тексте.\nВторая строка.\nНовый репорт добавлен.\n")
    sh(committed, "add", "notes.md")
    result = run_template_hook(home, committed)
    assert result.returncode == 1
    assert "notes.md:3: «репорт» → «отчёт»" in result.stdout and "glossary check failed" in result.stderr


def test_bootstrap_hook_lets_a_clean_commit_through(home, committed):
    (committed / "notes.md").write_text("Старая фича в тексте.\nВторая строка изменена.\n")
    sh(committed, "add", "notes.md")
    assert run_template_hook(home, committed).returncode == 0


def test_bootstrap_hook_accepts_a_neutral_checker_without_a_claude_profile(home, committed):
    (committed / "notes.md").write_text("Новый репорт добавлен.\n")
    sh(committed, "add", "notes.md")
    result = run_template_hook(home, committed, checker=CHECKER)
    assert result.returncode == 1 and "notes.md:1: «репорт» → «отчёт»" in result.stdout
    assert not (home / ".claude").exists()


def test_bootstrap_hook_reports_a_missing_baseline_scanner(home, committed):
    result = run_template_hook(home, committed, checker=CHECKER, missing_tool="gitleaks")
    assert result.returncode == 1 and "install gitleaks" in result.stderr


def test_bootstrap_hook_reports_a_missing_framework(home, committed):
    (committed / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")
    result = run_template_hook(home, committed, checker=CHECKER)
    assert result.returncode == 1 and "install the pre-commit executable" in result.stderr


def test_bootstrap_hook_reports_missing_glossary_coverage(home, committed):
    result = run_template_hook(home, committed, legacy=False)
    assert result.returncode == 1 and "configure the repository glossary-check hook" in result.stderr


def test_bootstrap_hook_runs_gitleaks_for_a_project_without_a_glossary(home, tmp_path):
    root = make_project(tmp_path, {"AGENTS.md": "# Project\n"})
    sh(root, "add", "AGENTS.md")
    assert run_template_hook(home, root, legacy=False).returncode == 0


def test_bootstrap_hook_requires_the_configured_glossary_check(home, committed):
    (committed / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")
    result = run_template_hook(home, committed, legacy=False, framework=True)
    assert result.returncode == 1 and "No hook with id \u0060glossary-check\u0060" in result.stdout + result.stderr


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
    result = run_template_hook(home, committed, legacy=False, framework=True)
    assert result.returncode == 1 and "notes.md:1: «репорт» → «отчёт»" in result.stdout + result.stderr


def test_bootstrap_hook_runs_the_glossary_step_before_the_framework_delegation():
    text = TEMPLATE_HOOK.read_text(encoding="utf-8")
    assert 0 < text.index("glossary.py") < text.index('exec "${runner[@]}"')


def test_repository_config_declares_the_glossary_check():
    config = (REPO / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "id: glossary-check" in config
    assert "entry: python3 shared/glossary_check.py --staged" in config


@pytest.mark.parametrize(
    ("staged_text", "missing_tool", "invalid_contract", "expected_failure"),
    [
        ("Test content.\n", None, False, None),
        ("synthetic credential", None, False, "leaks found: 1"),
        (f"Новый {'«репорт»'.strip('«»')} добавлен.\n", None, False, "fixture.txt:1: «репорт» → «отчёт»"),
        ("Test content.\n", "pre-commit", False, "install the pre-commit executable"),
        (None, "gitleaks", False, "Executable `gitleaks` not found"),
        (None, None, True, "Invalid operation class"),
    ],
    ids=["clean", "synthetic-credential", "glossary", "missing-framework", "missing-scanner", "contract-only"],
)
def test_beads_hook_enforces_checkout_quality_gate(
    home, tmp_path, staged_text, missing_tool, invalid_contract, expected_failure
):
    root = make_project(tmp_path, {"AGENTS.md": GLOSSARY_MD}, git=False)
    sh(root, "init", "-q", "--template=")
    fixture_hooks = root / ".fixture-hooks"
    fixture_hooks.mkdir()
    initial_hook = fixture_hooks / "pre-commit"
    initial_hook.write_text(f"#!/bin/sh\nexec python3 {shlex.quote(str(CHECKER))} --staged\n", encoding="utf-8")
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
        if command == missing_tool or (missing_tool == "pre-commit" and command == "gitleaks"):
            continue
        executable = shutil.which(command)
        if executable is None:
            pytest.skip(f"{command} is required for this Git hook integration test")
        (tools / command).symlink_to(executable)

    if staged_text is not None:
        (root / "fixture.txt").write_text(
            "gh" + "p_" + ("ABCD1234" * 5)[:36] + "\n"
            if staged_text == "synthetic credential" else staged_text,
            encoding="utf-8",
        )
        sh(root, "add", "fixture.txt")
    result = subprocess.run(
        ["git", "-c", "core.hooksPath=.beads/hooks", "-c", "user.name=Test",
         "-c", "user.email=test@example.invalid", "commit", "--allow-empty", "-m", "test"],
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


def test_global_instructions_name_the_glossary_mechanism_once():
    text = (REPO / "shared" / "AGENTS.md").read_text(encoding="utf-8")
    reference = (REPO / "shared" / "instructions-reference.md").read_text(encoding="utf-8")
    assert text.count("`## Glossary`") == 1
    assert reference.count("[portable glossary procedure]") == 1


def test_this_repository_glossary_fits_the_advisory_section_form():
    found = glossary_check.load_glossary(REPO)
    assert found is not None and not found.pointed and len(found.groups) >= 1
    assert len(found.lines) <= glossary.SECTION_MAX_LINES
    assert len("\n".join(found.lines)) <= glossary.MEMO_MAX_CHARS


GRACE_INIT = REPO / "Skills/grace/grace-init"
PYTHON_INIT = REPO / "Skills/python-development/python-init"


def test_both_generators_reference_the_asset():
    for skill in (PYTHON_INIT, GRACE_INIT):
        assert "shared/glossary-section.md.template" in (skill / "SKILL.md").read_text(encoding="utf-8"), skill


def test_the_skeleton_lives_only_in_the_asset():
    template = (GRACE_INIT / "assets/AGENTS.md.template").read_text(encoding="utf-8")
    assert glossary_check.GLOSSARY_HEADING not in template
    skeleton = ASSET.read_text(encoding="utf-8")
    assert skeleton.startswith(glossary_check.GLOSSARY_HEADING)
    assert all(form in skeleton for form in ("→ **канонический термин**", "- **термин без синонимов**", "- Исключение: «"))
