"""Offline acceptance checks for local accounting and matched task comparisons."""

import hashlib
from io import BytesIO
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

import session_monitor as monitor

SCRIPT = Path(__file__).with_name("session_mode.py")
ROOT = "parent-private"


def cli(home: Path, packet: dict | bytes | None = None) -> dict:
    data = json.dumps(packet).encode() if isinstance(packet, dict) else packet
    result = subprocess.run(
        [
            sys.executable,
            "-IB",
            SCRIPT,
            "monitor",
            *(["--compare"] if packet is not None else []),
        ],
        env=dict(os.environ, CODEX_HOME=str(home), CODEX_THREAD_ID=ROOT),
        capture_output=True,
        input=data,
        timeout=5,
    )
    assert result.returncode == 0 and not result.stderr, result.stderr
    assert str(home).encode() not in result.stdout
    assert b"private" not in result.stdout
    return json.loads(result.stdout)


def usage(inputs: int, cached: int = 0, outputs: int = 0) -> dict:
    return dict(input_tokens=inputs, cached_input_tokens=cached, output_tokens=outputs)


def event(total: dict, last: dict | None = None) -> str:
    info = {
        "total_token_usage": total,
        "last_token_usage": total if last is None else last,
    }
    return (
        json.dumps(
            {"type": "event_msg", "payload": {"type": "token_count", "info": info}}
        )
        + "\n"
    )


def metadata(home: Path, threads: dict, edges: tuple = ()) -> None:
    with closing(sqlite3.connect(home / "state_5.sqlite")) as db:
        db.execute(
            "CREATE TABLE threads(id TEXT PRIMARY KEY, rollout_path TEXT, model_provider TEXT)"
        )
        db.execute(
            "CREATE TABLE thread_spawn_edges(parent_thread_id TEXT, child_thread_id TEXT)"
        )
        for name, (path, provider) in threads.items():
            db.execute(
                "INSERT INTO threads VALUES (?,?,?)", (name, str(path), provider)
            )
        db.executemany("INSERT INTO thread_spawn_edges VALUES (?,?)", edges)
        db.commit()


def rollout(home: Path, name: str, stream: str) -> Path:
    sessions = home / "sessions"
    sessions.mkdir(exist_ok=True)
    file = sessions / f"rollout-{name}.jsonl"
    file.write_text(stream)
    return file


def state(home: Path, name: str, jobs: dict, totals: dict) -> Path:
    directory = home / "delegation"
    directory.mkdir(mode=0o700, exist_ok=True)
    file = directory / (hashlib.sha256(name.encode()).hexdigest() + ".json")
    file.write_text(json.dumps({"jobs": jobs, "totals": totals}))
    return file


def workers() -> tuple[dict, dict]:
    jobs = {
        "private-work": dict(status="completed", turns=[{}, {}], attempt=2),
        "draft": dict(status="completed", attempt=1),
        "failed": dict(status="failed", turns=[{}], attempt=1),
        "stopped": dict(status="interrupted", turns=[{}], attempt=1),
    }
    totals = dict(
        usage(800, 200, 30),
        attempts=5,
        completed=2,
        failed=2,
        interrupted=1,
        turns=4,
        missing_usage=usage(0),
    )
    return jobs, totals


def test_transitive_usage_deduplicates_totals_and_keeps_failures(tmp_path):
    first = event(usage(100, 50, 9), usage(10, 4, 3))
    stream = first * 2 + event(usage(112, 52, 13), usage(12, 2, 4))
    parent = rollout(tmp_path, ROOT, '{"type":"message","value":"private"}\n' + stream)
    child = rollout(tmp_path, "child", event(usage(17, 7, 3)))
    other = rollout(tmp_path, "other", event(usage(90)))
    grand = rollout(tmp_path, "grand", event(usage(10, 5, 1)))
    metadata(
        tmp_path,
        {
            ROOT: (parent, "openai"),
            "b": (child, "openai"),
            "c": (grand, "openai"),
            "d": (other, "openai"),
        },
        ((ROOT, "b"), ("b", "c"), (ROOT, "b")),
    )
    file = state(tmp_path, "c", *workers())
    state(
        tmp_path,
        ROOT,
        {"private": dict(status="completed", attempt=1)},
        dict(usage(10), attempts=1, completed=1, missing_usage=usage(0)),
    )
    contents = file.read_bytes()
    report = cli(tmp_path)
    assert report["complete"] and report["threads"] == 3
    assert report["parent"] == dict(usage(22, 6, 7), net_tokens=23)
    assert report["subagents"] == dict(usage(27, 12, 4), net_tokens=19)
    assert report["glm"] == dict(
        usage(810, 200, 30),
        net_tokens=640,
        attempts=6,
        failed=2,
        interrupted=1,
        running=0,
        handoffs=1,
        drafts=2,
        turns=4,
    )
    assert report["accepted_tasks"] is None
    assert file.read_bytes() == contents


