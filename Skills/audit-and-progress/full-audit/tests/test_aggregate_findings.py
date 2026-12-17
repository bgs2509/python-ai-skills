"""Tests for the per-run findings aggregator."""

import json
from pathlib import Path

from aggregate_findings import aggregate
from history_store import append_run, read_history


def _write(p: Path, body: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body)


def test_aggregate_combines_ruff_and_mypy(tmp_path: Path, golden_dir: Path):
    excerpts = tmp_path / "excerpts"
    _write(
        excerpts / "01-ruff-check.txt", (golden_dir / "ruff_concise.txt").read_text()
    )
    _write(excerpts / "03-mypy.txt", (golden_dir / "mypy.txt").read_text())
    out = tmp_path / "findings.jsonl"

    n = aggregate(excerpts, out, ai_report_path=None, self_check_sidecars=[])

    assert n == 5  # 3 ruff + 2 mypy
    lines = out.read_text().splitlines()
    assert len(lines) == 5
    rec = json.loads(lines[0])
    assert "fingerprint" in rec
    assert "fingerprint_loose" in rec
    assert len(rec["fingerprint"]) == 40
    assert rec["check_id"] in {"01-ruff-check", "03-mypy"}


def test_multiletter_ruff_rule_reaches_history(tmp_path: Path):
    excerpts = tmp_path / "excerpts"
    _write(
        excerpts / "01-ruff-check.txt",
        "sample.py:1:14: UP004 [*] Class `Sample` inherits from `object`\n",
    )
    findings = tmp_path / "findings.jsonl"
    history = tmp_path / "history.jsonl"

    assert (
        aggregate(excerpts, findings, ai_report_path=None, self_check_sidecars=[]) == 1
    )
    assert append_run(history, findings, "fixture", "2026-12-16T08:00:00Z") == 1
    (result,) = read_history(history)
    assert result["rule_id"] == "UP004"
    assert result["check_id"] == "01-ruff-check"
    assert result["message_raw"] == "Class `Sample` inherits from `object`"
