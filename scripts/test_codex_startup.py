"""Exercise the actual Beads lifecycle in a private, disposable home."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import test_skill_inventory

REPO = Path(__file__).resolve().parents[1]
FALLBACK = REPO / "shared/beads_startup.py"
safe_tmp_path = test_skill_inventory.safe_tmp_path


@pytest.fixture
def checkout(safe_tmp_path):
    home = safe_tmp_path / "home"
    config = home / ".config/bd/config.yaml"
    config.parent.mkdir(parents=True)
    policy = (
        "no-git-ops: true\nagent.profile: conservative\nmetrics:\n    disabled: true\n"
    )
    config.write_text(policy)
    profile = home / ".codex"
    profile.mkdir()
    env = {
        "HOME": str(home),
        "CODEX_HOME": str(profile),
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_ALLOW_PROTOCOL": "file",
        "LANG": "C.UTF-8",
    }
    project = safe_tmp_path / "project with spaces"
    project.mkdir()
    subprocess.run(
        ["git", "init", "--template=", "-q", "-b", "main"],
        cwd=project,
        env=env,
        check=True,
        timeout=10,
    )
    (project / ".codex").mkdir()
    for name in ("config.toml", "hooks.json"):
        shutil.copyfile(REPO / ".codex" / name, project / ".codex" / name)
    (project / ".beads").mkdir()
    for name in ("config.yaml", "metadata.json"):
        shutil.copyfile(REPO / ".beads" / name, project / ".beads" / name)
    yield project, env
    assert config.read_text() == policy


def invoke(root, env, event="SessionStart", source="startup", command=None):
    data = {
        "hook_event_name": event,
        "cwd": str(root),
        "session_id": "disposable-fixture",
        "prompt": "status",
    }
    data["source" if event == "SessionStart" else "trigger"] = source
    result = subprocess.run(
        command or ["bd", "codex-hook", event],
        cwd=root,
        env=env,
        input=json.dumps(data),
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    if not result.stdout.strip():
        return ""
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["hookEventName"] == event
    return output["additionalContext"]


def test_project_git_authority_survives_resume_and_compaction(checkout):
    root, env = checkout
    assert "BD_NO_GIT_OPS" not in env
    prime = invoke(root, env, command=["bd", "prime", "--hook-json"])
    startup = invoke(root, env)
    assert "Local git operations follow" in prime
    assert "Local git operations follow" in startup
    assert not invoke(root, env, "UserPromptSubmit")
    for event in ("PreCompact", "PostCompact"):
        assert not invoke(root, env, event, "manual")
    refresh = invoke(root, env, "UserPromptSubmit")
    assert not invoke(root, env, "UserPromptSubmit")
    resume = invoke(root, env, source="resume")
    for context in (prime, startup, refresh, resume):
        assert "no git operations in this context" not in context
        assert "Local git operations follow" in context
        assert "no push" in context


def test_explicit_restriction_and_other_checkout_keep_original_authority(checkout):
    root, env = checkout
    assert "no git operations in this context" in invoke(
        root, dict(env, BD_NO_GIT_OPS="true")
    )
    (root / ".beads/config.yaml").unlink()
    assert "no git operations in this context" in invoke(root, env)


def test_user_fallback_requires_the_trusted_project_handler(checkout):
    root, env = checkout
    hooks = root / ".codex/hooks.json"
    profile = Path(env["CODEX_HOME"])
    digest = hashlib.sha256(hooks.read_bytes()).hexdigest()
    command = [sys.executable, "-I", str(FALLBACK), str(root), digest, "fixture-hash"]
    config = profile / "config.toml"
    key = json.dumps(f"{hooks}:session_start:0:0")
    prefix = f'[projects.{json.dumps(str(root))}]\ntrust_level="trusted"\n[hooks.state.{key}]\n'
    config.write_text(prefix + 'trusted_hash="fixture-hash"\n')
    assert not invoke(root, env, command=command)
    assert not invoke(root, env, source="resume", command=command)
    assert invoke(root, env)
    child = root / "child"
    (child / ".beads").mkdir(parents=True)
    assert not invoke(child, env, command=command)
    marker = child / ".project-root"
    marker.touch()
    config.write_text(
        'project_root_markers=[".git",".project-root"]\n'
        + prefix
        + 'trusted_hash="fixture-hash"\n'
    )
    assert invoke(child, env, command=command)
    marker.unlink()
    assert not invoke(child, env, command=command)
    (child / ".git").mkdir()
    assert invoke(child, env, command=command)
    config.write_text(
        "project_root_markers=[]\n" + prefix + 'trusted_hash="fixture-hash"\n'
    )
    assert not invoke(root, env, command=command)
    assert invoke(child, env, command=command)
    for state in ('trusted_hash="other"', 'trusted_hash="fixture-hash"\nenabled=false'):
        config.write_text(prefix + state + "\n")
        assert invoke(root, env, command=command)
    config.write_text(prefix + 'trusted_hash="fixture-hash"\n')
    hooks.write_text('{"hooks": {}}')
    assert invoke(root, env, command=command)
    hooks.unlink()
    assert invoke(root, env, command=command)


def test_codex_bash_registration_enforces_git_policy(checkout):
    root, env = checkout
    config = json.loads((root / ".codex/hooks.json").read_bytes())
    (group,) = config["hooks"]["PreToolUse"]
    assert group["matcher"] == "Bash"
    (handler,) = group["hooks"]
    assert handler["type"] == "command"
    (Path(env["CODEX_HOME"]) / "AGENTS.md").symlink_to(REPO / "shared/AGENTS.md")
    # Configured root markers can keep a nested repository in the outer project.
    # Its checkout must never select the guard implementation.
    nested = root / "nested"
    (nested / "shared").mkdir(parents=True)
    subprocess.run(
        ["git", "init", "--template=", "-q"],
        cwd=nested,
        env=env,
        check=True,
        timeout=10,
    )
    (nested / "shared/git_guard.py").write_text("raise SystemExit(41)\n")
    for command, reason in (
        ("git status", None),
        ("git switch -c feat/branch-example", None),
        ("git commit -m example", None),
        ("git switch -c wrong", "N-BRANCH"),
        ("git commit --no-verify", "bypass"),
        ("git push origin main", "authorization"),
    ):
        event = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_input": {"command": command},
            "cwd": str(nested),
        }
        result = subprocess.run(
            ["sh", "-c", handler["command"]],
            cwd=nested,
            env=env,
            input=json.dumps(event),
            text=True,
            capture_output=True,
            timeout=10,
        )
        assert result.returncode == (2 if reason else 0), result.stderr
        if reason:
            assert reason in result.stderr
