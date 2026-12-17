"""Tests for render.py and session_hours.py of the plan-progress-page skill."""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import render
import session_hours

EXAMPLE = Path(__file__).resolve().parent.parent / "assets" / "example-plan.json"


def plan() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_example_plan_is_valid_and_fills_every_placeholder() -> None:
    p = plan()
    assert render.validate(p) == []
    page = render.render(p)
    assert "{{" not in page
    assert "<title>Ход навыка plan-progress-page</title>" in page


def test_script_closing_tag_in_data_is_neutralised() -> None:
    p = plan()
    p["stages"][0]["detail"] = "</script><b>x</b>"
    page = render.render(p)
    assert "</script><b>" not in page
    assert "<\\/script>" in page


def test_validate_reports_each_broken_invariant() -> None:
    p = copy.deepcopy(plan())
    p["stages"][1]["done"] = 1.0  # done stage not full
    p["stages"][3]["state"] = "run"  # two run stages
    p["stages"][2]["fact"] = True  # fact on a run stage
    p["stages"][0]["start"] = "15.10.2026"
    errors = "\n".join(render.validate(p))
    assert "done == hours" in errors
    assert "exactly one stage must be 'run'" in errors
    assert "fact is true only for done" in errors
    assert "start must be" in errors


def test_all_done_plan_needs_no_run_stage() -> None:
    p = plan()
    for st in p["stages"]:
        st.update(state="done", done=st["hours"], fact=True)
    assert render.validate(p) == []


def test_states_out_of_order_are_rejected() -> None:
    p = plan()
    p["stages"][0].update(state="wait", done=0, fact=False)
    assert any("done… → run → wait…" in e for e in render.validate(p))


def test_encode_matches_historical_claude_project_dir_naming() -> None:
    assert session_hours.encode(
        "/home/bgs/ai-steward/Gena_Beeline_Local/python-ai-skills"
    ) == ("-home-bgs-ai-steward-Gena-Beeline-Local-python-ai-skills")


def test_records_use_exact_project_in_selected_legacy_directories(
    tmp_path: Path,
) -> None:
    project = tmp_path / "work" / "Proj"
    project.mkdir(parents=True)
    base = session_hours.encode(str(project))
    for name in (
        base,
        base + "--claude-worktrees-feat",
        base + "-web",
        base + "/nested-session",
    ):
        directory = tmp_path / name
        directory.mkdir()
        (directory / "sample.jsonl").write_text(
            json.dumps(
                {
                    "timestamp": "2026-01-03T11:00:00Z",
                    "cwd": str(project),
                    "label": name,
                }
            )
        )
    found = session_hours.records(str(project), tmp_path)
    assert sorted(record["label"] for _, record in found) == sorted(
        [base, base + "--claude-worktrees-feat"]
    )


def test_working_hours_skips_breaks_and_clips_to_window() -> None:
    t0 = datetime(2026, 10, 15, 10, 0, tzinfo=timezone.utc)
    stamps = [t0 + timedelta(minutes=m) for m in (0, 5, 10, 40, 45, 200)]
    # gaps 5+5 counted, 30 is a break, 5 counted, 200 is outside the window
    assert (
        session_hours.working_hours(
            stamps, t0, t0 + timedelta(minutes=60), timedelta(minutes=10)
        )
        == 0.25
    )


def test_find_start_ignores_injected_text_and_respects_since(tmp_path: Path) -> None:
    def rec(ts: str, content: object) -> str:
        return json.dumps(
            {
                "type": "user",
                "timestamp": ts,
                "cwd": project,
                "message": {"content": content},
            }
        )

    project = "/tmp/demo"
    archive_project = tmp_path / session_hours.encode(project)
    archive_project.mkdir()
    log = archive_project / "s.jsonl"
    log.write_text(
        "\n".join(
            [
                rec("2026-10-01T08:00:00Z", "old release plan"),
                rec(
                    "2026-10-14T09:00:00Z",
                    "<local-command-stdout>release</local-command-stdout>",
                ),
                rec(
                    "2026-10-14T10:00:00Z",
                    [{"type": "tool_result", "content": "release"}],
                ),
                rec(
                    "2026-10-14T15:26:00Z",
                    [{"type": "text", "text": "Можно выкатить release за два дня?"}],
                ),
            ]
        )
    )
    since = datetime(2026, 10, 14, tzinfo=timezone.utc)
    hits = session_hours.find_start(
        session_hours.records(project, tmp_path), "release", top=5, since=since
    )
    assert [h.hour for h in hits] == [15]


