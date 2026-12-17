"""Offline execution cases. All external effect stand-ins live in disposable roots."""

import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

import test_routing_acceptance
import test_skill_inventory
from operation_receipts import verify_execution
from test_routing_acceptance import (
    ROOT,
    executor_observations,
    local_session,
    observed,
    request,
    review_context,
)

safe_tmp_path = test_skill_inventory.safe_tmp_path
registry_file = test_routing_acceptance.registry_file
SCRIPT = ROOT / "scripts/run_operation.py"
VERIFY = {"artifact": "independent-fixture-check"}
PROVIDER = """
import json
import os
import socket
import sys
import time

packet = json.load(sys.stdin)
task = json.loads(packet["task"])
mode = task.get("mode")
binding = packet["selection"]["binding"]
print("READY", file=sys.stderr, flush=True)
if mode == "retry" and packet["attempt"] == 1:
    sys.exit(75)
if mode == "unavailable":
    time.sleep(task.get("pause", 0))
    sys.exit(75)
if mode == "quiet" or mode == "timeout":
    time.sleep(task["pause"])
if mode == "fork":
    if os.fork() == 0:
        while True:
            print("fixture child active", file=sys.stderr, flush=True)
            time.sleep(0.03)
    time.sleep(5)
if mode == "diagnostic":
    sys.exit(0)
if mode == "isolation":
    assert "OPERATION_TEST_ENV" not in os.environ
    assert not os.path.exists(task["host"])
    assert not os.path.exists("/bin/sh")
    for fd in range(3, 32):
        try:
            os.fstat(fd)
        except OSError:
            continue
        sys.exit(7)
    with socket.socket() as connection:
        connection.settimeout(0.2)
        assert connection.connect_ex(("192.0.2.1", 443)) != 0
    assert open(packet["inputs"][0]["sandbox_path"]).read() == "permitted"
    try:
        open(packet["inputs"][0]["sandbox_path"], "w")
    except OSError:
        pass
    else:
        sys.exit(6)
answer = {
    "format": 1,
    **{k: packet[k] for k in (
        "operation_ref", "attempt", "input_revision", "base_revision", "plan_revision", "change_revision"
    )},
    "observed": packet["selection"],
    "answer": task.get("answer", "The final answer is complete."),
    "usage": {"input": 9, "cache_read": 3, "output": 5},
    "actions": {action["id"]: task["proposals"][action["id"]] for action in packet["actions"]},
}
if "review" in task:
    answer["review"] = task["review"]
if mode == "stale":
    answer["attempt"] -= 1
with open("/answer.json", "w") as stream:
    json.dump(answer, stream)
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def saved(path, value):
    path.write_text(json.dumps(value))
    return path


class Operation:
    def __init__(
        self, path, registry, *, task=None, choices=None, state_dir=None, **options
    ):
        self.root = path
        self.registry = registry
        self.workspace = path / "workspace"
        self.workspace.mkdir()
        self.state_dir = state_dir or path / "operations"
        self.state_dir.mkdir(mode=0o700, exist_ok=True)
        self.task = saved(path / "task.json", task or {})
        self.authority = path / "authority.json"
        provider = path / "provider.py"
        provider.write_text(PROVIDER)

        route = request(
            registry,
            **(
                {"operation": "retrieval", "input_data": ["synthetic"]}
                | (choices or {})
            ),
        )
        scope = route["scope"]
        scope["paths"] = [
            "answer.json",
            *(
                item["path"]
                for group in ("inputs", "actions")
                for item in options.get(group, [])
            ),
        ]
        route_preview = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "scripts/resolve_route.py"),
                "--registry",
                str(registry),
                "preview",
                "-",
            ],
            input=json.dumps(route),
            text=True,
            capture_output=True,
            check=True,
            timeout=5,
        )
        decision = json.loads(route_preview.stdout)
        candidates = [decision, *decision["fallback"]["reserves"]]
        self.spec = {
            "format": 1,
            "operation_ref": "fixture-operation",
            "policy_digest": route["policy_digest"],
            "route_request": route,
            "selection": decision["selection"],
            "skill": "do-feature",
            "skill_revision": digest(
                (ROOT / "Skills/development-workflows/do-feature/SKILL.md").read_bytes()
            ),
            "input_revision": digest(self.task.read_bytes()),
            "base_revision": "base-v1",
            "plan_revision": "plan-v1",
            "change_revision": "change-v1",
            "effect": "read-only",
            "deadline": time.time() + 8,
            "attempt_limit": 3,
            "input_limit": 16384,
            "output_limit": 16384,
            "workspace": str(self.workspace),
            "destination": "answer.json",
            "required_checks": list(VERIFY),
            "simulation": True,
            "adapters": {
                candidate["selection"]["binding"]: {
                    "selection": candidate["selection"],
                    "destination": candidate["data_destination"],
                    "executable": str(provider),
                    "sha256": digest(provider.read_bytes()),
                    "timeout_seconds": 2,
                }
                for candidate in candidates
                if candidate["selection"] is not None
            },
            **options,
        }
        self.state_path = self.state_dir / self.spec["operation_ref"] / "state.json"

    def argv(self, *args, script=None):
        saved(self.authority, self.spec)
        command = [sys.executable, "-B", str(SCRIPT)] if script is None else script
        return [
            *command,
            "--registry",
            str(self.registry),
            "--state-dir",
            str(self.state_dir),
            *args,
        ]

    def run(self, **kwargs):
        return subprocess.run(
            self.argv("run", str(self.authority), str(self.task)),
            text=True,
            capture_output=True,
            timeout=12,
            **kwargs,
        )

    def state(self):
        return json.loads(self.state_path.read_bytes())

    def review_proof(self, binding="independent", attempt=1, **overrides):
        selected = self.spec["adapters"][binding]["selection"]
        return {
            "kind": "synthetic",
            "source": "fixture-observer",
            "attempt": attempt,
            "policy_digest": self.spec["policy_digest"],
            "input_revision": self.spec["input_revision"],
            "binding": binding,
            "coordinates": {
                key: selected[key]
                for key in ("provider", "runner", "profile", "model", "effort")
            },
            "family": selected["model"],
            "catalog_revision": test_routing_acceptance.CATALOG,
            **overrides,
        }

    def verification(self, *, pin=None, **extra):
        evidence = {
            "format": 1,
            "operation_ref": self.spec["operation_ref"],
            "base_revision": self.spec["base_revision"],
            "plan_revision": self.spec["plan_revision"],
            "change_revision": self.spec["change_revision"],
            "answer_sha256": digest(
                (self.workspace / self.spec["destination"]).read_bytes()
            ),
            "checks": VERIFY,
            **extra,
        }
        evidence_path = saved(self.root / "verification.json", evidence)
        args = self.argv("verify", str(self.authority), str(evidence_path))
        if pin is not None:
            args.extend(
                [
                    "--verification-sha256",
                    digest(evidence_path.read_bytes()) if pin is True else pin,
                ]
            )
        return subprocess.run(
            args,
            text=True,
            capture_output=True,
            timeout=5,
        )


def test_r21_safe_retry_and_independent_acceptance(safe_tmp_path, registry_file):
    op = Operation(safe_tmp_path, registry_file, task={"mode": "retry"})
    result = op.run()
    assert result.returncode == 0, (result.stderr, result.stdout)
    assert json.loads(result.stdout)["status"] == "delivered"
    attempts = op.state()["attempts"]
    assert [row["outcome"] for row in attempts] == ["unavailable", "delivered"]
    assert attempts[0]["requested"] != attempts[1]["requested"]
    assert not op.state().get("accepted")
    assert op.verification(change_revision="stale").returncode != 0
    assert op.verification().returncode == 0
    assert op.state()["accepted"] is True
    assert json.loads(op.run().stdout)["status"] == "accepted"
    assert len(op.state()["attempts"]) == 2


def shared_operation(root, registry, name, mode=None, **options):
    folder = root / name
    folder.mkdir()
    choices = {"arguments": [f"--mode={mode}"]} if mode else {}
    return Operation(
        folder,
        registry,
        state_dir=root / "operations",
        operation_ref=name,
        choices=choices | options.pop("choices", {}),
        **options,
    )


def test_a15_concurrent_model_penalties_expire_independently(
    safe_tmp_path, registry_file
):
    root = safe_tmp_path
    unavailable = {"mode": "unavailable"}
    fast = shared_operation(root, registry_file, "fast-fails", "fast", task=unavailable)
    balanced = shared_operation(
        root, registry_file, "balanced-fails", "balanced", task=unavailable
    )
    before = time.time()
    rendezvous = root / "penalty-writers"
    rendezvous.mkdir()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [
            pool.submit(
                run_injected,
                op,
                f"""import time