def test_running_worker_is_never_reconciled(tmp_path):
    p = rollout(tmp_path, ROOT, event(usage(50)))
    metadata(tmp_path, {ROOT: (p, "openai")})
    file = state(
        tmp_path,
        ROOT,
        {"private": dict(status="running", attempt=1, turns=[], lease="lease-gone")},
        {},
    )
    before = file.read_bytes()
    report = cli(tmp_path)
    assert report["glm"]["running"] == report["glm"]["attempts"] == 1
    assert file.read_bytes() == before


@pytest.mark.parametrize(
    "kind",
    [
        "escape",
        "link",
        "directory",
        "duplicate",
        "provider",
        "missing",
        "cycle",
        "hardlink",
        "protected",
    ],
)
def test_bad_child_never_inflates_totals(tmp_path, kind):
    p = rollout(tmp_path, ROOT, event(usage(40)))
    child = rollout(tmp_path, "child", event(usage(999)))
    edges = [(ROOT, "b")]
    provider = "other" if kind == "provider" else "openai"
    if kind == "escape":
        child = child.rename(tmp_path / child.name)
    if kind == "link":
        link = child.with_name("rollout-link.jsonl")
        link.symlink_to(child)
        child = link
    if kind == "directory":
        link = child.parent / "alias"
        link.symlink_to(child.parent)
        child = link / child.name
    if kind == "duplicate":
        child = p
    if kind == "missing":
        child.unlink()
    edges.extend([("b", ROOT)] if kind == "cycle" else [])
    if kind == "hardlink":
        os.link(child, tmp_path / "copy")
    if kind == "protected":
        child = child.rename(child.with_name("rollout-private-secret.jsonl"))
    metadata(tmp_path, {ROOT: (p, "openai"), "b": (child, provider)}, tuple(edges))
    result = monitor.snapshot(tmp_path, ROOT)
    assert not result["complete"]
    assert result["parent"]["net_tokens"] == 40
    assert result["subagents"]["net_tokens"] == (999 if kind == "cycle" else None)


@pytest.mark.parametrize(
    "stream",
    [
        "",
        '{"type":"event_msg","payload":{"type":"token_count"}}\n',
        event(usage(10)) + event(usage(1)),
        event(usage(1)) + event(usage(5), usage(2)),
        event(usage(5, 6)),
        event(usage(True)),
        event(usage(1)) + '{"private":',
        event(dict(input_tokens=5, output_tokens=2)),
    ],
)
def test_bad_stream_marks_unknown(tmp_path, stream):
    p = rollout(tmp_path, ROOT, stream)
    metadata(tmp_path, {ROOT: (p, "openai")})
    report = monitor.snapshot(tmp_path, ROOT)
    assert not report["complete"] and report["parent"]["net_tokens"] is None


@pytest.mark.parametrize("problem", ["cache", "link", "bad", "totals", "negative"])
def test_untrusted_or_missing_usage_remains_unknown(tmp_path, problem):
    metadata(tmp_path, {ROOT: (rollout(tmp_path, ROOT, event(usage(50))), "openai")})
    jobs, totals = workers()
    if problem == "cache":
        totals["missing_usage"]["cached_input_tokens"] = 1
    if problem == "totals":
        totals["failed"] = 0
    if problem == "negative":
        totals["input_tokens"] = -1
    file = state(tmp_path, ROOT, jobs, totals)
    if problem == "bad":
        file.write_text("private")
    if problem == "link":
        file.symlink_to(file.rename(tmp_path / "private"))
    report = monitor.snapshot(tmp_path, ROOT)
    assert not report["complete"] and report["glm"]["net_tokens"] is None
    if problem == "cache":
        assert report["glm"]["failed"] == 2 and report["glm"]["handoffs"] == 1


