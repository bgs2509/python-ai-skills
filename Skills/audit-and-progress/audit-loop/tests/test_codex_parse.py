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

    git("init", "-q", "--template=")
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
def test_documented_capture_uses_only_a_successful_final_answer(
    repository, mode, dry_run
):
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
    (root / ".pre-commit-config.yaml").write_text("repos: []\n")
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
        AUDIT_SKILL_DIR=str(LIB.parent),
        AUDIT_PREVIEW="1" if dry_run else "0",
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
    steps = re.findall(r"^```bash\n([\s\S]*?)\n^```$", skill, re.M)
    commands = [
        "set -euo pipefail",
        "CODEX_MODEL_ARGS=()",
        "AUDIT_CHECK_COMMAND=(pre-commit run --all-files)",
        documented_block("prompt-version"),
        documented_block("AUDIT_REPORT="),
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
    (attempt,) = (
        set(output.glob(".round-3-*"))
        - {previous}
        - set(output.glob(".round-3-baseline-checks-*"))
    )
    assert (attempt / "codex.log").read_bytes() == payload.read_bytes()
    assert (attempt / "final-answer.json").is_file() == (mode != "missing")
    report = output / "round-3.json"
    assert report.is_file() == (mode == "complete"), result.stderr
    if mode == "complete":
        assert result.returncode == 0
        assert json.loads(report.read_bytes())["round"] == 3
        assert json.loads(result.stdout.splitlines()[-1])["stagnation"] == dry_run
        (receipt,) = output.glob(".round-3-baseline-checks-*")
        assert (
            receipt / "checks.txt"
        ).read_text() == "[pre-commit]\nfixture checks passed\n"
        assert (receipt / "statuses.tsv").read_text() == "pre-commit\t0\n"
        assert (receipt / "git-status.txt").is_file()
        for path, original in stale.items():
            assert path.read_text() == original
        if dry_run:
            assert not list(output.parent.glob(".round-3-baseline-checks-*"))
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


def documented_block(fragment, document="SKILL.md"):
    source = (LIB.parent / document).read_text()
    fence = chr(96) * 3
    blocks = re.findall(
        rf"^ {{0,3}}{fence}bash\n([\s\S]*?)\n^ {{0,3}}{fence}$", source, re.M
    )
    return "\n".join(block for block in blocks if fragment in block)


def run_documented(repository, script, setup="", **variables):
    root, _ = repository
    return subprocess.run(
        ["bash", "-c", f"set -euo pipefail\n{setup}\n{script}"],
        cwd=root,
        env={
            **os.environ,
            "AUDIT_DIR": "docs/audit-loop",
            "AUDIT_SKILL_DIR": str(LIB.parent),
            "AUDIT_PARSER": str(LIB / "codex_parse.py"),
            "N": "3",
            **variables,
        },
        capture_output=True,
        text=True,
        timeout=5,
    )


@pytest.mark.parametrize(
    ("command", "ready"),
    [
        ("", False),
        ("AUDIT_CHECK_COMMAND=()", False),
        ("AUDIT_CHECK_COMMAND=('')", False),
        ("AUDIT_CHECK_COMMAND=true", False),
        ("AUDIT_CHECK_COMMAND=(missing-audit-check-tool)", False),
        ("AUDIT_CHECK_COMMAND=(false)", False),
        ("AUDIT_CHECK_COMMAND=(true)", True),
        ("readonly -a AUDIT_CHECK_COMMAND=(true)", True),
    ],
)
def test_documented_baseline_holds_without_a_successful_real_check(
    repository, command, ready
):
    root, git = repository
    directory = root / "docs/audit-loop"
    directory.mkdir(parents=True)
    stale = directory / "round-3-hooks.exit"
    stale.write_text("0\n")
    gate = documented_block("AUDIT_REPORT=")
    assert gate
    result = run_documented(
        repository,
        gate + '\nprintf "ready=%s\\n" "${AUDIT_GATE_RECEIPT-}"',
        command,
        AUDIT_PRE_COMMIT_REQUIRED="0",
    )
    assert (result.returncode == 0) == ready, result.stderr
    assert stale.read_text() == "0\n"
    if ready:
        receipt = root / result.stdout.split("ready=", 1)[1].strip()
        assert (receipt / "revision").read_text().strip() == git("rev-parse", "HEAD")
        assert "project\t0\n" in (receipt / "statuses.tsv").read_text()
    else:
        assert "ready=" not in result.stdout


@pytest.mark.parametrize("phase", ["baseline", "close"])
@pytest.mark.parametrize("hook", ["missing", "fails", "passes"])
def test_documented_gate_runs_the_adopted_pre_commit_check(repository, phase, hook):
    root, _ = repository
    gate = documented_block("AUDIT_REPORT=")
    assert gate
    (root / ".pre-commit-config.yaml").write_text("repos: []\n")
    controls = root / "controls"
    controls.mkdir()
    if hook != "missing":
        binary = controls / "pre-commit"
        binary.write_text(
            "#!/bin/sh\n"
            'printf "%s\\n" "$*" > "$MARKER"\n'
            f"exit {0 if hook == 'passes' else 17}\n"
        )
        binary.chmod(0o755)
    marker = root / "pre-commit-called"
    result = run_documented(
        repository,
        gate + '\nprintf "ready=%s\\n" "${AUDIT_GATE_RECEIPT-}"',
        "AUDIT_CHECK_COMMAND=(true)",
        AUDIT_CHECK_PHASE=phase,
        MARKER=str(marker),
        PATH=f"{controls}:/usr/bin:/bin",
    )
    assert (result.returncode == 0) == (hook == "passes"), result.stderr
    if hook == "missing":
        assert "pre-commit" in result.stderr and not marker.exists()
    else:
        assert marker.read_text() == "run --all-files\n"
        records = list(
            (root / "docs/audit-loop").glob(f".round-3-{phase}-checks-*/statuses.tsv")
        )
        assert len(records) == 1
        status = 0 if hook == "passes" else 17
        assert f"pre-commit\t{status}\n" in records[0].read_text()


@pytest.mark.parametrize("blocker", ["directory", "output", "status"])
def test_documented_gate_withholds_acceptance_on_io_failure(repository, blocker):
    root, _ = repository
    directory = root / "docs/audit-loop"
    directory.parent.mkdir()
    if blocker == "directory":
        directory.write_text("unavailable")
    else:
        directory.mkdir()
        controls = root / "controls"
        controls.mkdir()
        mktemp = controls / "mktemp"
        blocked = "checks.txt" if blocker == "output" else "statuses.tsv"
        mktemp.write_text(
            "#!/bin/sh\n"
            'receipt=$(/usr/bin/mktemp "$@") || exit "$?"\n'
            f'mkdir "$receipt/{blocked}" || exit "$?"\n'
            'printf "%s\\n" "$receipt"\n'
        )
        mktemp.chmod(0o755)
    gate = documented_block("AUDIT_REPORT=")
    assert gate
    result = run_documented(
        repository,
        gate + '\nprintf "ready=%s\\n" "${AUDIT_GATE_RECEIPT-}"',
        "AUDIT_CHECK_COMMAND=(true)",
        AUDIT_PRE_COMMIT_REQUIRED="0",
        PATH=f"{root / 'controls'}:{os.environ['PATH']}",
    )
    assert result.returncode != 0
    assert "ready=" not in result.stdout


@pytest.mark.parametrize("recorded_version", [None, 3])
def test_documented_prompt_preflight_compares_the_shipped_version(
    repository, recorded_version
):
    root, _ = repository
    directory = root / "docs/audit-loop"
    config = directory / "config.toml"
    state = directory / "state.json"
    if recorded_version is not None:
        directory.mkdir(parents=True)
        config.write_text(f"[prompt]\ncodex_prompt_version = {recorded_version}\n")
        state.write_text(
            json.dumps(
                {
                    "prompt_version": recorded_version,
                    "rounds": [{"n": 1, "interrupted_at": "fixture"}],
                }
            )
        )
        prior = {file: file.read_bytes() for file in (config, state)}
    preflight = documented_block("prompt-version")
    assert preflight
    result = run_documented(
        repository,
        preflight + '\nprintf "released=%s\\n" "$AUDIT_PROMPT_VERSION"',
    )
    if recorded_version is None:
        assert result.returncode == 0, result.stderr
        assert result.stdout == "released=4\n"
        assert not directory.exists()
    else:
        assert result.returncode != 0
        assert "version" in result.stderr.lower()
        assert "released=" not in result.stdout
        assert {file: file.read_bytes() for file in (config, state)} == prior
        assert set(directory.iterdir()) == set(prior)


def test_documented_budget_command_defers_at_limit(repository):
    root, _ = repository
    state = root / "docs/audit-loop/state.json"
    state.parent.mkdir(parents=True)
    state.write_text(
        json.dumps({"rounds": [{"still_open": [{"fingerprint": "abcdef12"}]}] * 2})
    )
    command = documented_block("lib/budget.py")
    assert command
    result = run_documented(
        repository, command, FINGERPRINT="abcdef12", FINGERPRINT_LIMIT="2"
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "appearances": 2,
        "over_budget": True,
        "limit": 2,
    }


def test_documented_reversal_only_prints_the_plan(repository):
    root, git = repository
    head = git("rev-parse", "HEAD")
    state = root / "docs/audit-loop/state.json"
    state.parent.mkdir(parents=True)
    state.write_text(
        json.dumps(
            {
                "rounds": [
                    {
                        "n": 1,
                        "auto_applied": [
                            {"fingerprint": "abcdef12", "commit_sha": head}
                        ],
                    }
                ]
            }
        )
    )
    report = "reference/final-report.md"
    command = documented_block("lib/revert_finding.py", document=report)
    assert command
    result = run_documented(repository, command, FINGERPRINT="abcdef12")
    assert result.returncode == 0, result.stderr
    assert f"git revert {head}" in result.stdout
    assert git("rev-parse", "HEAD") == head
    assert (root / "src/code.py").is_file()
    source = (LIB.parent / report).read_text()
    fence = chr(96) * 4
    assert source.count(fence) == 2


@pytest.mark.parametrize("config", ["absent", "directory", "dangling"])
def test_documented_default_pre_commit_policy_cannot_be_bypassed(repository, config):
    root, _ = repository
    path = root / ".pre-commit-config.yaml"
    if config == "directory":
        path.mkdir()
    elif config == "dangling":
        path.symlink_to("missing-pre-commit-config")
    result = run_documented(
        repository,
        documented_block("AUDIT_REPORT="),
        "AUDIT_CHECK_COMMAND=(true)",
    )
    assert result.returncode != 0
    assert "pre-commit" in result.stderr
    assert not (root / "docs/audit-loop").exists()


def test_explicit_alternate_gate_does_not_ignore_dangling_config(repository):
    root, _ = repository
    (root / ".pre-commit-config.yaml").symlink_to("missing-pre-commit-config")
    result = run_documented(
        repository,
        documented_block("AUDIT_REPORT="),
        "AUDIT_CHECK_COMMAND=(true)",
        AUDIT_PRE_COMMIT_REQUIRED="0",
    )
    assert result.returncode != 0
    assert "invalid pre-commit configuration" in result.stderr


def test_documented_gate_runs_the_configured_native_hook(repository):
    root, git = repository
    git("config", "core.hooksPath", "local-hooks")
    hook = root / "local-hooks/pre-commit"
    hook.parent.mkdir()
    hook.write_text("#!/bin/sh\nprintf '%s\\n' 'native fixture checks passed'\n")
    hook.chmod(0o755)
    result = run_documented(
        repository,
        documented_block("AUDIT_REPORT=")
        + '\nprintf "ready=%s\\n" "$AUDIT_GATE_RECEIPT"',
        "AUDIT_CHECK_COMMAND=(true)",
    )
    assert result.returncode == 0, result.stderr
    receipt = root / result.stdout.split("ready=", 1)[1].strip()
    assert "native fixture checks passed" in (receipt / "checks.txt").read_text()


@pytest.mark.parametrize(
    ("command", "message"),
    [
        ("AUDIT_CHECK_COMMAND=(false)", "exited 1"),
        (
            "AUDIT_CHECK_COMMAND=(sh -c 'printf regression > src/code.py')",
            "source changed",
        ),
    ],
)
def test_documented_gate_ignores_prior_valid_receipt_on_new_failure(
    repository, command, message
):
    root, _ = repository
    script = (
        documented_block("AUDIT_REPORT=")
        + '\nprintf "ready=%s\\n" "$AUDIT_GATE_RECEIPT"'
    )
    first = run_documented(
        repository, script, "AUDIT_CHECK_COMMAND=(true)", AUDIT_PRE_COMMIT_REQUIRED="0"
    )
    assert first.returncode == 0, first.stderr
    receipt = root / first.stdout.split("ready=", 1)[1].strip()
    result = run_documented(repository, script, command, AUDIT_PRE_COMMIT_REQUIRED="0")
    assert result.returncode != 0
    assert message in result.stderr
    assert "ready=" not in result.stdout
    assert (receipt / "statuses.tsv").read_text() == "project\t0\n"


def test_released_prompt_preflight_respects_fresh_and_active_versions(repository):
    root, _ = repository
    script = (
        documented_block("prompt-version") + '\nprintf "%s\\n" "$AUDIT_PROMPT_VERSION"'
    )
    directory = root / "docs/audit-loop"
    directory.mkdir(parents=True)
    (directory / "config.toml").write_text("[prompt]\ncodex_prompt_version = 4\n")
    state = directory / "state.json"
    assert run_documented(repository, script).stdout == "4\n"
    state.write_text(json.dumps({"prompt_version": 3}))
    assert run_documented(repository, script).returncode == 2
    assert run_documented(repository, script, AUDIT_PREVIEW="1").stdout == "4\n"
    state.write_text(json.dumps({"prompt_version": 4}))
    assert run_documented(repository, script).stdout == "4\n"


def configure_both_pre_commit_gates(repository, hooks_path=None):
    root, git = repository
    controls = root / "controls"
    controls.mkdir()
    framework = controls / "pre-commit"
    framework.write_text(
        "#!/bin/sh\n"
        'test "$*" = "run --all-files" || exit 19\n'
        'printf "all-files\\n" >> "$MARKER"\n'
    )
    framework.chmod(0o755)
    (root / ".pre-commit-config.yaml").write_text("repos: []\n")
    if hooks_path is not None:
        git("config", "core.hooksPath", str(hooks_path))
    hooks = root / (hooks_path or ".git/hooks")
    hooks.mkdir(parents=True, exist_ok=True)
    native = hooks / "pre-commit"
    native.write_text(
        '#!/bin/sh\nprintf "native\\n" >> "$MARKER"\nexit "$NATIVE_EXIT"\n'
    )
    native.chmod(0o755)
    marker = root / "pre-commit-calls"
    return marker, {"MARKER": str(marker), "PATH": f"{controls}:/usr/bin:/bin"}


@pytest.mark.parametrize("phase", ["baseline", "close"])
@pytest.mark.parametrize(
    "path_kind", ["default", "relative with spaces", "absolute with spaces"]
)
def test_documented_gate_requires_both_checks_even_after_prior_success(
    repository, phase, path_kind
):
    root, _ = repository
    hooks_path = {
        "default": None,
        "relative with spaces": Path("local hooks"),
        "absolute with spaces": root / "absolute hooks",
    }[path_kind]
    marker, env = configure_both_pre_commit_gates(repository, hooks_path)
    script = (
        documented_block("AUDIT_REPORT=")
        + '\nprintf "ready=%s\\n" "$AUDIT_GATE_RECEIPT"'
    )

    successful = run_documented(
        repository,
        script,
        "AUDIT_CHECK_COMMAND=(true)",
        AUDIT_CHECK_PHASE=phase,
        NATIVE_EXIT="0",
        **env,
    )
    assert successful.returncode == 0, successful.stderr
    receipt = root / successful.stdout.split("ready=", 1)[1].strip()
    assert marker.read_text() == "all-files\nnative\n"
    assert (receipt / "statuses.tsv").read_text() == (
        "pre-commit\t0\nnative-pre-commit\t0\nproject\t0\n"
    )

    failed = run_documented(
        repository,
        script,
        "AUDIT_CHECK_COMMAND=(true)",
        AUDIT_CHECK_PHASE=phase,
        NATIVE_EXIT="17",
        **env,
    )
    assert failed.returncode != 0
    assert "ready=" not in failed.stdout
    assert "native-pre-commit check exited 17" in failed.stderr
    assert marker.read_text() == "all-files\nnative\nall-files\nnative\n"
    (current,) = set(receipt.parent.glob(f".round-3-{phase}-checks-*")) - {receipt}
    assert (
        current / "statuses.tsv"
    ).read_text() == "pre-commit\t0\nnative-pre-commit\t17\n"
    assert (receipt / "statuses.tsv").read_text().endswith("project\t0\n")


@pytest.mark.parametrize(
    "project_command",
    ["pre-commit run --all-files", "git hook run pre-commit"],
)
def test_documented_gate_deduplicates_an_identical_project_check(
    repository, project_command
):
    root, _ = repository
    marker, env = configure_both_pre_commit_gates(repository)
    script = (
        documented_block("AUDIT_REPORT=")
        + '\nprintf "ready=%s\\n" "$AUDIT_GATE_RECEIPT"'
    )
    result = run_documented(
        repository,
        script,
        f"AUDIT_CHECK_COMMAND=({project_command})",
        NATIVE_EXIT="0",
        **env,
    )
    assert result.returncode == 0, result.stderr
    assert marker.read_text() == "all-files\nnative\n"
    receipt = root / result.stdout.split("ready=", 1)[1].strip()
    assert (
        receipt / "statuses.tsv"
    ).read_text() == "pre-commit\t0\nnative-pre-commit\t0\n"


def test_documented_gate_holds_on_hook_directory_ending_with_newline(repository):
    root, _ = repository
    marker, env = configure_both_pre_commit_gates(repository, Path("local hooks\n"))
    result = run_documented(
        repository,
        documented_block("AUDIT_REPORT="),
        "AUDIT_CHECK_COMMAND=(true)",
        NATIVE_EXIT="17",
        **env,
    )
    assert result.returncode != 0
    assert "hook path" in result.stderr
    assert not marker.exists()
    assert not (root / "docs/audit-loop").exists()


def test_documented_baseline_holds_when_native_hook_fails(repository):
    _, env = configure_both_pre_commit_gates(repository)
    result = run_documented(
        repository,
        documented_block("AUDIT_REPORT="),
        "AUDIT_CHECK_COMMAND=(true)",
        NATIVE_EXIT="17",
        **env,
    )
    assert result.returncode != 0
    assert "native-pre-commit check exited 17" in result.stderr


def test_documented_gate_rejects_truncated_hook_path_output(repository):
    root, _ = repository
    marker, env = configure_both_pre_commit_gates(repository)
    git = root / "controls/git"
    git.write_text(
        "#!/bin/sh\n"
        'case " $* " in\n'
        '  *" --git-path hooks/pre-commit "*) printf "%s" "$PWD/.git/hooks/pre-commit";;\n'
        '  *) exec /usr/bin/git "$@";;\n'
        "esac\n"
    )
    git.chmod(0o755)
    result = run_documented(
        repository,
        documented_block("AUDIT_REPORT="),
        "AUDIT_CHECK_COMMAND=(true)",
        NATIVE_EXIT="0",
        **env,
    )
    assert result.returncode != 0
    assert "hook path" in result.stderr
    assert not marker.exists()


def test_documented_gate_holds_if_framework_changes_the_hook_path(repository):
    root, _ = repository
    marker, env = configure_both_pre_commit_gates(repository)
    framework = root / "controls/pre-commit"
    with framework.open("a") as script:
        script.write("git config core.hooksPath 'different hooks'\n")
    result = run_documented(
        repository,
        documented_block("AUDIT_REPORT="),
        "AUDIT_CHECK_COMMAND=(true)",
        NATIVE_EXIT="0",
        **env,
    )
    assert result.returncode != 0
    assert "hook path or executability changed" in result.stderr
    assert marker.read_text() == "all-files\n"
