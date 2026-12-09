"""Exercise the shared worktree inventory against disposable Git repositories."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from test_git_finish_state import env, git, init, repo  # noqa: F401

SCRIPT = Path(__file__).with_name("git-worktree-state.py")
BASE = "refs/heads/main"
STAGE = "refs/heads/feat/branch-stage"


def command(repo, env, *args, check=True):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--repo", str(repo), *args],
        env=env, capture_output=True, text=True, timeout=30,
    )
    if not check:
        return result
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def commit(repo, env, name, content):
    (repo / name).write_text(content)
    git(repo, env, "add", "--", name)
    git(repo, env, "commit", "-qm", name)
    return git(repo, env, "rev-parse", "HEAD").stdout.strip()


@pytest.fixture
def stage(repo, env, tmp_path):
    path = tmp_path / "stage with spaces"
    git(repo, env, "worktree", "add", "-qb", STAGE.removeprefix("refs/heads/"), str(path))
    tip = commit(path, env, "stage.txt", "change\n")
    return path, tip


def record(repo, env, run, path, tip):
    return command(repo, env, "record", "--run", run, "--ref", STAGE, "--task", "stage",
                   "--target", BASE, "--worktree", str(path), "--tip", tip, "--state", "assigned")


def stage_status(repo, env, *args):
    result = command(repo, env, "inspect", "--base", BASE, *args)
    return next(row for row in result["branches"] if row["ref"] == STAGE)


def test_read_only_probe_from_base_distinguishes_merge_and_copied_change(repo, env, stage):
    path, tip = stage
    assert stage_status(repo, env)["relation"] == "unmatched"
    assert not (repo / ".git/worktree-runs").exists()
    record(repo, env, "december", path, tip)
    commit(repo, env, "base.txt", "independent\n")
    git(repo, env, "cherry-pick", tip)
    row = stage_status(repo, env, "--run", "december")
    assert row["relation"] == "equivalent"
    assert row["worktrees"][0]["path"] == str(path)
    assert row["owners"][0]["state"] == "assigned"
    assert (path / "stage.txt").read_text() == "change\n"
    assert git(repo, env, "rev-parse", STAGE).stdout.strip() == tip


def test_inventory_is_shared_by_linked_worktree_and_keeps_interrupted_cleanup(repo, env, stage):
    path, tip = stage
    record(path, env, "run-one", path, tip)
    record(repo, env, "other-run", path, tip)
    git(repo, env, "merge", "--ff-only", STAGE)
    command(repo, env, "record", "--run", "run-one", "--ref", STAGE, "--tip", tip,
            "--state", "released", "--accepted-source", tip, "--destination", tip, "--method", "merge")
    row = stage_status(repo, env, "--run", "run-one")
    assert row["relation"] == "merged"
    assert {owner["state"] for owner in row["owners"]} == {"assigned", "released"}
    assert row["record"]["integration"]["destination"] == tip
    command(repo, env, "record", "--run", "other-run", "--ref", STAGE, "--tip", tip, "--state", "released")
    git(repo, env, "worktree", "remove", str(path))
    command(repo, env, "record", "--run", "run-one", "--ref", STAGE, "--outcome", "blocked", "--reason", "branch retained")
    row = stage_status(repo, env, "--run", "run-one")
    assert row["worktrees"] == [] and row["record"]["worktree"] == str(path)
    assert row["record"]["outcome"] == "blocked"
    git(repo, env, "branch", "-d", STAGE.removeprefix("refs/heads/"))
    row = stage_status(repo, env, "--run", "run-one")
    assert row["relation"] == "absent"


def test_hazards_and_moved_tip_are_reported(repo, env, stage):
    path, tip = stage
    record(repo, env, "hazards", path, tip)
    commit(path, env, ".gitignore", "ignored.txt\n")
    (path / "stage.txt").write_text("uncommitted\n")
    (path / "untracked.txt").write_text("untracked\n")
    (path / "ignored.txt").write_text("ignored\n")
    git(repo, env, "worktree", "lock", str(path))
    row = stage_status(repo, env, "--run", "hazards")
    assert row["tip_changed"]
    assert row["worktrees"][0]["locked"]
    assert set(row["worktrees"][0]["changes"]) == {"tracked", "untracked", "ignored"}
    result = command(repo, env, "record", "--run", "hazards", "--ref", STAGE, "--tip", tip,
                     "--state", "released", check=False)
    assert result.returncode != 0
    assert stage_status(repo, env, "--run", "hazards")["record"]["state"] == "assigned"


def test_inventories_are_repository_local_and_corruption_is_reported(repo, env, stage, tmp_path):
    path, tip = stage
    other = init(tmp_path / "other", env)
    record(repo, env, "same-run", path, tip)
    git(other, env, "branch", STAGE.removeprefix("refs/heads/"))
    assert stage_status(other, env)["owners"] == []
    assert command(other, env, "inspect", "--base", BASE, "--run", "same-run", check=False).returncode != 0
    (repo / ".git/worktree-runs/bad.json").parent.mkdir(exist_ok=True)
    (repo / ".git/worktree-runs/bad.json").write_text('{"wrong": true}')
    result = command(repo, env, "inspect", "--base", BASE)
    assert result["inventory_errors"]
    assert command(repo, env, "inspect", "--base", BASE, "--run", "bad", check=False).returncode != 0


def test_reassigned_path_and_removed_integration_remain_visible(repo, env, stage):
    path, tip = stage
    original_base = git(repo, env, "rev-parse", BASE).stdout.strip()
    record(repo, env, "run-one", path, tip)
    git(repo, env, "merge", "--ff-only", STAGE)
    command(repo, env, "record", "--run", "run-one", "--ref", STAGE, "--tip", tip,
            "--state", "released", "--accepted-source", tip, "--destination", tip, "--method", "merge")
    git(path, env, "switch", "--detach")
    git(repo, env, "reset", "--hard", original_base)
    row = stage_status(repo, env, "--run", "run-one")
    assert row["worktrees"] == []
    assert row["recorded_worktree"]["path"] == str(path)
    assert row["recorded_worktree"]["ref"] is None
    assert not row["integration_on_base"]
    (path / "draft.txt").write_text("untracked\n")
    unassociated = command(repo, env, "inspect", "--base", BASE)["unassociated_worktrees"]
    assert [(tree["path"], tree["changes"]) for tree in unassociated] == [(str(path), ["untracked"])]


@pytest.mark.parametrize("flag", ["assume-unchanged", "skip-worktree"])
def test_hidden_index_entries_block_a_clean_status(repo, env, stage, flag):
    path, _ = stage
    git(path, env, "update-index", f"--{flag}", "stage.txt")
    (path / "stage.txt").write_text("hidden edit\n")
    assert git(path, env, "status", "--porcelain").stdout == ""
    row = stage_status(repo, env)["worktrees"][0]
    assert row["index_flags"] == [flag]


def test_explicit_repository_overrides_inherited_git_location(repo, env, stage, tmp_path):
    other = init(tmp_path / "other", env)
    env = {**env, "GIT_DIR": str(repo / ".git"), "GIT_WORK_TREE": str(repo)}
    inspected = command(other, env, "inspect", "--base", BASE)
    assert inspected["repository"] == str(other)
    assert [row["ref"] for row in inspected["branches"]] == [BASE]
    assert inspected["branches"][0]["worktrees"][0]["path"] == str(other)