def snapshot(inputs: int, children: int = 0, delegated: bool = False) -> dict:
    glm = dict(
        usage(0),
        net_tokens=0,
        attempts=0,
        failed=0,
        interrupted=0,
        running=0,
        handoffs=0,
        drafts=0,
        turns=0,
    )
    if delegated:
        glm.update(
            usage(800, 200, 30),
            net_tokens=630,
            attempts=4,
            failed=2,
            interrupted=1,
            handoffs=1,
            turns=7,
        )
    return dict(
        format=1,
        complete=True,
        problems=[],
        threads=1 + int(children > 0),
        parent=dict(usage(inputs), net_tokens=inputs),
        subagents=dict(usage(children), net_tokens=children),
        glm=glm,
        accepted_tasks=None,
    )


def pair(cost: int = 20000) -> dict:
    evidence = dict(
        task="private-test",
        base="base",
        settings="same",
        context="clean",
        checks="suite",
        independently_accepted=True,
        exclusive=True,
        idle_boundaries=True,
    )
    return dict(
        control=dict(evidence, before=snapshot(10), after=snapshot(100010)),
        supervised=dict(
            evidence,
            before=snapshot(15),
            after=snapshot(cost - 985, 1000, True),
            delivery_verified=True,
        ),
    )


@pytest.mark.parametrize("cost", [20000, 20001, 101000])
def test_comparison_includes_reviewers_and_preserves_sign(tmp_path, cost):
    result = cli(tmp_path, pair(cost))
    assert result["comparable"] and result["accepted_tasks"] == 2
    assert result["control_gpt_tokens"] == 100000
    assert result["supervised_gpt_tokens"] == cost
    assert result["supervised_glm_tokens"] == 630
    assert result["gpt_saved_tokens"] == 100000 - cost
    assert result["fivefold"] is (cost == 20000)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    ("path", "replacement"),
    [
        ("supervised.task", "different"),
        ("supervised.base", "different"),
        ("supervised.settings", "different"),
        ("supervised.context", "different"),
        ("supervised.checks", "different"),
        ("supervised.independently_accepted", False),
        ("control.independently_accepted", 1),
        ("control.exclusive", False),
        ("supervised.idle_boundaries", False),
        ("supervised.delivery_verified", False),
        ("supervised.after.complete", False),
        ("supervised.before", snapshot(30000)),
        (
            "supervised.after.glm",
            dict(snapshot(0, 0, True)["glm"], running=1, attempts=5),
        ),
        ("control.after.parent.cached_input_tokens", None),
        ("control.after", snapshot(10)),
        ("control.after", snapshot(100010, delegated=True)),
        (
            "supervised.after.glm",
            dict(snapshot(0, 0, True)["glm"], handoffs=0, drafts=1),
        ),
        ("supervised.after.glm.attempts", 0),
        ("supervised.after.parent.input_tokens", True),
        ("supervised.after.subagents.net_tokens", 0),
    ],
)
def test_uncertain_pairs_never_report_savings(path, replacement):
    request = pair()
    target = request
    *keys, field = path.split(".")
    for key in keys:
        target = target[key]
    target[field] = replacement
    report = monitor.compare(BytesIO(json.dumps(request).encode()))
    assert not report["comparable"]
    assert report["fivefold"] is report["gpt_saved_tokens"] is None


@pytest.mark.parametrize(
    "data",
    [b'{"private":1,"private":2}', b"[" * 2000, b" " * 131073, b"null"],
    ids=["duplicate", "deep", "large", "null"],
)
def test_bad_request_is_bounded_and_silent(tmp_path, data):
    assert not cli(tmp_path, data)["comparable"]


