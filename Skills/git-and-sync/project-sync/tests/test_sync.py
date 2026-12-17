"""Tests for the shared repo-sync core (Skills/git-and-sync/project-sync/lib/sync.py).

Pure parsing + classification logic is tested directly; the subprocess-backed
``diagnose_repo`` is tested with an injected fake runner so no real git is touched.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from sync import (
    RepoStatus,
    classify,
    diagnose_repo,
    parse_ahead_behind,
    parse_find_output,
    parse_status_porcelain,
    status_to_dict,
)

SYNC = Path(__file__).resolve().parents[1] / "lib/sync.py"


# --- parse_status_porcelain ------------------------------------------------


def test_porcelain_empty_means_clean():
    assert parse_status_porcelain("") == []
    assert parse_status_porcelain("\n") == []


def test_porcelain_lists_changed_files():
    out = " M src/app.py\n?? new.txt\nA  staged.py\n"
    assert parse_status_porcelain(out) == ["src/app.py", "new.txt", "staged.py"]


# --- parse_ahead_behind ----------------------------------------------------


def test_ahead_behind_parses_left_right_count():
    # `git rev-list --left-right --count @{u}...HEAD` => "<behind>\t<ahead>"
    assert parse_ahead_behind("0\t0\n") == (0, 0)
    assert parse_ahead_behind("3\t2\n") == (3, 2)


def test_ahead_behind_handles_spaces():
    assert parse_ahead_behind("1   4") == (1, 4)


# --- classify (the decision heart) -----------------------------------------


def test_classify_no_remote_takes_priority():
    assert classify(has_remote=False, dirty=True, ahead=5, behind=5) == "no_remote"


def test_classify_dirty_before_divergence():
    assert classify(has_remote=True, dirty=True, ahead=1, behind=1) == "dirty"


def test_classify_diverged():
    assert classify(has_remote=True, dirty=False, ahead=2, behind=3) == "diverged"


def test_classify_ahead_only():
    assert classify(has_remote=True, dirty=False, ahead=2, behind=0) == "ahead"


def test_classify_behind_only():
    assert classify(has_remote=True, dirty=False, ahead=0, behind=4) == "behind"


def test_classify_up_to_date():
    assert classify(has_remote=True, dirty=False, ahead=0, behind=0) == "up_to_date"


# --- diagnose_repo with an injected fake runner ----------------------------


class _FakeResult:
    def __init__(self, stdout: str = "", returncode: int = 0):
        self.stdout = stdout
        self.returncode = returncode


def _make_runner(responses):
    """Supply Git facts by command family for the pure diagnostic cases."""
    fixture_tip = "a" * 40
    defaults = {
        "git rev-parse --show-toplevel": "/repo\n",
        "git rev-parse --absolute-git-dir": "/repo/.git\n",
        "git rev-parse --path-format=absolute": "/repo/.git\n",
        "git show-ref --verify": f"{fixture_tip}\n",
        "git cat-file -t": "commit\n",
        "git remote get-url": "https://github.com/acme/fixture\n",
    }

    def run(cmd, cwd=None):  # noqa: ARG001
        args = cmd[3:]
        if args[:2] == ["-c", "core.fsmonitor=false"]:
            args = args[2:]
        if args[0] == "symbolic-ref" and args[-1] != "HEAD":
            return _FakeResult(returncode=1)
        if args[0] == "for-each-ref":
            return _FakeResult(
                f"{args[-1]}\0origin\0refs/heads/main\0refs/remotes/origin/main\n"
            )
        key = " ".join([cmd[0], *args[:2]])
        return responses.get(key, _FakeResult(defaults.get(key, "")))

    return run


def test_diagnose_clean_repo_up_to_date():
    run = _make_runner(
        {
            "git symbolic-ref --quiet": _FakeResult("refs/heads/main\n"),
            "git remote": _FakeResult("origin\n"),
            "git status --porcelain=v1": _FakeResult(""),
            "git rev-list --left-right": _FakeResult("0\t0\n"),
        }
    )
    st = diagnose_repo("/repo", run=run)
    assert isinstance(st, RepoStatus)
    assert st.state == "up_to_date"
    assert st.has_remote is True
    assert st.dirty_files == []
    assert st.branch == "main"


def test_diagnose_dirty_repo():
    run = _make_runner(
        {
            "git symbolic-ref --quiet": _FakeResult("refs/heads/dev\n"),
            "git remote": _FakeResult("origin\n"),
            "git status --porcelain=v1": _FakeResult(" M a.py\n"),
            "git rev-list --left-right": _FakeResult("0\t0\n"),
        }
    )
    st = diagnose_repo("/repo", run=run)
    assert st.state == "dirty"
    assert st.dirty_files == ["a.py"]


def test_diagnose_no_remote_skips_ahead_behind():
    run = _make_runner(
        {
            "git symbolic-ref --quiet": _FakeResult("refs/heads/main\n"),
            "git remote": _FakeResult("\n"),
            "git status --porcelain=v1": _FakeResult(""),
        }
    )
    st = diagnose_repo("/repo", run=run)
    assert st.has_remote is False
    assert st.state == "no_remote"
    assert st.ahead == 0 and st.behind == 0


# --- parse_find_output (projects-sync discovery) ---------------------------


def test_find_output_strips_git_suffix_and_sorts():
    out = "/home/u/b/.git\n/home/u/a/.git\n"
    assert parse_find_output(out) == ["/home/u/a", "/home/u/b"]


def test_find_output_ignores_blank_and_non_git_lines():
    out = "\n/home/u/proj/.git\nfind: permission denied\n"
    assert parse_find_output(out) == ["/home/u/proj"]


def test_find_output_dedups():
    out = "/x/.git\n/x/.git\n"
    assert parse_find_output(out) == ["/x"]


# --- status_to_dict (CLI serialization) ------------------------------------


def test_status_to_dict_adds_derived_dirty_flag():
    st = RepoStatus(
        path="/r",
        branch="main",
        has_remote=True,
        dirty_files=["a.py"],
        ahead=1,
        behind=0,
        state="dirty",
    )
    d = status_to_dict(st)
    assert d["dirty"] is True
    assert d["dirty_files"] == ["a.py"]
    assert d["state"] == "dirty"
    assert d["branch"] == "main"


def git(path, *args):
    return subprocess.run(
        ["git", *args], cwd=path, text=True, capture_output=True, check=True
    )


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    for key in git(tmp_path, "rev-parse", "--local-env-vars").stdout.splitlines():
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for identity in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{identity}_NAME", "Fixture")
        monkeypatch.setenv(f"GIT_{identity}_EMAIL", "fixture@example.invalid")
    root = tmp_path / "checkout"
    root.mkdir()
    git(root, "init", "-qb", "main")
    (root / "a").write_text("checkout\n")
    (root / ".gitignore").write_text(
        "*.ignored\nartifacts/*\n!artifacts/keep\ntracked*\n"
    )
    (root / "tracked").write_text("tracked despite ignore pattern\n")
    git(root, "add", "--", "a", ".gitignore")
    git(root, "add", "-f", "--", "tracked")
    git(root, "commit", "-qm", "fixture")
    return root


def sync_cli(*args, env=None):
    result = subprocess.run(
        [sys.executable, "-B", str(SYNC), *map(str, args)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    return result.returncode, json.loads(result.stdout)


@pytest.mark.parametrize(
    "kind",
    [
        "missing",
        "nested",
        "detached",
        "untracked-origin",
        "wrong-origin",
        "broken-tracking",
    ],
)
def test_diagnose_fails_closed_for_unverified_identity_or_tracking(
    checkout, tmp_path, kind
):
    path = checkout
    if kind == "missing":
        path = tmp_path
    elif kind == "nested":
        path = checkout / "nested"
        path.mkdir()
    elif kind == "detached":
        git(checkout, "checkout", "-q", "--detach")
    else:
        git(checkout, "remote", "add", "origin", "https://github.com/acme/fixture")
        if kind == "wrong-origin":
            git(
                checkout,
                "remote",
                "set-url",
                "--push",
                "origin",
                "git@github.com:someone/other.git",
            )
        elif kind == "broken-tracking":
            git(checkout, "config", "branch.main.remote", "origin")
            git(checkout, "config", "branch.main.merge", "refs/heads/gone")
    code, report = sync_cli("diagnose", path)
    assert code == 2 and report["state"] == "blocked" and report["error"]


def test_report_uses_explicit_repo_and_keeps_index_refs_and_files(checkout, tmp_path):
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(checkout), str(other))
    git(checkout, "remote", "add", "origin", "https://github.com/Acme/Fixture.git")
    git(
        checkout,
        "remote",
        "set-url",
        "--push",
        "origin",
        "git@github.com:acme/fixture.git",
    )
    tip = git(checkout, "rev-parse", "HEAD").stdout.strip()
    git(checkout, "update-ref", "refs/remotes/origin/main", tip)
    git(checkout, "branch", "--set-upstream-to=origin/main")
    (checkout / "a").write_text("ahead\n")
    git(checkout, "commit", "-qam", "ahead")
    before = (
        (checkout / ".git/index").read_bytes(),
        git(checkout, "show-ref").stdout,
        (checkout / "a").read_bytes(),
    )
    redirected = {
        **os.environ,
        "GIT_DIR": str(other / ".git"),
        "GIT_WORK_TREE": str(other),
        "GIT_INDEX_FILE": str(other / ".git/index"),
    }
    code, report = sync_cli("diagnose", checkout, env=redirected)
    assert code == 0 and report["state"] == "ahead" and report["ahead"] == 1
    assert report["path"] == str(checkout)
    assert report["origin"] == "acme/fixture" and report["tracking_tip"] == tip
    assert (
        (checkout / ".git/index").read_bytes(),
        git(checkout, "show-ref").stdout,
        (checkout / "a").read_bytes(),
    ) == before


def test_ignore_only_artifact_check_fails_for_tracked_unignored_and_symlink_paths(
    checkout,
):
    (checkout / "a.ignored").write_text("ignored")
    (checkout / "alias.ignored").symlink_to(checkout / "a")
    artifacts = checkout / "artifacts"
    artifacts.mkdir()
    (artifacts / "keep").write_text("unignored")
    assert sync_cli("artifact", checkout, "a.ignored")[0] == 0
    for unsafe in (
        "tracked",
        "a",
        "alias.ignored",
        "artifacts",
        "../checkout/a.ignored",
    ):
        code, report = sync_cli("artifact", checkout, unsafe)
        assert code == 2 and report["state"] == "blocked"


def test_discovery_error_is_visible_and_independent_diagnosis_still_runs(checkout):
    # A fixture runner mimics a partial discovery result without invoking SSH.
    from sync import SyncError, discover_remote_repos

    def failed_discovery(cmd, cwd):
        return subprocess.CompletedProcess(cmd, 1, "/one/.git\n", "fixture failure")

    with pytest.raises(SyncError, match="discovery"):
        discover_remote_repos("gpu-1", "/repos", run=failed_discovery)
    assert diagnose_repo(str(checkout)).state == "no_remote"


def test_push_holds_when_origin_changes_during_remote_observation(checkout):
    from sync import SyncError, _run, push

    git(checkout, "remote", "add", "origin", "https://github.com/acme/fixture")
    tip = git(checkout, "rev-parse", "HEAD").stdout.strip()
    git(checkout, "update-ref", "refs/remotes/origin/main", tip)
    git(checkout, "branch", "--set-upstream-to=origin/main")
    (checkout / "a").write_text("ahead\n")
    git(checkout, "commit", "-qam", "ahead")
    report = status_to_dict(diagnose_repo(str(checkout)))
    transfers = []

    def run(cmd, cwd):
        if "ls-remote" in cmd:
            git(
                checkout,
                "remote",
                "set-url",
                "origin",
                "https://github.com/acme/replacement",
            )
            return subprocess.CompletedProcess(cmd, 0, f"{tip}\trefs/heads/main\n", "")
        if "push" in cmd:
            transfers.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return _run(cmd, cwd)

    with pytest.raises(SyncError, match="changed"):
        push(str(checkout), expected=report, run=run)
    assert transfers == []


def test_fetch_uses_exact_checked_out_branch_and_upstream(checkout):
    from sync import _run, fetch

    git(checkout, "remote", "add", "origin", "https://github.com/acme/fixture")
    head = git(checkout, "rev-parse", "HEAD").stdout.strip()
    git(checkout, "update-ref", "refs/remotes/origin/main", head)
    git(checkout, "update-ref", "refs/remotes/origin/feature", head)
    git(checkout, "branch", "--set-upstream-to=origin/main")
    branch = "main\u00a0"
    git(checkout, "checkout", "-qb", branch, "--track", "origin/feature")
    (checkout / "a").write_text("different tip\n")
    git(checkout, "commit", "-qam", "different tip")
    git(
        checkout,
        "update-ref",
        "refs/remotes/origin/main",
        git(checkout, "rev-parse", "HEAD").stdout.strip(),
    )
    transfers = []

    def run(cmd, cwd):
        if cmd[1] == "fetch":
            transfers.append(cmd[-1])
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return _run(cmd, cwd)

    status = diagnose_repo(str(checkout))
    assert status.branch == branch and status.state == "ahead"
    assert status.remote_ref == "refs/heads/feature"
    assert status.tracking_ref == "refs/remotes/origin/feature"
    result = fetch(str(checkout), expected=status_to_dict(status), run=run)
    assert result.returncode == 0
    assert transfers == ["+refs/heads/feature:refs/remotes/origin/feature"]


def test_report_uses_exact_branch_and_tracking_refs_despite_tags(checkout):
    git(checkout, "remote", "add", "origin", "https://github.com/acme/fixture")
    initial = git(checkout, "rev-parse", "HEAD").stdout.strip()
    git(checkout, "update-ref", "refs/remotes/origin/main", initial)
    git(checkout, "branch", "--set-upstream-to=origin/main")
    (checkout / "a").write_text("different tip\n")
    git(checkout, "commit", "-qam", "different tip")
    head = git(checkout, "rev-parse", "HEAD").stdout.strip()
    git(checkout, "tag", "main", head)
    git(checkout, "tag", "refs/remotes/origin/main", head)

    status = diagnose_repo(str(checkout))
    assert status.branch == "main"
    assert status.tracking_tip == initial
    assert status.head == head and status.state == "ahead"


def test_action_refuses_a_report_from_another_checkout(checkout, tmp_path):
    from sync import SyncError, create_github_remote_and_push

    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(checkout), str(other))
    git(other, "remote", "remove", "origin")
    report = status_to_dict(diagnose_repo(str(checkout)))
    with pytest.raises(SyncError, match="changed"):
        create_github_remote_and_push(
            str(other), expected=report, repository="acme/fixture"
        )


@pytest.mark.parametrize("action", ["fetch", "pull"])
def test_fetch_and_pull_leave_ancillary_configured_refs_intact(
    checkout, tmp_path, monkeypatch, action
):
    from sync import _run, fast_forward_pull, fetch

    # Keep the effective URL check synthetic, while Git uses the real local transport
    # and repository fetch refspecs. The fixture cannot use any network protocol.
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    tracked_dir = checkout / "tracked-dir"
    tracked_dir.mkdir()
    tracked_child = tracked_dir / "a"
    tracked_child.write_text("old tracked entry\n")
    git(checkout, "add", "-f", "--", "tracked-dir/a")
    git(checkout, "commit", "-qm", "tracked directory")
    origin = tmp_path / "origin.git"
    git(tmp_path, "clone", "-q", "--bare", str(checkout), str(origin))
    url = "https://github.com/acme/fixture"
    git(checkout, "remote", "add", "origin", url)
    git(checkout, "config", f"url.{origin}.insteadOf", url)
    old = git(checkout, "rev-parse", "HEAD").stdout.strip()
    git(checkout, "update-ref", "refs/remotes/origin/main", old)
    git(checkout, "branch", "--set-upstream-to=origin/main")
    git(checkout, "branch", "unrelated")
    git(
        checkout,
        "config",
        "--add",
        "remote.origin.fetch",
        "+refs/heads/main:refs/heads/unrelated",
    )
    (checkout / "a").write_text("new origin content\n")
    tracked_child.unlink()
    tracked_dir.rmdir()
    tracked_dir.write_text("new tracked file\n")
    git(checkout, "add", "-f", "-A", "--", "tracked-dir")
    git(checkout, "commit", "-qam", "new origin content")
    new = git(checkout, "rev-parse", "HEAD").stdout.strip()
    git(
        origin,
        "fetch",
        "-q",
        "--no-write-fetch-head",
        str(checkout),
        "main:refs/heads/main",
    )
    git(checkout, "reset", "--hard", old)
    if action == "pull":
        git(checkout, "update-ref", "refs/remotes/origin/main", new)
    unrelated_artifact = checkout / "saved.ignored"
    unrelated_artifact.write_bytes(b"keep local data\n")

    def run(cmd, cwd):
        if "get-url" in cmd:
            return subprocess.CompletedProcess(cmd, 0, url + "\n", "")
        return _run(cmd, cwd)

    expected = status_to_dict(diagnose_repo(str(checkout), run=run))
    transfer = fetch if action == "fetch" else fast_forward_pull
    result = transfer(str(checkout), expected=expected, run=run)
    assert result.returncode == 0, result.stderr
    assert git(checkout, "rev-parse", "refs/remotes/origin/main").stdout.strip() == new
    assert git(checkout, "rev-parse", "refs/heads/unrelated").stdout.strip() == old
    assert git(checkout, "rev-parse", "HEAD").stdout.strip() == (
        new if action == "pull" else old
    )
    assert unrelated_artifact.read_bytes() == b"keep local data\n"
    if action == "pull":
        assert tracked_dir.read_text() == "new tracked file\n"
    else:
        assert tracked_child.read_text() == "old tracked entry\n"


@pytest.mark.parametrize(
    "local,incoming",
    [
        ("payload.ignored", "payload.ignored"),
        ("payload.ignored", "payload.ignored/nested"),
        ("payload.ignored/nested", "payload.ignored"),
        ("payload.ignored/keep", "payload.ignored/incoming"),
        ("payload\nold.ignored", "payload\nold.ignored"),
        ("dangling.ignored", "dangling.ignored/nested"),
        ("late.ignored", "late.ignored"),
        ("empty.ignored", "empty.ignored"),
    ],
)
def test_pull_preserves_ignored_paths(checkout, tmp_path, monkeypatch, local, incoming):
    from sync import SyncError, _run, fast_forward_pull

    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    git(checkout, "branch", "-m", "test=bar")
    old = git(checkout, "rev-parse", "HEAD").stdout.strip()
    destination = checkout / incoming
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("incoming data\n")
    git(checkout, "add", "-f", "--", incoming)
    git(checkout, "commit", "-qm", "incoming data")
    new = git(checkout, "rev-parse", "HEAD").stdout.strip()
    bare = tmp_path / "origin.git"
    git(tmp_path, "clone", "-q", "--bare", str(checkout), str(bare))
    git(checkout, "reset", "--hard", old)
    url = "https://github.com/acme/fixture"
    git(checkout, "remote", "add", "origin", url)
    git(checkout, "config", f"url.{bare}.insteadOf", url)
    git(checkout, "config", "branch.test=bar.mergeOptions", "--overwrite-ignore")
    git(checkout, "update-ref", "refs/remotes/origin/test=bar", new)
    git(checkout, "branch", "--set-upstream-to=origin/test=bar")
    artifact = checkout / local
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact_bytes = b"unpublished data\n"
    if local == "dangling.ignored":
        artifact.symlink_to("missing-local-artifact")
    elif local == "empty.ignored":
        artifact.mkdir()
    elif local != "late.ignored":
        artifact.write_bytes(artifact_bytes)

    def run(cmd, cwd):
        if "get-url" in cmd:
            return subprocess.CompletedProcess(cmd, 0, url + "\n", "")
        if "pull" in cmd and local == "late.ignored":
            artifact.write_bytes(artifact_bytes)
        return _run(cmd, cwd)

    expected = status_to_dict(diagnose_repo(str(checkout), run=run))
    assert expected["state"] == "behind"
    if local == "payload.ignored/keep":
        result = fast_forward_pull(str(checkout), expected=expected, run=run)
        assert result.returncode == 0, result.stderr
        assert git(checkout, "rev-parse", "HEAD").stdout.strip() == new
    elif local == "late.ignored":
        result = fast_forward_pull(str(checkout), expected=expected, run=run)
        assert result.returncode != 0
        assert git(checkout, "rev-parse", "HEAD").stdout.strip() == old
    else:
        before = (checkout / ".git/index").read_bytes()
        with pytest.raises(SyncError, match="untracked"):
            fast_forward_pull(str(checkout), expected=expected, run=run)
        assert git(checkout, "rev-parse", "HEAD").stdout.strip() == old
        assert not (checkout / ".git/FETCH_HEAD").exists()
        assert (checkout / ".git/index").read_bytes() == before
    if artifact.is_symlink():
        assert os.readlink(artifact) == "missing-local-artifact"
    elif local == "empty.ignored":
        assert artifact.is_dir() and not list(artifact.iterdir())
    else:
        assert artifact.read_bytes() == artifact_bytes


def test_fetch_holds_symbolic_tracking_destination_even_when_the_tip_matches(
    checkout, tmp_path, monkeypatch
):
    from sync import SyncError, _run, fetch

    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    origin = tmp_path / "origin.git"
    git(tmp_path, "clone", "-q", "--bare", str(checkout), str(origin))
    url = "https://github.com/acme/fixture"
    git(checkout, "remote", "add", "origin", url)
    git(checkout, "config", f"url.{origin}.insteadOf", url)
    old = git(checkout, "rev-parse", "HEAD").stdout.strip()
    git(checkout, "update-ref", "refs/remotes/origin/main", old)
    git(checkout, "branch", "--set-upstream-to=origin/main")
    git(checkout, "branch", "unrelated")
    (checkout / "a").write_text("new origin content\n")
    git(checkout, "commit", "-qam", "new origin content")
    git(
        origin,
        "fetch",
        "-q",
        "--no-write-fetch-head",
        str(checkout),
        "refs/heads/main:refs/heads/main",
    )
    git(checkout, "reset", "--hard", old)

    def run(cmd, cwd):
        if "get-url" in cmd:
            return subprocess.CompletedProcess(cmd, 0, url + "\n", "")
        return _run(cmd, cwd)

    expected = status_to_dict(diagnose_repo(str(checkout), run=run))
    git(checkout, "symbolic-ref", "refs/remotes/origin/main", "refs/heads/unrelated")
    with pytest.raises(SyncError, match="symbolic"):
        fetch(str(checkout), expected=expected, run=run)
    assert git(checkout, "rev-parse", "refs/heads/unrelated").stdout.strip() == old


@pytest.mark.parametrize("flag", ["assume-unchanged", "skip-worktree"])
def test_diagnose_holds_when_index_can_hide_tracked_work(checkout, flag):
    git(checkout, "remote", "add", "origin", "https://github.com/acme/fixture")
    tip = git(checkout, "rev-parse", "HEAD").stdout.strip()
    git(checkout, "update-ref", "refs/remotes/origin/main", tip)
    git(checkout, "branch", "--set-upstream-to=origin/main")
    git(checkout, "update-index", f"--{flag}", "a")
    (checkout / "a").write_text("hidden local edit\n")
    before = (checkout / ".git/index").read_bytes()
    code, report = sync_cli("diagnose", checkout)
    assert code == 2 and report["state"] == "blocked" and flag in report["error"]
    assert (checkout / ".git/index").read_bytes() == before
    assert (checkout / "a").read_text() == "hidden local edit\n"


def test_report_preserves_literal_cr_lf_and_non_utf8_filename_bytes(checkout):
    name = b"literal\rnot-lf\nnon-utf8-\xff"
    (checkout / os.fsdecode(name)).write_text("new file\n")
    code, report = sync_cli("diagnose", checkout)
    assert code == 0
    assert [os.fsencode(path) for path in report["dirty_files"]] == [name]


@pytest.mark.parametrize("dry_run", [False, True])
@pytest.mark.parametrize(
    "kind",
    [
        "tracked",
        "symlink",
        "directory",
        "contents",
        "nested-repo",
        "substitute-target",
        "ignored",
        "ignored-contents",
        "ignored-nested",
    ],
)
def test_artifact_transfer_requires_verified_ignored_receiving_target(
    checkout, tmp_path, dry_run, kind
):
    from sync import SyncError, _run, rsync_artifacts

    receiver = tmp_path / "receiver"
    git(tmp_path, "clone", "-q", str(checkout), str(receiver))
    artifact = "data.ignored"
    source = checkout / artifact
    destination = receiver / "copy.ignored"
    if kind == "tracked":
        destination = receiver / "tracked-new"
    elif kind in {"directory", "contents", "ignored-contents", "ignored-nested"}:
        destination.mkdir()
    elif kind == "nested-repo":
        destination = destination / "nested/a"
        destination.parent.mkdir(parents=True)
    if kind in {"contents", "ignored-contents"}:
        artifact += "/"
    if kind in {"contents", "ignored-contents", "ignored-nested"}:
        source.mkdir()
        (source / "other.ignored").write_text("fixture source contents\n")
    else:
        source.write_text("fixture artifact\n")
    transfers = []
    substitute_target = False

    def run(cmd, cwd):
        if cmd[0] == "rsync":
            transfers.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "", "")
        if cmd[0] == "ssh":
            # Run only the expected local inspection, never SSH itself.
            observed = _run(["sh", "-c", cmd[-1]], str(receiver))
            if substitute_target and observed.returncode == 0:
                receipt = json.loads(observed.stdout)
                receipt["target"] = str(receiver / "unexpected.ignored")
                observed.stdout = json.dumps(receipt)
            return observed
        return _run(cmd, cwd)

    args = (str(checkout), artifact, "fixture-host", str(destination))
    options = {
        "destination_root": str(receiver),
        "destination_engine": str(SYNC),
        "dry_run": dry_run,
        "run": run,
    }
    if not dry_run:
        preview, approved = rsync_artifacts(*args, **(options | {"dry_run": True}))
        assert preview.returncode == 0
        transfers.clear()
        options["expected_receiver"] = approved

    tracked = {
        "tracked": destination,
        "directory": destination / artifact,
        "contents": destination / "tracked",
    }
    if kind in tracked:
        tracked[kind].write_text("tracked receiver content\n")
        git(receiver, "add", "-f", "--", str(tracked[kind]))
    elif kind == "symlink":
        destination.symlink_to(receiver / "tracked")
    elif kind == "nested-repo":
        git(receiver, "clone", "-q", str(checkout), str(destination.parent))
    substitute_target = kind == "substitute-target"

    if kind.startswith("ignored"):
        outcome, report = rsync_artifacts(*args, **options)
        assert outcome.returncode == 0 and len(transfers) == 1
        target = destination / source.name if kind == "ignored-nested" else destination
        suffix = "/" if source.is_dir() else ""
        assert report["target"] == str(target)
        assert transfers[0][-1] == f"fixture-host:{target}{suffix}"
        assert ("--dry-run" in transfers[0]) is dry_run
    else:
        with pytest.raises(SyncError, match="[Rr]eceiv"):
            rsync_artifacts(*args, **options)
        assert transfers == []
    assert (receiver / "tracked").read_text() == "tracked despite ignore pattern\n"


def test_artifact_source_holds_a_file_tracked_in_nested_checkout(checkout):
    containing = checkout / "backup.ignored"
    containing.mkdir()
    nested = containing / "nested"
    git(checkout, "clone", "-q", str(checkout), str(nested))
    code, report = sync_cli("artifact", checkout, "backup.ignored/nested/a")
    assert code == 2 and "checkout" in report["error"]


@pytest.mark.parametrize(
    "changed",
    [
        "source",
        "source-slash",
        "checkout",
        "git-dir",
        "common-dir",
        "host",
        "destination",
        "engine",
    ],
)
def test_artifact_preview_cannot_authorize_another_transfer(
    checkout, tmp_path, changed
):
    from sync import SyncError, _run, rsync_artifacts

    for name in ("one.ignored", "two.ignored"):
        (checkout / name).mkdir()
        (checkout / name / "item.ignored").write_text("fixture source contents\n")
    receiver = tmp_path / "receiver"
    git(tmp_path, "clone", "-q", str(checkout), str(receiver))
    other = tmp_path / "other"
    git(tmp_path, "clone", "-q", str(checkout), str(other))
    (other / "one.ignored").mkdir()
    engine = tmp_path / "another-engine.py"
    engine.write_bytes(SYNC.read_bytes())
    destination = str(receiver / "copy.ignored")
    commands = []
    replacement = None

    def run(cmd, cwd):
        if cmd[0] in {"ssh", "rsync"}:
            commands.append(cmd[0])
        if cmd[0] == "ssh":
            return _run(["sh", "-c", cmd[-1]], str(receiver))
        if cmd[0] == "rsync":
            return subprocess.CompletedProcess(cmd, 0, "", "")
        if cwd == str(checkout) and replacement and cmd[-1] == replacement:
            return subprocess.CompletedProcess(cmd, 0, f"{other / '.git'}\n", "")
        return _run(cmd, cwd)

    args = [str(checkout), "one.ignored/", "fixture-host", destination]
    options = {
        "destination_root": str(receiver),
        "destination_engine": str(SYNC),
        "run": run,
    }
    result, approved = rsync_artifacts(*args, dry_run=True, **options)
    assert result.returncode == 0 and approved["target"] == destination
    if changed == "git-dir":
        replacement = "--absolute-git-dir"
    elif changed == "common-dir":
        replacement = "--git-common-dir"
    elif changed == "engine":
        options["destination_engine"] = str(engine)
    else:
        index, value = {
            "source": (1, "two.ignored/"),
            "source-slash": (1, "one.ignored"),
            "checkout": (0, str(other)),
            "host": (2, "another-host"),
            "destination": (3, destination + "/"),
        }[changed]
        args[index] = value
    commands.clear()

    with pytest.raises(SyncError, match="approved preview"):
        rsync_artifacts(*args, **options, expected_receiver=approved)
    assert commands == []


def test_artifact_receiver_rechecks_git_at_start_and_holds_changed_target(
    checkout, tmp_path
):
    from sync import _run, rsync_artifacts

    receiver = tmp_path / "receiver"
    git(tmp_path, "clone", "-q", str(checkout), str(receiver))
    source = checkout / "data.ignored"
    source.write_text("source bytes\n")
    destination = receiver / "copy.ignored"
    marker = tmp_path / "receiver-started"
    shim = tmp_path / "rsync"
    shim.write_text(f'#!/bin/sh\ntouch "{marker}"\n')
    shim.chmod(0o755)

    def run(cmd, cwd):
        if cmd[0] == "ssh":
            return _run(["sh", "-c", cmd[-1]], str(receiver))
        if cmd[0] == "rsync":
            command = next(
                arg.split("=", 1)[1] for arg in cmd if arg.startswith("--rsync-path=")
            )
            env = os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}"}
            shell = f'{command} --server -n . "$1"'
            return subprocess.run(
                ["sh", "-c", shell, "fixture", str(destination)],
                env=env,
                cwd=receiver,
                text=True,
                capture_output=True,
                check=False,
            )
        return _run(cmd, cwd)

    args = (str(checkout), source.name, "fixture-host", str(destination))
    options = {
        "destination_root": str(receiver),
        "destination_engine": str(SYNC),
        "run": run,
    }
    result, approved = rsync_artifacts(*args, dry_run=True, **options)
    assert result.returncode == 0, result.stderr
    assert marker.exists()
    marker.unlink()

    def changed_after_preflight(cmd, cwd):
        if cmd[0] == "rsync":
            destination.write_text("newly tracked receiver bytes\n")
            git(receiver, "add", "-f", "--", str(destination))
        return run(cmd, cwd)

    result, _ = rsync_artifacts(
        *args,
        **(options | {"run": changed_after_preflight}),
        expected_receiver=approved,
    )
    assert result.returncode != 0 and "Tracked files" in result.stderr
    assert not marker.exists()
    assert destination.read_text() == "newly tracked receiver bytes\n"
