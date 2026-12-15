"""Exercise the installed Python bootstrap without client-specific tooling."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest


SKILL = Path(__file__).resolve().parent
REPO = SKILL.parents[2]


def run(root, *args, env):
    return subprocess.run(
        args, cwd=root, env=env, capture_output=True, text=True, timeout=30
    )


@pytest.fixture
def project(tmp_path):
    release = tmp_path / "release source"
    source = release / SKILL.relative_to(REPO)
    source.mkdir(parents=True)
    shutil.copy2(SKILL / "bootstrap.py", source)
    shutil.copytree(SKILL / "assets", source / "assets")
    (release / "shared").mkdir()
    for name in ("glossary-section.md.template", "glossary_check.py"):
        shutil.copy2(REPO / "shared" / name, release / "shared")
    profiles = tmp_path / "isolated profile" / "skills"
    profiles.mkdir(parents=True)
    installed = profiles / "python-init"
    installed.symlink_to(source, target_is_directory=True)
    home = tmp_path / "home"
    home.mkdir()
    target = tmp_path / "new project"
    target.mkdir()
    tools = tmp_path / "tools"
    tools.mkdir()
    for binary in ("bash", "sh", "git", "python3", "pre-commit", "gitleaks", "ruff"):
        executable = shutil.which(binary)
        if executable:
            (tools / binary).symlink_to(executable)
    env = {
        "HOME": str(home),
        "PATH": str(tools),
        "GIT_CONFIG_NOSYSTEM": "1",
        "PRE_COMMIT_HOME": str(tmp_path / "pre-commit-cache"),
    }
    args = [
        sys.executable,
        str(installed / "bootstrap.py"),
        str(target),
        "--name",
        "Example",
        "--description",
        "An example project.",
        "--architecture",
        "monolith",
        "--framework",
        "CLI",
        "--database",
        "none",
        "--cache",
        "none",
    ]
    return target, env, args


def snapshot(root):
    return {
        path.relative_to(root): (
            path.readlink() if path.is_symlink() else path.read_bytes(),
            path.lstat().st_mtime_ns,
        )
        for path in root.rglob("*")
        if path.is_symlink() or path.is_file()
    }


def test_installed_bootstrap_writes_portable_files_and_preserves_a_second_run(project):
    root, env, args = project
    result = run(root, *args, env=env)
    assert result.returncode == 0, result.stderr
    instructions = root / "AGENTS.md"
    text = instructions.read_text(encoding="utf-8")
    assert text.startswith("# Example\n\nproject_type: dev\n")
    assert "Glossary file: `glossary.md`" in text
    assert (root / "CLAUDE.md").readlink() == Path("AGENTS.md")
    assert (
        (root / "glossary.md").read_text(encoding="utf-8").startswith("## Glossary\n")
    )
    assert (root / "tools/glossary_check.py").is_file()
    assert (root / ".pre-commit-config.yaml").is_file()
    assert all(
        (root / "docs" / name).is_dir()
        for name in ("backlog", "plans", "adr", "reports")
    )
    assert not (root / ".claude").exists()
    assert not (root / ".git").exists()
    instructions.write_text(
        text + "\n## Local rules\n\nKeep this paragraph.\n", encoding="utf-8"
    )
    (root / "glossary.md").write_text(
        "## Glossary\n\n- «репорт» → **отчёт**\n", encoding="utf-8"
    )
    before = snapshot(root)
    result = run(root, *args, env=env)
    assert result.returncode == 0, result.stderr
    assert snapshot(root) == before


@pytest.mark.parametrize("collision", ["CLAUDE.md", "tools"])
def test_bootstrap_refuses_unsafe_destination_before_writing(
    project, tmp_path, collision
):
    root, env, args = project
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "owner.txt").write_text("Owner content", encoding="utf-8")
    (root / collision).symlink_to(outside, target_is_directory=True)
    result = run(root, *args, env=env)
    assert result.returncode != 0 and collision in result.stderr
    assert sorted(path.name for path in root.iterdir()) == [collision]
    assert [path.name for path in outside.iterdir()] == ["owner.txt"]


def test_bootstrap_preflights_required_resources(project):
    root, env, args = project
    source = Path(args[1]).parent.resolve()
    (source.parents[2] / "shared" / "glossary-section.md.template").unlink(
        missing_ok=True
    )
    result = run(root, *args, env=env)
    assert result.returncode != 0 and "glossary-section.md.template" in result.stderr
    assert list(root.iterdir()) == []


@pytest.mark.parametrize(
    ("contents", "diagnostic"),
    [
        ("# Notes\n", "no '## Glossary' heading"),
        ("## Glossary\n\nGlossary file: `elsewhere.md`\n", "must not point further"),
        ("## Glossary\n\n- invalid entry\n", "bullet matches no glossary form"),
    ],
    ids=["missing-heading", "nested-pointer", "invalid-bullet"],
)
def test_invalid_existing_glossary_blocks_new_instructions(
    project, contents, diagnostic
):
    root, env, args = project
    (root / "glossary.md").write_text(contents, encoding="utf-8")
    before = snapshot(root)
    result = run(root, *args, env=env)
    assert result.returncode == 2 and "glossary.md" in result.stderr
    assert diagnostic in result.stderr
    assert list(root.iterdir()) == [root / "glossary.md"]
    assert snapshot(root) == before


def test_valid_existing_glossary_is_preserved_and_used(project):
    root, env, args = project
    glossary = root / "glossary.md"
    contents = "## Glossary\n\n- «репорт» → **отчёт**\n"
    glossary.write_text(contents, encoding="utf-8")
    (root / "glossary_check.py").write_text(
        "raise AssertionError('Do not execute the target project file.')\n",
        encoding="utf-8",
    )
    before = snapshot(root)
    result = run(root, *args, env=env)
    assert result.returncode == 0, result.stderr
    assert snapshot(root)[Path("glossary.md")] == before[Path("glossary.md")]
    assert "Glossary file: `glossary.md`" in (root / "AGENTS.md").read_text(
        encoding="utf-8"
    )
    (root / "notes.md").write_text("Новый репорт добавлен.\n", encoding="utf-8")
    for command in (("git", "init", "-q", "--template="), ("git", "add", ".")):
        result = run(root, *command, env=env)
        assert result.returncode == 0, result.stderr
    result = run(root, sys.executable, "tools/glossary_check.py", "--staged", env=env)
    assert result.returncode == 1 and "notes.md:1: «репорт» → «отчёт»" in result.stdout


def test_existing_config_and_effective_git_hook_are_preserved(project):
    root, env, args = project
    for command in (
        ("git", "init", "-q", "--template="),
        ("git", "config", "core.hooksPath", "hooks"),
    ):
        result = run(root, *command, env=env)
        assert result.returncode == 0, result.stderr
    (root / "hooks").mkdir()
    hook = root / "hooks/pre-commit"
    hook.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    hook.chmod(0o755)
    config = root / ".pre-commit-config.yaml"
    config.write_text("repos: []\n", encoding="utf-8")
    before = snapshot(root)
    result = run(root, *args, env=env)
    assert result.returncode == 0, result.stderr
    after = snapshot(root)
    assert all(after[path] == state for path, state in before.items())
    assert hook.stat().st_mode & 0o777 == 0o755


def test_generated_hooks_reject_staged_terms_and_scanner_fixture(project):
    root, env, args = project
    for binary in ("git", "pre-commit", "gitleaks", "ruff"):
        if shutil.which(binary, path=env["PATH"]) is None:
            pytest.skip(f"{binary} is required for the Git hook integration test")

    def checked(*command):
        result = run(root, *command, env=env)
        assert result.returncode == 0, result.stdout + result.stderr

    def commit(message):
        return run(
            root,
            "git",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-m",
            message,
            env=env,
        )

    checked(*args)
    checked("git", "init", "-q", "--template=")
    checked("pre-commit", "install")
    (root / "glossary.md").write_text(
        "## Glossary\n\n- «репорт» → **отчёт**\n- «log_value» → **значение**\n",
        encoding="utf-8",
    )
    (root / "notes.md").write_text("Добавлен репорт.\n", encoding="utf-8")
    checked("git", "add", ".")
    rejected = commit("reject term")
    assert rejected.returncode != 0
    assert "notes.md:1: «репорт» → «отчёт»" in rejected.stdout + rejected.stderr

    (root / "notes.md").write_text(
        "Добавлен отчёт и поле log_value.\n", encoding="utf-8"
    )
    checked("git", "add", "notes.md")
    accepted = commit("accept canonical term and identifier")
    assert accepted.returncode == 0, accepted.stdout + accepted.stderr
    checked(
        "gitleaks", "detect", "--no-git", "--source", ".", "--no-banner", "--redact"
    )
    checked("pre-commit", "run", "ruff-check", "--all-files")
    checked("pre-commit", "run", "ruff-format", "--all-files")

    (root / "fixture.txt").write_text(
        "gh" + "p_" + ("ABCD1234" * 5)[:36] + "\n", encoding="utf-8"
    )
    checked("git", "add", "fixture.txt")
    rejected = commit("reject scanner fixture")
    assert rejected.returncode != 0
    assert "leaks found: 1" in rejected.stdout + rejected.stderr
    # CI runs the scanner against the checked-out files.
    scanned = run(
        root,
        "gitleaks",
        "detect",
        "--no-git",
        "--source",
        ".",
        "--no-banner",
        "--redact",
        env=env,
    )
    assert (
        scanned.returncode != 0 and "leaks found: 1" in scanned.stdout + scanned.stderr
    )
