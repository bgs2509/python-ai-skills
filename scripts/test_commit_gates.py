"""Exercise commit-time selection with real local hooks and disposable Git state."""

import json
import os
import re
import shutil
import site
import subprocess
from pathlib import Path

import pytest
import yaml

import test_skill_inventory

ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path(".pre-commit-config.yaml")
REGISTRY = Path("shared/model-registry.json")
WORKFLOW = Path("Skills/development-workflows/do-feature/reviewer-prompt.md")
safe_tmp_path = test_skill_inventory.safe_tmp_path


def test_guard_changes_run_all_supported_consumers():
    config = yaml.safe_load((ROOT / CONFIG).read_bytes())
    suites = {
        arg
        for repo in config["repos"]
        for hook in repo["hooks"]
        if re.search(hook.get("files", "."), "shared/git_guard.py")
        for arg in hook.get("args", [])
    }
    assert {
        "shared/test_git_guard.py",
        "shared/test_git_commands.py",
        "shared/test_project_hooks.py",
        "scripts/test_codex_startup.py",
    } <= suites


@pytest.fixture
def checkout(safe_tmp_path: Path) -> Path:
    root = safe_tmp_path / "checkout"
    root.mkdir()
    config = yaml.safe_load((ROOT / CONFIG).read_text(encoding="utf-8"))
    for repo in config["repos"]:
        assert repo["repo"] == "local"
        assert all(hook["language"] == "system" for hook in repo["hooks"])

    for path in (
        CONFIG,
        REGISTRY,
        WORKFLOW,
        Path("scripts/resolve_route.py"),
        Path("scripts/operation_io.py"),
        Path("scripts/operation_receipts.py"),
        Path("scripts/skill_contracts.py"),
        Path("scripts/skill_inventory.py"),
        Path("scripts/test_skill_contracts.py"),
        Path("scripts/test_skill_inventory.py"),
    ):
        destination = root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / path, destination)

    test_skill_inventory.fixture_git(root, "init", "--quiet", "--template=")
    test_skill_inventory.commit_fixture(root)
    return root


def run_staged_hook(root: Path, path: Path, hook: str) -> tuple[int, str]:
    git = test_skill_inventory.fixture_git
    git(root, "add", "--", str(path))
    assert git(root, "status", "--porcelain=v1") == f"M  {path}"

    home = root.parent / "home"
    home.mkdir()
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ALLOW_PROTOCOL": "",
        "PRE_COMMIT_HOME": str(root.parent / "pre-commit-cache"),
        "PYTHONUSERBASE": site.getuserbase(),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTEST_ADDOPTS": "-p no:cacheprovider",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    }
    result = subprocess.run(
        ["pre-commit", "run", hook, "--verbose", "--color=never"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=45,
    )
    output = result.stdout + result.stderr
    assert f"- hook id: {hook}\n" in output, output
    return result.returncode, output


@pytest.mark.parametrize("valid", [True, False], ids=["valid", "invalid"])
def test_registry_only_selects_routing_validation(checkout: Path, valid: bool) -> None:
    path = checkout / REGISTRY
    registry = json.loads(path.read_bytes())
    if valid:
        registry["updated"] = "fixture registry-only update"
    else:
        registry["roles"]["reviewer"]["models"] = ["fixture-unknown-reviewer"]
    path.write_text(json.dumps(registry), encoding="utf-8")

    status, output = run_staged_hook(checkout, REGISTRY, "routing-registry")
    assert status == int(not valid), output
    assert ("Passed" if valid else "fixture-unknown-reviewer") in output, output


@pytest.mark.parametrize("valid", [True, False], ids=["valid", "invalid"])
def test_workflow_only_selects_reviewer_contract(checkout: Path, valid: bool) -> None:
    path = checkout / WORKFLOW
    prompt = path.read_text(encoding="utf-8")
    if valid:
        prompt += "\n<!-- Fixture workflow-only edit. -->\n"
    else:
        prompt = prompt.replace("```markdown\n", "```text\n", 1)
    path.write_text(prompt, encoding="utf-8")

    status, output = run_staged_hook(checkout, WORKFLOW, "workflow-review-contract")
    assert status == int(not valid), output
    diagnostic = "The review protocol must include a Markdown answer template"
    assert ("Passed" if valid else diagnostic) in output, output


@pytest.mark.parametrize(
    "path",
    [
        "scripts/session_monitor.py",
        "scripts/test_session_monitor.py",
        "scripts/session_work.py",
        "scripts/test_session_work.py",
        "Skills/development-workflows/session-mode/SKILL.md",
    ],
)
def test_work_boundary_selects_new_suite(path):
    hooks = yaml.safe_load((ROOT / CONFIG).read_bytes())["repos"][0]["hooks"]
    hook = next(h for h in hooks if h["id"] == "routing-execution")
    assert re.search(hook["files"], path)
    assert "scripts/test_session_work.py" in hook["args"]
    assert "scripts/test_session_monitor.py" in hook["args"]
