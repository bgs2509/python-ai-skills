"""Replay only metadata from isolated Codex App Server requests."""

import sys
from collections.abc import Iterator
from dataclasses import replace

import pytest

from codex_observation import Scope, observe
from operation_io import encode, sha256

CATALOG = {"fixture": {"model-a": ["medium", "high"], "model-b": ["high"]}}
PIN = Scope("review", 1, "input", "base", "plan", "change", sha256(encode(CATALOG)))
THREAD = (
    "thread/start",
    {
        "thread": {"id": "private-thread"},
        "model": "model-a",
        "modelProvider": "fixture",
        "reasoningEffort": "medium",
    },
)
UPDATE = (
    "thread/settings/updated",
    {
        "threadId": "private-thread",
        "threadSettings": {
            "modelProvider": "fixture",
            "model": "model-a",
            "effort": "high",
        },
    },
)
ROUTE = (
    "model/rerouted",
    {
        "threadId": "private-thread",
        "turnId": "private-turn",
        "fromModel": "model-a",
        "toModel": "model-b",
    },
)


def turn(status: str) -> tuple[str, dict]:
    event = "turn/started" if status == "inProgress" else "turn/completed"
    return event, {
        "threadId": "private-thread",
        "turn": {
            "id": "private-turn",
            "status": status,
            "items": ["private-message"],
        },
    }


START = turn("inProgress")
END = turn("completed")


def hook(number: int, status: str = "") -> tuple[str, dict]:
    return ("PostModelRequest" if status else "PreModelRequest"), {
        "thread_id": "private-thread",
        "turn_id": "private-turn",
        "request_id": f"private-request-{number}",
        "attempt_number": number,
        "kind": "sampling",
        "model": "model-a",
        "status": status,
        "error": "private-error",
    }


def replay(*events: tuple[str, dict], current: Scope = PIN) -> dict:
    result = observe(
        PIN, current, CATALOG, iter(events), "private-thread", "private-turn"
    )
    assert result["status"] == "review_pending"
    assert b"private" not in encode(result)
    assert "identity" not in result and "launch_allowed" not in result
    return result


def test_reroute_keeps_report_separate_from_hook_model() -> None:
    result = replay(THREAD, UPDATE, START, hook(1), ROUTE, hook(1, "completed"), END)
    assert result == {
        "provider": "fixture",
        "configured_model": "model-a",
        "effort": "high",
        "rerouted_to": "model-b",
        "outcome": "completed",
        "status": "review_pending",
        "reason": "rerouted",
    }


def test_completed_without_reroute_is_not_attestation() -> None:
    result = replay(THREAD, START, END)
    assert result["effort"] == "medium"
    assert result["reason"] == "unverified"
    assert result["rerouted_to"] is None


def test_unknown_effort_preserved() -> None:
    result = replay((THREAD[0], dict(THREAD[1], reasoningEffort=None)), START, END)
    assert result["effort"] is None


@pytest.mark.parametrize("status", ["failed", "interrupted"])
def test_failed_turn_is_not_completion(status: str) -> None:
    result = replay(THREAD, START, hook(1), hook(1, "failed"), turn(status))
    assert result["outcome"] == status
    assert result["reason"] == "unsuccessful"


def test_retried_request_keeps_pending_status() -> None:
    result = replay(
        THREAD, START, hook(1), hook(1, "failed"), hook(2), hook(2, "completed"), END
    )
    assert result["reason"] == "unverified"


@pytest.mark.parametrize(
    "field",
    [
        "operation_ref",
        "attempt",
        "input_revision",
        "base_revision",
        "plan_revision",
        "change_revision",
        "catalog_digest",
    ],
)
def test_stale_scope_rejected(field: str) -> None:
    current = replace(PIN, **{field: 2 if field == "attempt" else "changed"})
    assert replay(THREAD, START, END, current=current)["reason"] == "stale_scope"


def test_catalog_contents_must_match_pin() -> None:
    assert (
        observe(
            PIN, PIN, {}, iter([THREAD, START, END]), "private-thread", "private-turn"
        )["reason"]
        == "stale_scope"
    )


