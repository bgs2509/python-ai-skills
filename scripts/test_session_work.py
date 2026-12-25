"""Offline GLM transcript, real local checks and a disposable project."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from operation_io import sha256
from resolve_route import DEFAULT_REGISTRY
from test_session_mode import SCRIPT, setup_profile

CHECK = """\
import json, os, sys
assert not os.path.exists('/bin/sh')
assert not os.environ.get('CODEX_HOME')
assert not os.path.exists('HOST_FILE')
inputs = json.load(sys.stdin)
assert set(inputs) == {'calc'}
passed = open(inputs['calc']).read() == 'correct\\n'
with open('/answer.json', 'w') as result:
    json.dump({'passed': passed, 'feedback': 'rounding case'}, result)
"""
READ = {"action": "read", "file": "calc"}
EDIT = {"action": "replace", "file": "calc", "text": "correct\n"}
TEST = {"action": "check", "id": "rounding"}
DONE = {"action": "finish"}
SUCCESS = [READ, EDIT, TEST, DONE]


class Project:
    def __init__(self, path: Path):
        self.path = path
        self.home = path / "profile"
        self.home.mkdir()
        setup_profile(self.home)
        self.source = path / "source.py"
        self.source.write_text("original\n")
        self.checker = path / "immutable.py"
        self.checker.write_text(CHECK.replace("HOST_FILE", str(self.source)))
        self.manifest = path / "scope.json"
        self.spec = {
            "format": 1,
            "skill": "prompt",
            "operation": "analysis",
            "risk": "low",
            "data": "synthetic",
            "base_revision": "a79d62e",
            "policy_digest": sha256(DEFAULT_REGISTRY.read_bytes()),
            "inputs": {"calc": self.entry(self.source)},
            "outputs": ["calc"],
            "checks": {
                "rounding": self.entry(self.checker) | {"feedback": ["rounding case"]}
            },
        }
        self.calls = path / "calls"
        self.script(SUCCESS)

    @staticmethod
    def entry(path: Path) -> dict:
        return {"path": path.name, "sha256": sha256(path.read_bytes())}

    def script(self, actions: list, extra: str = "") -> None:
        fake = self.path / "codex"
        fake.write_text(f"""#!/usr/bin/python3
import sys, json, pathlib, os
assert '--ephemeral' in sys.argv and '--no-subagents' in sys.argv
assert 'CODEX_THREAD_ID' not in os.environ
root = pathlib.Path({str(self.path)!r})
calls = root / 'calls'
i = len(calls.read_text().splitlines()) if calls.exists() else 0
with calls.open('a') as log:
    print(json.dumps(sys.stdin.read()), file=log)