def test_time_view_inputs_are_validated() -> None:
    p = plan()
    p["updated"] = "19:10 15.10"
    p["work_window"] = [23, 10]
    p["stages"][0]["end"] = "15.10 18:00"  # before its start 18:59
    errors = "\n".join(render.validate(p))
    assert "updated must start with" in errors
    assert "work_window must be" in errors
    assert "end is earlier than start" in errors


def test_work_window_reaches_the_page() -> None:
    p = plan()
    p["work_window"] = [9, 21]
    assert '"work_window": [\n  9,\n  21\n ]' in render.render(p)


def test_page_carries_the_stage_dialog() -> None:
    page = render.render(plan())
    assert '<dialog id="stage-dlg"' in page
    assert "Столбец этапов: доли часов плана" in page


def test_renderer_counts_overlaps_excludes_idle_and_reports_missing_clock(
    tmp_path: Path,
) -> None:
    p = plan()
    p["work_evidence"] = {
        "plan_start": {
            "at": "2026-10-14T18:59:00+03:00",
            "source": "release ledger <checked>",
        },
        "intervals": [
            {
                "start": "2026-10-14T16:00:00Z",
                "end": "2026-10-14T16:30:00Z",
                "state": "active",
                "source": "ledger A",
            },
            {
                "start": "2026-10-14T19:15:00+03:00",
                "end": "2026-10-14T19:45:00+03:00",
                "state": "active",
                "source": "ledger B",
            },
            {
                "start": "2026-10-14T16:45:00Z",
                "end": "2026-10-14T17:30:00Z",
                "state": "idle",
                "source": "ledger A",
            },
            {
                "start": "2026-10-14T17:30:00Z",
                "end": "2026-10-14T17:45:00Z",
                "state": "active",
                "source": "ledger A",
            },
            {
                "start": "2026-10-14T17:45:00",
                "end": "2026-10-14T18:00:00Z",
                "state": "active",
                "source": "missing offset",
            },
            {
                "start": None,
                "end": "2026-10-14T18:00:00Z",
                "state": "active",
                "source": "missing start",
            },
        ],
    }
    source = tmp_path / "synthetic-plan.json"
    source.write_text(json.dumps(p), encoding="utf-8")
    page = tmp_path / "out.html"

    assert render.main(["render.py", str(source), str(page)]) == 0
    body = page.read_text(encoding="utf-8")
    assert "Учтённое рабочее время</b> — 1 ч" in body
    assert "Полное рабочее время</b> — неизвестно" in body
    assert "Интервалы без подтверждённых границ</b> — 2" in body
    assert "release ledger &lt;checked&gt;" in body
    assert all(
        provenance in body
        for provenance in ("ledger A", "ledger B", "missing offset", "missing start")
    )