def test_control_and_supervised_real_snapshots_compare(tmp_path):
    request = pair()
    for key, final in (("control", 10100), ("supervised", 2100)):
        folder = tmp_path / key
        folder.mkdir()
        first = event(usage(100))
        source = rollout(folder, ROOT, first)
        metadata(folder, {ROOT: (source, "openai")})
        request[key]["before"] = monitor.snapshot(folder, ROOT)
        if key == "supervised":
            state(folder, ROOT, *workers())
        source.write_text(first + event(usage(final), usage(final - 100)))
        request[key]["after"] = monitor.snapshot(folder, ROOT)

    result = cli(tmp_path, request)
    assert result["fivefold"] and result["supervised_glm_tokens"] == 630


def test_unmetered_interrupted_draft_preserves_counts(tmp_path):
    metadata(tmp_path, {ROOT: (rollout(tmp_path, ROOT, event(usage(10))), "openai")})
    state(
        tmp_path,
        ROOT,
        {"private": dict(status="interrupted", attempt=1)},
        dict(attempts=1, interrupted=1),
    )
    report = monitor.snapshot(tmp_path, ROOT)
    assert not report["complete"]
    assert report["glm"]["net_tokens"] is None
    assert report["glm"]["interrupted"] == 1


def test_active_wal_read_observes_commit_without_touching_files(tmp_path):
    db_path = tmp_path / "state_5.sqlite"
    metadata(tmp_path, {})
    path = rollout(tmp_path, ROOT, event(usage(42)))
    with closing(sqlite3.connect(db_path)) as writer:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute(
            "INSERT INTO threads VALUES (?,?,?)", (ROOT, str(path), "openai")
        )
        writer.commit()
        files = [db_path, Path(str(db_path) + "-wal"), Path(str(db_path) + "-shm")]
        before = [file.read_bytes() for file in files]
        result = cli(tmp_path)
        assert result["complete"] and result["parent"]["net_tokens"] == 42
        assert [file.read_bytes() for file in files] == before


@pytest.mark.parametrize("suffix", ["", "-shm", "-wal", "-journal"])
def test_hardlinked_metadata_is_rejected(tmp_path, suffix):
    metadata(tmp_path, {ROOT: (rollout(tmp_path, ROOT, event(usage(10))), "openai")})
    database = tmp_path / "state_5.sqlite"
    with closing(sqlite3.connect(database)) as writer:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute("CREATE TABLE fixture(data TEXT)")
        path = Path(str(database) + suffix)
        if suffix == "-journal":
            path.touch()
        os.link(path, tmp_path / "other")
        assert not monitor.snapshot(tmp_path, ROOT)["complete"]


def test_json_escapes_do_not_hide_usage(tmp_path):
    stream = event(usage(10)) + event(usage(110), usage(100)).replace(
        "token_count", r"token\u005fcount"
    )
    path = rollout(tmp_path, ROOT, stream)
    metadata(tmp_path, {ROOT: (path, "openai")})
    assert cli(tmp_path)["parent"]["net_tokens"] == 110


def test_invalid_json_cannot_confirm_complete_history(tmp_path):
    path = rollout(tmp_path, ROOT, event(usage(10)) + "bad object}\n")
    metadata(tmp_path, {ROOT: (path, "openai")})
    assert not cli(tmp_path)["complete"]


def test_missing_home_matches_empty_profile_without_creating_it(tmp_path):
    absent = tmp_path / "missing"
    assert cli(absent) == cli(tmp_path)
    assert not absent.exists()


def test_wal_without_isolation_never_falls_back_to_writable_profile(
    tmp_path, monkeypatch
):
    metadata(tmp_path, {ROOT: (rollout(tmp_path, ROOT, event(usage(10))), "openai")})
    database = tmp_path / "state_5.sqlite"
    with closing(sqlite3.connect(database)) as writer:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute("CREATE TABLE fixture(data TEXT)")
        monkeypatch.setattr(monitor.io, "BWRAP", str(tmp_path / "missing"))
        assert not monitor.snapshot(tmp_path, ROOT)["complete"]


def test_profile_link_cycle_is_redacted(tmp_path):
    profile = tmp_path / "private-home"
    profile.symlink_to(profile)
    assert cli(profile) == cli(tmp_path)
    assert profile.is_symlink()