reply = {actions!r}[i]
usage = dict(input_tokens=42, cached_input_tokens=20, output_tokens=7, reasoning_output_tokens=2)
{extra}
print(json.dumps(dict(type='item.completed', item=dict(type='agent_message',text=json.dumps(reply)))))
print(json.dumps(dict(type='turn.completed', usage=usage)))
""")
        fake.chmod(0o700)

    def cli(self, *args: str, ok: bool = True, data: str = "fix rounding") -> dict:
        res = subprocess.run(
            [sys.executable, "-IB", SCRIPT, *args],
            env={
                "PATH": str(self.path),
                "CODEX_HOME": str(self.home),
                "CODEX_THREAD_ID": "fixture",
            },
            cwd=self.path,
            capture_output=True,
            timeout=15,
            text=True,
            input=data,
        )
        assert res.returncode == (0 if ok else 2), (res.stdout, res.stderr)
        return json.loads(res.stdout)

    def work(self, *args: str, ok: bool = True) -> dict:
        self.manifest.write_text(json.dumps(self.spec))
        return self.cli(
            "work",
            "--manifest",
            self.manifest.name,
            "--allow-zai",
            "--data",
            "synthetic",
            *args,
            ok=ok,
        )


@pytest.fixture
def project(tmp_path):
    project = Project(tmp_path)
    project.cli("glm")
    return project


@pytest.mark.parametrize(
    "args",
    [
        ("--local-only",),
        ("--override",),
        ("--skill", "git-commit", "--operation", "fix"),
        ("--data", "private", "--private-approved"),
        ("--skill", "v-intake"),
        ("--operation", "review"),
        ("--signal", "conflict"),
        ("--risk", "high"),
    ],
)
def test_forbidden_dispatch_never_launches(project, args):
    assert project.work(*args, ok=False)["action"] == "hold"
    assert not project.calls.exists()


@pytest.mark.parametrize(
    "case",
    ["traversal", "absolute", "protected", "symlink", "parent", "hardlink", "stale"],
)
def test_snapshot_denial_precedes_provider(project, case):
    entry = project.spec["inputs"]["calc"]
    if case in {"symlink", "parent", "hardlink"}:
        link = project.path / "alias"
        if case == "hardlink":
            link.hardlink_to(project.source)
        else:
            link.symlink_to(project.path if case == "parent" else project.source)
        entry["path"] = "alias/source.py" if case == "parent" else "alias"
    elif case == "stale":
        project.source.write_text("drift")
    else:
        entry["path"] = {
            "traversal": "../source.py",
            "absolute": str(project.source),
            "protected": ".env",
        }[case]
    assert project.work(ok=False)["action"] == "hold"
    assert not project.calls.exists()


@pytest.mark.parametrize(
    "bad_scope",
    [
        {"operation": "acceptance"},
        {"policy_digest": "0" * 64},
        {"data": "private"},
        {"outputs": ["calc", "extra"]},
        {"limits": {"max_turns": 13}},
        {"limits": {"timeout_seconds": 181}},
        {"checks": {}},
        {"outputs": ["calc", "calc"]},
    ],
)
def test_bad_manifest_never_launches(project, bad_scope):
    project.spec.update(bad_scope)
    project.work(ok=False)
    assert not project.calls.exists()


@pytest.mark.parametrize("group", ["checks", "inputs"])
def test_repeated_path_never_launches(project, group):
    project.spec[group]["other"] = project.spec["inputs"]["calc"]
    project.work(ok=False)
    assert not project.calls.exists()


def test_corrects_in_one_dispatch_and_returns_a_bound_patch(project):
    project.script([READ, {**EDIT, "text": "wrong\n"}, TEST, EDIT, TEST, DONE])
    result = project.work()
    assert result["action"] == "handoff"
    assert result["changed"] == ["source.py"]
    assert project.source.read_text() == "original\n"
    assert result["turns"] == 6 and result["usage"]["input_tokens"] == 252
    assert result["observed_model"] is None
    assert result["checks"]["rounding"]["revision"] == result["candidate_revision"]
    assert result["checks"]["rounding"]["passed"]
    calls = project.calls.read_text().splitlines()
    assert "original" in calls[1] and "rounding case" in calls[3]
    assert all(
        x not in str(calls)
        for x in (str(project.path), "source.py", "immutable.py", "HOST_FILE")
    )
    patch = Path(result["patch"])
    assert sha256(patch.read_bytes()) == result["patch_sha256"]
    assert project.work("--verify")["action"] == "verified"
    patch_bytes = patch.read_bytes()
    patch.write_text("tampered")
    assert project.work("--verify", ok=False)["action"] == "hold"
    patch.write_bytes(patch_bytes)
    subprocess.run(["git", "apply", patch], cwd=project.path, check=True)
    assert project.source.read_text() == "correct\n"
    assert project.work("--verify", ok=False)["action"] == "hold"
    assert len(project.calls.read_text().splitlines()) == 6
    stats = project.cli("stats")["workers"]
    assert stats["attempts"] == 1 and stats["output_tokens"] == 42
    log = next((project.home / "delegation").glob("*.json")).read_text()
    assert "original" not in log and "fix rounding" not in log


@pytest.mark.parametrize(
    ("actions", "reason"),
    [
        ([{**READ, "file": "untrusted"}], "action.unknown_file"),
        ([{**READ, "untrusted": "extra"}], "read.invalid_fields"),
        ([{**EDIT, "file": "rounding"}], "action.unknown_file"),
        ([{**TEST, "id": "untrusted"}], "check.unknown_id"),
        ([{**TEST, "file": "untrusted"}], "check.invalid_fields"),
        ([{**TEST, "id": ["untrusted"]}], "check.invalid_id"),
        ([{"action": "check"}], "check.missing_id"),
        ([TEST, TEST], "check.already_run"),
        ([{"action": "shell", "command": "untrusted"}], "action.unsupported"),
        ([{**EDIT, "extra": "untrusted"}], "replace.invalid_fields"),
        ([READ, EDIT, TEST, {**EDIT, "text": "wrong\n"}, DONE], "finish.unverified"),
        ([EDIT], "replace.not_authorized"),
        ([DONE], "finish.unverified"),
        (["untrusted"], "reply.invalid_object"),
        ([{"action": "block", "summary": "untrusted"}], "worker.blocked"),
    ],
)
def test_refuse_unproven_or_malformed_results(project, actions, reason):
    project.script(actions)
    result = project.work(ok=False)
    assert result["action"] == "hold" and result["reason"] == reason
    assert not result["retryable"] and result["turns"] == len(actions)
    assert len(project.calls.read_text().splitlines()) == len(actions)
    assert "untrusted" not in json.dumps(result)
    assert project.source.read_text() == "original\n"
    assert not list(project.home.rglob("*.patch"))


@pytest.mark.parametrize(
    ("reply", "reason"),
    [
        ("not JSON untrusted", "reply.invalid_json"),
        ('```json\n{"action":"read","file":"calc"}\n```', "reply.fenced"),
        ('{"untrusted":1,"untrusted":2}', "reply.invalid_object"),
        ('{"note":"untrusted"}', "action.unsupported"),
        ('{"action":"read","file":"/untrusted"}', "action.invalid_file"),
    ],
)
def test_bad_reply_exposes_only_local_reason(project, reply, reason):
    project.script(
        SUCCESS,
        f"""
