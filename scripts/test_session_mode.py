"""Contract coverage, isolated session lifecycles and bounded Flash worker execution."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

import resolve_route as routing

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/session_mode.py"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    monkeypatch.setenv("CODEX_THREAD_ID", "fixture-a")
    monkeypatch.delenv("CODEX_SESSION_ID", raising=False)

    def cli(*args, data="", fails=False):
        result = subprocess.run(
            [sys.executable, "-IB", SCRIPT, *args],
            input=data,
            text=True,
            capture_output=True,
            timeout=10,
        )
        assert result.returncode == (2 if fails else 0), (result.stdout, result.stderr)
        return json.loads(result.stdout)

    return cli


def test_thread_lifecycle(client, tmp_path, monkeypatch):
    def event(prompt="", source=None):
        name = "SessionStart" if source else "UserPromptSubmit"
        return client(
            "hook",
            data=json.dumps(
                dict(
                    hook_event_name=name,
                    session_id="fixture-a",
                    prompt=prompt,
                    source=source,
                )
            ),
        )

    assert event("Quote: Включи режим GLM") == {}
    assert client("status")["mode"] == "default"
    assert "glm" in str(event("Включи режим GLM"))
    assert client("status")["mode"] == "glm"
    assert "glm" in str(event("ordinary task"))
    for source in ("compact", "resume"):
        assert "glm" in str(event(source=source))
    monkeypatch.setenv("CODEX_THREAD_ID", "fixture-b")
    assert client("status")["mode"] == "default"
    monkeypatch.setenv("CODEX_THREAD_ID", "fixture-a")
    event("Выполни эту задачу без GLM")
    event("ordinary task")
    assert client("route", "--operation", "planning")["action"] == "inline"
    event("next task")
    assert client("route", "--operation", "planning")["action"] == "delegate"
    event("Выключи режим GLM")
    assert client("status")["mode"] == "default"
    assert event("ordinary task") == {}
    for path in tmp_path.rglob("*"):
        assert "fixture-a" not in path.name
        if path.is_file():
            assert b"fixture-a" not in path.read_bytes()
            assert b"ordinary task" not in path.read_bytes()


def test_session_policy_covers_every_contract():
    catalog = json.loads(routing.DEFAULT_REGISTRY.read_text())
    policy = routing.Policy(catalog, "fixture")
    for path in ROOT.glob("Skills/*/*/contract.json"):
        operation = json.loads(path.read_text())["operation"]
        route = routing.session_route(policy, operation, "low", None)
        assert route["action"] in {"inline", "delegate"}, path


def test_do_feature_and_overrides(client):
    client("glm")
    base = ("route", "--skill", "do-feature")
    assert client(*base)["action"] == "inline"
    assert (
        client(*base, "--operation", "discovery")["selection"]["model"]
        == "glm-5.3-flash"
    )
    assert (
        client(*base, "--operation", "planning", "--risk", "high")["action"]
        == "escalate"
    )
    assert (
        client(*base, "--operation", "planning", "--risk", "medium")["control"]
        == "review"
    )
    assert client(*base, "--operation", "review")["action"] == "independent"
    assert (
        client(*base, "--operation", "implementation", "--signal", "failed-twice")[
            "action"
        ]
        == "escalate"
    )
    assert client(*base, "--operation", "implementation")["action"] == "delegate"
    assert (
        client(*base, "--operation", "implementation", "--local-only")["action"]
        == "inline"
    )
    assert client("route", "--skill", "full-audit")["action"] == "delegate"
    assert client("route", "--skill", "session-mode")["action"] == "inline"
    assert client("route", "--skill", "customer-tz", "--override")["action"] == "inline"
    client(*base, "--operation", "typo", fails=True)
    client("route", "--skill", "../untrusted", fails=True)


def setup_profile(home: Path) -> None:
    binding = json.loads(routing.DEFAULT_REGISTRY.read_bytes())[
        "skill_execution_modes"
    ]["glm"]
    (home / "glm-flash.config.toml").write_text(
        f'model_provider="ZAI"\nmodel="{binding["model_arg"]}"\n'
        f'model_catalog_json="{home}/models.json"\nmodel_reasoning_effort="high"\n'
    )
    (home / "models.json").write_text(
        json.dumps(
            {
                "models": [
                    {
                        "slug": binding["model_arg"],
                        "supported_reasoning_levels": [{"effort": "high"}],
                    }
                ]
            }
        )
    )
    (home / "config.toml").write_text(
        '[model_providers.ZAI]\nname="ZAI"\nbase_url="https://api.z.ai/api/v1"\n'
        'wire_api="responses"\n[model_providers.ZAI.auth]\ncommand="/bin/cat"\n'
        'args=["/dev/null"]\n[mcp_servers.ignored]\ncommand="ignored"\n'
    )


RUN = (
    "run",
    "--skill",
    "do-feature",
    "--operation",
    "implementation",
    "--allow-zai",
    "--data",
    "synthetic",
)


def test_execution_receipt_and_scope(client, tmp_path, monkeypatch):
    setup_profile(tmp_path)
    executable = tmp_path / "codex"
    executable.write_text("""#!/usr/bin/python3
