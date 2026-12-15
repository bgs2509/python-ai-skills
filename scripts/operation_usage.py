"""Read durable operation receipts and aggregate provider counters once per attempt."""

from collections import defaultdict
from datetime import datetime
from pathlib import Path

from operation_io import read_file
from operation_receipts import FORMAT, USAGE_FIELDS, usage_counters
from resolve_route import read_object


def in_window(ts, cutoff: datetime | None) -> bool:
    if cutoff is None:
        return True
    try:
        return datetime.fromisoformat(ts) >= cutoff
    except (ValueError, TypeError):
        return False


def operation_attempts(root: Path, cutoff: datetime | None = None) -> list[dict]:
    rows = []
    for path in sorted(root.glob("*/state.json")):
        try:
            state = read_object(read_file(path.absolute()), "operation journal")
        except (OSError, ValueError):
            continue
        if (
            state.get("format") != FORMAT
            or state.get("operation_ref") != path.parent.name
            or not isinstance(state.get("attempts"), list)
        ):
            continue
        seen = set()
        for attempt in state["attempts"]:
            if not isinstance(attempt, dict):
                continue
            number = attempt.get("attempt")
            if (
                type(number) is not int
                or number < 1
                or number in seen
                or attempt.get("started") is not True
                or not in_window(attempt.get("ts"), cutoff)
            ):
                continue
            seen.add(number)
            observed = attempt.get("observed")
            identity = observed or attempt.get("requested") or {}
            identity = identity if isinstance(identity, dict) else {}
            rows.append(
                {
                    **attempt,
                    "operation_ref": state["operation_ref"],
                    "skill": state.get("skill", "?"),
                    "role": state.get("operation", "?"),
                    "model": identity.get("model") or "?",
                    "pool": str(identity.get("provider", "?")).lower(),
                }
            )
    return rows


def usage_summary(rows: list[dict]) -> dict:
    usage = [usage_counters(row.get("usage")) for row in rows]
    measured = {
        key: [item[key] for item in usage if key in item] for key in USAGE_FIELDS
    }
    return {
        "totals": {
            key: sum(values) if values else None for key, values in measured.items()
        },
        "measured_attempts": {key: len(values) for key, values in measured.items()},
        "partial_or_missing_attempts": sum(
            len(item) != len(USAGE_FIELDS) for item in usage
        ),
        "savings_estimate": None,
    }


def delivery_summary(rows: list[dict]) -> dict:
    return {
        "attempts": len(rows),
        "accepted": sum(row.get("accepted") is True for row in rows),
        "rejected": sum(row.get("rejected") is True for row in rows),
        "verified": sum(row.get("verified") is True for row in rows),
        "model_finished": sum(row.get("model_finished") is True for row in rows),
        "delivered": sum(row.get("output_delivered") is True for row in rows),
        "delivery_failed": sum(
            row.get("outcome") == "delivery_failed"
            or bool(row.get("delivery_failures"))
            for row in rows
        ),
        "effect_unknown": sum(row.get("effect_unknown") is True for row in rows),
    }


def operation_summary(rows: list[dict]) -> dict:
    skills = defaultdict(list)
    for row in rows:
        skills[row["skill"]].append(row)
    return {
        **delivery_summary(rows),
        "usage": usage_summary(rows),
        "by_skill": {
            name: delivery_summary(attempts) | {"usage": usage_summary(attempts)}
            for name, attempts in sorted(skills.items())
        },
    }


def delivery_line(summary: dict) -> str:
    return (
        f"Confirmed deliveries: {summary['delivered']} attempts. "
        f"Accepted: {summary['accepted']} attempts. Rejected: {summary['rejected']} attempts."
    )


def usage_line(summary: dict) -> str:
    usage = summary["usage"]
    tokens = ", ".join(
        f"{label} {count if count is not None else 'unavailable'}"
        for label, count in usage["totals"].items()
    )
    return (
        f"Operation counters in tokens ({tokens}). "
        f"Partial or missing counters: {usage['partial_or_missing_attempts']} of "
        f"{summary['attempts']} attempts. Savings estimate unavailable."
    )
