"""Host transport boundaries; use no desktop, credentials or network."""

from contextlib import ExitStack
import json
import os
import uuid

import pytest

import pi_orca_transport as tr


@pytest.fixture
def setup(tmp_path, monkeypatch):
    root = tmp_path / "profile"
    root.mkdir(mode=0o700)
    for name in ("control", "grants", "roles", "workspaces", "desktop"):
        (root / name).mkdir(mode=0o700, parents=True)
    for role in ("coordinator", "tester"):
        w = root / "workspaces" / role
        (w / ".git").mkdir(parents=True)
        s = root / "roles" / role
        s.mkdir(mode=0o700)
        f = root / "grants" / f"{role}.json"
        f.write_text(json.dumps(dict(role=role, workspace=str(w), state=str(s))))
        f.chmod(0o600)
    tr.publish(root / "policy.json", {"roleGrants": True, "hostTransport": True})
    tr.publish(
        root / "pins.json",
        {
            "bin/pi_orca_transport.py": "fixture",
            "bin/pi_revision_packet.py": "fixture",
            "bin/pi_handoff_protocol.py": "fixture",
        },
    )
    monkeypatch.setenv("ORCA_USER_DATA_PATH", str(root / "desktop"))
    monkeypatch.setenv("ORCA_TERMINAL_HANDLE", "term_owner")
    monkeypatch.chdir(root / "workspaces/coordinator")
    return root


def test_no_other_profile_or_role_can_dispatch(setup, monkeypatch):
    monkeypatch.chdir(setup / "workspaces/tester")
    with pytest.raises(ValueError):
        tr.owner(setup)
    monkeypatch.chdir(setup / "workspaces/coordinator")
    monkeypatch.setenv("ORCA_USER_DATA_PATH", "/other")
    with pytest.raises(ValueError):
        tr.owner(setup)


def test_stray_executable_cannot_enable_transport(setup):
    (setup / "policy.json").unlink()
    tr.publish(setup / "policy.json", {"roleGrants": True})
    with pytest.raises(ValueError, match="not enabled"):
        tr.owner(setup)


def test_request_id_cannot_name_a_path(setup):
    with pytest.raises(ValueError):
        tr.slot(setup, "../grants")


def test_at_most_one_publication_and_no_symlink_read(setup):
    path = setup / "control/file"
    tr.publish(path, {"first": True})
    with pytest.raises(FileExistsError):
        tr.publish(path, {"first": False})
    alias = path.with_name("alias")
    alias.symlink_to(path)
    with pytest.raises(OSError):
        tr.read(alias)
    assert tr.read(path) == {"first": True}


def test_revision_fences_recreated_grant(setup):
    identity = tr.owner(setup)
    grant = setup / "grants/coordinator.json"
    replacement = grant.with_suffix(".next")
    replacement.write_bytes(grant.read_bytes())
    replacement.chmod(0o600)
    os.replace(replacement, grant)
    assert tr.owner(setup) != identity


@pytest.mark.parametrize(
    ("outcome", "sha"),
    [
        ("ready", "a" * 40),
        ("succeeded", "deadbeef"),
        ("failed", "x" * 40),
        ("failed", "a" * 40 + "\n"),
    ],
)
def test_only_fixed_outcomes_and_full_git_revision(outcome, sha):
    with pytest.raises(ValueError):
        tr.outcome_fields(outcome, sha)


@pytest.fixture
def lost_start(setup, monkeypatch):
    key = uuid.uuid4().hex

    def lost(*args, **kwargs):
        assert args[1] == "worker-start" and key in args[args.index("--task-title") + 1]
        raise TimeoutError

    monkeypatch.setattr(tr, "native", lost)
    with pytest.raises(TimeoutError):
        tr.dispatch(setup, key, "tester", "Check the synthetic revision.")
    b = dict(
        runId="run_demo",
        dispatchId="ctx_demo",
        taskId="task_demo",
        terminal="term_test",
    )
    pane = setup / "control" / (tr.prefix(b["terminal"]) + "fixture")
    pane.mkdir()
    tr.publish(pane / "identity", tr.grant_record(setup, "tester"))
    task = dict(
        task_title=tr.start_title(key),
        id=b["taskId"],
        dispatch_id=b["dispatchId"],
        run_id=b["runId"],
        assignee_handle=b["terminal"],
        created_by_terminal_handle="term_owner",
        status="dispatched",
    )
    return key, b, task