from pathlib import Path
original = runner.os.replace
markers = Path({str(rendezvous)!r})
def replace(source, target):
    if target.name == "until.json":
        (markers / target.parent.name).touch()
        deadline = time.monotonic() + 3
        while len(list(markers.iterdir())) < 2:
            if time.monotonic() >= deadline:
                raise RuntimeError("Both model penalty writes must reach publication")
            time.sleep(0.01)
    return original(source, target)
runner.os.replace = replace""",
            )
            for op in (fast, balanced)
        ]
        for result in results:
            completed = result.result(timeout=10)
            assert completed.returncode == 1, (completed.stderr, completed.stdout)
            report = json.loads(completed.stdout)
            assert [row["outcome"] for row in report["attempts"]] == ["unavailable"]

    records = list((fast.state_dir / ".model-penalties").glob("*/until.json"))
    assert len(records) == 2
    for path in records:
        assert (
            before + 3600
            <= json.loads(path.read_bytes())["until"]
            <= time.time() + 3600
        )

    fast_retry = shared_operation(
        root,
        registry_file,
        "fast-retry",
        "fast",
        choices={"arguments": ["--mode=fast", "--effort=medium"]},
    )
    balanced_retry = shared_operation(root, registry_file, "balanced-retry", "balanced")
    for operation in (fast_retry, balanced_retry):
        report = json.loads(operation.run().stdout)
        assert report["status"] == "hold"
        assert "cooldown" in report["reason"]
        assert report["attempts"] == []
        assert report["remaining_attempts"] == 3

    fast_record = next(
        path
        for path in records
        if json.loads(path.read_bytes())["model"] == fast.spec["selection"]["model"]
    )
    record = json.loads(fast_record.read_bytes())
    saved(fast_record, record | {"until": time.time() - 1})
    assert json.loads(fast_retry.run().stdout)["status"] == "delivered"
    assert json.loads(balanced_retry.run().stdout)["attempts"] == []
    balanced_record = next(path for path in records if path != fast_record)
    record = json.loads(balanced_record.read_bytes())
    saved(balanced_record, record | {"until": time.time() - 1})
    assert json.loads(balanced_retry.run().stdout)["status"] == "delivered"


@pytest.mark.parametrize("interrupt", [False, True])
def test_penalty_update_recovers_without_relaunching_failed_model(
    safe_tmp_path, registry_file, interrupt
):
    op = shared_operation(
        safe_tmp_path, registry_file, "recover", task={"mode": "retry"}
    )
    fail = (
        "os._exit(91)"
        if interrupt
        else 'raise OSError(errno.EIO, "penalty write failed")'
    )
    result = run_injected(
        op,
        f"""original = runner.os.replace
def replace(source, target):
    if target.name == "until.json":
        {fail}
    return original(source, target)
runner.os.replace = replace""",
    )
    assert result.returncode == (91 if interrupt else 2), result.stdout
    assert [row["outcome"] for row in op.state()["attempts"]] == ["unavailable"]
    assert not (op.workspace / "answer.json").exists()
    pending = op.state()["attempts"][0]["pending_penalty_until"]
    assert not list((op.state_dir / ".model-penalties").glob("*/until.json"))

    retry = shared_operation(safe_tmp_path, registry_file, "cooled", "fast")
    report = json.loads(retry.run().stdout)
    assert report["status"] == "hold"
    assert "cooldown" in report["reason"]
    assert report["attempts"] == []
    assert report["remaining_attempts"] == 3
    assert not (retry.workspace / "answer.json").exists()

    unrelated = shared_operation(safe_tmp_path, registry_file, "unrelated", "balanced")
    assert json.loads(unrelated.run().stdout)["status"] == "delivered"

    assert json.loads(op.run().stdout)["status"] == "delivered"
    (record,) = (op.state_dir / ".model-penalties").glob("*/until.json")
    assert json.loads(record.read_bytes())["until"] == pending
    assert not list(record.parent.glob(".pending-*"))
    assert [row["outcome"] for row in op.state()["attempts"]] == [
        "unavailable",
        "delivered",
    ]
    assert json.loads(retry.run().stdout)["attempts"] == []


def test_cooldown_survives_rename_between_listing_and_read(
    safe_tmp_path, registry_file
):
    op = shared_operation(
        safe_tmp_path,
        registry_file,
        "rename-source",
        "fast",
        task={"mode": "unavailable"},
    )
    failed = run_injected(
        op,
        """original = runner.os.replace
def replace(source, target):
    if target.name == "until.json":
        raise OSError(errno.EIO, "penalty write failed")
    return original(source, target)
runner.os.replace = replace""",
    )
    assert failed.returncode == 2, failed.stdout
    expiry = op.state()["attempts"][0]["pending_penalty_until"]
    retry = shared_operation(safe_tmp_path, registry_file, "rename-reader", "fast")
    observed = run_injected(
        retry,
        """original = runner.penalty_expiry
def read(path, identity):
    if path.name.startswith(".pending-"):
        os.replace(path, path.with_name("until.json"))
    return original(path, identity)
runner.penalty_expiry = read""",
    )
    assert observed.returncode == 1, (observed.stderr, observed.stdout)
    assert json.loads(observed.stdout)["attempts"] == []
    (record,) = (op.state_dir / ".model-penalties").glob("*/until.json")
    assert json.loads(record.read_bytes())["until"] == expiry


def test_initial_penalty_write_failure_leaves_attempt_uncertain(
    safe_tmp_path, registry_file
):
    op = shared_operation(
        safe_tmp_path, registry_file, "stage-fails", task={"mode": "retry"}
    )
    failed = run_injected(
        op,
        """original = runner.os.replace
