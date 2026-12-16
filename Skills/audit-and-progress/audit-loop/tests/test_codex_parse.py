"""Tests for lib/codex_parse.py."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

LIB = Path(__file__).resolve().parent.parent / "lib"
sys.path.insert(0, str(LIB))
import codex_parse  # noqa: E402


def document():
    return {
        "round": 3,
        "revision": "a" * 40,
        "tree": "b" * 40,
        "summary": {"critical": 1, "medium": 0, "minor": 0},
        "findings": [
            {
                "id": "fnd-1",
                "severity": "critical",
                "module_id": "M-X",
                "file": "src/code.py",
                "line": 2,
                "category": "bug",
                "kind": "missing-await",
                "description": "The caller drops the coroutine.",
                "evidence": "Unawaited call at src/code.py:2",
                "repeated": False,
            }
        ],
    }


def test_parse_raw_json():
    data = document()
    assert codex_parse.parse(json.dumps(data)) == data


@pytest.mark.parametrize(
    "wrapper",
    ["```json\n{}\n```", "old log\n{}\ntrailing log", "{}\n{{}}", "{} trailing"],
)
def test_parse_rejects_non_document_output(wrapper):
    with pytest.raises(ValueError):
        codex_parse.parse(wrapper.format(json.dumps(document())))


def test_parse_rejects_duplicate_keys():
    with pytest.raises(ValueError, match="round"):
        codex_parse.parse('{"round": 1, "round": 3}')


@pytest.mark.parametrize(
    "summary",
    [
        {},
        {"critical": True, "medium": 0, "minor": 0},
        {"critical": -1, "medium": 0, "minor": 0},
        {"critical": 0, "medium": 0, "minor": 0},
    ],
)
def test_validate_rejects_incorrect_summary(summary):
    with pytest.raises(ValueError, match="summary"):
        codex_parse.validate(document() | {"summary": summary})


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("severity", "blocker"),
        ("category", "mystery"),
        ("line", False),
        ("line", 0),
        ("file", "../outside.py"),
        ("kind", ""),
        ("repeated", "yes"),
        ("description", " "),
        ("evidence", {}),
    ],
)
def test_validate_rejects_invalid_finding_fields(key, value):
    data = document()
    data["findings"][0][key] = value
    with pytest.raises(ValueError, match=key):
        codex_parse.validate(data)


def test_validate_rejects_malformed_findings():
    data = document()
    del data["findings"][0]["file"]
    with pytest.raises(ValueError, match="finding"):
        codex_parse.validate(data)


def test_validate_accepts_supported_empty_report():
    data = document() | {
        "summary": dict.fromkeys(("critical", "medium", "minor"), 0),
        "findings": [],
    }
    codex_parse.validate(data)


def test_fingerprint_stable_and_8_chars():
    fp1 = codex_parse.fingerprint("M-PREPROC", "bug", "missing-await")
    fp2 = codex_parse.fingerprint("M-PREPROC", "bug", "missing-await")
    assert fp1 == fp2
    assert len(fp1) == 8


def test_fingerprint_differs_per_field():
    fp1 = codex_parse.fingerprint("M-A", "bug", "x")
    fp2 = codex_parse.fingerprint("M-B", "bug", "x")
    fp3 = codex_parse.fingerprint("M-A", "regression", "x")
    fp4 = codex_parse.fingerprint("M-A", "bug", "y")
    assert len({fp1, fp2, fp3, fp4}) == 4


@pytest.fixture
def repository(tmp_path):
    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=tmp_path, text=True, timeout=5
        ).strip()

    git("init", "-q")
    (tmp_path / "src").mkdir()
    (tmp_path / "src/code.py").write_text("def run():\n    work()\n")
    git("add", "src")
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-qm",
        "fixture",
    )
    return tmp_path, git


def run_parser(root, git, answer, report, *, revision=None, tree=None, env=None):
    return subprocess.run(
        [
            sys.executable,
            str(LIB / "codex_parse.py"),
            "accept",
            str(answer),
            str(report),
            "--round",
            "3",
            "--revision",
            revision or git("rev-parse", "HEAD"),
            "--tree",
            tree or git("rev-parse", "HEAD^{tree}"),
        ],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=5,
        env=env,
    )


@pytest.mark.parametrize(
    ("field", "value"), [("round", 1), ("revision", "a" * 40), ("tree", "b" * 40)]
)
def test_stale_answer_preserves_existing_round_report(repository, field, value):
    root, git = repository
    data = document() | {
        "revision": git("rev-parse", "HEAD"),
        "tree": git("rev-parse", "HEAD^{tree}"),
    }
    answer, report = root / "answer.json", root / "round-3.json"
    answer.write_text(json.dumps(data | {field: value}))
    report.write_text("previous validated report")
    outcome = run_parser(root, git, answer, report)
    assert outcome.returncode == 2
    assert field in outcome.stderr
    assert report.read_text() == "previous validated report"


@pytest.mark.parametrize(
    ("mode", "dry_run"),
    [("missing", False), ("failed", False), ("complete", False), ("complete", True)],
)
def test_documented_capture_uses_only_a_successful_final_answer(repository, mode, dry_run):
    root, git = repository
    controls = root / "fixture-bin"
    controls.mkdir()
    launcher = controls / "codex"
    launcher.write_text(
        "#!/bin/bash\nset -euo pipefail\n"
        'while [[ "$1" != -o ]]; do shift; done\n'
        'test ! -e "$2"\n'
        'cat "$FIXTURE_ANSWER"\n'
        'if [[ "$FIXTURE_MODE" != missing ]]; then cp -- "$FIXTURE_ANSWER" "$2"; fi\n'
        'test "$FIXTURE_MODE" != failed\n'
    )
    launcher.chmod(0o755)
    pre_commit = controls / "pre-commit"
    pre_commit.write_text("#!/bin/sh\nprintf '%s\\n' 'fixture checks passed'\n")
    pre_commit.chmod(0o755)
    payload = root / "fixture-answer.json"
    payload.write_text(
        json.dumps(
            document()
            | {
                "revision": git("rev-parse", "HEAD"),
                "tree": git("rev-parse", "HEAD^{tree}"),
            }
        )
    )
    env = dict(
        os.environ,
        PATH=f"{controls}:{os.environ['PATH']}",
        AUDIT_PARSER=str(LIB / "codex_parse.py"),
        AUDIT_STAGNATION=str(LIB / "stagnation.py"),
        STAGNATION_THRESHOLD="0.5",
        N="3",
        PROMPT="fixture prompt",
        AUDIT_DIR="docs/audit-loop/dry-run" if dry_run else "docs/audit-loop",
        FIXTURE_MODE=mode,
        FIXTURE_ANSWER=str(payload),
    )
    output = root / env["AUDIT_DIR"]
    previous = output / ".round-3-previous"
    previous.mkdir(parents=True)
    (previous / "final-answer.json").write_bytes(payload.read_bytes())
    prior = document() | {"round": 2}
    fingerprint = codex_parse.fingerprint("M-X", "bug", "missing-await")
    prior["findings"][0]["fingerprint"] = fingerprint if dry_run else "different"
    (output / "round-2.json").write_text(json.dumps(prior))
    stale = {}
    if dry_run:
        for number in (2, 3):
            path = output.parent / f"round-{number}.json"
            report = document() | {"round": number}
            report["findings"][0]["fingerprint"] = f"regular-{number}"
            stale[path] = json.dumps(report)
            path.write_text(stale[path])
    skill = (LIB.parent / "SKILL.md").read_text()
    steps = re.findall(r"```bash\n([\s\S]*?)\n```", skill)
    commands = [
        "set -euo pipefail",
        "CODEX_MODEL_ARGS=()",
        next(step for step in steps if "git status --short" in step),
        next(step for step in steps if step.startswith("SNAPSHOT=")),
        next(step for step in steps if step.startswith("codex exec")),
        next(step for step in steps if '"$AUDIT_PARSER" accept' in step),
        next(step for step in steps if "$AUDIT_STAGNATION" in step),
    ]
    result = subprocess.run(
        ["bash", "-c", "\n".join(commands)],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        timeout=5,
    )
    (attempt,) = set(output.glob(".round-3-*")) - {previous}
    assert (attempt / "codex.log").read_bytes() == payload.read_bytes()
    assert (attempt / "final-answer.json").is_file() == (mode != "missing")
    report = output / "round-3.json"
    assert report.is_file() == (mode == "complete"), result.stderr
    if mode == "complete":
        assert result.returncode == 0
        assert json.loads(report.read_bytes())["round"] == 3
        assert json.loads(result.stdout.splitlines()[-1])["stagnation"] == dry_run
        assert (output / "round-3-hooks.txt").read_text() == "fixture checks passed\n"
        assert (output / "round-3-gitstatus.txt").is_file()
        for path, original in stale.items():
            assert path.read_text() == original
        if dry_run:
            assert not (output.parent / "round-3-hooks.txt").exists()
            assert not (output.parent / "round-3-gitstatus.txt").exists()
    else:
        assert result.returncode != 0


@pytest.mark.parametrize("change", ["worktree", "commit"])
def test_main_rejects_tree_changes_after_launch(repository, change):
    root, git = repository
    revision, tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
    answer, report = root / "answer.json", root / "round-3.json"
    answer.write_text(json.dumps(document() | {"revision": revision, "tree": tree}))
    if change == "worktree":
        (root / "src/code.py").write_text("changed\n")
        expected = "working tree"
    else:
        git(
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "--allow-empty",
            "-qm",
            "new revision",
        )
        expected = "revision"
    outcome = run_parser(root, git, answer, report, revision=revision, tree=tree)
    assert outcome.returncode == 2
    assert expected in outcome.stderr
    assert not report.exists()


def test_finding_must_reference_the_pinned_source_tree(repository):
    root, git = repository
    data = document() | {
        "revision": git("rev-parse", "HEAD"),
        "tree": git("rev-parse", "HEAD^{tree}"),
    }
    data["findings"][0]["file"] = "untracked.py"
    (root / "untracked.py").write_text("pass\n")
    answer, report = root / "answer.json", root / "round-3.json"
    answer.write_text(json.dumps(data))
    result = run_parser(root, git, answer, report)
    assert result.returncode == 2
    assert "finding file" in result.stderr
    assert not report.exists()


def test_main_writes_fingerprints(repository):
    root, git = repository
    answer, report = root / "answer.json", root / "round-3.json"
    data = document() | {
        "revision": git("rev-parse", "HEAD"),
        "tree": git("rev-parse", "HEAD^{tree}"),
    }
    raw = json.dumps(data)
    answer.write_text(raw)
    outcome = run_parser(root, git, answer, report)
    assert outcome.returncode == 0, outcome.stderr
    assert json.loads(outcome.stdout)["count"] == 1
    assert answer.read_text() == raw
    actual = json.loads(report.read_text())
    assert actual["revision"] == data["revision"]
    assert actual["findings"][0]["fingerprint"] == codex_parse.fingerprint(
        "M-X", "bug", "missing-await"
    )


def run_snapshot(root, *, env=None):
    return subprocess.run(
        [sys.executable, str(LIB / "codex_parse.py"), "snapshot"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=5,
        env=env,
    )


@pytest.mark.parametrize("flag", ["assume-unchanged", "skip-worktree"])
def test_hidden_source_edits_invalidate_snapshot(repository, flag):
    root, git = repository
    original = json.loads(run_snapshot(root).stdout)
    answer, report = root / "answer.json", root / "round-3.json"
    answer.write_text(json.dumps(document() | original))
    git("update-index", f"--{flag}", "src/code.py")
    (root / "src/code.py").write_text("hidden edit\n")
    assert git("status", "--porcelain", "--untracked-files=no") == ""
    assert run_snapshot(root).returncode == 2
    result = run_parser(root, git, answer, report, **original)
    assert result.returncode == 2
    assert "index flags" in result.stderr
    assert not report.exists()


def test_git_environment_cannot_redirect_snapshot(repository):
    root, git = repository
    git_dir = str(root / ".git")
    redirected = dict(os.environ, GIT_DIR=git_dir, GIT_WORK_TREE=str(root))
    result = run_snapshot(root, env=redirected)
    assert result.returncode == 2
    assert "environment" in result.stderr


def test_snapshot_never_runs_fsmonitor(repository):
    root, git = repository
    monitor = root / "monitor"
    marker = root / "called"
    monitor.write_text(f'#!/bin/sh\ntouch "{marker}"\n')
    monitor.chmod(0o755)
    git("config", "core.fsmonitor", str(monitor))
    result = run_snapshot(root)
    assert result.returncode == 0, result.stderr
    assert not marker.exists()


def test_tracked_round_state_can_change_without_invalidating_source(repository):
    root, git = repository
    state = root / "docs/audit-loop/state.json"
    state.parent.mkdir(parents=True)
    state.write_text("{}")
    git("add", str(state))
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-qm",
        "state",
    )
    before = run_snapshot(root)
    state.write_text('{"current_round": 3}')
    after = run_snapshot(root)
    assert before.returncode == after.returncode == 0, after.stderr
    assert json.loads(before.stdout) == json.loads(after.stdout)
