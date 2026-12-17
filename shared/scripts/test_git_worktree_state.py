"""Exercise the shared worktree inventory against disposable Git repositories."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from test_git_finish_state import env as fixture_env
from test_git_finish_state import git, init
from test_git_finish_state import repo as fixture_repo

env = fixture_env
repo = fixture_repo

SCRIPT = Path(__file__).with_name("git-worktree-state.py")
BASE = "refs/heads/main"
STAGE = "refs/heads/feat/branch-stage"


def command(repo, env, *args, check=True):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--repo", str(repo), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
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
    git(
        repo,
        env,
        "worktree",
        "add",
        "-qb",
        STAGE.removeprefix("refs/heads/"),
        str(path),
    )
    tip = commit(path, env, "stage.txt", "change\n")
    return path, tip


def record(repo, env, run, path, tip):
    return command(
        repo,
        env,
        "record",
        "--run",
        run,
        "--ref",
        STAGE,
        "--task",
        "stage",
        "--target",
        BASE,
        "--worktree",
        str(path),
        "--tip",
        tip,
        "--state",
        "assigned",
    )


def stage_status(repo, env, *args):
    result = command(repo, env, "inspect", "--base", BASE, *args)
    return next(row for row in result["branches"] if row["ref"] == STAGE)


@pytest.mark.parametrize("separator", ["\u00a0", "\u2028"])
def test_inspect_preserves_distinct_refs_with_unicode_whitespace(
    repo, env, tmp_path, separator
):
    alternate = f"main{separator}"
    alternate_ref = f"refs/heads/{alternate}"
    linked = tmp_path / "linked"
    main_tip = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(repo, env, "worktree", "add", "-qb", alternate, str(linked))
    alternate_tip = commit(linked, env, "alternate.txt", "different tip\n")
    git(repo, env, "tag", BASE, alternate_tip)

    report = command(repo, env, "inspect", "--base", BASE)
    rows = {row["ref"]: row for row in report["branches"]}
    assert report["base_tip"] == main_tip
    assert rows[BASE]["tip"] == main_tip
    assert rows[alternate_ref]["tip"] == alternate_tip
    assert rows[alternate_ref]["relation"] == "unmatched"
    (worktree,) = rows[alternate_ref]["worktrees"]
    assert worktree["path"] == str(linked) and not worktree["errors"]


def test_inspect_blocks_symbolic_local_branch_even_when_worktree_lists_its_target(
    repo, env
):
    alias = "refs/heads/alias"
    git(repo, env, "symbolic-ref", alias, BASE)
    git(repo, env, "symbolic-ref", "HEAD", alias)

    result = command(repo, env, "inspect", "--base", BASE)
    rows = {row["ref"]: row for row in result["branches"]}
    assert rows[BASE]["worktrees"][0]["current"]
    assert rows[alias]["relation"] == "unknown"
    assert rows[alias]["errors"] == [f"Branch is a symbolic ref to {BASE!r}"]
    blocked = command(repo, env, "inspect", "--base", alias, check=False)
    assert blocked.returncode == 1 and "symbolic ref" in blocked.stderr


def test_read_only_probe_from_base_distinguishes_merge_and_copied_change(
    repo, env, stage
):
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
    copied = git(repo, env, "rev-parse", BASE).stdout.strip()
    receipt = command(
        repo,
        env,
        "record",
        "--run",
        "december",
        "--ref",
        STAGE,
        "--tip",
        tip,
        "--state",
        "released",
        "--accepted-source",
        tip,
        "--destination",
        copied,
        "--method",
        "cherry-pick",
    )
    assert receipt["integration"] == {
        "source": tip,
        "destination": copied,
        "method": "cherry-pick",
    }


def test_inventory_is_shared_by_linked_worktree_and_keeps_interrupted_cleanup(
    repo, env, stage
):
    path, tip = stage
    record(path, env, "run-one", path, tip)
    record(repo, env, "other-run", path, tip)
    git(repo, env, "merge", "--ff-only", STAGE)
    command(
        repo,
        env,
        "record",
        "--run",
        "run-one",
        "--ref",
        STAGE,
        "--tip",
        tip,
        "--state",
        "released",
        "--accepted-source",
        tip,
        "--destination",
        tip,
        "--method",
        "merge",
    )
    row = stage_status(repo, env, "--run", "run-one")
    assert row["relation"] == "merged"
    assert {owner["state"] for owner in row["owners"]} == {"assigned", "released"}
    assert row["record"]["integration"]["destination"] == tip
    command(
        repo,
        env,
        "record",
        "--run",
        "other-run",
        "--ref",
        STAGE,
        "--tip",
        tip,
        "--state",
        "released",
    )
    git(repo, env, "worktree", "remove", str(path))
    command(
        repo,
        env,
        "record",
        "--run",
        "run-one",
        "--ref",
        STAGE,
        "--outcome",
        "blocked",
        "--reason",
        "branch retained",
    )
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
    result = command(
        repo,
        env,
        "record",
        "--run",
        "hazards",
        "--ref",
        STAGE,
        "--tip",
        tip,
        "--state",
        "released",
        check=False,
    )
    assert result.returncode != 0
    assert stage_status(repo, env, "--run", "hazards")["record"]["state"] == "assigned"


@pytest.mark.parametrize("claim_integration", [False, True])
def test_new_source_tip_cannot_inherit_prior_release(
    repo, env, stage, claim_integration
):
    path, tip = stage
    run = "stale-release"
    record(repo, env, run, path, tip)
    command(
        repo,
        env,
        "record",
        "--run",
        run,
        "--ref",
        STAGE,
        "--tip",
        tip,
        "--state",
        "released",
    )
    new_tip = commit(path, env, "late.txt", "late change\n")
    git(repo, env, "merge", "--ff-only", STAGE)
    arguments = []
    if claim_integration:
        arguments = [
            "--accepted-source",
            new_tip,
            "--destination",
            new_tip,
            "--method",
            "merge",
        ]
    result = command(
        repo,
        env,
        "record",
        "--run",
        run,
        "--ref",
        STAGE,
        "--tip",
        new_tip,
        *arguments,
        check=False,
    )
    assert result.returncode == 1
    assert "release" in result.stderr.lower()
    row = stage_status(repo, env, "--run", run)
    assert row["tip_changed"]
    assert row["record"]["tip"] == tip
    assert row["record"]["integration"] is None


def test_merge_receipt_requires_the_source_in_the_destination_history(repo, env, stage):
    path, source = stage
    run = "wrong-destination"
    record(repo, env, run, path, source)
    command(
        repo,
        env,
        "record",
        "--run",
        run,
        "--ref",
        STAGE,
        "--tip",
        source,
        "--state",
        "released",
    )
    unchanged_base = git(repo, env, "rev-parse", BASE).stdout.strip()
    result = command(
        repo,
        env,
        "record",
        "--run",
        run,
        "--ref",
        STAGE,
        "--tip",
        source,
        "--accepted-source",
        source,
        "--destination",
        unchanged_base,
        "--method",
        "merge",
        check=False,
    )
    assert result.returncode == 1
    assert "source" in result.stderr.lower()
    assert stage_status(repo, env, "--run", run)["record"]["integration"] is None


def test_interrupted_commit_and_promotion_are_visible_without_repeating_git_effects(
    repo, env, tmp_path
):
    run = "interrupted"
    source_path = tmp_path / "source"
    integration_path = tmp_path / "integration"
    integration_ref = "refs/heads/feat/branch-integration"
    base = git(repo, env, "rev-parse", BASE).stdout.strip()
    git(
        repo,
        env,
        "worktree",
        "add",
        "-qb",
        STAGE.removeprefix("refs/heads/"),
        str(source_path),
    )
    record(repo, env, run, source_path, base)
    source = commit(source_path, env, "source.txt", "accepted change\n")
    after_commit = stage_status(repo, env, "--run", run)
    assert after_commit["tip"] == source and after_commit["tip_changed"]
    assert after_commit["record"]["state"] == "assigned"
    assert after_commit["record"]["integration"] is None
    assert git(
        source_path, env, "show", "--format=", "--name-only", source
    ).stdout.split() == ["source.txt"]
    command(
        repo,
        env,
        "record",
        "--run",
        run,
        "--ref",
        STAGE,
        "--tip",
        source,
        "--state",
        "released",
    )
    git(
        repo,
        env,
        "worktree",
        "add",
        "-qb",
        integration_ref.removeprefix("refs/heads/"),
        str(integration_path),
    )
    command(
        repo,
        env,
        "record",
        "--run",
        run,
        "--ref",
        integration_ref,
        "--task",
        "integration",
        "--target",
        BASE,
        "--worktree",
        str(integration_path),
        "--tip",
        base,
        "--state",
        "assigned",
    )
    git(integration_path, env, "merge", "--no-ff", "--no-commit", STAGE)
    interrupted = command(repo, env, "inspect", "--base", BASE, "--run", run)
    integration = next(
        row for row in interrupted["branches"] if row["ref"] == integration_ref
    )
    assert interrupted["base_tip"] == base
    assert "MERGE_HEAD" in integration["worktrees"][0]["operations"]
    assert (
        git(integration_path, env, "rev-parse", "MERGE_HEAD").stdout.strip() == source
    )
    git(integration_path, env, "commit", "-qm", "verify integrated source")
    git(repo, env, "merge", "--ff-only", integration_ref)
    accepted = git(repo, env, "rev-parse", BASE).stdout.strip()
    without_receipt = stage_status(repo, env, "--run", run)
    assert without_receipt["record"]["integration"] is None
    assert without_receipt["relation"] == "merged"
    assert (repo / "source.txt").read_text() == "accepted change\n"
    command(
        repo,
        env,
        "record",
        "--run",
        run,
        "--ref",
        STAGE,
        "--tip",
        source,
        "--accepted-source",
        source,
        "--destination",
        accepted,
        "--method",
        "merge",
    )
    after_recovery = stage_status(repo, env, "--run", run)
    assert after_recovery["record"]["integration"]["destination"] == accepted
    assert after_recovery["integration_on_base"]
    assert (
        git(repo, env, "rev-list", "--count", f"{base}..{BASE}").stdout.strip() == "2"
    )


def test_base_movement_requires_testing_the_combined_tree(repo, env, stage, tmp_path):
    path, source = stage
    run = "combined-check"
    other_path = tmp_path / "independent"
    integration_path = tmp_path / "combined"
    record(repo, env, run, path, source)
    checked = command(repo, env, "inspect", "--base", BASE, "--run", run)
    git(repo, env, "worktree", "add", "-qb", "feat/branch-other", str(other_path))
    other_source = commit(other_path, env, "other.txt", "conflicting setting\n")

    def check(path):
        return subprocess.run(
            [
                sys.executable,
                "-c",
                "from pathlib import Path; "
                "assert not (Path('stage.txt').exists() and Path('other.txt').exists())",
            ],
            cwd=path,
            capture_output=True,
            timeout=15,
        ).returncode

    assert check(path) == check(other_path) == 0
    git(repo, env, "merge", "--ff-only", "feat/branch-other")
    new_base = command(repo, env, "inspect", "--base", BASE, "--run", run)["base_tip"]
    assert new_base == other_source and new_base != checked["base_tip"]
    git(
        repo,
        env,
        "worktree",
        "add",
        "-qb",
        "feat/branch-combined",
        str(integration_path),
    )
    git(
        integration_path,
        env,
        "merge",
        "--no-ff",
        "-m",
        "combine isolated changes",
        STAGE,
    )
    assert check(integration_path) == 1
    assert git(repo, env, "rev-parse", BASE).stdout.strip() == new_base
    assert git(repo, env, "rev-parse", STAGE).stdout.strip() == source
    assert (
        git(repo, env, "rev-parse", "feat/branch-other").stdout.strip() == other_source
    )
    assert stage_status(repo, env, "--run", run)["record"]["integration"] is None


def test_reassignment_invalidates_receipts_and_unexpected_missing_source_is_visible(
    repo, env, stage
):
    path, tip = stage
    run = "reassigned"
    record(repo, env, run, path, tip)
    git(repo, env, "merge", "--ff-only", STAGE)
    command(
        repo,
        env,
        "record",
        "--run",
        run,
        "--ref",
        STAGE,
        "--tip",
        tip,
        "--state",
        "released",
        "--accepted-source",
        tip,
        "--destination",
        tip,
        "--method",
        "merge",
        "--outcome",
        "kept",
        "--reason",
        "available for a new assignment",
    )
    reassigned = record(repo, env, run, path, tip)
    assert reassigned["state"] == "assigned"
    assert reassigned["integration"] is None and not reassigned["outcome"]
    git(repo, env, "worktree", "remove", str(path))
    git(repo, env, "branch", "-d", STAGE.removeprefix("refs/heads/"))
    missing = stage_status(repo, env, "--run", run)
    assert missing["relation"] == "absent" and missing["tip"] is None
    assert (
        missing["record"]["state"] == "assigned"
        and missing["recorded_worktree"] is None
    )
    release = command(
        repo,
        env,
        "record",
        "--run",
        run,
        "--ref",
        STAGE,
        "--tip",
        tip,
        "--state",
        "released",
        check=False,
    )
    assert release.returncode == 1
    assert "Branch tip differs" in release.stderr


def test_inventories_are_repository_local_and_corruption_is_reported(
    repo, env, stage, tmp_path
):
    path, tip = stage
    other = init(tmp_path / "other", env)
    record(repo, env, "same-run", path, tip)
    git(other, env, "branch", STAGE.removeprefix("refs/heads/"))
    assert stage_status(other, env)["owners"] == []
    assert (
        command(
            other, env, "inspect", "--base", BASE, "--run", "same-run", check=False
        ).returncode
        != 0
    )
    (repo / ".git/worktree-runs/bad.json").parent.mkdir(exist_ok=True)
    (repo / ".git/worktree-runs/bad.json").write_text('{"wrong": true}')
    result = command(repo, env, "inspect", "--base", BASE)
    assert result["inventory_errors"]
    assert (
        command(
            repo, env, "inspect", "--base", BASE, "--run", "bad", check=False
        ).returncode
        != 0
    )


def test_reassigned_path_and_removed_integration_remain_visible(repo, env, stage):
    path, tip = stage
    original_base = git(repo, env, "rev-parse", BASE).stdout.strip()
    record(repo, env, "run-one", path, tip)
    git(repo, env, "merge", "--ff-only", STAGE)
    command(
        repo,
        env,
        "record",
        "--run",
        "run-one",
        "--ref",
        STAGE,
        "--tip",
        tip,
        "--state",
        "released",
        "--accepted-source",
        tip,
        "--destination",
        tip,
        "--method",
        "merge",
    )
    git(path, env, "switch", "--detach")
    git(repo, env, "reset", "--hard", original_base)
    row = stage_status(repo, env, "--run", "run-one")
    assert row["worktrees"] == []
    assert row["recorded_worktree"]["path"] == str(path)
    assert row["recorded_worktree"]["ref"] is None
    assert not row["integration_on_base"]
    (path / "draft.txt").write_text("untracked\n")
    unassociated = command(repo, env, "inspect", "--base", BASE)[
        "unassociated_worktrees"
    ]
    assert [(tree["path"], tree["changes"]) for tree in unassociated] == [
        (str(path), ["untracked"])
    ]


@pytest.mark.parametrize("flag", ["assume-unchanged", "skip-worktree"])
def test_hidden_index_entries_block_a_clean_status(repo, env, stage, flag):
    path, _ = stage
    git(path, env, "update-index", f"--{flag}", "stage.txt")
    (path / "stage.txt").write_text("hidden edit\n")
    assert git(path, env, "status", "--porcelain").stdout == ""
    row = stage_status(repo, env)["worktrees"][0]
    assert row["index_flags"] == [flag]


def test_explicit_repository_overrides_inherited_git_location(
    repo, env, stage, tmp_path
):
    other = init(tmp_path / "other", env)
    env = {**env, "GIT_DIR": str(repo / ".git"), "GIT_WORK_TREE": str(repo)}
    inspected = command(other, env, "inspect", "--base", BASE)
    assert inspected["repository"] == str(other)
    assert [row["ref"] for row in inspected["branches"]] == [BASE]
    assert inspected["branches"][0]["worktrees"][0]["path"] == str(other)


def test_report_preserves_refs_tracked_bytes_and_indices(repo, env, stage, tmp_path):
    assigned, tip = stage
    record(repo, env, "assigned-owner", assigned, tip)
    unknown = tmp_path / "unknown"
    detached = tmp_path / "detached"
    git(repo, env, "worktree", "add", "-qb", "unknown", str(unknown))
    git(repo, env, "worktree", "add", "--detach", "-q", str(detached))
    (unknown / "a.txt").write_bytes(b"edited bytes\0\n")
    git(unknown, env, "add", "a.txt")

    def snapshot():
        checkouts = {}
        for path in (repo, assigned, unknown, detached):
            tracked = git(path, env, "ls-files", "-z").stdout.strip("\0").split("\0")
            index = (
                path / git(path, env, "rev-parse", "--git-path", "index").stdout.strip()
            )
            checkouts[path] = (
                index.read_bytes(),
                {name: (path / name).read_bytes() for name in tracked},
            )
        return git(repo, env, "show-ref", "--head").stdout, checkouts

    before = snapshot()
    result = command(repo, env, "inspect", "--base", BASE)
    rows = {branch["ref"]: branch for branch in result["branches"]}
    assert rows[BASE]["relation"] == "merged"
    assert rows[STAGE]["owners"][0]["state"] == "assigned"
    assert rows["refs/heads/unknown"]["owners"] == []
    assert rows["refs/heads/unknown"]["worktrees"][0]["changes"] == ["tracked"]
    assert [row["path"] for row in result["unassociated_worktrees"]] == [str(detached)]
    assert snapshot() == before


def test_read_only_inspection_does_not_run_checkout_fsmonitor(repo, env, tmp_path):
    monitor = tmp_path / "monitor"
    marker = tmp_path / "side-effect"
    monitor.write_text(f'#!/bin/sh\ntouch "{marker}"\n')
    monitor.chmod(0o755)
    git(repo, env, "config", "core.fsmonitor", str(monitor))
    result = command(repo, env, "inspect", "--base", BASE)
    assert not result["branches"][0]["worktrees"][0]["errors"]
    assert not marker.exists()


@pytest.mark.parametrize(
    "name", ["repo\rpath", "repo\npath\n", os.fsdecode(b"repo-\xff")]
)
def test_inspection_preserves_checkout_paths_and_operation_markers(tmp_path, env, name):
    repo = init(tmp_path / name, env)
    linked = tmp_path / os.fsdecode(b"linked\rwith\nnewline-\xff\n")
    git(
        repo,
        env,
        "worktree",
        "add",
        "-qb",
        STAGE.removeprefix("refs/heads/"),
        str(linked),
    )
    tip = commit(linked, env, "stage.txt", "change\n")
    git(repo, env, "merge", "--no-ff", "--no-commit", STAGE)
    before = git(repo, env, "show-ref").stdout

    record(repo, env, "literal-paths", linked, tip)
    assert (repo / ".git/worktree-runs/literal-paths.json").is_file()
    result = command(linked, env, "inspect", "--base", BASE)
    rows = {branch["ref"]: branch["worktrees"][0] for branch in result["branches"]}
    assert rows[BASE]["path"] == str(repo)
    assert not rows[BASE]["errors"]
    assert rows[BASE]["operations"] == ["MERGE_HEAD"]
    assert rows[STAGE]["path"] == str(linked)
    assert rows[STAGE]["current"] and not rows[STAGE]["errors"]
    assert git(repo, env, "show-ref").stdout == before