def replace(source, target):
    if target.name.startswith(".pending-"):
        raise OSError(errno.EIO, "pending penalty write failed")
    return original(source, target)
runner.os.replace = replace""",
    )
    assert failed.returncode == 2, failed.stdout
    assert [row["outcome"] for row in json.loads(failed.stdout)["attempts"]] == [
        "started"
    ]
    assert [row["outcome"] for row in op.state()["attempts"]] == ["started"]
    result = op.run()
    assert result.returncode == 2, result.stdout
    assert "uncertain" in json.loads(result.stdout)["reason"]
    assert len(op.state()["attempts"]) == 1
    assert not (op.workspace / "answer.json").exists()


def test_penalty_identity_separates_provider_and_simulation(
    safe_tmp_path, registry_file
):
    root = safe_tmp_path
    unavailable = {"mode": "unavailable"}
    cloud = shared_operation(
        root, registry_file, "cloud-model", "fast", task=unavailable
    )
    assert [row["outcome"] for row in json.loads(cloud.run().stdout)["attempts"]] == [
        "unavailable"
    ]

    local = local_session() | {
        "model": cloud.spec["selection"]["model"],
        "supported_efforts": ["medium"],
    }
    choices = {"session": local}
    simulated = shared_operation(
        root,
        registry_file,
        "local-simulation",
        "default",
        choices=choices,
        task=unavailable,
    )
    assert [
        row["outcome"] for row in json.loads(simulated.run().stdout)["attempts"]
    ] == ["unavailable"]
    retry = shared_operation(
        root, registry_file, "local-simulation-retry", "default", choices=choices
    )
    assert json.loads(retry.run().stdout)["attempts"] == []
    actual = shared_operation(
        root,
        registry_file,
        "local-actual",
        "default",
        choices=choices,
        simulation=False,
    )
    assert json.loads(actual.run().stdout)["status"] == "delivered"


def test_penalty_skips_only_to_an_already_approved_reserve(
    safe_tmp_path, registry_file
):
    root = safe_tmp_path
    unavailable = {"mode": "unavailable"}
    op = shared_operation(root, registry_file, "initial", "fast", task=unavailable)
    assert [row["outcome"] for row in json.loads(op.run().stdout)["attempts"]] == [
        "unavailable"
    ]
    successor = shared_operation(root, registry_file, "automatic", attempt_limit=1)
    report = json.loads(successor.run().stdout)
    assert report["status"] == "delivered"
    assert [row["binding"] for row in report["attempts"]] == ["bounded"]
    assert report["remaining_attempts"] == 0


@pytest.mark.parametrize("seconds", [True, 0, 10**100])
def test_penalty_policy_cli_rejects_invalid_duration(registry_file, seconds):
    test_routing_acceptance.mutate(
        registry_file,
        lambda registry: registry.update(
            offline_operation={"penalty_seconds": seconds}
        ),
    )
    result = test_routing_acceptance.cli(registry_file, "validate")
    assert result.returncode == 2, result.stdout
    assert "penalty_seconds" in result.stderr


def test_previous_registry_keeps_default_cooldown(safe_tmp_path, registry_file):
    test_routing_acceptance.mutate(
        registry_file, lambda registry: registry.pop("offline_operation", None)
    )
    result = test_routing_acceptance.cli(registry_file, "validate")
    assert result.returncode == 0, result.stderr
    op = shared_operation(
        safe_tmp_path,
        registry_file,
        "prior-policy",
        "fast",
        task={"mode": "unavailable"},
    )
    started = time.time()
    report = json.loads(op.run().stdout)
    assert [row["outcome"] for row in report["attempts"]] == ["unavailable"]
    (record,) = (op.state_dir / ".model-penalties").glob("*/until.json")
    assert (
        started + 3600 <= json.loads(record.read_bytes())["until"] <= time.time() + 3600
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [("provider", "spark-qwen"), ("model", "different"), ("simulation", 1)],
)
def test_invalid_penalty_identity_blocks_all_launches(
    safe_tmp_path, registry_file, field, value
):
    op = shared_operation(
        safe_tmp_path,
        registry_file,
        "failed-model",
        "fast",
        task={"mode": "unavailable"},
    )
    assert [row["outcome"] for row in json.loads(op.run().stdout)["attempts"]] == [
        "unavailable"
    ]
    (record,) = (op.state_dir / ".model-penalties").glob("*/until.json")
    saved(record, json.loads(record.read_bytes()) | {field: value})
    successor = shared_operation(safe_tmp_path, registry_file, "invalid-state")
    report = json.loads(successor.run().stdout)
    assert report["status"] == "hold"
    assert "penalty identity" in report["reason"]
    assert report["attempts"] == []


def test_penalty_state_symlink_blocks_launch(safe_tmp_path, registry_file):
    op = shared_operation(safe_tmp_path, registry_file, "unsafe-state", "fast")
    outside = safe_tmp_path / "outside"
    outside.mkdir(mode=0o700)
    (op.state_dir / ".model-penalties").symlink_to(outside, target_is_directory=True)
    report = json.loads(op.run().stdout)
    assert report["status"] == "hold"
    assert report["attempts"] == []
    assert list(outside.iterdir()) == []


def test_timeout_does_not_penalize_model(safe_tmp_path, registry_file):
    op = shared_operation(
        safe_tmp_path,
        registry_file,
        "timed-out",
        "fast",
        task={"mode": "timeout", "pause": 3},
    )
    op.spec["adapters"]["fast"]["timeout_seconds"] = 0.3
    report = json.loads(op.run().stdout)
    assert [row["outcome"] for row in report["attempts"]] == ["timeout"]
    retry = shared_operation(safe_tmp_path, registry_file, "after-timeout", "fast")
    assert json.loads(retry.run().stdout)["status"] == "delivered"


def test_r14_strict_cloud_ingress_cannot_launch(safe_tmp_path, registry_file):
    op = Operation(
        safe_tmp_path, registry_file, choices={"arguments": ["--mode=local-only"]}
    )
    result = op.run()
    assert result.returncode != 0
    assert "locally initiated" in result.stdout
    assert not op.state_path.exists()


def test_r14_local_sandbox_restricts_launch_environment_and_files(
    safe_tmp_path, registry_file
):
    session = local_session() | {"model": "unavailable-inherited-model"}
    candidate = observed(
        "synthetic-qwen-medium",
        "medium",
        provider="spark-qwen",
        profile="spark-qwen",
        contained=True,
        locality="local",
        tools={
            "read-files": {
                "status": "working",
                "source": "fixture",
                "locality": "local",
            }
        },
    )
    permitted = b"permitted"
    host = safe_tmp_path / "host-only.txt"
    host.write_text("host file")
    op = Operation(
        safe_tmp_path,
        registry_file,
        task={"mode": "isolation", "host": str(host)},
        choices={
            "session": session,
            "observations": [candidate],
            "arguments": ["--mode=local-only"],
            "required_tools": ["read-files"],
        },
        inputs=[{"path": "permitted.txt", "sha256": digest(permitted)}],
        simulation=False,
    )
    (op.workspace / "permitted.txt").write_bytes(permitted)
    result = op.run(env={**os.environ, "OPERATION_TEST_ENV": "fixture-only"})
    assert result.returncode == 0, (result.stderr, result.stdout)
    assert host.read_text() == "host file"
    assert not any(
        "192.0.2.1" in path.read_text(errors="ignore")
        for path in op.state_path.parent.glob("state.json")
    )


@pytest.mark.parametrize("mode", ["diagnostic", "stale"])
def test_r26_only_current_structured_answer_qualifies(
    safe_tmp_path, registry_file, mode
):
    op = Operation(safe_tmp_path, registry_file, task={"mode": mode})
    assert op.run().returncode != 0
    assert not (op.workspace / "answer.json").exists()
    assert all(row["outcome"] == "check_failed" for row in op.state()["attempts"])


def test_r25_shared_deadline_after_slow_candidates(safe_tmp_path, registry_file):
    op = Operation(safe_tmp_path, registry_file, task={"mode": "timeout", "pause": 5})
    op.spec["deadline"] = time.time() + 1.4
    for adapter in op.spec["adapters"].values():
        adapter["timeout_seconds"] = 0.9
    start = time.monotonic()
    assert op.run().returncode != 0
    assert time.monotonic() - start < 2.7
    attempts = op.state()["attempts"]
    assert [a["outcome"] for a in attempts] == ["timeout", "timeout"]
    assert op.run().returncode != 0
    assert len(op.state()["attempts"]) == 2


def test_r25_quiet_worker_within_budget_keeps_running(safe_tmp_path, registry_file):
    op = Operation(safe_tmp_path, registry_file, task={"mode": "quiet", "pause": 0.35})
    result = op.run()
    assert result.returncode == 0, (result.stderr, result.stdout)
    assert len(op.state()["attempts"]) == 1


def test_repeated_operation_cannot_extend_deadline_or_reset_attempts(
    safe_tmp_path, registry_file
):
    op = Operation(safe_tmp_path, registry_file)
    assert op.run().returncode == 0
    attempts = op.state()["attempts"]
    op.spec["deadline"] += 500
    op.spec["attempt_limit"] += 1
    assert op.run().returncode != 0
    assert op.state()["attempts"] == attempts


def test_r23_single_writer_and_interrupt(safe_tmp_path, registry_file):
    op = Operation(safe_tmp_path, registry_file, task={"mode": "quiet", "pause": 5})
    process = subprocess.Popen(
        op.argv("run", str(op.authority), str(op.task)),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        end = time.monotonic() + 3
        while not op.state_path.exists() or not op.state()["attempts"]:
            assert process.poll() is None and time.monotonic() < end
            time.sleep(0.01)
        second = op.run()
        assert second.returncode != 0
        assert "active" in second.stdout
        process.send_signal(signal.SIGTERM)
        process.communicate(timeout=3)
        assert process.returncode != 0
        assert len(op.state()["attempts"]) == 1
        assert op.state()["attempts"][0]["outcome"] == "interrupted"
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=3)


def run_injected(op, injection):
    """Inject a coordinator failure outside the sandbox."""
    code = (
        "import sys, os, errno; "
        f"sys.path.insert(0, {str(ROOT / 'scripts')!r}); "
        "import run_operation as runner; "
        f"exec({injection!r}); "
        "sys.exit(runner.main())"
    )
    return subprocess.run(
        op.argv(
            "run",
            str(op.authority),
            str(op.task),
            script=[sys.executable, "-B", "-c", code],
        ),
        text=True,
        capture_output=True,
        timeout=9,
    )


def run_with_fault(op, function):
    return run_injected(
        op, "original = runner.io.create\n" + function + "\nrunner.io.create = fault"
    )


def proposing(path, registry, *, effect="repeatable"):
    import base64

    actions = [
        {"id": "first", "path": "a.txt", "sha256": digest(b"published first")},
        {"id": "second", "path": "b.txt", "sha256": digest(b"published second")},
    ]
    proposals = {
        "first": base64.b64encode(b"published first").decode(),
        "second": base64.b64encode(b"published second").decode(),
    }
    return Operation(
        path, registry, task={"proposals": proposals}, effect=effect, actions=actions
    )


def test_r22_lost_receipt_resumes_only_unperformed_file_actions(
    safe_tmp_path, registry_file
):
    op = proposing(safe_tmp_path, registry_file)
    result = run_with_fault(
        op,
        "def fault(parent, name, data, check):\n original(parent, name, data, check)\n os._exit(79)\n",
    )
    assert result.returncode == 79
    first = op.workspace / "a.txt"
    before = first.stat()
    assert first.read_text() == "published first"
    assert not (op.workspace / "b.txt").exists()
    assert op.state()["checkpoint"] == "prepared"
    assert op.run().returncode == 0
    assert (op.workspace / "b.txt").read_text() == "published second"
    after = first.stat()
    assert (after.st_ino, after.st_mtime_ns, after.st_size) == (
        before.st_ino,
        before.st_mtime_ns,
        before.st_size,
    )
    assert len(op.state()["attempts"]) == 1
    assert op.verification().returncode == 0


def test_r23_conflicting_authoritative_effect_holds(safe_tmp_path, registry_file):
    op = proposing(safe_tmp_path, registry_file, effect="consequential")
    assert (
        run_with_fault(
            op,
            "def fault(parent, name, data, check):\n original(parent, name, data, check)\n os._exit(79)\n",
        ).returncode
        == 79
    )
    first = op.workspace / "a.txt"
    first.write_text("changed by the authoritative system")
    blocked = op.run()
    assert blocked.returncode != 0
    assert "effect is unknown" in blocked.stdout
    assert first.read_text() == "changed by the authoritative system"
    assert not (op.workspace / "b.txt").exists()
    assert not (op.workspace / "answer.json").exists()
    assert op.state()["attempts"][0]["effect_unknown"] is True


def test_r27_valid_answer_failed_delivery_is_private_and_recoverable(
    safe_tmp_path, registry_file
):
    op = Operation(safe_tmp_path, registry_file)
    fault = "def fault(parent, name, data, check):\n raise OSError(errno.ENOSPC, 'fixture delivery fault')\n"
    result = run_with_fault(op, fault)
    assert result.returncode != 0
    assert "Delivery pending" in result.stdout
    (attempt,) = op.state()["attempts"]
    assert attempt["outcome"] == "delivery_failed"
    assert attempt["model_finished"] is True
    assert attempt["output_delivered"] is False
    assert not attempt.get("accepted")
    saved_answer = op.state_path.parent / "attempt-1/result.json"
    assert saved_answer.stat().st_mode & 0o077 == 0
    assert (
        json.loads(saved_answer.read_bytes())["answer"]
        == "The final answer is complete."
    )
    assert op.run().returncode == 0
    assert len(op.state()["attempts"]) == 1


@pytest.mark.parametrize(
    "kind", ["task", "policy", "symlink", "existing", "adapter", "destination"]
)
def test_authority_mismatches_fail_closed(safe_tmp_path, registry_file, kind):
    op = Operation(safe_tmp_path, registry_file)
    destination = op.workspace / "answer.json"
    external = safe_tmp_path / "external"
    external.write_text("untouched")
    if kind == "task":
        op.task.write_text("different")
    elif kind == "policy":
        registry_file.write_bytes(registry_file.read_bytes() + b"\n")
    elif kind == "symlink":
        destination.symlink_to(external)
    elif kind == "existing":
        destination.write_text("existing output")
    elif kind == "adapter":
        adapter = next(iter(op.spec["adapters"].values()))
        Path(adapter["executable"]).write_text("raise Exception('tampered')")
    else:
        adapter = next(iter(op.spec["adapters"].values()))
        adapter["destination"] = "denied"
    assert op.run().returncode != 0
    assert external.read_text() == "untouched"
    assert not op.state_path.exists() or not any(
        a["started"] for a in op.state()["attempts"]
    )
    if kind == "existing":
        assert destination.read_text() == "existing output"


def test_another_operation_cannot_take_over_same_write_scope(
    safe_tmp_path, registry_file
):
    op = Operation(safe_tmp_path, registry_file, task={"mode": "quiet", "pause": 0.7})
    process = subprocess.Popen(
        op.argv("run", str(op.authority), str(op.task)),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        until = time.monotonic() + 3
        while not op.state_path.exists() or not op.state()["attempts"]:
            assert process.poll() is None and time.monotonic() < until
            time.sleep(0.01)
        op.spec["operation_ref"] = "other-operation"
        denied = op.run()
        assert denied.returncode != 0
        assert "writer is active" in denied.stdout
        older_output, older_errors = process.communicate(timeout=5)
        assert process.returncode == 0, (older_output, older_errors)
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=3)


def reviewing(
    path,
    registry,
    verdict,
    *,
    coverage=None,
    findings=(),
    unproven=(),
    stale_route=False,
    provisional=False,
    retry=False,
    attempts=(),
    revision="change-3",
    operation_ref="fixture-operation",
):
    context = review_context(attempts=attempts)
    context["change_revision"] = context["history"]["change_revision"] = revision
    observations = executor_observations()
    if provisional:
        context["provisional"] = True
        for item in observations:
            item.pop("identity", None)
    revisions = {
        name: context[name]
        for name in ("base_revision", "plan_revision", "change_revision")
    }
    if stale_route:
        revisions["change_revision"] = "change-unreviewed"
    files = ["a.py", "b.py"]
    return Operation(
        path,
        registry,
        operation_ref=operation_ref,
        choices={
            "operation": "review",
            "review": context,
            "observations": observations,
        },
        task={
            "mode": "retry" if retry else None,
            "review": {
                "verdict": verdict,
                "coverage": files if coverage is None else coverage,
                "findings": list(findings),
                "unproven": list(unproven),
            },
        },
        review={
            "paths": files,
            "phase_evidence": {
                "a.py": revisions
                | {
                    "change_revision": "earlier",
                    "reference": "phase-a",
                    "verified": True,
                },
            },
        },
        **revisions,
    )


@pytest.mark.parametrize(
    ("coverage", "findings", "unproven"),
    [
        (["a.py"], (), ()),
        (None, ("unexpected edit",), ()),
        (None, (), ("mandatory test missing",)),
        (None, ("NOT READY",), ()),
        (None, (), ("**NOT READY**",)),
    ],
)
def test_review_rejects_stale_coverage_and_conflicting_ready(
    safe_tmp_path, registry_file, coverage, findings, unproven
):
    op = reviewing(
        safe_tmp_path,
        registry_file,
        "READY",
        coverage=coverage,
        findings=findings,
        unproven=unproven,
    )
    assert op.run().returncode != 0
    assert {attempt["outcome"] for attempt in op.state()["attempts"]} == {
        "check_failed"
    }


@pytest.mark.parametrize(
    "line",
    [
        "1. NOT READY",
        "**Verdict**: NOT READY",
        "Final verdict: NOT READY — the required check failed.",
        "  2) > **Final verdict**: `NOT READY` — check the failing test.",
        "- **NOT READY**: one requirement remains unproven.",
        "NOT READY. The check failed.",
        "Verdict — READY WITH FIXES; a correction is required.",
        "Final **verdict:** ‘NOT READY’ (startup check incomplete).",
    ],
)
def test_r26_rejects_additional_verdict_in_structured_answer(
    safe_tmp_path, registry_file, line
):
    op = reviewing(safe_tmp_path, registry_file, "READY")
    task = json.loads(op.task.read_bytes()) | {
        "answer": f"Reviewed the candidate.\n{line}"
    }
    saved(op.task, task)
    op.spec["input_revision"] = digest(op.task.read_bytes())
    op.spec["attempt_limit"] = 1
    result = op.run()
    assert result.returncode == 1
    report = json.loads(result.stdout)
    assert report["status"] == "hold"
    assert report["attempts"][0]["reason"] == "Conflicting verdicts"


def test_missing_current_phase_evidence_restores_full_review(
    safe_tmp_path, registry_file
):
    op = reviewing(safe_tmp_path, registry_file, "READY")
    task = json.loads(op.task.read_bytes()) | {
        "answer": "The past review recorded NOT READY.\n"
        "Ready checks covered the interaction.\n"
        "Verdict tracking retains prior results.\n"
        "READY-made fixtures are available.\n"
        "READY_TO_START is a fixture marker.\n"
        "‘NOT READY’ was a value in the previous fixture."
    }
    saved(op.task, task)
    op.spec["input_revision"] = digest(op.task.read_bytes())
    assert op.run().returncode == 0
    assert op.verification(execution=op.review_proof(), pin=True).returncode == 0


@pytest.mark.parametrize(
    ("phase_overrides", "review_paths", "accepted"),
    [
        pytest.param(None, ["b.py"], False, id="missing-partial"),
        pytest.param(None, ["a.py", "b.py"], True, id="missing-full"),
        pytest.param(
            {"change_revision": "earlier"}, ["b.py"], False, id="stale-partial"
        ),
        pytest.param(
            {"change_revision": "earlier"}, ["a.py", "b.py"], True, id="stale-full"
        ),
        pytest.param({"base_revision": "earlier"}, ["b.py"], False, id="stale-base"),
        pytest.param({"plan_revision": "earlier"}, ["b.py"], False, id="stale-plan"),
        pytest.param({"verified": False}, ["b.py"], False, id="unverified-partial"),
        pytest.param({"verified": False}, ["a.py", "b.py"], True, id="unverified-full"),
        pytest.param({}, [], True, id="all-phases-current"),
    ],
)
def test_r26_mixed_phase_evidence_requires_full_review(
    safe_tmp_path, registry_file, phase_overrides, review_paths, accepted
):
    op = reviewing(safe_tmp_path, registry_file, "READY", coverage=review_paths)
    evidence = op.spec["review"]["phase_evidence"]
    evidence["a.py"]["change_revision"] = op.spec["change_revision"]
    if phase_overrides is not None:
        evidence["b.py"] = evidence["a.py"] | {"reference": "phase-b"} | phase_overrides

    result = op.run()
    if accepted:
        assert result.returncode == 0, (result.stderr, result.stdout)
        assert op.verification(execution=op.review_proof(), pin=True).returncode == 0
    else:
        assert result.returncode != 0, result.stdout
        assert {attempt["reason"] for attempt in op.state()["attempts"]} == {
            "Incomplete or stale review coverage"
        }


@pytest.mark.parametrize(
    "findings",
    [
        (),
        ("required test failed",),
        ("a.py:1 | Evidence: check failed | Impact: startup fails",),
        (
            "../a.py:1 | Evidence: check failed | Impact: startup fails | Next check: run test_a",
        ),
    ],
)
def test_conditional_review_requires_anchored_findings_and_stays_held(
    safe_tmp_path, registry_file, findings
):
    op = reviewing(safe_tmp_path, registry_file, "READY WITH FIXES", findings=findings)
    op.spec["attempt_limit"] = 1
    result = op.run()
    assert result.returncode == 1
    report = json.loads(result.stdout)
    assert report["status"] == "hold"
    assert report["remaining_attempts"] == 0
    assert report["attempts"][0]["outcome"] == "check_failed"
    assert not (op.workspace / op.spec["destination"]).exists()
    assert op.run().returncode == 1
    assert len(op.state()["attempts"]) == 1


@pytest.mark.parametrize("verdict", ["NOT READY", "READY WITH FIXES"])
def test_negative_review_delivers_but_blocks_acceptance_and_substitution(
    safe_tmp_path, registry_file, verdict
):
    finding = "a.py:1 | Evidence: check failed | Impact: startup fails | Next check: run test_a"
    op = reviewing(safe_tmp_path, registry_file, verdict, findings=(finding,))
    assert json.loads(op.run().stdout)["status"] == "delivered"
    delivered = json.loads((op.workspace / op.spec["destination"]).read_bytes())
    assert delivered["review"]["findings"] == [finding]
    assert op.verification(change_revision="stale").returncode != 0
    assert op.state()["checkpoint"] == "delivered"
    rejection = op.verification()
    assert rejection.returncode == 2
    assert json.loads(rejection.stdout)["status"] == "rejected"
    assert op.state()["checkpoint"] == "rejected"
    assert op.state()["accepted"] is False
    (attempt,) = op.state()["attempts"]
    assert attempt["verified"] is True
    assert attempt["rejected"] is True
    assert attempt["review_verdict"] == verdict
    assert attempt["output_delivered"] is True
    assert op.verification().returncode != 0
    assert op.run().returncode != 0
    assert op.state()["attempts"] == [attempt]


def test_revised_review_requires_current_recheck_evidence(safe_tmp_path, registry_file):
    op = reviewing(safe_tmp_path, registry_file, "READY")
    checks = VERIFY | {"recheck-startup": "startup-passed-on-the-candidate"}
    op.spec["required_checks"] = list(checks)
    assert json.loads(op.run().stdout)["status"] == "delivered"
    assert (
        json.loads(op.verification(execution=op.review_proof(), pin=True).stdout)[
            "status"
        ]
        == "hold"
    )
    stale = op.verification(
        execution=op.review_proof(),
        pin=True,
        plan_revision="earlier-plan",
        checks=checks,
    )
    assert json.loads(stale.stdout)["status"] == "hold"
    assert op.state()["checkpoint"] == "delivered"
    confirmed = op.verification(execution=op.review_proof(), pin=True, checks=checks)
    assert confirmed.returncode == 0
    assert json.loads(confirmed.stdout)["status"] == "accepted"
    assert op.state()["verification"]["checks"] == checks


def test_review_history_must_cover_the_authorized_change(safe_tmp_path, registry_file):
    op = reviewing(safe_tmp_path, registry_file, "READY", stale_route=True)
    assert op.run().returncode != 0
    assert not op.state_path.exists()


def test_r23_abrupt_owner_exit_never_replaces_uncertain_worker(
    safe_tmp_path, registry_file
):
    op = Operation(safe_tmp_path, registry_file, task={"mode": "fork"})
    for adapter in op.spec["adapters"].values():
        adapter["timeout_seconds"] = 5
    process = subprocess.Popen(
        op.argv("run", str(op.authority), str(op.task)),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    diagnostics = op.state_path.parent / "attempt-1/diagnostics"
    try:
        until = time.monotonic() + 3
        while (
            not diagnostics.exists()
            or "fixture child active" not in diagnostics.read_text()
        ):
            assert process.poll() is None and time.monotonic() < until
            time.sleep(0.02)
        process.kill()
        process.communicate(timeout=3)
        blocked = op.run()
        assert blocked.returncode != 0
        assert "executor or effect is uncertain" in blocked.stdout
        size = diagnostics.stat().st_size
        time.sleep(0.15)
        assert diagnostics.stat().st_size == size
        assert len(op.state()["attempts"]) == 1
        assert not (op.workspace / "answer.json").exists()
    finally:
        if process.poll() is None:
            process.kill()
            process.communicate(timeout=3)


def test_confirmed_effect_that_disappears_cannot_be_replayed(
    safe_tmp_path, registry_file
):
    op = proposing(safe_tmp_path, registry_file)
    fault = "def fault(parent, name, data, check):\n if name == 'b.txt': os._exit(79)\n original(parent, name, data, check)\n"
    assert run_with_fault(op, fault).returncode == 79
    assert (op.workspace / "a.txt").is_file()
    (op.workspace / "a.txt").unlink()
    blocked = op.run()
    assert blocked.returncode != 0
    assert "effect is unknown" in blocked.stdout
    assert not (op.workspace / "a.txt").exists()
    assert not (op.workspace / "b.txt").exists()


def test_r24_synthetic_remote_postcondition_survives_lost_receipt(
    safe_tmp_path, registry_file
):
    import base64

    revision = b"f" * 40 + b"\n"
    stand_in = "remote-ref"
    op = Operation(
        safe_tmp_path,
        registry_file,
        task={"proposals": {stand_in: base64.b64encode(revision).decode()}},
        effect="consequential",
        actions=[{"id": stand_in, "path": stand_in, "sha256": digest(revision)}],
    )
    local = safe_tmp_path / "synthetic-local-ref"
    tracking = safe_tmp_path / "synthetic-tracking-ref"
    local.write_bytes(revision)
    tracking.write_bytes(revision)
    lost = "def fault(parent, name, data, check):\n original(parent, name, data, check)\n os._exit(79)\n"
    assert run_with_fault(op, lost).returncode == 79
    remote = op.workspace / stand_in
    original = remote.stat()
    assert (
        local.read_bytes() == tracking.read_bytes() == remote.read_bytes() == revision
    )
    assert op.run().returncode == 0
    assert (
        local.read_bytes() == tracking.read_bytes() == remote.read_bytes() == revision
    )
    assert remote.stat().st_ino == original.st_ino
    assert remote.stat().st_mtime_ns == original.st_mtime_ns
    assert len(op.state()["attempts"]) == 1


def operation_with_input(path, registry):
    data = b"authorized input"
    tools = {
        "read-files": {"status": "working", "source": "fixture", "locality": "local"}
    }
    op = Operation(
        path,
        registry,
        choices={
            "observations": [
                selection | {"tools": tools} for selection in executor_observations()
            ],
            "required_tools": ["read-files"],
        },
        inputs=[{"path": "data.txt", "sha256": digest(data)}],
    )
    source = op.workspace / "data.txt"
    source.write_bytes(data)
    return op, source


def test_verify_holds_when_an_authorized_input_changed_after_delivery(
    safe_tmp_path, registry_file
):
    op, source = operation_with_input(safe_tmp_path, registry_file)
    assert op.run().returncode == 0
    source.write_bytes(b"input changed after delivery")
    denied = op.verification()
    assert denied.returncode != 0
    assert "Authorized input revision changed" in denied.stdout
    assert not op.state().get("accepted")
    assert not op.state()["attempts"][0].get("verified")


def test_recovery_holds_when_an_authorized_input_changed_before_publication(
    safe_tmp_path, registry_file
):
    op, source = operation_with_input(safe_tmp_path, registry_file)
    assert (
        run_with_fault(
            op, "def fault(parent, name, data, check): os._exit(79)"
        ).returncode
        == 79
    )
    assert op.state()["checkpoint"] == "prepared"
    source.write_bytes(b"input changed before recovery")
    denied = op.run()
    assert denied.returncode != 0
    assert "Authorized input revision changed" in denied.stdout
    assert not (op.workspace / "answer.json").exists()
    assert len(op.state()["attempts"]) == 1


def test_changed_input_after_launch_cannot_prepare_or_replace_result(
    safe_tmp_path, registry_file
):
    op, source = operation_with_input(safe_tmp_path, registry_file)
    fault = (
        "original = runner.io.wait_child\n"
        "def change(*args):\n"
        "    code = original(*args)\n"
        f"    runner.Path({str(source)!r}).write_bytes(b'changed after launch')\n"
        "    return code\n"
        "runner.io.wait_child = change\n"
    )
    denied = run_injected(op, fault)
    assert denied.returncode != 0
    assert not (op.workspace / "answer.json").exists()
    assert not (op.state_path.parent / "attempt-1/result.json").exists()
    (attempt,) = op.state()["attempts"]
    assert attempt["outcome"] == "input_changed"
    assert attempt["model_finished"] is True


def test_changed_input_at_publication_leaves_the_result_private(
    safe_tmp_path, registry_file
):
    op, source = operation_with_input(safe_tmp_path, registry_file)
    fault = (
        "def fault(parent, name, data, check):\n"
        f"    runner.Path({str(source)!r}).write_bytes(b'changed at publication')\n"
        "    original(parent, name, data, check)\n"
    )
    denied = run_with_fault(op, fault)
    assert denied.returncode != 0
    assert "Authorized input revision changed" in denied.stdout
    assert op.state()["checkpoint"] == "prepared"
    assert not (op.workspace / "answer.json").exists()


@pytest.mark.parametrize("fault", ["deadline", "popen"])
def test_proven_failed_launch_is_not_counted_as_a_started_provider(
    safe_tmp_path, registry_file, fault
):
    op = Operation(safe_tmp_path, registry_file)
    if fault == "deadline":
        next(iter(op.spec["adapters"].values()))["timeout_seconds"] = 1e-9
        result = op.run()
    else:
        absent = str(op.root / "no-fixture-executable")
        result = run_injected(op, f"runner.io.capsule = lambda *_: [{absent!r}]")
    assert result.returncode != 0
    (attempt,) = op.state()["attempts"]
    assert attempt["outcome"] == "launch_failed"
    assert attempt["started"] is False
    assert not attempt.get("model_finished")
    assert not (op.workspace / "answer.json").exists()
    repeated = op.run()
    assert repeated.returncode != 0
    assert "uncertain" not in repeated.stdout
    assert op.state()["attempts"] == [attempt]


def test_error_after_spawn_keeps_uncertain_slot_and_blocks_replacement(
    safe_tmp_path, registry_file
):
    op = Operation(safe_tmp_path, registry_file, task={"mode": "quiet", "pause": 0.4})
    error = "def failed_wait(*args): raise OSError(errno.EIO, 'fixture wait failure')\nrunner.io.wait_child = failed_wait\n"
    assert run_injected(op, error).returncode != 0
    (attempt,) = op.state()["attempts"]
    assert attempt["started"] is True
    assert attempt["outcome"] == "started"
    until = time.monotonic() + 2
    while True:
        repeated = op.run()
        assert repeated.returncode != 0
        if "uncertain" in repeated.stdout:
            break
        assert "writer is active" in repeated.stdout and time.monotonic() < until
        time.sleep(0.02)
    assert op.state()["attempts"] == [attempt]


def test_ready_requires_independent_execution_proof(safe_tmp_path, registry_file):
    op = reviewing(safe_tmp_path, registry_file, "READY")
    assert json.loads(op.run().stdout)["status"] == "delivered"
    result = op.verification()
    assert json.loads(result.stdout)["status"] == "hold"
    assert op.state()["checkpoint"] == "delivered"


def test_provisional_review_uses_actual_reserve(safe_tmp_path, registry_file):
    op = reviewing(safe_tmp_path, registry_file, "READY", provisional=True, retry=True)
    result = json.loads(op.run().stdout)
    assert result["status"] == "delivered", result
    assert [a["binding"] for a in result["attempts"]] == ["independent", "external"]
    assert result["attempts"][1]["reviewer_family"] == "glm-5.3"
    assert op.verification(execution=op.review_proof(attempt=2), pin=True).returncode
    proof = op.review_proof(binding="external", attempt=2)
    accepted = json.loads(op.verification(execution=proof, pin=True).stdout)
    assert accepted["status"] == "accepted", accepted
    assert accepted["simulation"] is True


@pytest.mark.parametrize("provisional", [False, True])
def test_review_pin_and_replay(safe_tmp_path, registry_file, provisional):
    op = reviewing(safe_tmp_path, registry_file, "READY", provisional=provisional)
    assert op.run().returncode == 0
    proof = op.review_proof()
    for pin in (None, "0" * 64):
        result = op.verification(execution=proof, pin=pin)
        assert json.loads(result.stdout)["status"] == "hold"
    assert op.verification(pin=True).returncode != 0
    assert op.state()["checkpoint"] == "delivered"
    for _ in range(2):
        result = json.loads(op.verification(execution=proof, pin=True).stdout)
        assert result["status"] == "accepted"
    assert op.verification(execution=dict(proof, source="other"), pin=True).returncode
    assert json.loads(op.run().stdout)["status"] == "hold"
    assert len(op.state()["attempts"]) == 1
    legacy = op.state()
    del legacy["verification"]["execution_sha256"]
    saved(op.state_path, legacy)
    assert op.run().returncode != 0
    assert op.verification(execution=proof, pin=True).returncode != 0


@pytest.mark.parametrize(
    "change",
    [
        {"attempt": 2},
        {"attempt": True},
        {"kind": "served-model"},
        {"kind": "weights"},
        {"kind": "adapter-reported"},
        {"source": ""},
        {"input_revision": "stale"},
        {"family": "another"},
        {"policy_digest": "0" * 64},
        {"catalog_revision": "old"},
        {"rerouted": True},
    ],
)
def test_review_proof_conflict_holds_delivery(safe_tmp_path, registry_file, change):
    op = reviewing(safe_tmp_path, registry_file, "READY", provisional=True)
    assert op.run().returncode == 0
    proof = op.review_proof(**change)
    assert op.verification(execution=proof, pin=True).returncode != 0
    assert op.state()["checkpoint"] == "delivered"


@pytest.mark.parametrize("key", ["runner", "provider", "model", "effort", "profile"])
def test_review_proof_checks_all_coordinates(safe_tmp_path, registry_file, key):
    op = reviewing(safe_tmp_path, registry_file, "READY")
    assert op.run().returncode == 0
    proof = op.review_proof()
    proof["coordinates"][key] = "different"
    assert op.verification(execution=proof, pin=True).returncode != 0
    assert op.state()["checkpoint"] == "delivered"


def test_provisional_review_cannot_supply_own_authority(safe_tmp_path, registry_file):
    op = reviewing(safe_tmp_path, registry_file, "READY", provisional=True)
    op.spec["adapters"] = {}
    assert op.run().returncode != 0
    assert not op.state_path.exists()


@pytest.mark.parametrize("kind", ["served-model", "weights"])
def test_execution_proof_separates_simulated_and_live_kinds(kind):
    expected = {"attempt": 1, "family": "fixture"}
    proof = {"execution": dict(expected, kind=kind, source="independent-observer")}
    verify_execution(proof, expected, simulation=False)
    with pytest.raises(ValueError, match="kind"):
        verify_execution(proof, expected, simulation=True)
    proof["execution"]["kind"] = "synthetic"
    with pytest.raises(ValueError, match="kind"):
        verify_execution(proof, expected, simulation=False)


def test_review_proof_is_bound_to_answer_and_operation(safe_tmp_path, registry_file):
    op = reviewing(safe_tmp_path, registry_file, "READY")
    assert op.run().returncode == 0
    for field in ("base_revision", "change_revision", "operation_ref", "answer_sha256"):
        result = op.verification(
            execution=op.review_proof(), pin=True, **{field: "other"}
        )
        assert json.loads(result.stdout)["status"] == "hold"
    assert op.state()["checkpoint"] == "delivered"


def test_simulated_review_rejects_mixed_inputs(safe_tmp_path, registry_file):
    op = reviewing(safe_tmp_path, registry_file, "READY", provisional=True)
    op.spec["route_request"]["input_data"] = ["synthetic", "public-query"]
    assert op.run().returncode != 0
    assert not op.state_path.exists()


def recheck_operation(path, registry, *, prior=None, **options):
    if prior is None:
        prior = test_routing_acceptance.repaired_attempt()
    op = reviewing(path, registry, attempts=[prior], **options)
    op.spec["required_checks"].append("recheck-startup")
    return op


def test_repaired_review_preserves_rejection(safe_tmp_path, registry_file):
    old_root = safe_tmp_path / "old"
    old_root.mkdir()
    finding = "a.py:1 | Evidence: failed | Impact: startup | Next check: test_a"
    old = reviewing(
        old_root,
        registry_file,
        "READY WITH FIXES",
        findings=[finding],
        operation_ref="old-review",
        revision="rejected-1",
    )
    assert old.run().returncode == 0
    assert json.loads(old.verification().stdout)["status"] == "rejected"
    rejected = old.state()
    prior = test_routing_acceptance.repaired_attempt()
    for field in ("rejection", "reconciliation"):
        prior[field]["answer_sha256"] = rejected["answer_sha256"]
    op = recheck_operation(safe_tmp_path, registry_file, prior=prior, verdict="READY")
    assert json.loads(op.run().stdout)["status"] == "delivered"
    assert op.spec["selection"]["binding"] == "external"
    checks = VERIFY | {"recheck-startup": "pass-startup"}
    proof = op.review_proof(binding="external")
    for change in (
        {"checks": VERIFY},
        {"checks": VERIFY | {"recheck-startup": "stale"}},
        {"change_revision": "rejected-1"},
        {"execution": {}},
    ):
        args = {"checks": checks, "execution": proof, "pin": True} | change
        assert json.loads(op.verification(**args).stdout)["status"] == "hold"
        assert op.state()["checkpoint"] == "delivered"
    for _ in range(2):
        result = op.verification(execution=proof, checks=checks, pin=True)
        assert json.loads(result.stdout)["status"] == "accepted"
    assert old.state() == rejected


@pytest.mark.parametrize("problem", ["id", "checks"])
def test_repaired_review_requires_new_authority(safe_tmp_path, registry_file, problem):
    op = recheck_operation(safe_tmp_path, registry_file, verdict="READY")
    if problem == "id":
        op.spec["operation_ref"] = "old-review"
    else:
        op.spec["required_checks"] = list(VERIFY)
    assert op.run().returncode != 0
    assert not (op.state_dir / op.spec["operation_ref"]).exists()


def test_repaired_review_cannot_skip_phase_coverage(safe_tmp_path, registry_file):
    op = recheck_operation(safe_tmp_path, registry_file, verdict="READY", coverage=[])
    op.spec["review"]["phase_evidence"] = {
        path: dict(
            base_revision="base-1",
            plan_revision="plan-2",
            change_revision="change-3",
            verified=True,
            reference="phase",
        )
        for path in op.spec["review"]["paths"]
    }
    assert op.run().returncode != 0
    assert op.state()["attempts"][0]["reason"] == "Incomplete or stale review coverage"


def test_repaired_review_new_negative_still_rejected(safe_tmp_path, registry_file):
    op = recheck_operation(
        safe_tmp_path, registry_file, verdict="NOT READY", unproven=["still blocked"]
    )
    assert op.run().returncode == 0
    result = op.verification(checks=VERIFY | {"recheck-startup": "pass-startup"})
    assert json.loads(result.stdout)["status"] == "rejected"


def test_repaired_review_reserve_must_recheck(safe_tmp_path, registry_file):
    prior = test_routing_acceptance.repaired_attempt(test_routing_acceptance.LUNA)
    op = recheck_operation(
        safe_tmp_path,
        registry_file,
        prior=prior,
        verdict="READY",
        provisional=True,
        retry=True,
    )
    assert op.run().returncode == 0
    proof = op.review_proof(binding="external", attempt=2)
    assert op.verification(execution=proof, pin=True).returncode != 0
    result = op.verification(
        execution=proof, pin=True, checks=VERIFY | {"recheck-startup": "pass-startup"}
    )
    assert json.loads(result.stdout)["status"] == "accepted"
