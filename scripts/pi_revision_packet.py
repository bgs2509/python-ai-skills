"""Bounded local Git bundle handoff for the opt-in Orca host transport."""

import ctypes
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

import pi_orca_transport as host

LIMIT = 8 * 1024 * 1024  # This acceptance profile is for small local projects.


def data(path):
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb"
    ) as f:
        s = os.fstat(f.fileno())
        host.check(
            stat.S_ISREG(s.st_mode) and 0 < s.st_size <= LIMIT,
            "unacceptable Git bundle",
        )
        blob = f.read(LIMIT + 1)
        host.check(len(blob) == s.st_size, "bundle changed while reading")
        return blob


def deliver(control, path, blob):
    # Never hard-link the authoritative packet itself into writable Pi state.
    fd, tmp = tempfile.mkstemp(dir=control)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(blob)
            os.fchmod(f.fileno(), 0o400)
        os.link(tmp, path)
    finally:
        os.unlink(tmp)


def isolated(mounts, script, *args, capture=False):
    cmd = [
        "/usr/bin/bwrap",
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--new-session",
        "--die-with-parent",
        "--clearenv",
        "--cap-drop",
        "ALL",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "LC_ALL",
        "C",
        "--setenv",
        "PATH",
        "/usr/bin",
        "--setenv",
        "GIT_CONFIG_NOSYSTEM",
        "1",
        "--setenv",
        "GIT_OPTIONAL_LOCKS",
        "0",
        "--setenv",
        "GIT_ALLOW_PROTOCOL",
        "file",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/bin",
        "/bin",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--dev",
        "/dev",
        "--proc",
        "/proc",
        "--size",
        str(128 << 20),
        "--tmpfs",
        "/tmp",
        *mounts,
        "--chdir",
        "/tmp",
        "--",
        "/usr/bin/sh",
        "-eu",
        "-c",
        script,
        "git",
        *args,
    ]
    p = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=25,
    )
    host.check(p.returncode == 0, "offline Git check failed")
    return p.stdout


def clean_head(checkout, sha):
    isolated(
        ["--ro-bind", str(checkout), "/repo"],
        """cd /repo
        test "$(git rev-parse --verify HEAD)" = "$1"
        git -c core.fsmonitor=false status --porcelain --untracked-files=all > /tmp/status
        test ! -s /tmp/status""",
        sha,
    )


def materialize(bundle, reviewer, tester, base, sha):
    # Unpack/checkout in size-limited tmpfs first. No repository config from the worker is imported.
    isolated(
        [
            "--ro-bind",
            str(bundle),
            "/packet",
            "--bind",
            str(reviewer),
            "/review",
            "--bind",
            str(tester),
            "/test",
        ],
        """git init --quiet --template= /tmp/repo
        cd /tmp/repo
        git -c fetch.fsckObjects=true fetch -q --no-tags --no-recurse-submodules /packet HEAD
        test "$(git rev-parse FETCH_HEAD)" = "$2"
        git merge-base --is-ancestor "$1" "$2"
        git ls-tree -r "$2" > /tmp/tree
        test "$(wc -l < /tmp/tree)" -le 4096
        if grep -qvE '^100(644|755) blob ' /tmp/tree; then exit 1; fi
        git -c core.hooksPath=/dev/null checkout -q --detach "$2"
        cp -a /tmp/repo/. /review/
        cp -a /tmp/repo/. /test/""",
        base,
        sha,
    )


def success(root, key, role):
    b = host.owned(root, key)
    host.live(root, b)
    vote = host.read(host.slot(root, key) / "verified")
    host.check(
        vote
        == {
            **host.coordinates(b),
            **host.outcome_fields("succeeded", vote["sha"]),
            "dispatchState": "succeeded",
            "taskState": "completed",
        }
        and b["target"]["role"] == role,
        "requires verified successful task from the assigned role",
    )
    return b, vote["sha"]


def move_new(source, target):
    # Linux renameat2(RENAME_NOREPLACE): atomically publish a complete checkout or refuse.
    fn = ctypes.CDLL(None, use_errno=True).renameat2
    if fn(-100, os.fsencode(source), -100, os.fsencode(target), 1) != 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))


def freeze(root, worker, base, reviewer, tester):
    binding, sha = success(root, worker, "worker")
    host.check(
        re.fullmatch(r"[a-f0-9]{40}", base) and sha != base, "invalid candidate base"
    )
    host.check(
        reviewer != tester
        and all(re.fullmatch(r"[A-Za-z0-9_-]+", n) for n in (reviewer, tester)),
        "requires two new checkout names",
    )
    targets = [root / "workspaces" / n for n in (reviewer, tester)]
    host.check(
        not any(
            os.path.lexists(p) or os.path.lexists(root / "grants" / (p.name + ".json"))
            for p in targets
        ),
        "will not replace an existing checkout or assignment",
    )
    clean_head(root / "workspaces" / binding["origin"]["checkout"], base)
    d = host.slot(root, worker)
    if (d / "candidate-policy").exists():
        host.check(
            host.read(d / "candidate-policy")["base"] == base, "wrong candidate base"
        )
    packet = d / "candidate.bundle"
    blob = data(root / "roles" / binding["target"]["checkout"] / "candidate.bundle")
    deliver(root / "control", packet, blob)
    with tempfile.TemporaryDirectory(dir=root / "control") as scratch:
        clones = [Path(scratch) / n for n in ("review", "test")]
        for p in clones:
            p.mkdir(mode=0o700)
        materialize(packet, *clones, base, sha)
        host.live(root, binding)
        for src, dest in zip(clones, targets, strict=True):
            host.check(
                not os.path.lexists(root / "grants" / (dest.name + ".json")),
                "assignment appeared during staging",
            )
            move_new(src, dest)
    record = dict(
        base=base,
        sha=sha,
        reviewer=reviewer,
        tester=tester,
        digest=hashlib.sha256(blob).hexdigest(),
    )
    host.publish(d / "frozen", record)
    return record


def release(root, worker, reviewer, tester):
    host.check(
        len({worker, reviewer, tester}) == 3, "requires three distinct dispatches"
    )
    first, sha = success(root, worker, "worker")
    d = host.slot(root, worker)
    packet = host.read(d / "frozen")
    host.check(packet["sha"] == sha, "packet revision changed")
    bindings = [first]
    for key, role in ((reviewer, "reviewer"), (tester, "tester")):
        b, vote = success(root, key, role)
        host.check(
            vote == sha
            and b["target"]["checkout"] == packet[role]
            and b["origin"] == first["origin"]
            and b["runId"] == first["runId"],
            "vote does not match this staged revision and run",
        )
        clean_head(root / "workspaces" / packet[role], sha)
        bindings.append(b)
    clean_head(root / "workspaces" / first["origin"]["checkout"], packet["base"])
    if (d / "candidate-policy").exists():
        decision = host.read(d / "appointments")
        host.check(
            decision
            == {
                "decision": "appoint",
                "sha": sha,
                "reviewer": reviewer,
                "tester": tester,
            },
            "missing or different paired appointments",
        )
    blob = data(d / "candidate.bundle")
    host.check(
        hashlib.sha256(blob).hexdigest() == packet["digest"], "frozen packet changed"
    )
    for b in bindings:
        host.live(root, b)
    host.publish(d / "release-intent", {"reviewer": reviewer, "tester": tester})
    deliver(
        root / "control",
        root / "roles" / first["origin"]["checkout"] / "approved.bundle",
        blob,
    )
    result = {"base": packet["base"], "sha": sha, "digest": packet["digest"]}
    host.publish(d / "released", result)
    return result