@pytest.mark.parametrize(
    "events",
    [
        (),
        (THREAD,),
        (THREAD, START),
        (THREAD, END),
        (THREAD, THREAD, START, END),
        (THREAD, START, START, END),
        (THREAD, START, END, END),
        (THREAD, START, END, ROUTE),
        (THREAD, START, UPDATE, END),
        (THREAD, START, ROUTE, ROUTE, END),
        (THREAD, START, ("other", {"model": "private"}), END),
        (THREAD, START, (ROUTE[0], dict(ROUTE[1], fromModel="model-b")), END),
        (THREAD, START, (ROUTE[0], dict(ROUTE[1], toModel="private")), END),
        (THREAD, START, (ROUTE[0], dict(ROUTE[1], turnId="other")), END),
        (THREAD, (UPDATE[0], dict(UPDATE[1], threadId="other")), START, END),
        (THREAD, START, (END[0], dict(END[1], threadId="other"))),
        (THREAD, START, (START[0], {}), END),
        (THREAD, START, turn("private")),
        (THREAD, START, hook(1), END),
        (THREAD, START, hook(1, "completed"), END),
        (THREAD, START, hook(1), hook(1, "failed"), END),
        (THREAD, START, hook(1), hook(1, "failed"), hook(3), hook(3, "completed"), END),
        (THREAD, START, hook(1), hook(1), hook(1, "completed"), END),
        (
            THREAD,
            START,
            hook(1),
            ("PostModelRequest", dict(hook(1, "completed")[1], request_id="other")),
            END,
        ),
        (THREAD, START, ("PreModelRequest", dict(hook(1)[1], thread_id="other")), END),
        (THREAD, START, hook(True), hook(True, "completed"), END),
        ((THREAD[0], dict(THREAD[1], model="private")), START, END),
        ((THREAD[0], dict(THREAD[1], reasoningEffort="private")), START, END),
        ((THREAD[0], dict(THREAD[1], thread=None)), START, END),
    ],
)
def test_conflicting_or_incomplete_events_are_discarded(events: tuple) -> None:
    assert replay(*events) == {"status": "review_pending", "reason": "invalid_stream"}


def test_interleaved_turns_cannot_share_a_reroute() -> None:
    def interleaved() -> Iterator[tuple[str, dict]]:
        yield THREAD
        yield START
        other = observe(
            PIN,
            PIN,
            CATALOG,
            [
                THREAD,
                (
                    "turn/started",
                    {
                        "threadId": "private-thread",
                        "turn": {"id": "other", "status": "inProgress"},
                    },
                ),
                (
                    "turn/completed",
                    {
                        "threadId": "private-thread",
                        "turn": {"id": "other", "status": "completed"},
                    },
                ),
            ],
            "private-thread",
            "other",
        )
        assert other["reason"] == "unverified"
        yield ROUTE
        yield END

    result = observe(PIN, PIN, CATALOG, interleaved(), "private-thread", "private-turn")
    assert result["rerouted_to"] == "model-b"


@pytest.mark.parametrize("bad", [None, False, {}, 1, "wrong"])
def test_missing_scope_returns_pending_without_echo(bad: object) -> None:
    assert observe(PIN, bad, CATALOG, [], "private-thread", "private-turn") == {
        "status": "review_pending",
        "reason": "stale_scope",
    }


@pytest.mark.parametrize("error", [ConnectionError, EOFError, RuntimeError])
def test_abandoned_stream_does_not_expose_transport_errors(
    error: type[Exception],
) -> None:
    def interrupted() -> Iterator[tuple[str, dict]]:
        yield THREAD
        yield START
        raise error("private-error")

    assert observe(
        PIN, PIN, CATALOG, interrupted(), "private-thread", "private-turn"
    ) == {
        "status": "review_pending",
        "reason": "invalid_stream",
    }


def test_rejected_stream_closes_without_unraisable_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    closed = []
    unraisable = []
    monkeypatch.setattr(sys, "unraisablehook", unraisable.append)

    def rejected() -> Iterator[tuple[str, dict]]:
        try:
            yield "unknown", {}
        finally:
            closed.append(True)
            raise EOFError("private-cleanup")

    result = observe(PIN, PIN, CATALOG, rejected(), "private-thread", "private-turn")
    assert result == {"status": "review_pending", "reason": "invalid_stream"}
    assert closed == [True]
    assert not unraisable
    assert capsys.readouterr().err == ""