@pytest.mark.parametrize("outer", [True, False], ids=["outer", "payload"])
@pytest.mark.parametrize("invalid", [None, 5, "  "], ids=["missing", "number", "blank"])
def test_missing_event_type_invalidates_apparent_fivefold_result(
    tmp_path, outer, invalid
):
    request = pair()
    supervised = request["supervised"]
    first = event(usage(15)) + event(usage(20015), usage(20000))
    unrelated = '{"type":"other"}\n{"type":"event_msg","payload":{"type":"other"}}\n'
    path = rollout(tmp_path, ROOT, first + unrelated)
    metadata(tmp_path, {ROOT: (path, "openai")})
    state(tmp_path, ROOT, *workers())
    supervised["after"] = cli(tmp_path)
    assert cli(tmp_path, request)["fivefold"] is True

    last = json.loads(event(usage(20016), usage(1)))
    row = last if outer else last["payload"]
    if invalid is None:
        del row["type"]
    else:
        row["type"] = invalid
    path.write_text(first + unrelated + json.dumps(last) + "\n")
    supervised["after"] = cli(tmp_path)
    assert not supervised["after"]["complete"]
    assert cli(tmp_path, request)["fivefold"] is None


def test_local_pair_and_mixed_providers(tmp_path):
    packet = pair()
    for arm in packet.values():
        for key in ("before", "after"):
            report = arm[key]
            report["format"] = 2
            report["local"] = report["glm"]
            report["glm"] = snapshot(1)["glm"]
    result = cli(tmp_path, packet)
    assert result["supervised_local_tokens"] == 630
    assert result["supervised_glm_tokens"] == 0
    assert result["gpt_saved_tokens"] == 80000
    packet["supervised"]["after"]["glm"] = snapshot(1, delegated=True)["glm"]
    assert not cli(tmp_path, packet)["comparable"]


def test_split_jobs_after_switch_and_incomplete_local_usage(tmp_path):
    metadata(tmp_path, {ROOT: (rollout(tmp_path, ROOT, event(usage(10))), "openai")})
    jobs, totals = workers()
    file = state(tmp_path, ROOT, jobs, totals)
    data = json.loads(file.read_bytes())
    data["jobs"]["local"] = dict(
        mode="local", status="completed", turns=[{}], attempt=1
    )
    data["local_totals"] = dict(
        usage(30, 8, 3), attempts=1, completed=1, turns=1, missing_usage=usage(0)
    )
    file.write_text(json.dumps(data))
    result = cli(tmp_path)
    assert result["complete"] and result["local"]["net_tokens"] == 25
    assert result["glm"]["net_tokens"] == 630
    data["local_totals"]["missing_usage"]["input_tokens"] = 1
    file.write_text(json.dumps(data))
    result = cli(tmp_path)
    assert not result["complete"] and result["local"]["net_tokens"] is None
    assert result["glm"]["net_tokens"] == 630


def test_comparison_rejects_lost_local_group(tmp_path):
    packet = pair()
    packet["supervised"]["before"].update(format=2, local=snapshot(1)["glm"])
    assert not cli(tmp_path, packet)["comparable"]
    packet["supervised"]["after"]["format"] = 2
    assert not cli(tmp_path, packet)["comparable"]


def test_weekly_observation_and_comparison_ignore_reset_or_missing_data(tmp_path):
    import time

    reset = int(time.time()) + 3600
    data = json.loads(event(usage(42)))
    data["payload"]["rate_limits"] = {
        "limit_id": "codex",
        "secondary": {"window_minutes": 10080, "used_percent": 85, "resets_at": reset},
    }
    path = rollout(tmp_path, ROOT, json.dumps(data) + "\n")
    metadata(tmp_path, {ROOT: (path, "openai")})
    observed = cli(tmp_path)["weekly"]
    assert observed == {"used_percent": 85, "resets_at": reset}
    sample = pair()
    before = sample["control"]["before"]
    after = sample["control"]["after"]
    before["weekly"] = observed
    after["weekly"] = dict(observed, used_percent=87)
    result = monitor.compare(BytesIO(json.dumps(sample).encode()))
    assert result["control_weekly_points"] == 2
    assert result["supervised_weekly_points"] is None
    after["weekly"]["resets_at"] += 1
    assert monitor.weekly_delta(sample["control"]) is None
