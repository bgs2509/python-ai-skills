"""Regression suite for the settings.json render in install-claude-symlinks.sh.

Claude Code runs each hook `command` through a shell, so the rendered
{{CLAUDE_HOME}} path must survive word splitting: a Claude home with a space
used to split and the hook failed with exit 126 (bd python-ai-skills-4nb).

Every run redirects HOME, CLAUDE_HOME, CODEX_HOME, PI_HOME and XDG_CONFIG_HOME
into a throwaway directory, so the real ~/.claude, ~/.codex, ~/.pi and
~/.config stay untouched.

Run: pytest scripts/test_install_claude_symlinks.py
"""

import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

import test_skill_inventory
from skill_inventory import current_release

INSTALLER = Path(__file__).parent / "install-claude-symlinks.sh"
safe_tmp_path = test_skill_inventory.safe_tmp_path


def run_installer(
    base: Path,
    claude_home: Path,
    extra_env: dict[str, str] | None = None,
    installer: Path = INSTALLER,
) -> subprocess.CompletedProcess:
    env = {
        **os.environ,
        "HOME": str(base / "home"),
        "CLAUDE_HOME": str(claude_home),
        "CODEX_HOME": str(base / "home" / ".codex"),
        "PI_HOME": str(base / "home" / ".pi" / "agent"),
        "PI_CODING_AGENT_DIR": "",
        "XDG_CONFIG_HOME": str(base / "xdg"),
        **(extra_env or {}),
    }
    return subprocess.run(
        ["bash", str(installer), "--compatibility-fixture", str(base)],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def hook_commands(settings: dict) -> list[str]:
    return [
        hook["command"]
        for groups in settings["hooks"].values()
        for group in groups
        for hook in group["hooks"]
        if hook.get("type") == "command"
    ]


@pytest.fixture
def rendered(safe_tmp_path) -> tuple[Path, dict]:
    base = safe_tmp_path
    claude_home = base / "claude home"
    result = run_installer(base, claude_home)
    assert result.returncode == 0, result.stderr
    return claude_home, json.loads((claude_home / "settings.json").read_text())


def test_every_hook_path_is_one_shell_word(rendered):
    claude_home, settings = rendered
    commands = [c for c in hook_commands(settings) if str(claude_home) in c]
    assert commands, "template declares no hook commands under CLAUDE_HOME"
    for command in commands:
        words = [w for w in shlex.split(command) if str(claude_home) in w]
        assert len(words) == 1, f"path split into several words: {command}"
        assert Path(words[0]).is_file(), f"hook path does not exist: {words[0]}"


@pytest.mark.parametrize("char", ["'", '"', "\\", "|", "&", "\n"])
def test_unsafe_claude_home_is_refused(safe_tmp_path, char):
    result = run_installer(safe_tmp_path, safe_tmp_path / f"bad{char}home")
    assert result.returncode != 0
    assert "CLAUDE_HOME" in result.stderr


@pytest.fixture
def skill_homes(safe_tmp_path):
    homes = [
        safe_tmp_path / "claude home",
        safe_tmp_path / "home" / ".codex",
        safe_tmp_path / "home" / ".pi" / "agent",
    ]
    for home in homes:
        (home / "skills").mkdir(parents=True)
    return homes


def test_every_client_gets_the_same_flat_inventory(safe_tmp_path, skill_homes):
    repo = INSTALLER.parent.parent
    expected = {
        Path(destination).name: repo / source
        for destination, source in current_release(repo).entries.items()
        if destination.startswith("skills/")
    }
    assert not list(repo.glob("*/SKILL.md"))
    for _ in range(2):
        result = run_installer(safe_tmp_path, skill_homes[0])
        assert result.returncode == 0, result.stderr
        for home in skill_homes:
            actual = {p.name: p for p in (home / "skills").iterdir()}
            assert actual.keys() == expected.keys()
            assert all(
                p.is_symlink() and p.resolve() == expected[name]
                for name, p in actual.items()
            )


def test_pi_instructions_follow_runtime_override(safe_tmp_path, skill_homes):
    root = INSTALLER.parent.parent
    custom = safe_tmp_path / "orca profile"
    custom.mkdir()
    for profile in (skill_homes[-1], custom, custom):
        extra_env = {"PI_CODING_AGENT_DIR": str(custom)} if profile == custom else None
        result = run_installer(safe_tmp_path, skill_homes[0], extra_env)
        assert result.returncode == 0, result.stderr
        instructions = profile / "AGENTS.md"
        assert instructions.is_symlink()
        assert instructions.resolve() == root / "claude-home/CLAUDE.md"
        assert (profile / "skills" / "code-quality" / "SKILL.md").is_file()


@pytest.mark.parametrize(
    "name", ["AGENTS.override.md", "AGENTS.md", "AGENTS.MD", "CLAUDE.md", "CLAUDE.MD"]
)
def test_pi_instruction_collision_skips_only_pi(safe_tmp_path, skill_homes, name):
    claude_home, codex_home, pi_home = skill_homes
    dest = pi_home / name
    dest.write_text("local instructions")
    result = run_installer(safe_tmp_path, claude_home)
    assert result.returncode == 0, result.stderr
    assert "skipping Pi" in result.stderr and str(dest) in result.stderr
    assert dest.read_text() == "local instructions"
    assert set(pi_home.iterdir()) == {dest, pi_home / "skills"}
    assert not list((pi_home / "skills").iterdir())
    assert (claude_home / "settings.json").is_file()
    assert (codex_home / "skills" / "code-quality" / "SKILL.md").is_file()


@pytest.mark.parametrize("peer", [0, 1], ids=["claude", "codex"])
@pytest.mark.parametrize("alias", [False, True], ids=["same-path", "symlink"])
def test_pi_profile_cannot_share_a_peer_directory(
    safe_tmp_path, skill_homes, peer, alias
):
    shared_home = skill_homes[peer]
    instructions = shared_home / "AGENTS.md"
    instructions.write_text("local instructions")
    profile = shared_home
    if alias:
        profile = safe_tmp_path / "pi alias"
        profile.symlink_to(shared_home, target_is_directory=True)
    result = run_installer(
        safe_tmp_path, skill_homes[0], {"PI_CODING_AGENT_DIR": str(profile)}
    )
    assert result.returncode != 0
    assert "Pi profile shares its directory" in result.stderr
    assert not instructions.is_symlink()
    assert instructions.read_text() == "local instructions"
    assert all(not list((home / "skills").iterdir()) for home in skill_homes)


def test_upgrade_retires_only_our_legacy_links(safe_tmp_path, skill_homes):
    repo = INSTALLER.parent.parent
    custom = safe_tmp_path / "custom"
    custom.mkdir()
    for home in skill_homes:
        old = home / "skills"
        (old / "_testing").symlink_to(repo / "_testing")
        (old / "architecture").symlink_to(repo / "architecture")
        (old / "testing").symlink_to(repo / "Skills" / "another-topic" / "testing")
        (old / "_init").symlink_to(repo / "_init")
        (old / "_logging").symlink_to(custom)
        (old / "_docker").mkdir()
    result = run_installer(safe_tmp_path, skill_homes[0])
    assert result.returncode == 0, result.stderr
    for home in skill_homes:
        installed = home / "skills"
        assert (
            installed / "testing"
        ).resolve() == repo / "Skills/python-development/testing"
        assert (
            installed / "architecture"
        ).resolve() == repo / "Skills/python-development/architecture"
        assert (installed / "python-init" / "SKILL.md").is_file()
        assert not (installed / "init").exists()
        assert not (installed / "_testing").is_symlink()
        assert not (installed / "_init").is_symlink()
        assert (installed / "_logging").resolve() == custom
        assert (installed / "_docker").is_dir()


@pytest.mark.parametrize("kind", ["link", "directory", "file"])
def test_collision_aborts_before_touching_any_skill(safe_tmp_path, skill_homes, kind):
    dest = skill_homes[-1] / "skills" / "testing"
    if kind == "link":
        dest.symlink_to(safe_tmp_path / "external")
    elif kind == "directory":
        dest.mkdir()
    else:
        dest.write_text("unmanaged")
    result = run_installer(safe_tmp_path, skill_homes[0])
    assert result.returncode != 0
    assert "skill destination is not owned" in result.stderr
    assert dest.exists() or dest.is_symlink()
    assert not list((skill_homes[0] / "skills").iterdir())


@pytest.fixture
def sample_installer(safe_tmp_path):
    installer = safe_tmp_path / "sample-repo" / "scripts" / INSTALLER.name
    installer.parent.mkdir(parents=True)
    shutil.copyfile(INSTALLER, installer)
    (installer.parent.parent / "claude-home").symlink_to(
        INSTALLER.parent.parent / "claude-home"
    )
    return installer


def write_skill(repo, rel, name):
    file = repo / rel / "SKILL.md"
    file.parent.mkdir(parents=True)
    file.write_text(
        f"---\nname: {name}\ndescription: Sample skill.\n---\n", encoding="utf-8"
    )


@pytest.mark.parametrize(
    ("rel", "name", "diagnostic"),
    [
        ("Skills/other/sample", "sample", "duplicate skill name"),
        ("Skills/other/not-sample", "sample", "invalid skill directory or name"),
        ("Skills/other/_invalid", "_invalid", "invalid skill directory or name"),
    ],
)
def test_invalid_inventory_stops_before_install(
    safe_tmp_path, sample_installer, rel, name, diagnostic
):
    repo = sample_installer.parent.parent
    write_skill(repo, "Skills/example/sample", "sample")
    write_skill(repo, rel, name)
    home = safe_tmp_path / "claude"
    result = run_installer(safe_tmp_path, home, installer=sample_installer)
    assert result.returncode != 0
    assert diagnostic in result.stderr
    assert not (home / "skills").exists()


def test_discovers_only_one_category_level(safe_tmp_path, sample_installer):
    repo = sample_installer.parent.parent
    write_skill(repo, "Skills/example/sample", "sample")
    write_skill(repo, "Skills/example/sample/assets/fixture", "fixture")
    write_skill(repo, "outside", "outside")
    home = safe_tmp_path / "claude"
    result = run_installer(safe_tmp_path, home, installer=sample_installer)
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in (home / "skills").iterdir()) == ["sample"]


