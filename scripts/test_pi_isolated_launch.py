"""Local acceptance tests for the offline Pi launcher; no live model required."""

import json
import os
import select
import shlex
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

LAUNCHER = Path(__file__).with_name("pi_isolated_launch.py")
SESSION_ID = "adde3038-6280-4c26-88e6-e95e7a0314ae"


@pytest.fixture
def launch(tmp_path):
    workspace = tmp_path / "checkout"
    state = tmp_path / "state"
    workspace.mkdir()
    subprocess.run(["git", "init", "-q", "--template=", str(workspace)], check=True)
    state.mkdir(mode=0o700)
    manifest = tmp_path / "assignment.json"
    manifest.write_text(
        json.dumps({"role": "worker", "workspace": str(workspace), "state": str(state)})
    )
    manifest.chmod(0o600)
    instructions = tmp_path / "instructions.md"
    instructions.write_text("# Disposable instructions\n")
    packages = tmp_path / "packages"
    args = [
        sys.executable,
        str(LAUNCHER),
        "--assignment",
        str(manifest),
        "--node",
        sys.executable,
        "--pi-packages",
        str(packages),
        "--instructions",
        str(instructions),
    ]
    return args, manifest, workspace, state


@pytest.mark.parametrize(
    "reason", ["missing", "public", "overlap", "linked", "symlink", "role"]
)
def test_launch_refuses_invalid_assignment(launch, reason):
    args, manifest, workspace, state = launch
    if reason == "missing":
        manifest.unlink()
    elif reason == "public":
        manifest.chmod(0o644)
    elif reason == "symlink":
        target = manifest.rename(manifest.with_name("real.json"))
        manifest.symlink_to(target)
    elif reason == "linked":
        (workspace / ".git").rename(workspace / "git-dir")
        (workspace / ".git").write_text("gitdir: git-dir\n")
    else:
        data = json.loads(manifest.read_text())
        if reason == "overlap":
            state = state.rename(workspace / "state")
            data["state"] = str(state)
            args[args.index("--pi-packages") + 1] = str(state.parent)
        else:
            data["role"] = "admin"
        manifest.write_text(json.dumps(data))
    result = subprocess.run(
        [*args, "--resume"], capture_output=True, text=True, timeout=8
    )
    assert result.returncode == 2
    expected = {
        "missing": "No such file",
        "public": "private regular file",
        "overlap": "must not overlap",
        "linked": "independent Git checkout",
        "symlink": "Too many levels",
        "role": "Unrecognized role",
    }
    assert expected[reason] in result.stderr


@pytest.fixture
def live_launch(launch):
    packages = os.environ.get("PI_TEST_PACKAGES")
    node = shutil.which("node")
    if not packages or not node:
        pytest.skip(
            "Set PI_TEST_PACKAGES to the installed Pi node_modules directory and provide node"
        )
    args = launch[0]
    args[args.index("--pi-packages") + 1] = packages
    args[args.index("--node") + 1] = node
    return launch


def rpc_reply(args, request, cwd=None):
    with subprocess.Popen(
        args,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=cwd,
        env={**os.environ, "PI_BOUNDARY_MARKER": "fixture"},
    ) as process:
        try:
            process.stdin.write(json.dumps(request) + "\n")
            process.stdin.flush()
            # A bash command can emit streaming events with the same id before its response.
            reply, pending, deadline = None, b"", time.monotonic() + 15
            while reply is None:
                assert select.select(
                    [process.stdout], [], [], max(0, deadline - time.monotonic())
                )[0]
                chunk = os.read(process.stdout.fileno(), 65536)
                assert chunk, "Pi RPC closed without a response"
                *lines, pending = (pending + chunk).split(b"\n")
                for line in lines:
                    event = json.loads(line)
                    if (
                        event.get("type") == "response"
                        and event.get("id") == request["id"]
                    ):
                        reply = event
                        break
            assert reply["success"], reply
            process.stdin.close()
            assert process.wait(timeout=8) == 0, process.stderr.read()
            return reply["data"]
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=8)


