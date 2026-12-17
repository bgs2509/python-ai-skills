"""Exercise the git-finish state probe and remote phases in disposable repositories."""

import importlib.util
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent / "git-finish-state.sh"
COMMIT = SCRIPT.parents[2] / "Skills/git-and-sync/git-commit/lib/commit.py"
BEADS = SCRIPT.parents[2] / "Skills/git-and-sync/beads-sync/lib/store.py"
FINISH = SCRIPT.parents[2] / "Skills/git-and-sync/git-finish/SKILL.md"
REMOTE = FINISH.parent / "lib/remote.py"
GUARD = SCRIPT.parents[2] / "shared/git_guard.py"
KEYS = [
    "mode",
    "branch",
    "base",
    "main_root",
    "worktree",
    "remote",
    "branch_on_remote",
    "ahead_of_origin",
    "repo_root",
    "common_dir",
    "branch_tip",
    "base_tip",
    "tracking_tip",
    "origin_fingerprint",
    "publication",
    "local_cleanup",
    "base_push",
    "remote_delete",
]


@pytest.fixture
def env(tmp_path):
    # A minimal environment: no inherited GIT_DIR / GIT_INDEX_FILE / GIT_WORK_TREE can
    # redirect the fixtures into the developer's own repository.
    return {
        "HOME": str(tmp_path),
        "PATH": "/usr/bin:/bin",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@t",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@t",
    }