def test_orca_managed_hooks_survive_rerender(safe_tmp_path, skill_homes):
    home = skill_homes[0]
    assert run_installer(safe_tmp_path, home).returncode == 0
    live = home / "settings.json"
    before = json.loads(live.read_text())
    orca_groups = {
        "PostCompact": {
            "hooks": [
                {
                    "type": "command",
                    "command": 'ORCA_HOOK_AGENT_PID=$$ "$HOME/.orca/agent-hooks/claude-hook.sh"',
                }
            ],
        },
        "SessionStart": {
            "hooks": [
                {
                    "type": "command",
                    "command": 'test -n "$ORCA_AGENT_HOOK_PORT" && "$HOME/.orca/agent-hooks/claude-hook.sh"',
                }
            ],
        },
    }
    for event, group in orca_groups.items():
        before["hooks"].setdefault(event, []).append(group)
    before["voiceEnabled"] = True
    live.write_text(json.dumps(before), encoding="utf-8")
    for _ in range(2):
        result = run_installer(safe_tmp_path, home)
        assert result.returncode == 0, result.stderr
        assert json.loads(live.read_text()) == before


def test_unmanaged_hook_drift_does_not_switch_skills(safe_tmp_path, skill_homes):
    home = skill_homes[0]
    assert run_installer(safe_tmp_path, home).returncode == 0
    live = home / "settings.json"
    edited = json.loads(live.read_text())
    edited["hooks"]["PostCompact"] = [
        {"hooks": [{"type": "command", "command": "echo custom"}]}
    ]
    live.write_text(json.dumps(edited), encoding="utf-8")
    target = home / "skills" / "testing"
    target.unlink()
    result = run_installer(safe_tmp_path, home)
    assert result.returncode != 0
    assert "DRIFT" in result.stderr and "keys: hooks" in result.stderr
    assert json.loads(live.read_text()) == edited
    assert not target.exists()


def test_pi_block_is_opt_out(safe_tmp_path):
    result = run_installer(
        safe_tmp_path, safe_tmp_path / "claude home", {"PI_HOME": "/dev/null"}
    )
    assert result.returncode == 0, result.stderr
    assert not (safe_tmp_path / "home" / ".pi" / "agent" / "skills").exists()


def test_legacy_bootstrap_requires_an_explicit_fixture(safe_tmp_path):
    result = subprocess.run(
        ["bash", str(INSTALLER)],
        env={"PATH": os.defpath, "HOME": str(safe_tmp_path)},
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode != 0
    assert "--compatibility-fixture" in result.stderr
    assert list(safe_tmp_path.iterdir()) == []


def test_legacy_bootstrap_refuses_an_escaped_parent(safe_tmp_path):
    fixture = safe_tmp_path / "fixture"
    fixture.mkdir(mode=0o700)
    claude = fixture / "claude"
    claude.mkdir()
    outside = safe_tmp_path / "outside"
    outside.mkdir()
    (claude / "agents").symlink_to(outside, target_is_directory=True)
    result = run_installer(fixture, claude)
    assert result.returncode != 0
    assert str(claude / "agents") in result.stderr
    assert list(outside.iterdir()) == []