@pytest.mark.parametrize(
    "role,write",
    [("worker", True), ("coordinator", True), ("reviewer", False), ("tester", False)],
)
def test_live_pi_isolates_checkout_state_and_network(live_launch, role, write):
    args, manifest, workspace, state = live_launch
    data = json.loads(manifest.read_text())
    data["role"] = role
    manifest.write_text(json.dumps(data))
    secret_fixture = manifest.with_name("outside")
    secret_fixture.write_text("fixture only")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        probe = f"import socket; socket.create_connection(('127.0.0.1', {listener.getsockname()[1]}), 1)"
        command = (
            "set -eu; test -d /workspace/.git; "
            f"test ! -e {shlex.quote(str(secret_fixture))}; "
            'test "${PI_BOUNDARY_MARKER-unset}" = unset; test -z "${SSH_AUTH_SOCK-}"; '
            "grep -q Disposable /profile/AGENTS.override.md; "
            "if touch /profile/AGENTS.override.md 2>/dev/null; then exit 31; fi; "
            "touch /profile/profile-result; "
            f"if python3 -c {shlex.quote(probe)} 2>/dev/null; then exit 32; fi; "
        )
        if not write:
            # Keep the same boundary assertions in every role; only the write outcome differs.
            write_probe = "if touch /workspace/write-test 2>/dev/null; then exit 33; fi"
        else:
            write_probe = "touch /workspace/write-test"
        request = {
            "id": "scope",
            "type": "bash",
            "command": command + write_probe,
            "excludeFromContext": True,
        }
        reply = rpc_reply([*args, "--rpc"], request)
    assert reply["exitCode"] == 0, reply
    assert (workspace / "write-test").exists() is write
    assert (state / "profile-result").is_file()


def test_four_roles_handoff_same_revision_without_shared_git_dir(live_launch, tmp_path):
    """Deterministic transport regression. The live model/Orca evidence is a separate test."""
    args, original_grant, seed, _ = live_launch
    (seed / "value").write_text("old\n")

    def git(cwd, *cmd):
        return subprocess.check_output(
            ["git", "-C", str(cwd), *cmd],
            text=True,
            env={
                **os.environ,
                "GIT_CONFIG_GLOBAL": "/dev/null",
                "GIT_CONFIG_NOSYSTEM": "1",
            },
        ).strip()

    git(seed, "add", "value")
    git(
        seed,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-qm",
        "fixture: baseline",
    )
    base = git(seed, "rev-parse", "HEAD")
    copies = {}
    for role in ("worker", "reviewer", "tester", "coordinator"):
        checkout, state, grant = (
            tmp_path / f"{role}-{part}" for part in ("clone", "state", "grant")
        )
        git(
            tmp_path,
            "clone",
            "-q",
            "--no-local",
            "--template=",
            str(seed),
            str(checkout),
        )
        state.mkdir(mode=0o700)
        grant.write_text(
            json.dumps(dict(role=role, workspace=str(checkout), state=str(state)))
        )
        grant.chmod(0o600)
        copies[role] = checkout, state, grant

    def command(role, shell):
        invocation = args.copy()
        invocation[invocation.index(str(original_grant))] = str(copies[role][2])
        data = rpc_reply(
            [*invocation, "--rpc"],
            dict(id=role, type="bash", command=shell, excludeFromContext=True),
        )
        assert data["exitCode"] == 0
        return data["output"].strip()

    candidate = command(
        "worker",
        "set -eu; echo new > value; git add value; "
        "git -c user.name=Fixture -c user.email=fixture@example.invalid "
        'commit -qm "fix: candidate"; git bundle create /profile/candidate.bundle HEAD; '
        "git rev-parse HEAD",
    )
    assert candidate != base and candidate == git(
        copies["worker"][0], "rev-parse", "HEAD"
    )
    bundle = copies["worker"][1] / "candidate.bundle"
    for role in ("reviewer", "tester"):
        checkout = copies[role][0]
        git(checkout, "fetch", "-q", str(bundle), "HEAD")
        git(checkout, "checkout", "-q", "--detach", candidate)
        assert (
            command(
                role,
                'set -eu; test "$(cat value)" = new; '
                "if touch changed 2>/dev/null; then exit 1; fi; git rev-parse HEAD",
            )
            == candidate
        )
    integration, scratch, _ = copies["coordinator"]
    assert git(integration, "rev-parse", "HEAD") == base
    shutil.copyfile(bundle, scratch / "approved.bundle")
    assert (
        command(
            "coordinator",
            "set -eu; git fetch -q /profile/approved.bundle HEAD; "
            f'test "$(git rev-parse FETCH_HEAD)" = {candidate}; '
            "git merge -q --ff-only FETCH_HEAD; git rev-parse HEAD",
        )
        == candidate
    )
    assert git(integration, "status", "--porcelain") == ""


def store_session(state, *, cwd="/workspace", suffix="one"):
    directory = state / "sessions" / "--workspace--"
    directory.mkdir(parents=True, exist_ok=True)
    session = directory / f"{suffix}_{SESSION_ID}.jsonl"
    header = {
        "type": "session",
        "version": 3,
        "id": SESSION_ID,
        "cwd": cwd,
        "timestamp": "2026-01-01T00:00:00.000Z",
    }
    session.write_text(json.dumps(header) + "\n", encoding="utf-8")
    return session