print(json.dumps(dict(type='item.completed', item=dict(type='agent_message',text={reply!r}))))
print(json.dumps(dict(type='turn.completed', usage=usage)))
sys.exit(0)""",
    )
    result = project.work(ok=False)
    assert result["reason"] == reason
    assert result["action"] == "hold" and not result["retryable"]
    assert result["usage"]["input_tokens"] == 42 and result["turns"] == 1
    serialized = json.dumps(result)
    assert "untrusted" not in serialized and str(project.path) not in serialized
    state = next((project.home / "delegation").glob("*.json")).read_text()
    assert "untrusted" not in state and reply not in state
    project.work("--retry", ok=False)
    assert len(project.calls.read_text().splitlines()) == 1


@pytest.mark.parametrize(
    ("checker", "reason"),
    [
        ("raise RuntimeError('untrusted')", "check.unavailable"),
        ("open('/answer.json','w').write('untrusted')", "check.invalid_result"),
    ],
)
def test_check_error_does_not_expose_diagnostics(project, checker, reason):
    project.checker.write_text(checker)
    project.spec["checks"]["rounding"] = project.entry(project.checker)
    project.script([TEST])
    result = project.work(ok=False)
    assert result["reason"] == reason
    assert "untrusted" not in json.dumps(result)


def test_hold_keeps_check_status_but_not_feedback_or_notes(project):
    project.script([TEST, {"action": "block", "note": "draft", "summary": "details"}])
    result = project.work(ok=False)
    assert result["checks"]["rounding"]["passed"] is False
    assert result["reason"] == "worker.blocked"
    assert all(
        value not in json.dumps(result)
        for value in ("rounding case", "draft", "details")
    )


def test_testing_phase_dispatches_an_authorized_snapshot_in_one_assignment(project):
    flags = ("--skill", "do-feature", "--operation", "testing", "--risk", "medium")
    route = project.cli("route", *flags)
    assert route["action"] == "delegate" and route["work_eligible"] is True
    project.spec.update(
        skill="do-feature",
        operation="testing",
        risk="medium",
        plan_revision="fixture-plan",
    )
    result = project.work(*flags)
    assert result["action"] == "handoff" and result["turns"] == 4
    assert project.cli("stats")["workers"]["attempts"] == 1
    assert project.source.read_text() == "original\n"


def test_next_actions_use_exact_aliases_and_current_check_state(project):
    project.script([READ, TEST, EDIT, TEST, DONE])
    assert project.work()["action"] == "handoff"
    states = [
        json.loads(json.loads(line).splitlines()[-1])
        for line in project.calls.read_text().splitlines()
    ]
    assert states[0]["next_actions"] == [READ]
    assert all(READ not in state["next_actions"] for state in states[1:])
    assert TEST in states[1]["next_actions"]
    assert TEST not in states[2]["next_actions"]
    assert states[2]["next_actions"][0]["action"] == "replace"
    assert states[3]["next_actions"][0] == TEST
    assert states[4]["next_actions"] == [DONE]


def test_retrieval_route_only_permits_text_drafts(project):
    flags = ("--skill", "prompt", "--operation", "retrieval")
    route = project.cli("route", *flags)
    assert route["action"] == "delegate" and "work_eligible" not in route
    project.spec.update(operation="retrieval")
    assert project.work(*flags, ok=False)["action"] == "hold"
    assert not project.calls.exists()
    project.script(["fixture draft"])
    result = project.cli("run", *flags, "--data", "synthetic", "--allow-zai")
    assert "fixture draft" in result["answer"] and "patch" not in result


def test_two_failed_corrections_escalate(project):
    project.script(
        [
            READ,
            TEST,
            {**EDIT, "text": "one\n"},
            TEST,
            {**EDIT, "text": "two\n"},
            TEST,
            DONE,
        ]
    )
    result = project.work(ok=False)
    assert result["action"] == "escalate" and result["reason"] == "failed-twice"
    assert result["turns"] == 6
    assert not result["checks"]["rounding"]["passed"]


def test_deadline_and_turn_boundaries(project):
    project.spec["limits"] = {"max_turns": 2}
    assert project.work(ok=False)["turns"] == 2
    assert project.work("--retry", ok=False)["action"] == "hold"
    assert len(project.calls.read_text().splitlines()) == 2


def test_source_changed_during_turn_blocks_next_send(project):
    project.script(SUCCESS, "(root / 'source.py').write_text('drift')")
    assert project.work(ok=False)["reason"] == "snapshot.changed"
    assert len(project.calls.read_text().splitlines()) == 1


def test_do_feature_requires_an_approved_phase_and_plan(project):
    project.spec.update(skill="do-feature", operation="implementation", risk="high")
    flags = ("--skill", "do-feature", "--operation", "implementation", "--risk", "high")
    project.work(*flags, ok=False)
    assert not project.calls.exists()
    project.spec["plan_revision"] = "approved-p1"
    result = project.work(*flags)
    assert result["control"] == "review"
    assert result["requested"]["model"] == "glm-5.3-flash"


def test_work_requires_authority_and_active_mode(project):
    project.manifest.write_text(json.dumps(project.spec))
    args = ("work", "--manifest", "scope.json", "--data", "synthetic")
    project.cli(*args, ok=False)
    project.cli("default")
    project.work(ok=False)
    assert not project.calls.exists()


def test_pause_between_actions_stops_the_loop(project):
    project.script(
        SUCCESS,
        f"""
import subprocess
subprocess.run([sys.executable,'-IB',{str(SCRIPT)!r},'hook'],
    env={{'CODEX_HOME':str(root/'profile')}},stdout=subprocess.DEVNULL,
    input=json.dumps(dict(hook_event_name='UserPromptSubmit',session_id='fixture',
        prompt='Выполни эту задачу без GLM')).encode(),check=True)
