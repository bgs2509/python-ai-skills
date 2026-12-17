"""Summarize one scoped Codex turn in memory. Client events cannot attest execution."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from operation_io import encode, sha256
from resolve_route import record, require, text


@dataclass(frozen=True)
class Scope:
    operation_ref: str
    attempt: int
    input_revision: str
    base_revision: str
    plan_revision: str
    change_revision: str
    catalog_digest: str

    def matches(self, current: "Scope", catalog: dict) -> bool:
        return (
            self == current
            and type(self.attempt) is int
            and type(current.attempt) is int
            and self.attempt > 0
            and all(
                isinstance(value, str) and value.strip()
                for value in (
                    self.operation_ref,
                    self.input_revision,
                    self.base_revision,
                    self.plan_revision,
                    self.change_revision,
                )
            )
            and self.catalog_digest == sha256(encode(catalog))
        )


@dataclass
class _Requests:
    """Optional hook pairs for a single sampling request, including retries."""

    number: int = 0
    active: str | None = None
    status: str | None = None

    def accept(self, event: str, data: dict) -> None:
        number = data["attempt_number"]
        request = text(data["request_id"], "request")
        require(
            data["kind"] == "sampling" and type(number) is int,
            "Invalid sampling attempt",
        )
        if event == "PreModelRequest":
            require(
                self.active is None and self.status in (None, "failed"),
                "Unexpected retry",
            )
            require(number == self.number + 1, "Attempt gap")
            self.number = number
            self.active = request
            return
        require(self.active == request and number == self.number, "Unpaired request")
        require(
            data["status"] in ("failed", "cancelled", "completed"), "Unknown status"
        )
        self.status = data["status"]
        self.active = None


def _settings(
    data: dict, catalog: dict, effort_key: str
) -> tuple[str, str, str | None]:
    provider = text(data["modelProvider"], "provider")
    model = text(data["model"], "model")
    efforts = record(catalog[provider], "models")[model]
    effort = data.get(effort_key)
    require(isinstance(efforts, list), "Invalid catalog")
    if effort is not None:
        require(text(effort, "effort") in efforts, "Unsupported effort")
    return provider, model, effort


def _turn_events(
    events: Iterable[tuple[str, dict]], thread: str, turn: str, model: str, models: dict
) -> dict:
    requests = _Requests()
    target = outcome = None
    for event, data in events:
        require(outcome is None, "Late event")
        if event in ("PreModelRequest", "PostModelRequest"):
            require(
                data["thread_id"] == thread and data["turn_id"] == turn, "Foreign hook"
            )
            require(data["model"] == model, "Conflicting model")
            requests.accept(event, data)
            continue
        require(data["threadId"] == thread, "Foreign thread")
        if event == "model/rerouted":
            require(data["turnId"] == turn and target is None, "Unexpected reroute")
            target = text(data["toModel"], "target")
            require(
                data["fromModel"] == model and target != model and target in models,
                "Invalid reroute",
            )
        else:
            require(
                event == "turn/completed" and data["turn"]["id"] == turn,
                "Foreign event",
            )
            outcome = data["turn"]["status"]
            require(
                outcome in ("completed", "failed", "interrupted"), "Unknown turn status"
            )
    require(outcome is not None and requests.active is None, "Incomplete stream")
    if outcome == "completed":
        require(requests.status in (None, "completed"), "No successful request")
        reason = "rerouted" if target else "unverified"
    else:
        reason = "unsuccessful"
    return {"rerouted_to": target, "outcome": outcome, "reason": reason}


def _summarize(
    stream: Iterator[tuple[str, dict]], catalog: dict, thread: str, turn: str
) -> dict:
    event, data = next(stream)
    require(
        event == "thread/start" and data["thread"]["id"] == text(thread, "thread"),
        "Wrong thread",
    )
    provider, model, effort = _settings(data, catalog, "reasoningEffort")
    event, data = next(stream)
    if event == "thread/settings/updated":
        require(data["threadId"] == thread, "Foreign settings")
        provider, model, effort = _settings(data["threadSettings"], catalog, "effort")
        event, data = next(stream)
    require(event == "turn/started" and data["threadId"] == thread, "Missing turn")
    require(
        data["turn"]["id"] == text(turn, "turn")
        and data["turn"]["status"] == "inProgress",
        "Wrong turn",
    )
    result = _turn_events(stream, thread, turn, model, catalog[provider])
    return {"provider": provider, "configured_model": model, "effort": effort} | result


def observe(
    pinned: Scope,
    current: Scope,
    catalog: dict,
    events: Iterable[tuple[str, dict]],
    thread: str,
    turn: str,
) -> dict:
    """Consume the coordinator's filtered stream. Discard all correlation data on return."""
    pending = {"status": "review_pending"}
    try:
        stream = iter(events)
        try:
            if not isinstance(pinned, Scope) or not pinned.matches(current, catalog):
                return pending | {"reason": "stale_scope"}
            return pending | _summarize(stream, catalog, thread, turn)
        finally:
            # Close even rejected input here, before generator finalization can log errors.
            close = getattr(stream, "close", None)
            if close is not None:
                close()
    except Exception:
        # Neither transport nor cleanup exceptions are safe to expose to the caller.
        return pending | {"reason": "invalid_stream"}