@pytest.mark.parametrize(
    "condition",
    [
        "match",
        "absent",
        "duplicate",
        "wrong-origin",
        "wrong-run",
        "wrong-pane",
        "title-only",
        "unreadable",
        "incomplete",
        "legacy",
    ],
)
def test_inspect_start_read_only_exact_or_unknown(
    setup, monkeypatch, lost_start, condition
):
    key, b, t = lost_start
    tasks = [t]
    if condition == "absent":
        tasks = []
    if condition == "duplicate":
        tasks.append(t)
    if condition == "wrong-origin":
        t["created_by_terminal_handle"] = "term_other"
    if condition == "wrong-run":
        t["run_id"] = "other"
    if condition == "wrong-pane":
        b["terminal"] = "term_other"
    if condition == "title-only":
        t.pop("dispatch_id")

    def native(_, command, *args, **kw):
        if condition == "unreadable":
            raise TimeoutError
        if command == "task-list":
            return {
                "tasks": tasks,
                "runId": "run_demo",
                "count": len(tasks) + (condition == "incomplete"),
                "legacyReadOnly": condition == "legacy",
            }
        assert command == "worker-show" and args == ("--dispatch", "ctx_demo")
        return {**b, "state": "ready", "stage": "ready"}

    monkeypatch.setattr(tr, "native", native)

    def files():
        return sorted(tr.slot(setup, key).iterdir())

    original = files()
    for _ in range(2):
        result = tr.inspect_start(setup, key)
        assert result["startObservation"] == (
            "identified" if condition == "match" else "unconfirmed"
        )
        assert (result.get("dispatchId") == "ctx_demo") == (condition == "match")
    assert files() == original and not (tr.slot(setup, key) / "binding").exists()


def test_negative_receipt_preserves_stage_not_free_text(setup, monkeypatch):
    b = dict(
        dispatchId="ctx_old", taskId="task_old", runId="run_old", terminal="term_old"
    )
    raw = {
        "ok": False,
        "result": {
            **b,
            "state": "failed",
            "failedStage": "agent_readiness",
            "lastError": "private diagnostic",
            "nextCommands": ["private command"],
        },
    }
    from subprocess import CompletedProcess

    monkeypatch.setattr(
        tr.subprocess,
        "run",
        lambda *a, **kw: CompletedProcess([], 1, json.dumps(raw), ""),
    )
    key = uuid.uuid4().hex
    with pytest.raises(tr.StartRefused):
        tr.dispatch(setup, key, "tester", "brief")
    d = tr.slot(setup, key)
    assert tr.read(d / "refusal") == dict(
        cliExit=1, coordinates=b, state="failed", failedStage="agent_readiness"
    )
    assert not (d / "binding").exists() and not (d / "native").exists()


@pytest.mark.parametrize("changed", ["coordinator", "tester", "terminal"])
def test_observation_requires_original_assignments_and_pane(
    setup, monkeypatch, lost_start, changed
):
    key, _, _ = lost_start
    if changed == "terminal":
        monkeypatch.setenv("ORCA_TERMINAL_HANDLE", "term_other")
    else:
        (setup / "grants" / (changed + ".json")).unlink()
    monkeypatch.setattr(
        tr, "native", lambda *a, **kw: pytest.fail("unauthorized native lookup")
    )
    with pytest.raises(ValueError):
        tr.inspect_start(setup, key)


def test_uncertain_start_cannot_replay(setup, monkeypatch):
    calls = []

    def lost(*args, **kwargs):
        calls.append(args)
        raise TimeoutError

    monkeypatch.setattr(tr, "native", lost)
    key = uuid.uuid4().hex
    with pytest.raises(TimeoutError):
        tr.dispatch(setup, key, "tester", "Verify the fixture.")
    with pytest.raises(FileExistsError):
        tr.dispatch(setup, key, "tester", "Verify the fixture.")
    assert len(calls) == 1 and tr.slot(setup, key).is_dir()


def test_pane_rejects_intent_after_coordinator_grant_replacement(setup, monkeypatch):
    key = uuid.uuid4().hex
    origin = tr.owner(setup)
    target = tr.grant_record(setup, "tester")
    monkeypatch.chdir(setup / "workspaces/tester")
    monkeypatch.setenv("ORCA_TERMINAL_HANDLE", "term_tester")
    d = tr.slot(setup, key)
    d.mkdir(mode=0o700)
    with ExitStack() as stack:
        pane = tr.Pane(setup, target["revision"], stack)
        tr.publish(
            d / "binding",
            dict(
                origin=origin,
                target=target,
                pane=pane.path.name,
                terminal="term_tester",
                request=key,
            ),
        )
        tr.publish(d / "intent", tr.outcome_fields("failed", "b" * 40))
        tr.publish(pane.path / "request", key)
        grant = setup / "grants/coordinator.json"
        grant.touch()
        with pytest.raises(ValueError, match="assignment changed"):
            pane.poll()
        assert pane.process is None and not (d / "sent").exists()
    assert not pane.path.exists()


def test_no_result_from_dispatch_identity_mismatch(setup, monkeypatch):
    b = dict(
        dispatchId="ctx_fixture",
        taskId="task_fixture",
        runId="run_fixture",
        terminal="term_tester",
    )
    monkeypatch.setattr(tr, "native", lambda *args: {**b, "terminal": "term_other"})
    with pytest.raises(ValueError, match="identity"):
        tr.observe(setup, b)


def test_start_refuses_unassigned_target_and_raw_control_chars(setup, monkeypatch):
    monkeypatch.setattr(
        tr, "native", lambda *a, **kw: pytest.fail("unexpected native command")
    )
    for target, brief in [
        ("unassigned", "test"),
        ("../tester", "test"),
        ("tester", "\x1b[2J"),
        ("tester", "x" * 8193),
    ]:
        key = uuid.uuid4().hex
        with pytest.raises(ValueError):
            tr.dispatch(setup, key, target, brief)
        assert not tr.slot(setup, key).exists()