""",
    )
    project.work(ok=False)
    assert len(project.calls.read_text().splitlines()) == 1
    assert project.cli("stats")["in_flight"] == 0


def test_deadline_kills_late_reply_and_prevents_replay(project):
    project.spec["limits"] = {"timeout_seconds": 1}
    project.script(SUCCESS, "import time; time.sleep(3)")
    result = project.work(ok=False)
    assert result["reason"] == "budget.deadline"
    assert not result["retryable"] and result["turns"] == 1
    project.work("--retry", ok=False)
    assert project.cli("stats")["workers"]["usage_unknown"] == 1
    assert len(project.calls.read_text().splitlines()) == 1


def test_confirmed_prestart_failure_retries_under_original_budget(project):
    (project.path / "codex").unlink()
    result = project.work(ok=False)
    assert result["retryable"]
    project.script(SUCCESS)
    result = project.work("--retry")
    assert result["attempt"] == 2
    assert result["turns"] == 4
    assert result["missing_usage"]["input_tokens"] == 0
    project.work(ok=False)
    project.work("--retry", ok=False)
    stats = project.cli("stats")["workers"]
    assert stats["attempts"] == 2 and stats["input_tokens"] == 168
    assert stats["turns"] == 4 and not stats.get("usage_unknown")


def test_unknown_usage_and_partial_evidence(project):
    project.script(
        SUCCESS, "if i==0: usage = None\nif i==2: usage = {'input_tokens':7}"
    )
    result = project.work()
    assert result["usage"]["input_tokens"] == 91
    assert result["usage"]["output_tokens"] == 14
    assert result["missing_usage"]["input_tokens"] == 1
    assert result["missing_usage"]["output_tokens"] == 2
    assert project.cli("stats")["workers"]["input_tokens"] == 91


def test_missing_sandbox_stops_delivery(project, monkeypatch):
    import operation_io
    from session_work import run_check

    monkeypatch.setattr(operation_io, "BWRAP", "/unavailable-fixture")
    with project.source.open() as handle, pytest.raises(operation_io.LaunchFailed):
        run_check("pass", {}, handle.fileno(), float("inf"))


@pytest.mark.parametrize(
    "extra",
    [
        "print(json.dumps(dict(type='turn.started',model='other')))",
        "(root/'scope.json').write_text('{}')",
        "(root/'immutable.py').write_text('pass')",
    ],
)
def test_config_or_input_drift_during_work_never_publishes(project, extra):
    project.script(SUCCESS, extra)
    project.work(ok=False)
    assert len(project.calls.read_text().splitlines()) == 1
    assert not list(project.home.rglob("*.patch"))


def test_unapproved_feedback_is_never_forwarded(project):
    project.spec["checks"]["rounding"].pop("feedback")
    project.script([READ, TEST, EDIT, TEST, DONE])
    project.work()
    assert "rounding case" not in project.calls.read_text()


def test_new_file_absence_and_no_final_newline(project):
    project.source.unlink()
    project.spec["inputs"]["calc"]["sha256"] = None
    project.checker.write_text(
        project.checker.read_text().replace(r"correct\n", "correct")
    )
    project.spec["checks"]["rounding"] = project.entry(project.checker)
    project.script([READ, {**EDIT, "text": "correct"}, TEST, DONE])
    result = project.work()
    assert not project.source.exists()
    subprocess.run(["git", "apply", result["patch"]], cwd=project.path, check=True)
    assert project.source.read_bytes() == b"correct"


def test_duplicate_in_flight_work_is_not_launched(project):
    project.script(
        SUCCESS,
        f"""
if i==0:
    import subprocess
    other = subprocess.run([sys.executable, '-IB', {str(SCRIPT)!r}, 'work',
        '--manifest','scope.json','--allow-zai','--data','synthetic'],
        cwd=root,env={{'CODEX_HOME':str(root/'profile'),'CODEX_THREAD_ID':'fixture','PATH':str(root)}},
        input=b'fix rounding', capture_output=True, timeout=4)
    assert other.returncode==2 and 'Duplicate operation' in json.loads(other.stdout)['reason']
""",
    )
    assert project.work()["turns"] == 4
    assert len(project.calls.read_text().splitlines()) == 4


def test_verify_is_read_only_without_a_send_grant(project):
    project.work()
    result = project.cli(
        "work", "--manifest", "scope.json", "--verify", "--data", "synthetic"
    )
    assert result["action"] == "verified"
    assert len(project.calls.read_text().splitlines()) == 4


def test_interrupted_inference_counts_unknown_once(project):
    import session_worker

    job = {
        "status": "running",
        "lease": "lease-fixture",
        "turns": [],
        "pending_turn": True,
    }
    state = {"jobs": {"a": job}}
    for _ in range(2):
        session_worker.reconcile(state, project.path)
    assert job["status"] == "interrupted"
    assert state["totals"]["usage_unknown"] == 1
    assert state["totals"]["turns"] == 1
    assert state["totals"]["attempts"] == 1


def test_alias_read_cannot_expose_another_file(project):
    other = project.path / "read_only.py"
    other.write_text("unselected text")
    project.spec["inputs"]["other"] = project.entry(other)
    project.script([READ, {**EDIT, "file": "other"}])
    project.work(ok=False)
    assert "unselected text" not in project.calls.read_text()


def test_first_request_is_bounded_even_once_encoded(project):
    project.manifest.write_text(json.dumps(project.spec))
    project.cli(
        "work",
        "--manifest",
        "scope.json",
        "--data",
        "synthetic",
        "--allow-zai",
        data="x" * 131072,
        ok=False,
    )
    assert not project.calls.exists()


def test_work_holds_on_a_failed_check_after_an_initial_pass(project):
    project.script([READ, EDIT, TEST, {**EDIT, "text": "wrong\n"}, TEST, DONE])
    result = project.work(ok=False)
    assert not result["checks"]["rounding"]["passed"]
    assert not list(project.home.rglob("*.patch"))


@pytest.mark.parametrize("exit_code", [0, 1])
def test_measured_usage_survives_missing_answer(project, exit_code):
    project.script(
        SUCCESS,
        f"""