import sys, os, json, pathlib, tomllib
assert '--no-subagents' in sys.argv and '--ephemeral' in sys.argv
assert 'shell_tool' in sys.argv and 'hooks' in sys.argv and 'plugins' in sys.argv
assert os.environ['GLM_SESSION_WORKER'] == '1'
assert 'CODEX_THREAD_ID' not in os.environ
home = pathlib.Path(os.environ['CODEX_HOME'])
assert not list(pathlib.Path.cwd().iterdir())
cfg = tomllib.loads((home / 'config.toml').read_text())
assert 'mcp_servers' not in cfg
assert cfg['permissions']['packet']['filesystem'] == {':workspace_roots': 'read'}
assert cfg['default_permissions'] == 'packet'
assert json.loads((home/'catalog.json').read_text())['models'][0]['apply_patch_tool_type'] is None
assert 'fixture-input' in sys.stdin.read()
print(json.dumps(dict(type='item.completed', item=dict(type='agent_message',text='draft'))))
print(json.dumps(dict(type='turn.completed', usage=dict(input_tokens=42,output_tokens=4))))
""")
    executable.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    packet = "fixture-input"
    client(*RUN, data=packet, fails=True)
    client("glm")
    client(*RUN, "--local-only", data=packet, fails=True)
    client(*RUN, "--data", "private", data=packet, fails=True)
    client(*RUN, "--risk", "high", "--signal", "conflict", data=packet, fails=True)
    client(*RUN, data=" " * (128 * 1024) + packet, fails=True)
    result = client(*RUN, data=packet)
    assert result["answer"] == "draft"
    assert result["observed_model"] is None
    client(*RUN, data=packet, fails=True)
    client(*RUN, "--retry", data=packet, fails=True)
    stats = client("stats")
    assert stats["in_flight"] == 0
    assert stats["workers"]["attempts"] == 1
    assert stats["workers"]["input_tokens"] == 42
    for path in (tmp_path / "delegation").iterdir():
        assert packet not in path.read_text()
    monkeypatch.setenv("GLM_SESSION_WORKER", "1")
    client(*RUN, data="different", fails=True)


def test_failed_attempt_budget(client, tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    client("glm")
    for args in (RUN, RUN, (*RUN, "--retry"), (*RUN, "--retry")):
        client(*args, data="fixture", fails=True)
    assert client("stats")["workers"]["failed"] == 2


def test_reject_profile_drift(tmp_path):
    import session_worker as worker

    setup_profile(tmp_path)
    source = tmp_path / "config.toml"
    source.write_text(source.read_text().replace("api.z.ai", "example.invalid"))
    route = routing.Policy(json.loads(routing.DEFAULT_REGISTRY.read_bytes()), "fixture")
    with pytest.raises(ValueError, match="Provider drift"):
        worker.configure(
            tmp_path,
            tmp_path,
            route.binding("glm").selection(),
            route.registry["session_delegation"]["endpoint"],
        )


def test_reconcile_only_interrupted(tmp_path):
    import fcntl
    import session_worker as worker

    state = {"jobs": {}}
    with (tmp_path / "lease-fixture").open("w") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX)
        rules = {"max_parallel": 1, "max_attempts": 2}
        state["mode"] = "glm"
        worker.reserve(state, "a", rules, False, "lease-fixture")
        worker.reconcile(state, tmp_path)
        with pytest.raises(ValueError, match="capacity"):
            worker.reserve(state, "b", rules, False, "lease-b")
    worker.reconcile(state, tmp_path)
    assert state["jobs"]["a"]["status"] == "interrupted"
    with pytest.raises(ValueError, match="Duplicate"):
        worker.reserve(state, "a", rules, True, "lease-b")
    worker.reserve(state, "b", rules, False, "lease-b")


@pytest.mark.parametrize(
    "event",
    [
        {"type": "item.started", "item": {"type": "web_search"}},
        {"type": "item.completed", "item": {"type": "command_execution"}},
        {"type": "turn.started", "model": "different"},
        {"type": "model.rerouted"},
        {"type": "unrecognized"},
    ],
)
def test_unexpected_provider_events(event):
    import session_worker as worker

    transcript = [
        {"type": "turn.started", "model": "expected"},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "done"}},
        {"type": "turn.completed"},
    ]

    def parse(events):
        return worker.parse_events(
            b"\n".join(json.dumps(e).encode() for e in events), "expected"
        )

    assert parse(transcript)["observed_model"] == "expected"
    with pytest.raises(ValueError):
        parse([event, *transcript])


def test_pause_without_hooks_never_disables_later_tasks(client):
    client("glm")
    assert client("pause")["override_next_task"] is True
    assert client("route", "--override")["action"] == "inline"
    assert client("route")["action"] == "delegate"


@pytest.mark.parametrize("source", ["clear", "fork"])
def test_new_thread_does_not_inherit_mode(client, source):
    client("glm")
    assert (
        client(
            "hook",
            data=json.dumps(
                dict(
                    hook_event_name="SessionStart",
                    session_id="fixture-a",
                    source=source,
                )
            ),
        )
        == {}
    )
    assert client("status")["mode"] == "default"


def test_work_eligibility_and_existing_controls(client):
    client("glm")
    assert client("route")["work_eligible"]
    assert client("route", "--skill", "do-feature", "--operation", "fix")[
        "work_eligible"
    ]
    for skill in ("git-commit", "v-intake", "session-mode"):
        assert not client("route", "--skill", skill, "--operation", "fix").get(
            "work_eligible"
        )
    for args in (
        ("--operation", "review"),
        ("--signal", "conflict"),
        ("--override",),
        ("--local-only",),
    ):
        assert not client("route", *args).get("work_eligible")


def test_work_limits_are_part_of_policy():
    registry = json.loads(routing.DEFAULT_REGISTRY.read_bytes())
    policy = routing.Policy(registry, "fixture")
    rules = registry["session_delegation"]
    assert rules["max_turns"] == 12
    for field in ("max_turns", "max_attempts", "timeout_seconds"):
        old = rules[field]
        for invalid in (0, True, old + 1):
            rules[field] = invalid
            with pytest.raises(ValueError):
                routing.validate_policy(policy)
        rules[field] = old


def test_monitor_unavailable_history_leaves_profile_untouched(client, tmp_path):
    report = client("monitor")
    assert report["complete"] is False
    assert report["parent"]["net_tokens"] is None
    assert "fixture-a" not in str(report)
    assert not list(tmp_path.iterdir())
    assert client("stats") == {
        "mode": "default", "pause": False, "workers": {}, "in_flight": 0
    }
