"""Offline checks for the decision CLI used by the progress-watch skill."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "monitor.py"
RECEIPT = {"id": "job-12", "watch_id": "identity-12", "target": "pid:123"}
STOP = {"kind": "terminal", "expected": "synthetic exit evidence"}


def decide(request):
    result = subprocess.run(
        [sys.executable, "-I", str(SCRIPT)],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        check=True,
        timeout=5,
    )
    return json.loads(result.stdout)


def test_one_status_request_does_not_create_recurrence():
    assert decide({"action": "once"}) == {"action": "probe_once"}


def test_recurring_watch_requires_scheduler_and_stop_condition():
    assert (
        decide({"action": "start", "target": "pid:123", "stop": STOP})["reason"]
        == "scheduler_unavailable"
    )
    assert (
        decide({"action": "start", "target": "pid:123", "scheduler_available": True})[
            "reason"
        ]
        == "invalid_stop"
    )
    result = decide(
        {
            "action": "start",
            "target": "pid:123",
            "stop": STOP,
            "scheduler_available": True,
        }
    )
    assert result["action"] == "create"
    assert result["interval_minutes"] == 10
    assert result["target"] == "pid:123"
    assert result["watch_id"]


@pytest.mark.parametrize("interval", ["0m", "-1m", "1.5h", "2s", "1m junk"])
def test_invalid_interval_cannot_schedule(interval):
    result = decide(
        {
            "action": "start",
            "target": "pid:123",
            "stop": STOP,
            "scheduler_available": True,
            "interval": interval,
        }
    )
    assert result == {"action": "hold", "reason": "invalid_interval"}


def test_multi_hour_interval_uses_minutes():
    result = decide(
        {
            "action": "start",
            "target": "pid:123",
            "stop": STOP,
            "scheduler_available": True,
            "interval": "3h",
        }
    )
    assert result["interval_minutes"] == 180


@pytest.mark.parametrize(
    ("observation", "result", "state"),
    [
        ("probe_error", "unknown", "probe_failed"),
        ("gone", "unknown", "process_missing"),
        ("gone", "present", "finished"),
        ("gone", "absent", "failed"),
        ("terminal", "present", "finished"),
        ("terminal", "absent", "failed"),
        ("running", "present", "running"),
    ],
)
def test_observation_preserves_terminal_evidence(observation, result, state):
    decision = decide(
        {
            "action": "observe",
            "observation": observation,
            "result": result,
            "failures": 0,
        }
    )
    assert decision["state"] == state
    assert decision["action"] == (
        "keep" if state in {"running", "probe_failed"} else "stop"
    )


def test_two_consecutive_failures_stop_success_resets_the_count():
    first = decide(
        {
            "action": "observe",
            "observation": "probe_error",
            "result": "unknown",
            "failures": 0,
        }
    )
    assert first == {"action": "keep", "state": "probe_failed", "failures": 1}
    second = decide(
        {
            "action": "observe",
            "observation": "probe_error",
            "result": "unknown",
            "failures": first["failures"],
        }
    )
    assert second == {"action": "stop", "state": "probe_failed", "failures": 2}
    assert (
        decide(
            {
                "action": "observe",
                "observation": "running",
                "result": "unknown",
                "failures": 1,
            }
        )["failures"]
        == 0
    )


def test_only_exact_owned_job_is_eligible_for_cancellation():
    other_jobs = [
        {"id": "job-99", "watch_id": "identity-12", "target": "pid:123"},
        {"id": "job-12", "watch_id": "prefix-identity-12", "target": "pid:123"},
        {"id": "job-12", "watch_id": "identity-12", "target": "pid:432"},
    ]
    request = {"action": "stop", "receipt": RECEIPT}
    assert decide(request | {"jobs": other_jobs[:1]})["action"] == "hold"
    assert decide(request | {"jobs": other_jobs[1:2]})["action"] == "hold"
    assert decide(request | {"jobs": other_jobs[2:]})["action"] == "hold"
    assert decide(request | {"jobs": [*other_jobs[:1], RECEIPT]}) == {
        "action": "cancel",
        "id": "job-12",
    }
    assert decide(request | {"jobs": [other_jobs[1], RECEIPT]})["action"] == "hold"
    assert decide(request | {"jobs": [RECEIPT, RECEIPT]})["action"] == "hold"
    assert decide({"action": "stop", "jobs": [RECEIPT]})["action"] == "hold"


def test_terminal_observation_with_unknown_result_does_not_claim_success():
    decision = decide(
        {
            "action": "observe",
            "observation": "terminal",
            "result": "unknown",
            "failures": 0,
        }
    )
    assert decision == {"action": "stop", "state": "result_unknown", "failures": 0}