print(json.dumps(dict(type='turn.completed', usage=usage)))
sys.exit({exit_code})""",
    )
    result = project.work(ok=False)
    assert result["action"] == "hold"
    assert result["reason"] == (
        "worker.unavailable" if exit_code else "worker.no_answer"
    )
    assert result["usage"]["input_tokens"] == 42
    stats = project.cli("stats")["workers"]
    assert stats["input_tokens"] == 42 and stats["attempts"] == 1
    assert not stats.get("usage_unknown")


def test_empty_new_file_is_delivered(project):
    project.source.unlink()
    project.spec["inputs"]["calc"]["sha256"] = None
    project.checker.write_text(project.checker.read_text().replace(r"correct\n", ""))
    project.spec["checks"]["rounding"] = project.entry(project.checker)
    project.script([READ, {**EDIT, "text": ""}, TEST, DONE])
    result = project.work()
    subprocess.run(["git", "apply", result["patch"]], cwd=project.path, check=True)
    assert project.source.read_bytes() == b""


@pytest.mark.parametrize("stage", ["before", "after_read", "finish", "verify"])
def test_work_requires_actual_git_revision_even_for_unchanged_inputs(project, stage):
    from test_skill_inventory import fixture_git

    root = project.path
    fixture_git(root, "init", "--quiet", "--template=")
    for count in range(2):
        fixture_git(
            root,
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            f"Revision {count}",
        )
    project.spec["base_revision"] = fixture_git(root, "rev-parse", "HEAD")
    other = fixture_git(root, "rev-parse", "HEAD^")
    if stage in ("after_read", "finish"):
        project.script(
            SUCCESS,
            f"""
if i == {0 if stage == "after_read" else 3}:
    import subprocess
    subprocess.run(['/usr/bin/git','update-ref','HEAD','{other}'],cwd=root,check=True)
""",
        )
        project.work(ok=False)
        assert len(project.calls.read_text().splitlines()) == (
            1 if stage == "after_read" else 4
        )
        assert not list(project.home.rglob("*.patch"))
    else:
        if stage == "verify":
            project.work()
        fixture_git(root, "update-ref", "HEAD", other)
        args = ["--verify"] if stage == "verify" else []
        project.work(*args, ok=False)
        if stage == "before":
            assert not project.calls.exists()


def test_timeout_after_metered_completion_counts_usage(project):
    project.spec["limits"] = {"timeout_seconds": 1}
    project.script(
        SUCCESS,
        """
import time
print(json.dumps(dict(type='turn.completed', usage=usage)), flush=True)
time.sleep(3)
""",
    )
    result = project.work(ok=False)
    assert result["usage"]["input_tokens"] == 42
    assert project.cli("stats")["workers"]["input_tokens"] == 42
    assert not list(project.home.rglob("*.patch"))


def test_prestart_failure_does_not_consume_only_turn(project):
    project.spec["limits"] = {"max_turns": 1}
    (project.path / "codex").unlink()
    result = project.work(ok=False)
    assert result["retryable"] and result["turns"] == 0


def test_termination_reaps_isolated_codex(project):
    project.spec["limits"] = {"timeout_seconds": 2}
    project.script(
        SUCCESS,
        """
import signal, time
os.kill(os.getppid(),signal.SIGTERM)
time.sleep(4)
(root/"survived").touch()
""",
    )
    project.manifest.write_text(json.dumps(project.spec))
    result = subprocess.run(
        [
            sys.executable,
            "-IB",
            SCRIPT,
            "work",
            "--manifest",
            "scope.json",
            "--allow-zai",
            "--data",
            "synthetic",
        ],
        cwd=project.path,
        env={
            "PATH": str(project.path),
            "CODEX_HOME": str(project.home),
            "CODEX_THREAD_ID": "fixture",
        },
        input=b"fix rounding",
        capture_output=True,
        timeout=8,
    )
    assert project.cli("stats")["in_flight"] == 0
    assert result.returncode == 2
    assert not (project.path / "survived").exists()


@pytest.mark.parametrize("empty_first", [True, False])
@pytest.mark.parametrize("new", [True, False])
def test_mixed_empty_and_nonempty_patch(project, empty_first, new):
    empty = {"path": "empty.py", "sha256": None}
    inputs = project.spec["inputs"]
    project.spec["inputs"] = (
        {"empty": empty} | inputs if empty_first else inputs | {"empty": empty}
    )
    if new:
        project.source.unlink()
        inputs["calc"]["sha256"] = None
    project.checker.write_text(
        project.checker.read_text().replace("{'calc'}", "{'calc','empty'}")
    )
    project.spec["checks"]["rounding"] = project.entry(project.checker)
    project.spec["outputs"].append("empty")
    project.script(
        [
            READ,
            EDIT,
            {**READ, "file": "empty"},
            {**EDIT, "file": "empty", "text": ""},
            TEST,
            DONE,
        ]
    )
    result = project.work()
    subprocess.run(["git", "apply", result["patch"]], cwd=project.path, check=True)
    assert (project.path / "empty.py").read_bytes() == b""
    assert project.source.read_bytes() == b"correct\n"


def test_rejected_action_retains_terminal_usage(project):
    project.script(
        SUCCESS,
        """
print(json.dumps(dict(type='item.completed',item=dict(type='command_execution'))))
""",
    )
    result = project.work(ok=False)
    assert result["action"] == "hold" and result["turns"] == 1
    assert result["reason"] == "worker.rejected_output"
    assert result["usage"]["input_tokens"] == 42
    assert project.cli("stats")["workers"]["input_tokens"] == 42
    assert not list(project.home.rglob("*.patch"))


def test_partial_counter_does_not_appear_complete_in_stats(project):
    project.script(SUCCESS, "if i==2: usage = {'input_tokens':7}")
    result = project.work()
    stats = project.cli("stats")["workers"]
    assert stats["missing_usage"] == result["missing_usage"]
    assert stats["missing_usage"]["output_tokens"] == 1
    assert stats["missing_usage"]["input_tokens"] == 0


def test_invalid_tail_keeps_one_metered_receipt_and_rejects_answer(project):
    project.script(
        SUCCESS,
        """