def git(cwd, env, *args):
    return subprocess.run(
        ["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True
    )


def init(path, env, *extra):
    path.mkdir(parents=True, exist_ok=True)
    git(path, env, "init", "-q", "-b", "main", *extra)
    (path / "a.txt").write_text("a\n")
    git(path, env, "add", "a.txt")
    git(path, env, "commit", "-qm", "init")
    return path


@pytest.fixture
def repo(tmp_path, env):
    return init(tmp_path / "repo", env)


def probe(cwd, env, *args, timeout=20):
    out = subprocess.run(
        ["bash", str(SCRIPT), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
    )
    assert out.returncode == 0, out.stderr
    head = out.stdout.split("\n--- log\n", 1)[0]
    fields, errors = {}, []
    for line in head.splitlines():
        k, _, v = line.partition("=")
        if k == "error":
            errors.append(v)
        else:
            fields[k] = v
    return fields, errors, out.stdout


def assert_identity_hold(
    fields, errors, message="Git repository path contains a line separator"
):
    assert list(fields) == KEYS
    assert fields["mode"] == "error", (fields, errors)
    assert {key: value for key, value in fields.items() if value} == {
        "mode": "error",
        "publication": "hold",
        "local_cleanup": "hold",
        "base_push": "hold",
        "remote_delete": "hold",
    }
    assert errors == [message]


def test_outside_git_prints_the_full_schema(tmp_path, env):
    d = tmp_path / "plain"
    d.mkdir()
    fields, _, out = probe(d, env, ".")
    assert fields["mode"] == "no-git"
    assert list(fields) == KEYS
    assert "--- log" in out and "--- bd in_progress" in out and "bd: not on PATH" in out


def test_base_branch_without_remote(repo, env):
    fields, errors, _ = probe(repo, env, ".")
    assert (
        fields["mode"] == "base"
        and fields["base"] == "main"
        and fields["branch"] == "main"
    )
    assert fields["remote"] == "no" and fields["worktree"] == ""
    assert errors == []


def test_relative_repository_ignores_cdpath(tmp_path, env):
    invoking = tmp_path / "invoking"
    wanted = init(invoking / "checkout", env)
    elsewhere = tmp_path / "elsewhere"
    decoy = init(elsewhere / "checkout", env)
    git(decoy, env, "checkout", "-qb", "decoy")

    fields, errors, out = probe(
        invoking, {**env, "CDPATH": str(elsewhere)}, "checkout", "--without-issues"
    )
    assert fields["repo_root"] == str(wanted)
    assert fields["branch"] == "main" and not errors
    assert out.startswith("mode=base\n")


@pytest.mark.parametrize("role", ["checked-out", "requested-base", "detected-base"])
def test_finish_holds_branch_name_with_line_separator(repo, env, role):
    name = "alpha\u2028release"
    git(repo, env, "branch", name)
    args = []
    if role == "checked-out":
        git(repo, env, "checkout", "-q", name)
    elif role == "requested-base":
        args = ["--base", name]
    else:
        git(
            repo,
            env,
            "symbolic-ref",
            "refs/remotes/origin/HEAD",
            f"refs/remotes/origin/{name}",
        )

    fields, errors, _ = probe(repo, env, ".", "--without-issues", *args)
    assert_identity_hold(fields, errors, "Git branch name contains a line separator")


def test_relative_repository_with_symlink_parent_is_resolved_physically(tmp_path, env):
    left = init(tmp_path / "left", env)
    right = init(tmp_path / "right" / "real", env)
    nested = right / "nested"
    nested.mkdir()
    (left / "alias").symlink_to(nested, target_is_directory=True)

    fields, errors, _ = probe(tmp_path, env, "left/alias/..", "--without-issues")
    assert fields["repo_root"] == str(right) and not errors


def test_base_with_ref_namespace_in_its_branch_name_round_trips(repo, env):
    branch = "refs/heads/main"
    git(repo, env, "checkout", "-qb", branch)
    (repo / "a.txt").write_text("different tip\n")
    git(repo, env, "commit", "-qam", "different tip")

    fields, errors, _ = probe(
        repo, env, ".", "--base", f"refs/heads/{branch}", "--without-issues"
    )
    assert fields["mode"] == "base"
    assert fields["branch"] == fields["base"] == branch
    assert fields["branch_tip"] == fields["base_tip"] and not errors
    fields, errors, _ = probe(
        repo, env, ".", "--base", "refs/heads/main", "--without-issues"
    )
    assert fields["mode"] == "branch" and fields["base"] == "main" and not errors


@pytest.mark.parametrize("role", ["checked-out", "requested-base"])
def test_finish_holds_symbolic_local_branches(repo, env, role):
    git(repo, env, "symbolic-ref", "refs/heads/alias", "refs/heads/main")
    args = []
    if role == "checked-out":
        git(repo, env, "symbolic-ref", "HEAD", "refs/heads/alias")
    else:
        args = ["--base", "refs/heads/alias"]

    fields, errors, _ = probe(repo, env, ".", "--without-issues", *args)
    assert_identity_hold(
        fields,
        errors,
        "Git current branch is a symbolic ref"
        if role == "checked-out"
        else "Git base branch is a symbolic ref",
    )


def test_checkout_with_trailing_newline_does_not_report_its_sibling(tmp_path, env):
    sibling = init(tmp_path / "checkout", env)
    checkout = init(tmp_path / "checkout\n", env)
    for path in (sibling, checkout):
        git(path, env, "branch", "-m", "fixture-base")

    fields, errors, _ = probe(
        tmp_path, env, str(checkout), "--base", "fixture-base", "--without-issues"
    )
    assert_identity_hold(fields, errors)


@pytest.mark.parametrize(
    "separator",
    ["\n", "\r", "\v", "\f", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029"],
)
def test_checkout_with_line_separator_is_held(tmp_path, env, separator):
    checkout = init(tmp_path / f"checkout{separator}name", env)
    fields, errors, _ = probe(checkout, env, ".", "--without-issues")
    assert_identity_hold(fields, errors)


def test_linked_checkout_with_trailing_newline_is_held(repo, env, tmp_path):
    linked = tmp_path / "linked\n"
    git(repo, env, "worktree", "add", "-qb", "topic", str(linked))
    fields, errors, _ = probe(linked, env, ".", "--without-issues")
    assert_identity_hold(fields, errors)


def test_separate_common_dir_with_line_separator_is_held(tmp_path, env):
    common_dir = tmp_path / "metadata\rname"
    checkout = init(tmp_path / "checkout", env, "--separate-git-dir", str(common_dir))
    fields, errors, _ = probe(checkout, env, ".", "--without-issues")
    assert_identity_hold(fields, errors)


def test_linked_checkout_with_unrepresentable_primary_root_is_held(tmp_path, env):
    primary = init(tmp_path / "primary\n", env)
    linked = tmp_path / "linked"
    git(primary, env, "worktree", "add", "-qb", "topic", str(linked))
    fields, errors, _ = probe(linked, env, ".", "--without-issues")
    assert_identity_hold(fields, errors)


def test_linked_checkout_does_not_report_separate_metadata_as_primary_root(
    tmp_path, env
):
    primary = init(
        tmp_path / "primary\n", env, "--separate-git-dir", str(tmp_path / "metadata")
    )
    linked = tmp_path / "linked"
    git(primary, env, "worktree", "add", "-qb", "topic", str(linked))
    fields, errors, out = probe(linked, env, ".")
    assert_identity_hold(fields, errors, "cannot verify the primary Git worktree root")
    assert out.endswith(
        "--- log\n--- bd in_progress\nbd: skipped, Git repository identity unavailable\n"
    )


def test_missing_directory_with_line_separator_keeps_one_error_record(tmp_path, env):
    fields, errors, _ = probe(tmp_path, env, "missing\nname", "--without-issues")
    assert_identity_hold(
        fields, errors, "cannot enter directory whose path contains a line separator"
    )


def test_feature_branch_in_main_clone_has_no_removable_worktree(repo, env):
    git(repo, env, "checkout", "-qb", "feat")
    fields, _, _ = probe(repo, env, ".")
    assert fields["mode"] == "branch" and fields["branch"] == "feat"
    assert fields["main_root"] == str(repo) and fields["worktree"] == ""


def test_feature_branch_in_linked_worktree_is_reported(repo, env, tmp_path):
    wt = tmp_path / "wt"
    git(repo, env, "worktree", "add", "-q", "-b", "feat", str(wt))
    fields, _, _ = probe(wt, env, ".")
    assert fields["mode"] == "branch"
    assert fields["worktree"] == str(wt) and fields["main_root"] == str(repo)


def test_separate_git_dir_is_not_mistaken_for_a_worktree(tmp_path, env):
    work = init(
        tmp_path / "work", env, "--separate-git-dir", str(tmp_path / "meta.git")
    )
    git(work, env, "checkout", "-qb", "feat")
    fields, _, _ = probe(work, env, ".")
    assert fields["main_root"] == str(work)
    assert fields["worktree"] == ""


def test_detached_head(repo, env):
    sha = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(repo, env, "checkout", "-q", sha)
    assert probe(repo, env, ".")[0]["mode"] == "detached"


def test_unknown_base_is_its_own_mode(tmp_path, env):
    r = tmp_path / "r"
    r.mkdir()
    git(r, env, "init", "-q", "-b", "trunk")
    (r / "a").write_text("a")
    git(r, env, "add", "a")
    git(r, env, "commit", "-qm", "i")
    git(r, env, "checkout", "-qb", "feat")
    fields, _, _ = probe(r, env, ".")
    assert fields["mode"] == "unknown-base" and fields["base"] == ""


def test_base_override_wins(repo, env):
    git(repo, env, "checkout", "-qb", "develop")
    git(repo, env, "checkout", "-qb", "feat")
    fields, _, _ = probe(repo, env, ".", "--base", "develop")
    assert fields["base"] == "develop" and fields["mode"] == "branch"


def test_lone_base_flag_terminates_with_an_error(repo, env):
    fields, errors, _ = probe(repo, env, ".", "--base", timeout=5)
    assert "--base needs a branch name" in errors
    assert fields["base"] == "main"


@pytest.fixture
def bare(repo, env, tmp_path):
    bare = tmp_path / "origin.git"
    git(tmp_path, env, "init", "-q", "--bare", "-b", "main", str(bare))
    git(repo, env, "remote", "add", "origin", str(bare))
    return bare


def test_remote_state_from_tracking_refs_only(repo, env, bare):
    initial = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(repo, env, "update-ref", "refs/remotes/origin/main", initial)
    (repo / "b.txt").write_text("b\n")
    git(repo, env, "add", "b.txt")
    git(repo, env, "commit", "-qm", "two")
    git(repo, env, "checkout", "-qb", "topic")
    tip = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(
        bare,
        env,
        "fetch",
        "-q",
        "--no-write-fetch-head",
        str(repo),
        "refs/heads/topic:refs/heads/foo/topic",
    )
    git(repo, env, "update-ref", "refs/remotes/origin/foo/topic", tip)
    fields, _, _ = probe(repo, env, ".")
    assert fields["remote"] == "yes"
    assert fields["ahead_of_origin"] == "1"
    assert (
        fields["branch_on_remote"] == "no"
    )  # exact refs/remotes/origin/topic only, no glob
    git(repo, env, "update-ref", "refs/remotes/origin/topic", tip)
    assert probe(repo, env, ".")[0]["branch_on_remote"] == "yes"


def test_unreachable_remote_is_never_contacted(repo, env):
    git(repo, env, "remote", "add", "origin", "ssh://nonexistent.invalid/x.git")
    git(repo, env, "config", "core.sshCommand", "touch SSH_WAS_CALLED; false")
    fields, _, _ = probe(repo, env, ".", timeout=10)
    assert fields["remote"] == "yes" and fields["ahead_of_origin"] == "unknown"
    assert not (repo / "SSH_WAS_CALLED").exists()


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://github.com/acme/example.git",
        "ssh://git@github.com/acme/example.git",
        "git@github.com:acme/example.git",
        "git@[2001:db8::1]:acme/example.git",
        "file:///outside/example.git",
    ],
)
def test_finish_accepts_checkout_independent_origin(repo, env, endpoint):
    git(repo, env, "remote", "add", "origin", endpoint)
    fields, errors, _ = probe(repo, env, ".", "--without-issues")
    assert not errors
    assert fields["remote"] == "yes" and fields["origin_fingerprint"]


def test_dash_directory_argument_is_not_cd_minus(repo, env, tmp_path):
    d = repo / "-"
    d.mkdir()
    fields, _, out = probe(repo, env, "-")
    assert out.startswith("mode=")
    assert fields["mode"] == "base"


def test_log_block_and_no_status_block(repo, env):
    (repo / "new.txt").write_text("x\n")
    _, _, out = probe(repo, env, ".")
    assert "init" in out.split("--- log", 1)[1]
    assert "--- status" not in out


def test_probe_writes_nothing(repo, env):
    before = git(repo, env, "status", "--porcelain").stdout
    probe(repo, env, ".")
    assert git(repo, env, "status", "--porcelain").stdout == before


def test_base_value_that_is_a_flag_is_rejected(repo, env):
    fields, errors, _ = probe(repo, env, ".", "--base", "--no-push")
    assert fields["base"] == "main"
    assert "--base needs a branch name" in errors


def test_failing_mandatory_git_command_is_an_error_not_a_state(repo, env, tmp_path):
    fake = tmp_path / "fakebin"
    fake.mkdir()
    real = subprocess.run(
        ["which", "git"], capture_output=True, text=True
    ).stdout.strip()
    (fake / "git").write_text(
        f'#!/bin/bash\nfor a in "$@"; do [ "$a" = --show-current ] && exit 42; done\nexec {real} "$@"\n'
    )
    (fake / "git").chmod(0o755)
    fields, errors, _ = probe(repo, {**env, "PATH": f"{fake}:/usr/bin:/bin"}, ".")
    assert fields["mode"] == "error"
    assert any("--show-current" in e for e in errors)


def test_bd_is_not_run_after_a_failed_cd(tmp_path, env):
    fake = tmp_path / "fakebin"
    fake.mkdir()
    (fake / "bd").write_text('#!/bin/bash\necho "BD RAN IN $PWD"\n')
    (fake / "bd").chmod(0o755)
    _, errors, out = probe(
        tmp_path, {**env, "PATH": f"{fake}:/usr/bin:/bin"}, str(tmp_path / "missing")
    )
    assert "BD RAN" not in out and "bd: skipped" in out


def test_bd_listing_is_unlimited(repo, env, tmp_path):
    fake = tmp_path / "fakebin"
    fake.mkdir()
    (fake / "bd").write_text('#!/bin/bash\necho "ARGS $*"\n')
    (fake / "bd").chmod(0o755)
    _, _, out = probe(repo, {**env, "PATH": f"{fake}:/usr/bin:/bin"}, ".")
    assert "--limit 0" in out


def test_explicit_checkout_overrides_inherited_git_location(repo, env, tmp_path):
    worktree = tmp_path / "linked"
    git(repo, env, "worktree", "add", "-qb", "topic", str(worktree))
    redirected = {
        **env,
        "GIT_DIR": str(repo / ".git"),
        "GIT_WORK_TREE": str(repo),
        "GIT_INDEX_FILE": str(repo / ".git/index"),
    }
    facts, errors, _ = probe(repo, redirected, str(worktree))
    assert not errors
    assert facts["branch"] == "topic"
    assert facts["repo_root"] == str(worktree)
    assert facts["common_dir"] == str(repo / ".git")


def test_missing_explicit_base_holds_and_stale_remote_head_is_ignored(repo, env):
    git(
        repo,
        env,
        "symbolic-ref",
        "refs/remotes/origin/HEAD",
        "refs/remotes/origin/deleted",
    )
    facts, errors, _ = probe(repo, env, ".", "--base", "gone")
    assert facts["mode"] == "unknown-base" and not facts["base_tip"] and errors
    facts, errors, _ = probe(repo, env, ".")
    assert facts["mode"] == "base" and facts["base"] == "main" and not errors


def test_r24_remote_acceptance_after_interruption_is_never_replayed(repo, env, bare):
    original = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(repo, env, "update-ref", "refs/remotes/origin/main", original)
    (repo / "a.txt").write_text("accepted\n")
    git(repo, env, "commit", "-qam", "accepted")
    expected = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    # Simulate the server receiving the update while the sender loses the response.
    git(
        bare,
        env,
        "fetch",
        "-q",
        "--no-write-fetch-head",
        str(repo),
        "refs/heads/main:refs/heads/main",
    )
    observed = git(
        repo, env, "ls-remote", "--refs", "origin", "refs/heads/main"
    ).stdout.split()[0]
    origin = probe(repo, env, ".")[0]["origin_fingerprint"]
    args = (
        ".",
        "--expected-tip",
        expected,
        "--remote-tip",
        observed,
        "--expected-origin",
        origin,
    )
    before = git(repo, env, "show-ref").stdout
    assert probe(repo, env, *args)[0]["publication"] == "remote-matches"
    assert git(repo, env, "show-ref").stdout == before
    git(repo, env, "update-ref", "refs/remotes/origin/main", expected, original)
    assert probe(repo, env, *args)[0]["publication"] == "verified"
    git(
        repo,
        env,
        "remote",
        "set-url",
        "--push",
        "origin",
        str(bare.with_name("other.git")),
    )
    assert probe(repo, env, *args)[0]["publication"] == "hold"
    git(repo, env, "remote", "set-url", "--push", "origin", str(bare))
    git(repo, env, "update-ref", "refs/heads/main", original, expected)
    assert probe(repo, env, *args)[0]["publication"] == "hold"
    assert git(bare, env, "rev-parse", "refs/heads/main").stdout.strip() == expected


@pytest.mark.parametrize("direction", ["fetch", "push"])
def test_origin_with_trailing_lf_cannot_verify_old_receipt(repo, env, bare, direction):
    tip = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(repo, env, "update-ref", "refs/remotes/origin/main", tip)
    fingerprint = probe(repo, env, ".")[0]["origin_fingerprint"]
    args = (
        ".",
        "--expected-tip",
        tip,
        "--remote-tip",
        tip,
        "--expected-origin",
        fingerprint,
    )
    assert probe(repo, env, *args)[0]["publication"] == "verified"

    flags = ["--push"] if direction == "push" else []
    endpoint = bare.with_name(bare.name + "\n")
    git(repo, env, "remote", "set-url", *flags, "origin", str(endpoint))
    fields, errors, _ = probe(repo, env, *args)
    assert_identity_hold(
        fields, errors, "Expected one line-safe origin URL for each direction"
    )


def test_finish_reads_exact_base_and_tracking_refs_despite_tags(repo, env, bare):
    initial = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    (repo / "a.txt").write_text("different tip\n")
    git(repo, env, "commit", "-qam", "different tip")
    expected = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(repo, env, "tag", "refs/heads/main", initial)
    git(repo, env, "tag", "refs/remotes/origin/main", expected)
    git(repo, env, "update-ref", "refs/remotes/origin/main", initial)

    fields, errors, _ = probe(repo, env, ".", "--base", "main")
    assert not errors
    assert fields["base_tip"] == expected
    assert fields["tracking_tip"] == initial
    assert fields["ahead_of_origin"] == "1"


def test_finish_does_not_verify_publication_with_symbolic_tracking_ref(repo, env, bare):
    tip = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(repo, env, "symbolic-ref", "refs/remotes/origin/main", "refs/heads/main")
    fingerprint = probe(repo, env, ".")[0]["origin_fingerprint"]
    args = (
        ".",
        "--expected-tip",
        tip,
        "--remote-tip",
        tip,
        "--expected-origin",
        fingerprint,
    )
    fields, errors, _ = probe(repo, env, *args)
    assert fields["publication"] == "remote-matches"
    assert (
        fields["tracking_tip"] == ""
        and fields["branch_on_remote"] == "no"
        and not errors
    )


def test_finish_does_not_substitute_a_tag_for_missing_base_or_tracking_ref(
    repo, env, bare
):
    git(repo, env, "tag", "refs/heads/gone")
    git(repo, env, "tag", "refs/remotes/origin/main")
    fields, errors, _ = probe(repo, env, ".", "--base", "gone")
    assert fields["mode"] == "unknown-base" and not fields["base_tip"] and errors

    fields, errors, _ = probe(repo, env, ".")
    assert not errors
    assert fields["tracking_tip"] == "" and fields["ahead_of_origin"] == "unknown"


@pytest.mark.parametrize("kind", ["multiple", "rewritten"])
def test_finish_holds_ambiguous_effective_origin(repo, env, bare, kind):
    other = str(bare.with_name("another.git"))
    if kind == "multiple":
        git(repo, env, "remote", "set-url", "--add", "--push", "origin", str(bare))
        git(repo, env, "remote", "set-url", "--add", "--push", "origin", other)
    else:
        git(repo, env, "config", f"url.{other}\u2028.pushInsteadOf", str(bare))
    fields, errors, _ = probe(repo, env, ".", "--without-issues")
    assert_identity_hold(
        fields, errors, "Expected one line-safe origin URL for each direction"
    )


@pytest.mark.parametrize("direction", ["fetch", "push"])
@pytest.mark.parametrize("rewrite", [False, True])
def test_finish_holds_relative_origin_in_different_worktree_parents(
    tmp_path, env, direction, rewrite
):
    env["GIT_ALLOW_PROTOCOL"] = "file"
    primary = init(tmp_path / "primary" / "repo", env)
    linked = tmp_path / "linked" / "repo"
    linked.parent.mkdir()
    old = git(primary, env, "rev-parse", "HEAD").stdout.strip()
    git(primary, env, "worktree", "add", "-qb", "topic", str(linked))
    (linked / "a.txt").write_text("different server tip\n")
    git(linked, env, "commit", "-qam", "different tip")
    new = git(linked, env, "rev-parse", "HEAD").stdout.strip()
    absolute = str(primary.parent / "hub.git")
    for location, revision in ((primary, old), (linked, new)):
        bare = location.parent / "hub.git"
        git(location, env, "init", "-q", "--bare", "-b", "main", str(bare))
        git(
            bare,
            env,
            "fetch",
            "-q",
            "--no-write-fetch-head",
            str(location),
            f"{revision}:refs/heads/main",
        )

    git(primary, env, "remote", "add", "origin", absolute)
    relative = "../hub.git"
    if rewrite:
        key = "insteadOf" if direction == "fetch" else "pushInsteadOf"
        git(primary, env, "config", f"url.{relative}.{key}", absolute)
    else:
        flags = ["--push"] if direction == "push" else []
        git(primary, env, "remote", "set-url", *flags, "origin", relative)
    for location, revision in ((primary, old), (linked, new)):
        flags = ["--push"] if direction == "push" else []
        endpoint = git(
            location, env, "remote", "get-url", *flags, "origin"
        ).stdout.strip()
        assert endpoint == relative
        assert (
            git(
                location, env, "ls-remote", "--refs", endpoint, "refs/heads/main"
            ).stdout.split()[0]
            == revision
        )
        fields, errors, _ = probe(location, env, ".", "--without-issues")
        assert_identity_hold(
            fields, errors, "Origin transport URL depends on the checkout"
        )


def test_finish_commits_a_clean_merge_with_hooks_and_exact_parents(repo, env):
    git(repo, env, "switch", "-qc", "topic")
    (repo / "topic.txt").write_text("accepted topic\n")
    git(repo, env, "add", "--", "topic.txt")
    git(repo, env, "commit", "-qm", "topic change")
    source = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(repo, env, "switch", "-q", "main")
    base = git(repo, env, "rev-parse", "HEAD").stdout.strip()

    integration = (
        FINISH.read_text().split("## Phase 3:", 1)[1].split("## Phase 4:", 1)[0]
    )
    common_step = integration.partition("### Commit and verify the merge")[2]
    commit = 'git commit -m "$merge_message"'
    assert f"```bash\n{commit}\n```" in common_step
    merge_command = integration.split("```bash\nGIT_FINISH_MERGE_OPTIONS=", 1)[1].split(
        "```", 1
    )[0]
    merge_env = {
        **env,
        "authorized_source_tip": source,
        "BASE": "main",
        "merge_message": "feat(topic): integrate accepted topic",
    }
    expected_tree = git(
        repo, env, "merge-tree", "--write-tree", "HEAD", source
    ).stdout.strip()
    git(repo, env, "config", "branch.main.mergeOptions", "--strategy=ours")
    subprocess.run(
        ["bash", "-c", "GIT_FINISH_MERGE_OPTIONS=" + merge_command],
        cwd=repo,
        env=merge_env,
        check=True,
        capture_output=True,
    )
    assert git(repo, env, "rev-parse", "HEAD").stdout.strip() == base
    assert git(repo, env, "rev-parse", "MERGE_HEAD").stdout.strip() == source
    tree = git(repo, env, "write-tree").stdout.strip()
    assert tree == expected_tree

    hook = repo / ".git/hooks/pre-commit"
    hook.write_text("#!/bin/sh\nprintf 'called\\n' >> .git/commit-hook-calls\nexit 1\n")
    hook.chmod(0o755)
    failed = subprocess.run(
        ["bash", "-c", commit], cwd=repo, env=merge_env, capture_output=True
    )
    assert failed.returncode != 0
    assert git(repo, env, "rev-parse", "HEAD").stdout.strip() == base
    assert git(repo, env, "rev-parse", "MERGE_HEAD").stdout.strip() == source
    assert git(repo, env, "write-tree").stdout.strip() == tree
    hook.write_text("#!/bin/sh\nprintf 'called\\n' >> .git/commit-hook-calls\n")
    subprocess.run(
        ["bash", "-c", commit], cwd=repo, env=merge_env, check=True, capture_output=True
    )
    merge = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    assert git(repo, env, "rev-list", "--parents", "-n", "1", merge).stdout.split() == [
        merge,
        base,
        source,
    ]
    assert git(repo, env, "rev-parse", f"{merge}^{{tree}}").stdout.strip() == tree
    assert not (repo / ".git/MERGE_HEAD").exists()
    assert (repo / ".git/commit-hook-calls").read_text() == "called\ncalled\n"


def test_git_only_probe_leaves_beads_unobserved(repo, env, tmp_path):
    fake = tmp_path / "fakebin"
    fake.mkdir()
    (fake / "bd").write_text('#!/bin/bash\necho "UNAUTHORIZED BEADS QUERY"\n')
    (fake / "bd").chmod(0o755)
    _, errors, out = probe(
        repo, {**env, "PATH": f"{fake}:/usr/bin:/bin"}, ".", "--without-issues"
    )
    assert not errors and "UNAUTHORIZED BEADS QUERY" not in out


@pytest.mark.parametrize(
    ("flags", "restrictions"),
    [
        (("--no-push",), ("pending", "skip", "skip")),
        (("--keep-branch",), ("skip", "pending", "skip")),
        (("--no-push", "--keep-branch"), ("skip", "skip", "skip")),
        ((), ("pending", "pending", "approval-required")),
    ],
)
def test_finish_flags_restrict_effects_before_any_ref_changes(
    repo, env, bare, tmp_path, flags, restrictions
):
    worktree = tmp_path / "kept"
    git(repo, env, "worktree", "add", "-qb", "topic", str(worktree))
    before = git(repo, env, "show-ref").stdout
    registrations = git(repo, env, "worktree", "list", "--porcelain", "-z").stdout
    fields, errors, _ = probe(worktree, env, ".", *flags)
    assert not errors
    assert (
        tuple(fields[name] for name in ("local_cleanup", "base_push", "remote_delete"))
        == restrictions
    )
    assert git(repo, env, "show-ref").stdout == before
    assert (
        git(repo, env, "worktree", "list", "--porcelain", "-z").stdout == registrations
    )


@pytest.fixture
def finish_remote():
    spec = importlib.util.spec_from_file_location("git_finish_remote", REMOTE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RecordingRecipient:
    """Use Git for local evidence and model the receiving endpoint without pushing."""

    def __init__(self, path, env, endpoint, refs, tracking):
        self.path, self.env, self.endpoint = path, env, endpoint
        self.refs = refs
        self.tracking = tracking
        self.pushes = []
        self.observations = []
        self.push_endpoints = []
        self.other_refs = {}
        self.behavior = "accept"
        self.before_ancestry = None
        self.before_observation = None
        self.before_transfer = None

    def endpoint_for(self, args, command):
        options = args[1 : args.index(command)]
        remote = args[-2]
        if command == "ls-remote":
            return git(
                self.path, self.env, *options, "ls-remote", "--get-url", "--", remote
            ).stdout.strip()
        listing = git(self.path, self.env, *options, "remote", "--verbose").stdout
        urls = [
            row.removeprefix(f"{remote}\t").removesuffix(" (push)")
            for row in listing.splitlines()
            if row.startswith(f"{remote}\t") and row.endswith(" (push)")
        ]
        assert len(urls) == 1
        return urls[0]

    def __call__(self, args, cwd):
        args = list(args)
        if "ls-remote" in args and "--refs" in args:
            assert self.endpoint_for(args, "ls-remote") == self.endpoint
            self.observations.append(args[-1])
            if self.before_observation:
                self.before_observation(len(self.observations))
            tip = self.refs.get(args[-1])
            return subprocess.CompletedProcess(
                args, 0 if tip else 2, f"{tip}\t{args[-1]}\n" if tip else "", ""
            )
        if "push" in args:
            self.pushes.append(args[args.index("push") :])
            if self.before_transfer:
                self.before_transfer()
            endpoint = self.endpoint_for(args, "push")
            self.push_endpoints.append(endpoint)
            refs = self.refs if endpoint == self.endpoint else self.other_refs
            tip, ref = args[-1].split(":")
            lease = next(
                (arg for arg in args if arg.startswith("--force-with-lease=")), None
            )
            if lease and lease != f"--force-with-lease={ref}:{refs.get(ref, '')}":
                return subprocess.CompletedProcess(args, 1, "", "stale info")
            if self.behavior == "reject":
                return subprocess.CompletedProcess(
                    args, 1, "", "transport fixture diagnostic"
                )
            if self.behavior == "abort":
                raise subprocess.TimeoutExpired(args, 1)
            if tip:
                refs[ref] = tip
                if self.tracking and args[-2] == "origin":
                    git(
                        self.path,
                        self.env,
                        "update-ref",
                        f"refs/remotes/origin/{ref[11:]}",
                        tip,
                    )
            else:
                del refs[ref]
            if self.behavior == "lose-receipt":
                raise subprocess.TimeoutExpired(args, 1)
            return subprocess.CompletedProcess(args, 0, "", "")
        if "merge-base" in args and self.before_ancestry:
            self.before_ancestry()
        return subprocess.run(
            args,
            cwd=cwd,
            env=self.env,
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
        )


@pytest.fixture(params=["publish-base", "delete-branch"])
def delivery(request, repo, env, bare, tmp_path, finish_remote, capsys):
    action = request.param
    base_ref, branch_ref = "refs/heads/main", "refs/heads/feat/branch-fixture"
    old = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    (repo / "a.txt").write_text("verified base\n")
    git(repo, env, "commit", "-qam", "accepted fixture change")
    current = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    endpoint = str(tmp_path / "push-only.git")
    git(repo, env, "remote", "set-url", "--push", "origin", endpoint)
    git(repo, env, "update-ref", "refs/remotes/origin/main", old)
    fields, errors, _ = probe(repo, env, ".", "--without-issues")
    assert not errors
    common_dir, fingerprint = fields["common_dir"], fields["origin_fingerprint"]
    remote_ref = base_ref if action == "publish-base" else branch_ref
    scope = {
        "action": action,
        "checkout": str(repo),
        "common_dir": common_dir,
        "base_ref": base_ref,
        "base_tip": current,
        "flags": [],
        "origin_fingerprint": fingerprint,
        "remote_ref": remote_ref,
        "remote_tip": old,
        "release": {
            "base_tip": current,
            "verification": "fixture checks",
            "cleanup": "fixture cleanup receipt",
        },
        "finish_authority": "fixture original user request",
        "deletion_authority": None
        if action == "publish-base"
        else {
            "common_dir": common_dir,
            "origin_fingerprint": fingerprint,
            "ref": branch_ref,
            "tip": old,
            "approval": "fixture separate user approval",
        },
    }
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    path = private / f"{action}.json"
    recipient = RecordingRecipient(
        repo, env, endpoint, {base_ref: old, branch_ref: old}, tracking=True
    )

    def invoke(rewrite=False, selected_path=path):
        if rewrite or not path.exists():
            with path.open("w") as stream:
                json.dump(scope, stream)
            path.chmod(0o600)
        result = finish_remote.main([action, str(selected_path)], run=recipient)
        return result, json.loads(capsys.readouterr().out)

    return scope, path, recipient, invoke


def bash_guard(command, cwd):
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "cwd": str(cwd),
        "tool_input": {"command": command},
    }
    return subprocess.run(
        [sys.executable, "-B", str(GUARD)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        timeout=20,
    )


def test_finish_effect_is_callable_through_guard_and_confirms_exact_ref(
    delivery, repo, env, bare
):
    scope, path, recipient, invoke = delivery
    action, ref, tip = scope["action"], scope["remote_ref"], scope["remote_tip"]
    if action == "publish-base":
        expected = "remote-matches"
        refspec = f"{scope['base_tip']}:{ref}"
    else:
        expected = "deleted"
        refspec = f":{ref}"
    direct = [
        "git",
        "push",
        "--no-mirror",
        "--no-follow-tags",
        "--recurse-submodules=no",
        f"--force-with-lease={ref}:{tip}",
        "origin",
        refspec,
    ]
    assert bash_guard(shlex.join(direct), repo).returncode == 2
    documented = next(
        line.strip()
        for line in FINISH.read_text().splitlines()
        if f" {action} " in line
        and line.strip().startswith('python3 -B "$finish_remote" ')
    )
    words = shlex.split(documented)
    assert words[:4] == ["python3", "-B", "$finish_remote", action]
    command = shlex.join([*words[:2], str(REMOTE), action, str(path)])
    assert bash_guard(command, repo).returncode == 0
    remote_before = git(bare, env, "for-each-ref").stdout
    result, receipt = invoke()
    assert result == 0 and receipt["outcome"] == expected
    assert receipt["remote_ref"] == ref
    assert len(recipient.pushes) == 1
    push = recipient.pushes[0]
    assert push[:-3] == direct[1:-2] and push[-3] == "--" and push[-1] == refspec
    assert recipient.push_endpoints == [recipient.endpoint]
    if action == "publish-base":
        assert receipt["tracking_tip"] == tip
    assert recipient.observations == [ref, ref]
    assert git(bare, env, "for-each-ref").stdout == remote_before
    result, receipt = invoke()
    assert result == 0 and len(recipient.pushes) == 1
    if action == "publish-base":
        git(repo, env, "update-ref", "refs/remotes/origin/main", scope["base_tip"], tip)
        result, receipt = invoke()
        assert (
            result == 0
            and receipt["outcome"] == "verified"
            and len(recipient.pushes) == 1
        )


@pytest.mark.parametrize("behavior", ["reject", "lose-receipt", "abort"])
def test_finish_holds_or_reconciles_previous_attempt_without_replaying(
    delivery, behavior
):
    scope, _, recipient, invoke = delivery
    recipient.behavior = behavior
    result, receipt = invoke()
    assert result == 2 and receipt["outcome"] == "hold"
    assert len(recipient.pushes) == 1
    result, receipt = invoke()
    if behavior == "lose-receipt":
        assert result == 0 and receipt["outcome"] in {
            "remote-matches",
            "already-absent",
        }
    else:
        assert result == 2 and receipt["outcome"] == "hold"
    recipient.refs[scope["remote_ref"]] = scope["remote_tip"]
    result, receipt = invoke()
    assert result == 2 and receipt["outcome"] == "hold" and len(recipient.pushes) == 1


def test_finish_holds_changed_endpoint_after_remote_observation(delivery, repo, env):
    _, _, recipient, invoke = delivery
    recipient.before_observation = lambda _: git(
        repo,
        env,
        "remote",
        "set-url",
        "--push",
        "origin",
        recipient.endpoint + ".different",
    )
    result, receipt = invoke()
    assert result == 2 and receipt["outcome"] == "hold" and not recipient.pushes


@pytest.mark.parametrize("race", ["changed", "removed"])
def test_finish_transfer_requires_the_exact_observed_tip(delivery, race):
    scope, _, recipient, invoke = delivery
    ref, approved_tip = scope["remote_ref"], scope["remote_tip"]
    changed_tip = "2" * len(approved_tip)

    def change_target():
        if race == "changed":
            recipient.refs[ref] = changed_tip
        else:
            del recipient.refs[ref]

    recipient.before_transfer = change_target
    result, receipt = invoke()
    assert result == 2 and receipt["transport_exit"] == 1
    assert recipient.refs.get(ref) == (changed_tip if race == "changed" else None)
    recipient.refs[ref] = approved_tip
    result, receipt = invoke()
    assert result == 2 and receipt["outcome"] == "hold" and len(recipient.pushes) == 1


@pytest.mark.parametrize("routing", ["origin", "insteadOf", "pushInsteadOf"])
def test_finish_transfer_cannot_be_rerouted_at_launch(delivery, repo, env, routing):
    scope, _, recipient, invoke = delivery
    ref, approved_tip = scope["remote_ref"], scope["remote_tip"]
    other = recipient.endpoint + ".different"
    recipient.other_refs[ref] = approved_tip
    config = Path(scope["common_dir"]) / "config"
    original_config = config.read_bytes()

    def change_endpoint():
        if routing == "origin":
            git(repo, env, "remote", "set-url", "--push", "origin", other)
        else:
            git(repo, env, "config", f"url.{other}.{routing}", recipient.endpoint)
            git(repo, env, "config", "--add", f"url.{other}.{routing}", "./git-finish-")

    recipient.before_transfer = change_endpoint
    invoke()
    assert recipient.push_endpoints == [recipient.endpoint]
    assert recipient.other_refs[ref] == approved_tip
    assert recipient.refs.get(ref) == (
        scope["base_tip"] if scope["action"] == "publish-base" else None
    )
    config.write_bytes(original_config)
    recipient.before_transfer = None
    assert invoke()[0] == 0 and len(recipient.pushes) == 1


@pytest.mark.parametrize("delivery", ["publish-base"], indirect=True)
@pytest.mark.parametrize("appeared", [False, True])
def test_finish_explicit_creation_requires_absence_at_transfer(delivery, appeared):
    scope, _, recipient, invoke = delivery
    ref = scope["remote_ref"]
    appeared_tip = recipient.refs.pop(ref)
    scope["remote_tip"] = None
    if appeared:
        recipient.before_transfer = lambda: recipient.refs.update({ref: appeared_tip})
    result, receipt = invoke()
    assert result == (2 if appeared else 0)
    assert receipt["outcome"] == ("hold" if appeared else "remote-matches")
    assert recipient.refs[ref] == (appeared_tip if appeared else scope["base_tip"])
    assert f"--force-with-lease={ref}:" in recipient.pushes[0]


@pytest.mark.parametrize("delivery", ["publish-base"], indirect=True)
@pytest.mark.parametrize(
    "history", ["diverged", "missing", "grafted", "late-graft", "replaced"]
)
def test_finish_existing_base_requires_independent_fast_forward(
    delivery, repo, env, history
):
    scope, _, recipient, invoke = delivery
    parent = scope["remote_tip"]
    other = git(
        repo,
        env,
        "commit-tree",
        f"{parent}^{{tree}}",
        "-p",
        parent,
        "-m",
        "divergent remote commit",
    ).stdout.strip()
    if history == "missing":
        other = "2" * len(parent)
    elif history in {"grafted", "late-graft"}:
        grafts = Path(scope["common_dir"]) / "info/grafts"
        if history == "grafted":
            grafts.write_text(f"{scope['base_tip']} {other}\n")
        else:
            recipient.before_ancestry = lambda: grafts.write_text(
                f"{scope['base_tip']} {other}\n"
            )
    elif history == "replaced":
        git(repo, env, "replace", "--graft", scope["base_tip"], other)
    scope["remote_tip"] = recipient.refs[scope["remote_ref"]] = other
    result, receipt = invoke()
    assert result == 2 and receipt["outcome"] == "hold" and not recipient.pushes


@pytest.mark.parametrize("changed", ["base", "remote", "no-push", "dirty", "authority"])
def test_finish_invalid_scope_never_pushes(delivery, repo, env, changed):
    scope, _, recipient, invoke = delivery
    if changed == "base":
        git(repo, env, "commit", "-qm", "changed base", "--allow-empty")
    elif changed == "remote":
        recipient.refs[scope["remote_ref"]] = "2" * len(scope["remote_tip"])
    elif changed == "no-push":
        scope["flags"] = ["--no-push"]
    elif changed == "dirty":
        (repo / "a.txt").write_text("uncommitted edit\n")
    else:
        scope["finish_authority"] = ""
    result, receipt = invoke()
    assert result == 2 and receipt["outcome"] == "hold" and not recipient.pushes


def test_finish_keep_branch_still_allows_base_publication(delivery):
    scope, _, recipient, invoke = delivery
    scope["flags"] = ["--keep-branch"]
    result, receipt = invoke()
    if scope["action"] == "publish-base":
        assert (
            result == 0
            and receipt["outcome"] == "remote-matches"
            and len(recipient.pushes) == 1
        )
    else:
        assert result == 2 and receipt["outcome"] == "hold" and not recipient.pushes


@pytest.mark.parametrize(
    "changed", ["base-ref", "approval-ref", "approval-tip", "local-branch"]
)
@pytest.mark.parametrize("delivery", ["delete-branch"], indirect=True)
def test_finish_deletion_requires_the_separately_approved_cleaned_non_base_ref(
    delivery, repo, env, changed
):
    scope, _, recipient, invoke = delivery
    if changed == "base-ref":
        scope["remote_ref"] = scope["deletion_authority"]["ref"] = scope["base_ref"]
    elif changed == "approval-tip":
        scope["deletion_authority"]["tip"] = scope["base_tip"]
    elif changed == "approval-ref":
        scope["deletion_authority"]["ref"] += "-different"
    else:
        git(repo, env, "branch", scope["remote_ref"].removeprefix("refs/heads/"))
    result, receipt = invoke()
    assert (
        result == 2
        and receipt["outcome"] == "hold"
        and not recipient.observations
        and not recipient.pushes
    )


def test_finish_consumes_scope_even_when_no_write_is_needed(delivery):
    scope, _, recipient, invoke = delivery
    if scope["action"] == "publish-base":
        recipient.refs[scope["remote_ref"]] = scope["base_tip"]
        expected = "remote-matches"
    else:
        del recipient.refs[scope["remote_ref"]]
        expected = "already-absent"
    result, receipt = invoke()
    assert result == 0 and receipt["outcome"] == expected and not recipient.pushes
    recipient.refs[scope["remote_ref"]] = scope["remote_tip"]
    result, receipt = invoke()
    assert result == 2 and receipt["outcome"] == "hold" and not recipient.pushes


@pytest.mark.parametrize("marker_type", ["symlink", "unrelated", "changed-scope"])
def test_finish_attempt_marker_binds_private_scope_without_overwriting_other_files(
    delivery, tmp_path, marker_type
):
    scope, path, recipient, invoke = delivery
    marker = path.with_name(path.name + ".started")
    protected = tmp_path / "protected"
    protected.write_text("unrelated fixture content\n")
    if marker_type == "symlink":
        marker.symlink_to(protected)
    elif marker_type == "unrelated":
        marker.write_text("unrelated marker\n")
        marker.chmod(0o600)
    else:
        recipient.behavior = "abort"
        assert invoke()[0] == 2
        scope["finish_authority"] += " changed"
    original = marker.read_bytes()
    push_count = len(recipient.pushes)
    result, receipt = invoke(rewrite=marker_type == "changed-scope")
    assert (
        result == 2
        and receipt["outcome"] == "hold"
        and len(recipient.pushes) == push_count
    )
    assert marker.read_bytes() == original
    assert protected.read_text() == "unrelated fixture content\n"


def test_finish_cli_uses_exact_local_push_endpoint_for_reconciliation(
    delivery, repo, env, tmp_path
):
    scope, path, recipient, _ = delivery
    push_endpoint = Path(recipient.endpoint)
    git(tmp_path, env, "init", "-q", "--bare", "-b", "main", str(push_endpoint))
    alias = "file:///unused-fixture-alias.git"
    git(repo, env, "remote", "set-url", "--push", "origin", alias)
    git(repo, env, "config", f"url.{push_endpoint}.insteadOf", alias)
    if scope["action"] == "publish-base":
        git(
            push_endpoint,
            env,
            "fetch",
            "-q",
            "--no-write-fetch-head",
            str(repo),
            "refs/heads/main:refs/heads/main",
        )
        expected = "remote-matches"
    else:
        expected = "already-absent"
    path.write_text(json.dumps(scope))
    path.chmod(0o600)
    shim = tmp_path / "git-wrapper"
    shim.mkdir()
    exe = shim / "git"
    exe.write_text(
        '#!/bin/sh\nfor arg in "$@"; do [ "$arg" != push ] || exit 67; done\nexec /usr/bin/git "$@"\n'
    )
    exe.chmod(0o700)
    cmd = [sys.executable, "-B", str(REMOTE), scope["action"], str(path)]
    result = subprocess.run(
        cmd,
        cwd=repo,
        input="",
        text=True,
        capture_output=True,
        timeout=20,
        env={**env, "PATH": f"{shim}:{env['PATH']}", "GIT_ALLOW_PROTOCOL": "file"},
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert json.loads(result.stdout)["outcome"] == expected


def commit_command(repo, env, *args, payload=None):
    return subprocess.run(
        [sys.executable, "-B", str(COMMIT), args[0], str(repo), *args[1:]],
        env=env,
        capture_output=True,
        text=True,
        input=payload,
        check=False,
    )


def test_seal_rejects_unrelated_or_half_selected_rename(repo, env):
    git(repo, env, "mv", "a.txt", "b.txt")
    for selected in (["b.txt"], ["a.txt", "b.txt", "unrelated.txt"]):
        result = commit_command(repo, env, "seal", "--", *selected)
        assert result.returncode == 2 and "paths" in result.stderr
    result = commit_command(repo, env, "seal", "--", "b.txt", "a.txt")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["paths"] == ["a.txt", "b.txt"]


def test_seal_cannot_hide_unapproved_gitlink_with_repository_config(repo, env):
    tip = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(repo, env, "config", "diff.ignoreSubmodules", "all")
    git(repo, env, "update-index", "--add", "--cacheinfo", f"160000,{tip},unapproved")
    (repo / "a.txt").write_text("approved path\n")
    git(repo, env, "add", "a.txt")
    result = commit_command(repo, env, "seal", "--", "a.txt")
    assert result.returncode == 2 and "paths" in result.stderr


@pytest.mark.parametrize(
    "name", ["repo", "test\rrepo", "test\nrepo\n", os.fsdecode(b"test-\xff")]
)
def test_seal_and_apply_hold_in_progress_merge(tmp_path, env, name):
    repo = init(tmp_path / name, env)
    git(repo, env, "checkout", "-qb", "topic")
    (repo / "a.txt").write_text("topic\n")
    git(repo, env, "commit", "-qam", "topic")
    git(repo, env, "checkout", "-q", "main")
    git(repo, env, "merge", "--no-ff", "--no-commit", "topic")
    marker = repo / ".git/MERGE_HEAD"
    pending = tmp_path / "pending-merge"
    marker.rename(pending)
    approved = commit_command(repo, env, "seal", "--", "a.txt")
    assert approved.returncode == 0, approved.stderr
    assert json.loads(approved.stdout)["root"] == str(repo)
    pending.rename(marker)

    refs = git(repo, env, "show-ref").stdout
    index = (repo / ".git/index").read_bytes()
    payload = json.dumps(
        {"seal": json.loads(approved.stdout), "message": "fix(git): approved change"}
    )
    applied = commit_command(repo, env, "apply", payload=payload)
    assert git(repo, env, "show-ref").stdout == refs
    assert (repo / ".git/index").read_bytes() == index
    assert marker.exists()
    assert applied.returncode == 2 and "MERGE_HEAD" in applied.stderr
    result = commit_command(repo, env, "seal", "--", "a.txt")
    assert result.returncode == 2 and "MERGE_HEAD" in result.stderr


def test_sealed_commit_stops_on_staged_byte_change_and_recovers_hook_failure(
    repo, env, tmp_path
):
    def seal():
        result = commit_command(repo, env, "seal", "--", "a.txt")
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    def commit(receipt):
        payload = json.dumps(
            {"seal": receipt, "message": "fix(git): test real hooks\n\nFixture."}
        )
        return commit_command(repo, env, "apply", payload=payload)

    hooks = tmp_path / "hooks"
    hooks.mkdir()
    hook = hooks / "pre-commit"
    hook.write_text("#!/bin/sh\necho 'fixture hook rejected commit' >&2\nexit 1\n")
    hook.chmod(0o755)
    git(repo, env, "config", "core.hooksPath", str(hooks))
    (repo / "a.txt").write_text("selected bytes\n")
    git(repo, env, "add", "a.txt")
    stale = seal()
    (repo / "a.txt").write_text("changed bytes\n")
    git(repo, env, "add", "a.txt")
    assert "staged" in commit(stale).stderr
    receipt = seal()
    before = git(repo, env, "show-ref").stdout
    failed = commit(receipt)
    assert failed.returncode == 1 and "fixture hook rejected commit" in failed.stderr
    assert git(repo, env, "show-ref").stdout == before
    assert seal() == receipt
    hook.write_text("#!/bin/sh\necho 'fixture hook checked commit' >&2\n")
    fixed = commit(seal())
    assert fixed.returncode == 0, fixed.stderr
    assert "fixture hook checked commit" in fixed.stderr
    assert json.loads(fixed.stdout)["paths"] == ["a.txt"]
    assert git(repo, env, "status", "--porcelain").stdout == ""


def test_seal_holds_when_a_tag_would_supply_an_unborn_head(repo, env):
    actual = git(repo, env, "rev-parse", "HEAD").stdout.strip()
    git(repo, env, "tag", "HEAD", actual)
    git(repo, env, "symbolic-ref", "HEAD", "refs/heads/new-branch")
    (repo / "initial").write_text("initial\n")
    git(repo, env, "add", "--", "initial")

    before = git(repo, env, "show-ref").stdout
    result = commit_command(repo, env, "seal", "--", "initial")
    assert result.returncode == 2 and "HEAD is ambiguous" in result.stderr
    assert git(repo, env, "show-ref").stdout == before


def test_sealed_commit_accepts_an_initial_commit(tmp_path, env):
    git(tmp_path, env, "init", "-qb", "main")
    (tmp_path / "initial").write_text("initial\n")
    git(tmp_path, env, "add", "--", "initial")
    result = commit_command(tmp_path, env, "seal", "--", "initial")
    assert result.returncode == 0, result.stderr
    payload = json.dumps(
        {"seal": json.loads(result.stdout), "message": "feat(repo): start\n\nFixture."}
    )
    result = commit_command(tmp_path, env, "apply", payload=payload)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["paths"] == ["initial"]


@pytest.mark.parametrize(
    "mode", ["missing", "unsupported", "unsupported-mode", "no-remote", "configured"]
)
def test_beads_store_diagnostics_remain_separate_from_git_and_mutations(
    repo, env, tmp_path, mode
):
    fake = tmp_path / "fakebin"
    fake.mkdir()
    shim = fake / "bd"
    shim.write_text("""#!/usr/bin/python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
assert args[:2] == ["-C", os.environ["FIXTURE_REPO"]]
assert args[2:4] == ["--readonly", "--sandbox"]
assert args[-1] == "--json"
command = " ".join(args[4:-1])
with open(os.environ["FIXTURE_OBSERVATIONS"], "a") as out:
    out.write(command + "\\n")
mode = os.environ["FIXTURE_MODE"]
if mode == "missing":
    assert command == "where"
    print(json.dumps({"error": "no database", "schema_version": 1}))
    sys.exit(1)
root = Path(args[1]) / ".beads"
backend = "sqlite" if mode == "unsupported" else "dolt"
engine_mode = "unsupported-engine" if mode == "unsupported-mode" else "embedded"
data = str(root / "dolt")
records = {
    "where": {"path": str(root), "database_path": data, "prefix": "fixture", "schema_version": 1},
    "dolt status": {"mode": engine_mode, "data_dir": data, "data_dir_exists": True, "server_running": True, "schema_version": 1},
    "dolt show": {"backend": backend, "data_dir": data, "database": "fixture", "embedded": engine_mode == "embedded", "schema_version": 1},
    "dolt remote list": [{"name": "fixture", "url": "https://example.invalid/data?marker=private-value"}]
        if mode == "configured" else [],
}
print(json.dumps(records[command]))
""")
    shim.chmod(0o755)
    observations = tmp_path / "observations"
    result = subprocess.run(
        [sys.executable, "-B", str(BEADS), str(repo)],
        text=True,
        capture_output=True,
        env={
            **env,
            "PATH": f"{fake}:/usr/bin:/bin",
            "FIXTURE_REPO": str(repo),
            "FIXTURE_MODE": mode,
            "FIXTURE_OBSERVATIONS": str(observations),
        },
    )
    if mode == "configured":
        assert result.returncode == 0
        report = json.loads(result.stdout)
        assert report["status"] == "ready" and report["remotes"][0]["name"] == "fixture"
        assert "private-value" not in result.stdout + result.stderr
    else:
        assert result.returncode == 2
        assert json.loads(result.stdout)["status"] == "hold"
    observed = observations.read_text().splitlines()
    assert observed[0] == "where"
    assert all(
        command in {"where", "dolt status", "dolt show", "dolt remote list"}
        for command in observed
    )
    assert ("dolt remote list" in observed) is (mode in {"no-remote", "configured"})