def test_renderer_shows_unknown_without_work_evidence_or_clock(tmp_path: Path) -> None:
    p = plan()
    p.pop("work_evidence", None)
    p.update(start=None, finish=None)
    p["stages"][0]["start"] = None
    p["stages"][0]["fact"] = False
    source = tmp_path / "synthetic-plan.json"
    source.write_text(json.dumps(p), encoding="utf-8")
    out = tmp_path / "out.html"

    assert render.main(["render.py", str(source), str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    assert "Подтверждённое начало</b> — неизвестно" in page
    assert "Учтённое рабочее время</b> — неизвестно" in page
    assert "Для календарных графиков не хватает дат." in page


def test_verified_idle_is_zero_but_unavailable_history_is_unknown(
    tmp_path: Path, capsys
) -> None:
    p = plan()
    p["work_evidence"] = {
        "intervals": [
            {
                "start": "2026-10-14T16:00:00Z",
                "end": "2026-10-14T16:30:00Z",
                "state": "idle",
                "source": "recorded break",
            }
        ],
    }
    assert "Учтённое рабочее время</b> — 0 ч" in render.render(p)
    assert (
        session_hours.main(
            [
                "hours",
                "--project",
                str(tmp_path),
                "--history-root",
                str(tmp_path / "missing"),
                "--from",
                "2026-10-14 16:00",
                "--to",
                "2026-10-14 18:00",
            ],
        )
        == 1
    )
    assert "unknown" in capsys.readouterr().err


def test_invalid_interval_provenance_or_reversed_clock_is_rejected() -> None:
    p = plan()
    p["work_evidence"] = {
        "intervals": [
            {
                "start": "2026-10-14T16:30:00Z",
                "end": "2026-10-14T16:00:00Z",
                "state": "active",
            },
        ],
    }
    assert any("requires provenance" in error for error in render.validate(p))
    p["work_evidence"]["intervals"][0]["source"] = "ledger A"
    assert any("end must follow" in error for error in render.validate(p))


def test_unclocked_work_is_unknown_even_with_provenance() -> None:
    p = plan()
    p["work_evidence"] = {
        "plan_start": {"at": None, "source": "start record without a clock"},
        "intervals": [
            {
                "start": None,
                "end": None,
                "state": "active",
                "source": "work record without clocks",
            }
        ],
    }
    body = render.render(p)
    assert "Учтённое рабочее время</b> — неизвестно" in body
    assert (
        "Подтверждённое начало</b> — неизвестно (start record without a clock)" in body
    )
    assert "Интервалы без подтверждённых границ</b> — 1" in body


def test_historical_reader_returns_timestamps_without_private_transcript_details(
    tmp_path: Path, capsys
) -> None:
    project = "/tmp/demo"
    archive = tmp_path / session_hours.encode(project)
    archive.mkdir()
    transcript = archive / "synthetic-private-session.jsonl"
    transcript.write_text(
        "\n".join(
            json.dumps(
                {
                    "type": "user",
                    "timestamp": timestamp,
                    "cwd": project,
                    "sessionId": "MOCK_PRIVATE_SESSION_ID",
                    "message": {"content": "sample task MOCK_PRIVATE_CONTENT"},
                }
            )
            for timestamp in ("2026-01-03T11:00:00Z", "2026-01-03T11:05:00Z")
        ),
        encoding="utf-8",
    )
    common = ["--project", project, "--history-root", str(tmp_path), "--tz", "UTC"]
    assert session_hours.main(["start", *common, "--pattern", "sample task"]) == 0
    start = capsys.readouterr()
    assert start.out.splitlines() == ["2026-01-03 11:00", "2026-01-03 11:05"]
    assert start.err == ""

    assert (
        session_hours.main(
            ["hours", *common, "--from", "2026-01-03 11:00", "--to", "2026-01-03 11:05"]
        )
        == 0
    )
    hours = capsys.readouterr()
    assert hours.out.startswith("estimated 0.08 h")
    for private in (
        transcript.stem,
        "MOCK_PRIVATE_SESSION_ID",
        "MOCK_PRIVATE_CONTENT",
        str(tmp_path),
    ):
        assert private not in hours.out + hours.err


def _archive_payload(content: object) -> str:
    event = {
        "type": "user",
        "timestamp": "2026-01-03T11:00:00Z",
        "cwd": "/tmp/demo",
        "message": content,
    }
    return json.dumps(event)


def _historical_start(root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-I",
            session_hours.__file__,
            "start",
            "--project",
            "/tmp/demo",
            "--history-root",
            str(root),
            "--pattern",
            "synthetic task",
            "--tz",
            "UTC",
        ],
        capture_output=True,
        text=True,
        timeout=3,
    )


def test_historical_reader_holds_external_file_link(tmp_path: Path) -> None:
    outside = tmp_path / "outside.jsonl"
    outside.write_text(_archive_payload({"content": "synthetic task"}))
    root = tmp_path / "archive"
    project = root / session_hours.encode("/tmp/demo")
    project.mkdir(parents=True)
    (project / "linked.jsonl").symlink_to(outside)

    result = _historical_start(root)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "unknown" in result.stderr


def test_historical_reader_holds_external_project_directory_link(
    tmp_path: Path,
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "example.jsonl").write_text(
        _archive_payload({"content": "synthetic task"})
    )
    root = tmp_path / "archive"
    root.mkdir()
    (root / session_hours.encode("/tmp/demo")).symlink_to(
        outside, target_is_directory=True
    )

    result = _historical_start(root)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "unknown" in result.stderr


def test_historical_reader_holds_symlink_root(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    project = outside / session_hours.encode("/tmp/demo")
    project.mkdir(parents=True)
    (project / "example.jsonl").write_text(
        _archive_payload({"content": "synthetic task"})
    )
    root = tmp_path / "archive"
    root.symlink_to(outside, target_is_directory=True)

    result = _historical_start(root)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "unknown" in result.stderr


def test_historical_reader_ignores_fifo_even_with_a_transcript_suffix(
    tmp_path: Path,
) -> None:
    project = tmp_path / session_hours.encode("/tmp/demo")
    project.mkdir()
    os.mkfifo(project / "pipe.jsonl")

    result = _historical_start(tmp_path)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "unknown" in result.stderr


def test_historical_reader_ignores_malformed_messages(tmp_path: Path) -> None:
    project = tmp_path / session_hours.encode("/tmp/demo")
    project.mkdir()
    (project / "example.jsonl").write_text(
        "\n".join(
            _archive_payload(message)
            for message in (
                "invalid message object",
                {"content": 7},
                {
                    "content": [
                        {"type": "text", "text": 12},
                        {"type": "text", "text": "synthetic task"},
                    ]
                },
            )
        )
    )

    result = _historical_start(tmp_path)
    assert result.returncode == 0
    assert result.stdout.splitlines() == ["2026-01-03 11:00"]
    assert result.stderr == ""


def _history_request(
    root: Path, project: str, mode: str
) -> subprocess.CompletedProcess[str]:
    arguments = (
        ["--pattern", "synthetic task"]
        if mode == "start"
        else ["--from", "2026-01-03 11:00", "--to", "2026-01-03 12:00"]
    )
    return subprocess.run(
        [
            sys.executable,
            "-I",
            session_hours.__file__,
            mode,
            "--project",
            project,
            "--history-root",
            str(root),
            "--tz",
            "UTC",
            *arguments,
        ],
        capture_output=True,
        text=True,
        timeout=3,
    )


def test_historical_reader_rejects_all_unproven_project_records(tmp_path: Path) -> None:
    requested = "/tmp/demo-name"
    other = "/tmp/demo/name"
    assert session_hours.encode(requested) == session_hours.encode(other)
    directory = tmp_path / session_hours.encode(requested)
    directory.mkdir()
    raw = '{"type":"user","message":{"content":"synthetic task"},'
    (directory / "sample.jsonl").write_text(
        "\n".join(
            [
                raw + '"timestamp":"2026-01-03T11:00:00Z","cwd":"/tmp/demo/name"}',
                raw + '"timestamp":"2026-01-03T11:01:00Z","cwd":"/tmp/demo/name"}',
                raw + '"timestamp":"2026-01-03T11:02:00Z"}',
                raw + '"timestamp":"2026-01-03T11:03:00Z","cwd":["/tmp/demo-name"]}',
                raw
                + '"timestamp":"2026-01-03T11:04:00Z","cwd":"/tmp/demo/name","cwd":"/tmp/demo-name"}',
                raw
                + '"timestamp":"2026-01-03T11:05:00Z","cwd":"/tmp/../tmp/demo-name"}',
            ]
        ),
        encoding="utf-8",
    )
    results = [
        _history_request(tmp_path, requested, mode) for mode in ("start", "hours")
    ]
    assert [result.returncode for result in results] == [1, 1]
    assert all(result.stdout == "" and "unknown" in result.stderr for result in results)


def test_historical_reader_uses_only_exact_project_timestamps_in_mixed_archive(
    tmp_path: Path,
) -> None:
    requested = "/tmp/demo-name"
    other = "/tmp/demo/name"
    directory = tmp_path / session_hours.encode(requested)
    directory.mkdir()
    rows = (("08", other), ("10", requested), ("16", requested), ("20", other))
    (directory / "sample.jsonl").write_text(
        "\n".join(
            json.dumps(
                {
                    "type": "user",
                    "timestamp": f"2026-01-03T11:{minute}:00Z",
                    "cwd": cwd,
                    "message": {"content": "synthetic task"},
                }
            )
            for minute, cwd in rows
        ),
        encoding="utf-8",
    )

    start = _history_request(tmp_path, requested, "start")
    assert start.returncode == 0
    assert start.stdout.splitlines() == ["2026-01-03 11:10", "2026-01-03 11:16"]
    hours = _history_request(tmp_path, requested, "hours")
    assert hours.returncode == 0
    assert hours.stdout.startswith("estimated 0.10 h")
