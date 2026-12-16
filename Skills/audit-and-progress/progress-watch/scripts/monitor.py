#!/usr/bin/env python3
"""Read one JSON monitoring request on stdin and print its decision on stdout.

The caller supplies observed data and scheduler records. This program performs
no probes, scheduler calls, or cancellation itself.
"""

from __future__ import annotations

import json
import re
import sys
from uuid import uuid4

INTERVAL = re.compile(r"([1-9][0-9]*)(m|h)")
DEFAULT_INTERVAL = "10m"
FAILURE_LIMIT = 2
IDENTITY_FIELDS = ("id", "watch_id", "target")


def hold(reason: str) -> dict[str, str]:
    return {"action": "hold", "reason": reason}


def _nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def start(request: dict) -> dict:
    if request.get("scheduler_available") is not True:
        return hold("scheduler_unavailable")
    interval = request.get("interval", DEFAULT_INTERVAL)
    match = INTERVAL.fullmatch(interval) if isinstance(interval, str) else None
    if not match:
        return hold("invalid_interval")
    count, unit = match.groups()
    try:
        minutes = int(count) * (60 if unit == "h" else 1)
    except ValueError:
        return hold("invalid_interval")
    stop = request.get("stop")
    if (
        not isinstance(stop, dict)
        or stop.get("kind") != "terminal"
        or not _nonempty(stop.get("expected"))
    ):
        return hold("invalid_stop")
    target = request.get("target")
    if not _nonempty(target):
        return hold("invalid_target")
    return {
        "action": "create",
        "interval_minutes": minutes,
        "target": target,
        "watch_id": uuid4().hex,
    }


def observe(request: dict) -> dict:
    observation = request.get("observation")
    result = request.get("result")
    failures = request.get("failures")
    if observation not in (
        "running",
        "gone",
        "terminal",
        "probe_error",
    ) or result not in ("present", "absent", "unknown"):
        return hold("invalid_observation")
    if type(failures) is not int or not 0 <= failures < FAILURE_LIMIT:
        return hold("invalid_failures")
    if observation == "probe_error":
        failures += 1
        return {
            "action": "stop" if failures == FAILURE_LIMIT else "keep",
            "state": "probe_failed",
            "failures": failures,
        }
    if observation == "running":
        return {"action": "keep", "state": "running", "failures": 0}
    state = {
        "present": "finished",
        "absent": "failed",
        "unknown": "process_missing" if observation == "gone" else "result_unknown",
    }[result]
    return {"action": "stop", "state": state, "failures": 0}


def stop(request: dict) -> dict:
    receipt = request.get("receipt")
    jobs = request.get("jobs")
    if not isinstance(receipt, dict) or not all(
        _nonempty(receipt.get(key)) for key in IDENTITY_FIELDS
    ):
        return hold("ownership_unproven")
    if not isinstance(jobs, list) or not all(isinstance(job, dict) for job in jobs):
        return hold("scheduler_listing_unavailable")
    matches = [job for job in jobs if job.get("id") == receipt["id"]]
    if len(matches) != 1 or any(
        matches[0].get(key) != receipt[key] for key in IDENTITY_FIELDS
    ):
        return hold("ownership_unproven")
    return {"action": "cancel", "id": receipt["id"]}


def decide(request: object) -> dict:
    if not isinstance(request, dict):
        return hold("invalid_request")
    match request.get("action"):
        case "once":
            return {"action": "probe_once"}
        case "start":
            return start(request)
        case "observe":
            return observe(request)
        case "stop":
            return stop(request)
        case _:
            return hold("invalid_action")


if __name__ == "__main__":
    try:
        request = json.load(sys.stdin)
    except (ValueError, UnicodeError):
        print("invalid monitoring request JSON", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(decide(request)))