print(json.dumps(dict(type='turn.completed', usage=usage)))
print('incomplete')
sys.exit(1)""",
    )
    result = project.work(ok=False)
    assert result["action"] == "hold"
    assert result["usage"]["input_tokens"] == 42
    assert project.cli("stats")["workers"]["input_tokens"] == 42


def test_duplicate_completion_does_not_double_count(project):
    project.script(
        SUCCESS, "print(json.dumps(dict(type='turn.completed', usage=usage)))"
    )
    result = project.work(ok=False)
    assert result["usage"] == {}
    assert project.cli("stats")["workers"]["usage_unknown"] == 1


def test_local_preparation_and_correction(project):
    spec = local_scope(project)
    spec["checks"]["rounding"]["feedback"] = ["rounding case"]
    args = SCOPE_ARGS
    result = project.cli("prepare", *args, data=json.dumps(spec))
    assert result["action"] == "prepared"
    assert not project.calls.exists()
    project.script(
        [dict(EDIT, text="wrong"), EDIT],
        """
schema = pathlib.Path(sys.argv[sys.argv.index('--output-schema')+1])
assert schema.parent == pathlib.Path(os.environ["CODEX_HOME"])
assert json.loads(schema.read_text())["properties"]["action"]["enum"] == ["replace", "read", "block"]
""",
    )
    response = project.cli("work", *args, "--allow-local")
    assert response["action"] == "handoff"
    assert response["requested"]["model"] == "fixture-medium"
    calls = project.calls.read_text().splitlines()
    assert len(calls) == 2 and "original" in calls[0] and "rounding case" in calls[1]
    assert (
        project.cli("work", *args, "--verify")["patch_sha256"]
        == response["patch_sha256"]
    )
    assert project.cli("stats")["local"]["turns"] == 2
    assert project.source.read_text() == "original\n"
    project.source.write_text("changed")
    assert project.cli("work", *args, "--verify", ok=False)["action"] == "hold"


def local_scope(project: Project) -> dict:
    from test_session_mode import setup_local

    setup_local(project.home)
    project.cli("local")
    return dict(
        inputs={"calc": {"path": "source.py"}},
        outputs=["calc"],
        checks={"rounding": {"path": "immutable.py"}},
        base_revision="fixture",
    )


SCOPE_ARGS = ("--data", "synthetic", "--manifest", "scope.json")


@pytest.mark.parametrize(
    "case",
    [
        "protected",
        "symlink",
        "undeclared",
        "overwrite",
        "checker",
        "unapproved",
        "digest",
    ],
)
def test_prepare_refuses_unsafe_scope_without_launch(project, case):
    spec = local_scope(project)
    target = spec["inputs"]["calc"]
    if case == "protected":
        target["path"] = ".env"
    elif case == "symlink":
        (project.path / "link").symlink_to(project.source)
        target["path"] = "link"
    elif case == "undeclared":
        spec["outputs"] = ["other"]
    elif case == "overwrite":
        project.manifest.write_text("existing")
    elif case == "checker":
        spec["checks"]["rounding"]["path"] = target["path"]
    elif case == "unapproved":
        spec["inputs"]["other"] = dict(path="absent", new=True)
    else:
        target["sha256"] = "untrusted"
    result = project.cli("prepare", *SCOPE_ARGS, data=json.dumps(spec), ok=False)
    assert result["action"] == "hold" and not project.calls.exists()
    if case == "overwrite":
        assert project.manifest.read_text() == "existing"
    else:
        assert not project.manifest.exists()


def test_prepare_pins_git_and_absent_output(project):
    spec = local_scope(project)
    spec["inputs"]["calc"] = dict(path="absent.py", new=True)
    spec.pop("base_revision")
    from test_skill_inventory import fixture_git

    fixture_git(project.path, "init", "-q", "--template=")
    fixture_git(
        project.path,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "base",
        "--allow-empty",
    )
    project.cli("prepare", *SCOPE_ARGS, data=json.dumps(spec))
    prepared = json.loads(project.manifest.read_bytes())
    assert prepared["base_revision"] == fixture_git(project.path, "rev-parse", "HEAD")
    assert prepared["inputs"]["calc"]["sha256"] is None
    assert prepared["checks"]["rounding"] == project.entry(project.checker)
    (project.path / "absent.py").write_text("unexpected")
    project.cli("work", *SCOPE_ARGS, "--allow-local", ok=False)
    assert not project.calls.exists()


@pytest.mark.parametrize("restricted", [True, False])
def test_local_read_only_context_and_correction_limit(project, restricted):
    spec = local_scope(project)
    spec["inputs"]["extra"] = dict(path="aux.py")
    project.checker.write_text(
        project.checker.read_text().replace("{'calc'}", "{'calc', 'extra'}")
    )
    (project.path / "aux.py").write_text("extra evidence")
    project.cli("prepare", *SCOPE_ARGS, data=json.dumps(spec))
    project.script(
        [dict(READ, file="extra"), *[dict(EDIT, text=f"bad-{i}") for i in range(3)]]
    )
    flags = ["--local-only"] if restricted else []
    result = project.cli("work", *SCOPE_ARGS, "--allow-local", *flags, ok=False)
    if restricted:
        assert result["action"] == "hold" and "selection" not in result
    else:
        assert result["action"] == "escalate"
    assert result["turns"] == 4 and not result["checks"]["rounding"]["passed"]
    calls = project.calls.read_text().splitlines()
    assert "extra evidence" not in calls[0] and "extra evidence" in calls[1]
    assert project.source.read_text() == "original\n"
    assert not list((project.home / "delegation").glob("*.patch"))


def test_local_switch_during_work_prevents_delivery_and_preserves_usage(project):
    spec = local_scope(project)
    project.cli("prepare", *SCOPE_ARGS, data=json.dumps(spec))
    project.script(
        [EDIT],
        f"""
