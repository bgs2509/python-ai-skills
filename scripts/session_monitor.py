"""Read local session accounting on demand, without activating the controller."""

import os
import sqlite3
import stat
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import BinaryIO

import operation_io as io
from resolve_route import Json, read_object, record, require, sequence, text
from session_work import PROTECTED
from session_worker import LIMIT

TOKENS = ("input_tokens", "cached_input_tokens", "output_tokens")
JOBS = ("attempts", "failed", "interrupted", "running", "handoffs", "drafts", "turns")
OUTCOMES = JOBS[1:-1]
WORKERS = ("glm", "local")
GROUPS = ("parent", "subagents", *WORKERS)
BAD_DATA = (ValueError, KeyError, TypeError, RecursionError, OverflowError)


def count(value: int) -> int:
    require(type(value) is int and 0 <= value < 2**63, "Invalid counter")
    return value


def tokens(row: Json) -> dict[str, int]:
    values = {key: count(row[key]) for key in TOKENS}
    gross = values["input_tokens"] + values["output_tokens"]
    require(values["cached_input_tokens"] <= values["input_tokens"], "Invalid cache")
    require(count(row.get("total_tokens", gross)) == gross, "Invalid total")
    values["net_tokens"] = gross - values["cached_input_tokens"]
    return values


def percent(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if 0 <= value <= 100 else None


def weekly_limit(rates: object) -> Json | None:
    """A subscription observation is shared across tasks, never a token conversion."""
    if not isinstance(rates, dict) or rates.get("limit_id") != "codex":
        return None
    for name in ("primary", "secondary"):
        window = rates.get(name)
        if not isinstance(window, dict) or window.get("window_minutes") != 10080:
            continue
        used, reset = percent(window.get("used_percent")), window.get("resets_at")
        now = time.time()
        if used is not None and type(reset) is int and now < reset <= now + 604800:
            return {"used_percent": used, "resets_at": reset}
    return None


def token_events(stream: BinaryIO, budget: Json | None = None) -> Iterator[Json]:
    # Parse complete JSON lines, including escaped event names. Keep only usage.
    for line in stream:
        require(line.endswith(b"\n"), "Truncated history")
        event = read_object(line, "event")
        if text(event["type"], "event type") == "event_msg":
            payload = record(event["payload"], "event")
            if text(payload["type"], "payload type") == "token_count":
                if budget is not None:
                    budget["weekly"] = weekly_limit(payload.get("rate_limits"))
                yield record(payload["info"], "usage")


def history(stream: BinaryIO, budget: Json | None = None) -> Counter:
    result: Counter[str] = Counter()
    previous = None
    for info in token_events(stream, budget):
        total = tokens(record(info["total_token_usage"], "total"))
        if total == previous:
            continue
        last = tokens(record(info["last_token_usage"], "last"))
        # A fork can start with inherited totals. Charge only its first observed call.
        if previous is None:
            require(all(total[k] >= last[k] for k in total), "Invalid opening usage")
        else:
            require(
                all(total[k] - previous[k] == last[k] for k in total), "Gap in totals"
            )
        previous = total
        result.update(last)
    require(previous is not None, "Missing usage")
    return result


def rollout(
    home: Path, path: Path, seen: set[Path], budget: Json | None = None
) -> Counter:
    relative = io.absolute(str(path)).relative_to(home / "sessions")
    require(path.match("rollout-*.jsonl") and path not in seen, "Unexpected history")
    require(
        not any(PROTECTED.fullmatch(part) for part in relative.parts), "Private path"
    )
    seen.add(path)
    with io.directory(path.parent) as folder:
        fd = os.open(path.name, io.REGULAR, dir_fd=folder)
    with os.fdopen(fd, "rb") as stream:
        meta = os.fstat(fd)
        require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1, "Invalid file")
        return history(stream, budget)


def metadata_uri(home: Path) -> str | None:
    database = home / "state_5.sqlite"
    present = set()
    for suffix in ("", "-wal", "-shm", "-journal"):
        try:
            meta = Path(str(database) + suffix).lstat()
        except FileNotFoundError:
            continue
        require(
            stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1, "Invalid metadata file"
        )
        present.add(suffix)
    require(present in ({""}, {"", "-wal", "-shm"}), "Incomplete database")
    if "-wal" not in present:
        # Without a journal, prevent SQLite from creating new sidecars.
        return database.as_uri() + "?mode=ro&immutable=1"
    if all(os.statvfs(str(database) + s).f_flag & os.ST_RDONLY for s in present):
        return database.as_uri() + "?mode=ro"
    return None


def isolated_snapshot(home: Path, root: str) -> Json:
    # SQLite can update shared-memory read marks even in mode=ro. Expose live
    # profiles through a read-only mount so a WAL commit stays visible without writes.
    require("MONITOR_READ_ONLY" not in os.environ, "Read-only mount unavailable")
    command = [
        io.BWRAP,
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--die-with-parent",
        "--new-session",
        "--ro-bind",
        "/",
        "/",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--",
        sys.executable,
        "-IB",
        str(Path(__file__).with_name("session_mode.py")),
        "monitor",
    ]
    env = {"CODEX_HOME": str(home), "CODEX_THREAD_ID": root, "MONITOR_READ_ONLY": "1"}
    result = subprocess.run(
        command,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=30,
        check=True,
    )
    return read_object(result.stdout, "snapshot")