def test_confirmation_restore_cannot_write_coordinator_source(live_launch, monkeypatch):
    from types import SimpleNamespace
    import pi_isolated_launch as gate

    argv, grant, checkout, state = live_launch
    monkeypatch.chdir(checkout)
    store_session(state)
    opts = SimpleNamespace(
        assignment=str(grant),
        orca=True,
        session=SESSION_ID,
        node=argv[argv.index("--node") + 1],
        pi_packages=argv[argv.index("--pi-packages") + 1],
        instructions=argv[argv.index("--instructions") + 1],
        rpc=True,
        resume=False,
        confirm_only=True,
    )
    with pytest.raises(ValueError, match="coordinator session"):
        gate.launch_command(opts)
    grant.write_text(
        json.dumps(dict(role="coordinator", workspace=str(checkout), state=str(state)))
    )
    cmd = gate.launch_command(opts)
    assert "--no-tools" in cmd and "--no-mcp" in cmd and "--no-extensions" in cmd
    probe = rpc_reply(
        cmd,
        dict(
            id="ro",
            type="bash",
            command="touch /workspace/must-not-exist",
            excludeFromContext=True,
        ),
    )
    assert probe["exitCode"] != 0 and not (checkout / "must-not-exist").exists()


@pytest.mark.parametrize(
    "scenario,message",
    [
        ("wrong workspace", "working directory does not match"),
        ("extra flags", "Orca may only pass"),
        ("path", "full Pi session UUID"),
        ("unknown ID", "No unique regular session file"),
        ("duplicate ID", "No unique regular session file"),
        ("wrong header", "Session header does not match"),
        ("symlink", "No unique regular session file"),
        ("revoked", "No such file"),
    ],
)
def test_orca_restore_rejects_unassigned_requests(launch, scenario, message):
    args, manifest, workspace, state = launch
    cwd = workspace
    tail = ["--session", SESSION_ID]
    if scenario == "wrong workspace":
        cwd = workspace.parent
    elif scenario == "extra flags":
        tail.extend(("--instructions", "/tmp/untrusted"))
    elif scenario == "path":
        tail[-1] = "/etc/hosts"
    elif scenario == "duplicate ID":
        store_session(state)
        store_session(state, suffix="two")
    elif scenario == "wrong header":
        store_session(state, cwd="/other")
    elif scenario == "symlink":
        path = store_session(state)
        target = path.rename(state / "elsewhere.jsonl")
        path.symlink_to(target)
    elif scenario == "revoked":
        store_session(state)
        manifest.unlink()
    result = subprocess.run(
        [*args, "--", *tail], cwd=cwd, capture_output=True, text=True, timeout=8
    )
    assert result.returncode == 2 and message in result.stderr
    assert not result.stdout


@pytest.mark.parametrize("locator", ["uuid", "host-path", "sandbox-path"])
def test_live_pi_orca_new_then_restore_exact_session(live_launch, locator):
    args, _, workspace, state = live_launch
    request = {"id": "state", "type": "get_state"}
    new = rpc_reply([*args, "--rpc", "--"], request, cwd=workspace)
    assert new["sessionId"] != SESSION_ID
    path = store_session(state)
    target = {
        "uuid": SESSION_ID,
        "host-path": str(path),
        "sandbox-path": str(Path("/profile") / path.relative_to(state)),
    }[locator]
    restored = rpc_reply(
        [*args, "--rpc", "--", "--session", target], request, cwd=workspace
    )
    assert restored["sessionId"] == SESSION_ID


@pytest.mark.parametrize("change", ["unlink", "replace"])
def test_live_revocation_stops_rpc_process(live_launch, change):
    args, manifest, workspace, _ = live_launch
    with subprocess.Popen(
        [*args, "--rpc", "--"],
        cwd=workspace,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            process.stdin.write('{"id":"probe","type":"get_state"}\n')
            process.stdin.flush()
            assert select.select([process.stdout], [], [], 15)[0]
            assert json.loads(process.stdout.readline())["data"]["sessionId"]
            if change == "unlink":
                manifest.unlink()
            else:
                replacement = manifest.with_suffix(".new")
                replacement.write_bytes(manifest.read_bytes())
                replacement.chmod(0o600)
                replacement.replace(manifest)
            assert process.wait(timeout=4) == 2
            assert select.select([process.stdout], [], [], 3)[0]
            assert process.stdout.read() == ""
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