import subprocess
subprocess.run([sys.executable,'-IB',{str(SCRIPT)!r},'glm'], check=True,
    stdout=subprocess.DEVNULL,
    env={{'CODEX_HOME':str(root/'profile'),'CODEX_THREAD_ID':'fixture'}})
""",
    )
    result = project.cli("work", *SCOPE_ARGS, "--allow-local", ok=False)
    assert result["reason"] == "session.inactive"
    stats = project.cli("stats")
    assert stats["mode"] == "glm" and not stats["workers"]
    assert stats["local"]["turns"] == stats["local"]["failed"] == 1
    assert not list(project.home.rglob("*.patch"))


def test_local_plan_and_checker_pins(project):
    spec = local_scope(project)
    args = (*SCOPE_ARGS, "--skill", "do-feature", "--operation", "fix")
    project.cli("prepare", *args, data=json.dumps(spec), ok=False)
    spec["plan_revision"] = "approved"
    project.cli("prepare", *args, data=json.dumps(spec))
    project.checker.write_text("changed")
    project.cli("work", *args, "--allow-local", ok=False)
    assert not project.calls.exists()


@pytest.mark.parametrize("reply", [TEST, DONE, dict(EDIT, note="unexpected")])
def test_local_output_schema_is_enforced_by_controller(project, reply):
    spec = local_scope(project)
    project.cli("prepare", *SCOPE_ARGS, data=json.dumps(spec))
    project.script([reply])
    result = project.cli("work", *SCOPE_ARGS, "--allow-local", ok=False)
    assert result["reason"].startswith("action.")
    assert result["turns"] == 1
    assert not list(project.home.rglob("*.patch"))


def test_local_empty_outputs_cannot_prepare_or_launch(project):
    spec = local_scope(project)
    spec["outputs"] = []
    project.cli("prepare", *SCOPE_ARGS, data=json.dumps(spec), ok=False)
    assert not project.manifest.exists()
    project.spec["outputs"] = []
    project.manifest.write_text(json.dumps(project.spec))
    project.cli("work", *SCOPE_ARGS, "--allow-local", ok=False)
    assert not project.calls.exists()


DESTINATIONS = [("local", "--allow-local", "spark-qwen"), ("glm", "--allow-zai", "ZAI")]
PRIVATE_SCOPE = ("--manifest", "scope.json", "--data", "private", "--private-approved")


@pytest.mark.parametrize(("mode", "flag", "provider"), DESTINATIONS)
def test_authorized_private_assignment(project, mode, flag, provider):
    spec = local_scope(project)
    project.cli(mode)
    project.source.write_text("# internal implementation\ndef f(): return 0\n")
    project.cli("prepare", *PRIVATE_SCOPE[:-1], data=json.dumps(spec), ok=False)
    assert not project.manifest.exists()
    prepared = project.cli("prepare", *PRIVATE_SCOPE, data=json.dumps(spec))
    assert prepared["action"] == "prepared"
    assert json.loads(project.manifest.read_bytes())["provider"] == provider
    assert not project.calls.exists()
    project.cli("work", *PRIVATE_SCOPE[:-1], flag, ok=False)
    project.cli("work", *PRIVATE_SCOPE, ok=False)
    other = "--allow-zai" if mode == "local" else "--allow-local"
    project.cli("work", *PRIVATE_SCOPE, other, ok=False)
    project.cli("glm" if mode == "local" else "local")
    project.cli("work", *PRIVATE_SCOPE, other, ok=False)
    assert not project.calls.exists()
    project.cli(mode)
    project.script([EDIT] if mode == "local" else SUCCESS)
    result = project.cli("work", *PRIVATE_SCOPE, flag)
    assert result["action"] == "handoff"
    assert result["requested"]["provider"] == provider
    assert result["checks"]["rounding"]["passed"]
    assert "internal implementation" in project.calls.read_text()
    project.cli("work", *PRIVATE_SCOPE, "--verify", other, ok=False)
    assert (
        project.cli("work", *PRIVATE_SCOPE, "--verify")["patch_sha256"]
        == result["patch_sha256"]
    )
    assert project.source.read_text().startswith("# internal")


@pytest.mark.parametrize(("mode", "flag", "provider"), DESTINATIONS)
def test_authorized_private_text(project, mode, flag, provider):
    local_scope(project)
    project.cli(mode)
    project.script(["summary"])
    packet = "Internal design notes. Test log: calc.py:45 expected 7, received 8."
    args = ("run", "--data", "private", flag)
    project.cli(*args, data=packet, ok=False)
    assert not project.calls.exists()
    result = project.cli(*args, "--private-approved", data=packet)
    assert result["selection"]["provider"] == provider
    assert packet in project.calls.read_text()
    assert result["answer"] == '"summary"'


@pytest.mark.parametrize(("mode", "flag", "provider"), DESTINATIONS)
def test_draft_blocks_sensitive_content_before_start(project, mode, flag, provider):
    local_scope(project)
    project.cli(mode)
    message = "error: password=" + "synthetic-marker"
    result = project.cli(
        "run", "--data", "private", flag, "--private-approved", data=message, ok=False
    )
    assert result["action"] == "hold" and "synthetic-marker" not in str(result)
    assert not project.calls.exists()


@pytest.mark.parametrize(("mode", "flag", "provider"), DESTINATIONS)
@pytest.mark.parametrize("location", ["objective", "file", "feedback", "reply"])
def test_private_content_cannot_cross_boundary(project, mode, flag, provider, location):
    spec = local_scope(project)
    project.cli(mode)
    marker = "fixture-canary"
    unsafe = "test output: password=" + marker
    objective = unsafe if location == "objective" else "fix the calculation"
    if location == "file":
        project.source.write_text(unsafe)
    if location == "feedback":
        spec["checks"]["rounding"]["feedback"] = [unsafe]
    if location in ("file", "feedback"):
        result = project.cli("prepare", *PRIVATE_SCOPE, data=json.dumps(spec), ok=False)
        assert not project.manifest.exists()
        project.spec.update(
            data="private",
            provider=provider,
            checks={
                "rounding": project.entry(project.checker)
                | {"feedback": spec["checks"]["rounding"].get("feedback", [])}
            },
        )
        project.spec["inputs"]["calc"] = project.entry(project.source)
        project.manifest.write_text(json.dumps(project.spec))
    else:
        project.cli("prepare", *PRIVATE_SCOPE, data=json.dumps(spec))
    project.script([dict(EDIT, text=unsafe)])
    result = project.cli("work", *PRIVATE_SCOPE, flag, data=objective, ok=False)
    assert result["action"] == "hold" and marker not in str(result)
    if location == "reply":
        assert len(project.calls.read_text().splitlines()) == 1
        assert marker not in project.calls.read_text()
        assert result["usage"]["input_tokens"] == 42
    else:
        assert not project.calls.exists()
    for path in (project.home / "delegation").iterdir():
        assert marker not in path.read_text()


@pytest.mark.parametrize(("mode", "flag", "provider"), DESTINATIONS)
def test_private_worker_unavailable_does_not_fall_back(project, mode, flag, provider):
    spec = local_scope(project)
    project.cli(mode)
    project.cli("prepare", *PRIVATE_SCOPE, data=json.dumps(spec))
    project.script([READ], "sys.exit(1)")
    result = project.cli("work", *PRIVATE_SCOPE, flag, ok=False)
    assert result["action"] == "hold" and result["requested"]["provider"] == provider
    assert len(project.calls.read_text().splitlines()) == 1
    assert project.cli("status")["mode"] == mode


def test_private_input_cannot_be_relabelled_or_bypass_protected_paths(project):
    spec = local_scope(project)
    spec["inputs"]["calc"]["path"] = ".env"
    project.cli("prepare", *PRIVATE_SCOPE, data=json.dumps(spec), ok=False)
    assert not project.manifest.exists()
    spec["inputs"]["calc"]["path"] = "source.py"
    project.cli("prepare", *PRIVATE_SCOPE, data=json.dumps(spec))
    project.cli("work", *SCOPE_ARGS, "--allow-local", ok=False)
    project.cli("work", *SCOPE_ARGS, "--allow-local", "--private-approved", ok=False)
    assert not project.calls.exists()


@pytest.mark.parametrize("data", ["synthetic", "public", "private"])
def test_worker_output_screening_retains_metering(project, data):
    local_scope(project)
    marker = "canary-example"
    project.script(["api_key=" + marker])
    flags = ["--private-approved"] if data == "private" else []
    result = project.cli("run", "--allow-local", "--data", data, *flags, ok=False)
    assert result["reason"] == "Output screening failed"
    assert marker not in str(result) and "answer" not in result
    assert project.cli("stats")["local"]["input_tokens"] == 42


@pytest.mark.parametrize("local", [True, False])
def test_auto_work_binds_recipient_and_requires_verified_outcome(project, local):
    spec = local_scope(project)
    project.cli("auto")
    extra = project.path / "extra.py"
    extra.write_text("LIMIT = 36\n")
    spec["inputs"]["helper"] = {"path": "extra.py"}
    project.checker.write_text(
        project.checker.read_text().replace("{'calc'}", "{'calc', 'helper'}")
    )
    operation = "documentation" if local else "fix"
    args = (*SCOPE_ARGS, "--operation", operation)
    grant = "--allow-local" if local else "--allow-zai"
    project.cli("prepare", *args, data=json.dumps(spec))
    manifest = json.loads(project.manifest.read_bytes())
    assert manifest["provider"] == ("spark-qwen" if local else "ZAI")
    project.script([EDIT], "assert '--output-schema' in sys.argv")
    project.cli("work", *args, "--allow-zai" if local else "--allow-local", ok=False)
    assert not project.calls.exists()
    result = project.cli("work", *args, grant)
    assert result["action"] == "handoff"
    assert "LIMIT = 36" in project.calls.read_text()
    assert result["turns"] == 1
    feedback = ("feedback", result["receipt"], "accepted")
    project.cli(*feedback, "--verified", ok=False)
    assert project.cli("work", *args, "--verify", "--offline")["action"] == "verified"
    project.cli(*feedback, ok=False)
    project.cli(*feedback, "--verified")
    assert project.cli("stats")["outcomes"] == {"accepted": 1}
    assert project.source.read_text() == "original\n"


def test_auto_preload_preserves_packet_budget(project):
    from session_work import Candidate, LIMIT

    project.spec["inputs"]["helper"] = {"path": "helper.py"}
    project.source.write_text("a" * (120 * 1024))
    (project.path / "helper.py").write_text("b" * (8 * 1024))
    from types import SimpleNamespace

    snapshot = SimpleNamespace(
        inputs={
            "calc": project.source.read_text(),
            "helper": (project.path / "helper.py").read_text(),
        },
        spec=project.spec,
        checkers={"rounding": "fixture"},
    )
    candidate = Candidate(snapshot, "fix", automatic=True)
    candidate.include_dependencies()
    assert len(candidate.packet(12)) <= LIMIT
    assert READ | {"file": "helper"} in candidate.next_actions()