def threads(uri: str, root: str) -> tuple[dict[str, tuple | None], bool]:
    found = {}
    repeated = False
    pending = [root]
    with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
        db.execute("BEGIN")
        while pending:
            thread = pending.pop()
            if thread in found:
                repeated = True
                continue
            found[thread] = db.execute(
                "SELECT rollout_path, model_provider FROM threads WHERE id=?", (thread,)
            ).fetchone()
            rows = db.execute(
                "SELECT DISTINCT child_thread_id FROM thread_spawn_edges WHERE parent_thread_id=?",
                (thread,),
            )
            pending.extend(text(row[0], "child") for row in rows)
    return found, repeated


def jobs_summary(jobs: Json, totals: Json) -> Counter:
    result: Counter[str] = Counter()
    for item in jobs.values():
        job = record(item, "job")
        attempt = count(job["attempt"])
        require(attempt > 0, "Invalid attempt")
        result["attempts"] += attempt
        # The controller permits retries only after failure. Jobs store the last status.
        result["failed"] += attempt - 1
        status = job["status"]
        require(
            status in ("completed", "failed", "interrupted", "running"), "Invalid job"
        )
        if "turns" in job:
            result["turns"] += len(sequence(job["turns"], "turns"))
        if status == "completed":
            status = "handoffs" if "turns" in job else "drafts"
        if status == "interrupted" and "turns" not in job:
            result["incomplete"] += 1
        result[status] += 1
    for field in ("failed", "interrupted", "turns"):
        require(result[field] == count(totals.get(field, 0)), "Inconsistent outcomes")
    require(
        result["attempts"] - result["running"] == count(totals.get("attempts", 0)),
        "Inconsistent attempts",
    )
    require(
        result["handoffs"] + result["drafts"] == count(totals.get("completed", 0)),
        "Missing deliveries",
    )
    require(result["turns"] >= result["handoffs"], "Missing work turns")
    return result


def workers(home: Path, thread: str) -> dict[str, Counter]:
    directory = home / "delegation"
    path = directory / (io.sha256(thread.encode()) + ".json")
    try:
        io.private_directory(directory)
        require(path.lstat().st_nlink == 1, "Invalid worker file")
        data = io.read_file(path)
    except FileNotFoundError:
        return {name: Counter() for name in WORKERS}
    state = read_object(data, "state")
    groups: dict[str, Json] = {name: {} for name in WORKERS}
    for key, value in record(state.get("jobs", {}), "jobs").items():
        job = record(value, "job")
        groups[job.get("mode", "glm")][key] = job
    return {
        "glm": worker_summary(groups["glm"], record(state.get("totals", {}), "totals")),
        "local": worker_summary(
            groups["local"], record(state.get("local_totals", {}), "local totals")
        ),
    }


def worker_summary(jobs: Json, totals: Json) -> Counter:
    result = jobs_summary(jobs, totals)
    if result["turns"] or result["attempts"] > result["running"]:
        missing = record(totals.get("missing_usage", {}), "missing")
        if any(count(missing.get(k, 1)) for k in TOKENS) or count(
            totals.get("usage_unknown", 0)
        ):
            result["incomplete"] += 1
        else:
            result.update(tokens(totals))
    elif any(count(totals.get(k, 0)) for k in TOKENS):
        raise ValueError("Unattributed worker usage")
    return result


def snapshot(home: Path, root: str | None) -> Json:
    sums: dict[str, Counter] = {name: Counter() for name in GROUPS}
    unknown: set[str] = set()
    try:
        # Python 3.11 and 3.12 raise RuntimeError for a symlink loop.
        home = home.resolve(strict=True)
        thread_id = text(root, "thread")
        uri = metadata_uri(home)
        if uri is None:
            return isolated_snapshot(home, thread_id)
        linked, repeated = threads(uri, thread_id)
    except (
        OSError,
        RuntimeError,
        sqlite3.Error,
        subprocess.SubprocessError,
        *BAD_DATA,
    ):
        linked, repeated = {}, False
        unknown.update(GROUPS)
    budget = collect(home, root, linked, sums, unknown)
    report = usage_report(sums, unknown, len(linked), repeated)
    report["weekly"] = None if "parent" in unknown else budget.get("weekly")
    return report


def collect(
    home: Path,
    root: str | None,
    linked: dict[str, tuple | None],
    sums: dict[str, Counter],
    unknown: set[str],
) -> Json:
    seen: set[Path] = set()
    budget: Json = {}
    for thread, row in linked.items():
        group = "parent" if thread == root else "subagents"
        try:
            if not row or row[1] != "openai":
                raise ValueError("Unknown thread or provider")
            sums[group].update(
                rollout(home, Path(row[0]), seen, budget if thread == root else None)
            )
        except (OSError, *BAD_DATA):
            unknown.add(group)
        try:
            for name, usage in workers(home, thread).items():
                sums[name].update(usage)
        except (OSError, *BAD_DATA):
            unknown.update(WORKERS)
    return budget


