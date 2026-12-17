#!/usr/bin/env python3
"""Summarize explicit work intervals or inspect an authorized historical export.

The renderer uses interval evidence directly. Historical start and hours
subcommands require --history-root. They return candidate timestamps or an
activity estimate from old transcripts. The Claude Code directory suffix
and injected-message marker below only decode historical data.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

INJECTED = (
    "<local-command",
    "<command-",
    "<system-reminder",
    "Caveat:",
    "Another Claude session sent a message",
)


@dataclass
class WorkEvidence:
    observed_hours: float | None
    plan_start: str | None
    start_source: str | None
    sources: list[str]
    missing_intervals: int


def _clock(value: object) -> datetime | None:
    if isinstance(value, str):
        try:
            stamp = datetime.fromisoformat(value)
        except ValueError:
            return None
        if stamp.tzinfo is not None:
            return stamp
    return None


def _source(record: dict) -> str:
    source = record.get("source")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("work evidence record requires provenance in source")
    return source.strip()


def _union_hours(intervals: list[tuple[datetime, datetime]]) -> float:
    elapsed = timedelta()
    through = None
    for start, end in sorted(intervals):
        if through is None or start >= through:
            elapsed += end - start
        elif end > through:
            elapsed += end - through
        through = max(end, through) if through is not None else end
    return elapsed.total_seconds() / 3600


def summarize(evidence: object) -> WorkEvidence:
    """Count the union of observed active clocks and preserve missing evidence."""
    if not isinstance(evidence, dict):
        raise ValueError("work_evidence must be an object")
    start_record = evidence.get("plan_start")
    clock, start_source = None, None
    if start_record is not None:
        if not isinstance(start_record, dict):
            raise ValueError("work_evidence.plan_start must be an object")
        start_source = _source(start_record)
        clock = _clock(start_record.get("at"))
    records = evidence.get("intervals", [])
    if not isinstance(records, list):
        raise ValueError("work_evidence.intervals must be a list")

    active: list[tuple[datetime, datetime]] = []
    sources: set[str] = set()
    missing = 0
    for record in records:
        if not isinstance(record, dict) or record.get("state") not in (
            "active",
            "idle",
        ):
            raise ValueError("each work interval must be an active or idle record")
        sources.add(_source(record))
        start, end = _clock(record.get("start")), _clock(record.get("end"))
        if start is None or end is None:
            missing += 1
        elif end <= start:
            raise ValueError("work interval end must follow its start")
        elif record["state"] == "active":
            active.append((start, end))
    hours = _union_hours(active) if len(records) > missing else None
    return WorkEvidence(
        hours,
        clock.isoformat() if clock else None,
        start_source,
        sorted(sources),
        missing,
    )


def encode(project: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", project)


@contextmanager
def _directory(path: Path | str, parent: int | None = None) -> Iterator[int]:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


def _records_in_directory(
    directory: int, project: str
) -> Iterator[tuple[datetime, dict]]:
    with os.scandir(directory) as entries:
        for entry in entries:
            if not entry.name.endswith(".jsonl") or not entry.is_file(
                follow_symlinks=False
            ):
                continue
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            fd = os.open(entry.name, flags, dir_fd=directory)
            with os.fdopen(fd, encoding="utf-8", errors="replace") as stream:
                # The entry can change between listing and opening.
                if stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    yield from _decode_records(stream, project)


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("ambiguous historical record")
    return fields


def _decode_records(
    lines: Iterable[str], project: str
) -> Iterator[tuple[datetime, dict]]:
    for line in lines:
        try:
            rec = json.loads(line, object_pairs_hook=_unique_fields)
        except ValueError:
            continue
        if not isinstance(rec, dict) or rec.get("cwd") != project:
            continue
        if (ts := _clock(rec.get("timestamp"))) is not None:
            yield ts, rec


def records(project: str, root: Path) -> Iterator[tuple[datetime, dict]]:
    """Read records that explicitly identify the requested working directory."""
    project = str(Path(project).expanduser().resolve())
    base = encode(project)
    with _directory(root) as archive, os.scandir(archive) as entries:
        for entry in entries:
            if entry.name != base and not entry.name.startswith(
                base + "--claude-worktrees-"
            ):
                continue
            if entry.is_dir(follow_symlinks=False):
                with _directory(entry.name, archive) as directory:
                    yield from _records_in_directory(directory, project)


def prompt_text(rec: dict) -> str:
    """Text the person typed; empty for tool results and harness-injected text."""
    if rec.get("type") != "user" or rec.get("isMeta"):
        return ""
    message = rec.get("message")
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        text = "\n".join(
            block["text"]
            for block in content
            if isinstance(block, dict)
            and block.get("type") == "text"
            and isinstance(block.get("text"), str)
        )
    else:
        return ""
    text = text.strip()
    return "" if text.startswith(INJECTED) else text


def find_start(
    events: Iterable[tuple[datetime, dict]],
    pattern: str,
    top: int,
    since: datetime | None = None,
) -> list[datetime]:
    rx = re.compile(pattern, re.IGNORECASE)
    hits = [
        ts
        for ts, rec in events
        if (since is None or ts >= since)
        and (text := prompt_text(rec))
        and rx.search(text)
    ]
    return sorted(hits)[:top]


def working_hours(
    stamps: list[datetime], start: datetime, end: datetime, gap: timedelta
) -> float:
    inside = sorted(t for t in stamps if start <= t <= end)
    total = sum(
        ((b - a) for a, b in zip(inside, inside[1:]) if b - a <= gap),
        timedelta(),
    )
    return total.total_seconds() / 3600


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("start", "hours"):
        p = sub.add_parser(name)
        p.add_argument("--project", required=True, help="project working directory")
        p.add_argument(
            "--history-root",
            required=True,
            type=Path,
            help="authorized historical transcript export root",
        )
        p.add_argument(
            "--tz",
            default="Europe/Istanbul",
            help="owner time zone for input and output",
        )
    sub.choices["start"].add_argument("--pattern", required=True)
    sub.choices["start"].add_argument("--top", type=int, default=5)
    sub.choices["start"].add_argument(
        "--since", help="ignore prompts before this local time"
    )
    sub.choices["hours"].add_argument("--from", dest="frm", required=True)
    sub.choices["hours"].add_argument("--to", required=True)
    sub.choices["hours"].add_argument("--gap-min", type=float, default=10.0)
    args = ap.parse_args(argv)

    tz = ZoneInfo(args.tz)
    try:
        return _read_history(args, tz)
    except OSError:
        print("unknown: historical transcript data unavailable", file=sys.stderr)
        return 1


def _read_history(args: argparse.Namespace, tz: ZoneInfo) -> int:
    events = records(args.project, args.history_root)
    if args.cmd == "start":
        since = (
            datetime.strptime(args.since, "%Y-%m-%d %H:%M").replace(tzinfo=tz)
            if args.since
            else None
        )
        hits = find_start(events, args.pattern, args.top, since)
        if not hits:
            print("unknown: no historical prompt matches the pattern", file=sys.stderr)
            return 1
        for ts in hits:
            print(f"{ts.astimezone(tz):%Y-%m-%d %H:%M}")
        return 0
    start = datetime.strptime(args.frm, "%Y-%m-%d %H:%M").replace(tzinfo=tz)
    end = datetime.strptime(args.to, "%Y-%m-%d %H:%M").replace(tzinfo=tz)
    stamps = {ts for ts, _ in events if start <= ts <= end}
    if len(stamps) < 2:
        print("unknown: fewer than two historical timestamps in range", file=sys.stderr)
        return 1
    hours = working_hours(list(stamps), start, end, timedelta(minutes=args.gap_min))
    print(
        f"estimated {hours:.2f} h of activity in {args.frm} → {args.to} ({args.tz}), breaks > {args.gap_min:g} min excluded"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
