"""Bounded, offline transport of one candidate and two role-specific votes."""

import os
import shutil
import subprocess

import pytest

import pi_revision_packet as packet


def git(repo, *args):
    return subprocess.check_output(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            *args,
        ],
        text=True,
        env={
            **os.environ,
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
        },
    ).strip()


@pytest.mark.skipif(not shutil.which("bwrap"), reason="Linux Bubblewrap is required")
@pytest.mark.parametrize("symlink", [True, False])
def test_materialize_in_offline_namespace(tmp_path, symlink):
    src, red, blue = [tmp_path / n for n in ("source", "review", "test")]
    for p in (src, red, blue):
        p.mkdir()
    git(src, "init", "-q", "--template=")
    git(src, "commit", "-qm", "fixture: base", "--allow-empty")
    base = git(src, "rev-parse", "HEAD")
    if symlink:
        (src / "file").symlink_to("missing")
    else:
        (src / "file").write_text("candidate")
    git(src, "add", "file")
    git(src, "commit", "-qm", "fix: candidate")
    sha = git(src, "rev-parse", "HEAD")
    bundle = tmp_path / "input.bundle"
    git(src, "bundle", "create", str(bundle), "HEAD")
    if symlink:
        with pytest.raises(ValueError, match="offline Git"):
            packet.materialize(bundle, red, blue, base, sha)
        assert not list(red.iterdir()) and not list(blue.iterdir())
    else:
        packet.materialize(bundle, red, blue, base, sha)
        for clone in (red, blue):
            packet.clean_head(clone, sha)
            assert not git(clone, "remote")
        assert not os.path.samefile(red / ".git/index", blue / ".git/index")
        (red / "file").write_text("dirty")
        with pytest.raises(ValueError, match="offline Git"):
            packet.clean_head(red, sha)
        packet.clean_head(blue, sha)


def test_delivery_preserves_existing_target_and_separates_inodes(tmp_path):
    frozen = tmp_path / "packet"
    frozen.write_bytes(b"fixture")
    dest = tmp_path / "approved"
    packet.deliver(tmp_path, dest, packet.data(frozen))
    assert not os.path.samefile(frozen, dest)
    with pytest.raises(FileExistsError):
        packet.deliver(tmp_path, dest, b"different")
    assert dest.read_bytes() == b"fixture"


def test_new_checkout_never_replaces_even_an_empty_directory(tmp_path):
    a, b = tmp_path / "one", tmp_path / "two"
    a.mkdir()
    b.mkdir()
    with pytest.raises(FileExistsError):
        packet.move_new(a, b)
    assert a.is_dir() and b.is_dir()


def test_input_refuses_redirection_and_oversize(tmp_path):
    source = tmp_path / "source"
    with source.open("wb") as f:
        f.truncate(packet.LIMIT + 1)
    with pytest.raises(ValueError):
        packet.data(source)
    alias = tmp_path / "alias"
    alias.symlink_to(source)
    with pytest.raises(OSError):
        packet.data(alias)


@pytest.mark.parametrize(
    "error", ["other-run", "other-sha", "wrong-checkout", "single-voter", "digest"]
)
def test_release_never_creates_destination_on_bad_evidence(
    tmp_path, monkeypatch, error
):
    wk, rv, ts = "1" * 32, "2" * 32, "3" * 32
    d = tmp_path / "control" / wk
    d.mkdir(parents=True)
    sha = "a" * 40
    coord = tmp_path / "roles/coordinator"
    coord.mkdir(parents=True)
    packet.host.publish(
        d / "frozen",
        dict(sha=sha, base="b" * 40, reviewer="r", tester="t", digest="wrong"),
    )
    (d / "candidate.bundle").write_bytes(b"fixture")

    def success(root, key, role):
        name = {wk: "w", rv: "r", ts: "t"}[key]
        return {
            "origin": {"checkout": "coordinator"},
            "runId": "B" if error == "other-run" and key == ts else "A",
            "target": {
                "checkout": "x" if error == "wrong-checkout" and key == rv else name
            },
        }, ("b" * 40 if error == "other-sha" and key == rv else sha)

    monkeypatch.setattr(packet, "success", success)
    monkeypatch.setattr(packet, "clean_head", lambda *a: None)
    with pytest.raises(ValueError):
        packet.release(tmp_path, wk, rv, rv if error == "single-voter" else ts)
    assert (
        not (coord / "approved.bundle").exists() and not (d / "release-intent").exists()
    )