def usage_report(
    sums: dict[str, Counter], unknown: set[str], thread_count: int, repeated: bool
) -> Json:
    for name in WORKERS:
        if sums[name]["incomplete"]:
            unknown.add(name + "_usage")
    problems = sorted(unknown) + (["graph"] if repeated else [])
    report: Json = dict(
        format=2,
        complete=not problems,
        problems=problems,
        threads=thread_count,
        accepted_tasks=None,
    )
    for group, values in sums.items():
        unavailable = group in unknown or group + "_usage" in unknown
        report[group] = {
            k: None if unavailable else values[k] for k in (*TOKENS, "net_tokens")
        }
    for name in WORKERS:
        report[name].update(
            {k: None if name in unknown else sums[name][k] for k in JOBS}
        )
    return report


def validate_snapshot(report: Json) -> None:
    require(
        count(report["format"]) in (1, 2) and count(report["threads"]) > 0,
        "Invalid format",
    )
    require(report["complete"] is True and report["problems"] == [], "Partial history")
    if report["format"] == 1:
        require("local" not in report, "Ambiguous legacy report")
        report["local"] = dict.fromkeys((*TOKENS, "net_tokens", *JOBS), 0)
    for group in GROUPS:
        values = record(report[group], "group")
        expected = tokens(values)
        require(count(values["net_tokens"]) == expected["net_tokens"], "Invalid net")
    if report["threads"] == 1:
        require(not any(report["subagents"][k] for k in TOKENS), "Unlinked usage")
    for name in WORKERS:
        jobs = {k: count(report[name][k]) for k in JOBS}
        require(jobs["running"] == 0, "Busy worker")
        require(
            sum(jobs[k] for k in OUTCOMES) == jobs["attempts"], "Inconsistent outcomes"
        )
        require(jobs["turns"] >= jobs["handoffs"], "Missing work turns")


def interval(arm: Json) -> tuple[int, dict[str, Json]]:
    for field in ("independently_accepted", "idle_boundaries", "exclusive"):
        require(arm[field] is True, "Missing attestation")
    before = record(arm["before"], "start")
    after = record(arm["after"], "end")
    require(count(before["format"]) <= count(after["format"]), "Lost worker coverage")
    validate_snapshot(before)
    validate_snapshot(after)
    require(before["threads"] <= after["threads"], "Missing threads")
    deltas = {}
    for group in GROUPS:
        fields = (*TOKENS, *JOBS) if group in WORKERS else TOKENS
        diff = {k: count(after[group][k] - before[group][k]) for k in fields}
        deltas[group] = diff | tokens(diff)
    gpt = deltas["parent"]["net_tokens"] + deltas["subagents"]["net_tokens"]
    active = {k: deltas[k] for k in WORKERS if any(deltas[k].values())}
    return gpt, active


def weekly_delta(arm: Json) -> float | None:
    start, end = arm["before"].get("weekly"), arm["after"].get("weekly")
    if not isinstance(start, dict) or not isinstance(end, dict):
        return None
    reset = start.get("resets_at")
    if type(reset) is not int or reset <= 0 or reset != end.get("resets_at"):
        return None
    a, b = percent(start.get("used_percent")), percent(end.get("used_percent"))
    return b - a if a is not None and b is not None and a <= b else None


def compare(stream: BinaryIO) -> Json:
    """Compare complete coordinator-attested intervals, never raw worker shares."""
    try:
        data = stream.read(LIMIT + 1)
        require(len(data) <= LIMIT, "Pair too large")
        pair = read_object(data, "pair")
        control = record(pair["control"], "control")
        supervised = record(pair["supervised"], "supervised")
        for field in ("task", "base", "settings", "context", "checks"):
            require(text(control[field], field) == supervised[field], "Mismatched pair")
        baseline, direct = interval(control)
        cost, delegated = interval(supervised)
        require(baseline > 0 and not direct, "Invalid control")
        require(supervised["delivery_verified"] is True, "Unverified delivery")
        require(len(delegated) == 1, "Expected exactly one worker provider")
        delivery = next(iter(delegated.values()))
        require(delivery["turns"] >= delivery["handoffs"] > 0, "No verified work turns")
    except (OSError, *BAD_DATA):
        return dict(
            comparable=False, accepted_tasks=None, gpt_saved_tokens=None, fivefold=None
        )
    return dict(
        comparable=True,
        accepted_tasks=2,
        control_weekly_points=weekly_delta(control),
        supervised_weekly_points=weekly_delta(supervised),
        control_gpt_tokens=baseline,
        supervised_gpt_tokens=cost,
        supervised_glm_tokens=delegated.get("glm", {}).get("net_tokens", 0),
        supervised_local_tokens=delegated.get("local", {}).get("net_tokens", 0),
        gpt_saved_tokens=baseline - cost,
        fivefold=5 * cost <= baseline,
    )
