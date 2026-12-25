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
        "mode": "default",
        "pause": False,
        "workers": {},
        "in_flight": 0,
    }


def setup_local(home: Path) -> None:
    (home / "spark-qwen.config.toml").write_text(
        f'model_provider="spark-qwen"\nmodel_catalog_json="{home}/models-qwen.json"\n'
        'model="off"\nmodel_reasoning_effort="none"\n'
    )
    model = dict(
        slug="fixture-medium",
        default_reasoning_level="medium",
        supported_reasoning_levels=[{"effort": "medium"}],
    )
    (home / "models-qwen.json").write_text(json.dumps({"models": [model]}))
    with (home / "config.toml").open("a") as out:
        out.write(
            '[model_providers.spark-qwen]\nname="Spark"\n'
            'base_url="https://spark1.clevertry.com/fixture/v1"\n'
            'wire_api="responses"\n[model_providers.spark-qwen.auth]\n'
            'command="/bin/cat"\nargs=["/dev/null"]\n'
        )


def test_local_session_control(client, tmp_path):
    setup_local(tmp_path)
    event = dict(hook_event_name="UserPromptSubmit", session_id="fixture-a")

    def submit(prompt):
        return client("hook", data=json.dumps(dict(event, prompt=prompt)))

    assert "local" in str(submit("$session-mode local"))
    assert client("status") == dict(mode="local", pause=False)
    assert client("route", "--local-only")["selection"]["model"] == "fixture-medium"
    assert client("route", "--operation", "review")["action"] == "independent"
    assert client("route", "--override")["action"] == "inline"
    submit("$session-mode pause")
    submit("task")
    assert client("route")["action"] == "inline"
    submit("next task")
    assert client("route")["work_eligible"]
    assert client("default")["mode"] == "default"


def test_local_draft_provider_and_counters(client, tmp_path, monkeypatch):
    setup_profile(tmp_path)
    setup_local(tmp_path)
    fake = tmp_path / "codex"
    fake.write_text("""#!/usr/bin/python3
import json, os, sys, pathlib, tomllib
home = pathlib.Path(os.environ["CODEX_HOME"])
cfg = tomllib.loads((home / "config.toml").read_text())
provider, = cfg["model_providers"]
model = sys.argv[sys.argv.index("--model") + 1]
if provider == "spark-qwen":
    assert model == "fixture-medium"
    catalog = json.loads((home / "catalog.json").read_text())
    assert "one raw JSON action" in catalog["models"][0]["base_instructions"]
    assert 'model_reasoning_effort="medium"' in sys.argv
assert 'mcp_servers' not in cfg
assert 'same task' in sys.stdin.read()
print(json.dumps(dict(type="item.completed",item=dict(type="agent_message",text=provider))))
print(json.dumps(dict(type="turn.completed",usage=dict(input_tokens=42,cached_input_tokens=1,output_tokens=4))))
""")
    fake.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    local = ("run", "--allow-local", "--data", "synthetic")
    client("local")
    for args in (
        RUN,
        ("run", "--data", "public"),
        (*local, "--data", "private"),
    ):
        client(*args, data="same task", fails=True)
    assert client("stats")["local"] == {}
    assert client(*local, data="same task")["answer"] == "spark-qwen"
    client(*local, data="same task", fails=True)
    client("glm")
    client(*local, data="same task", fails=True)
    assert (
        client("run", "--allow-zai", "--data", "synthetic", data="same task")["answer"]
        == "ZAI"
    )
    stats = client("stats")
    assert stats["workers"]["attempts"] == stats["local"]["attempts"] == 1
    assert stats["workers"]["input_tokens"] == stats["local"]["input_tokens"] == 42


@pytest.mark.parametrize("drift", ["origin", "catalog", "ambiguous", "profile"])
def test_local_drift_blocks_launch(tmp_path, drift):
    import session_worker as worker

    setup_local(tmp_path)
    policy = routing.Policy(
        json.loads(routing.DEFAULT_REGISTRY.read_bytes()), "fixture"
    )
    rules = policy.registry["session_delegation"]
    selected = worker.local_selection(tmp_path, policy)
    catalog = tmp_path / "models-qwen.json"
    if drift == "ambiguous":
        models = json.loads(catalog.read_bytes())["models"]
        catalog.write_text(json.dumps({"models": models * 2}))
        with pytest.raises(ValueError, match="ambiguous"):
            worker.local_selection(tmp_path, policy)
        return
    if drift == "catalog":
        catalog.write_text(catalog.read_text() + " ")
    elif drift == "profile":
        path = tmp_path / "spark-qwen.config.toml"
        path.write_text(path.read_text().replace("spark-qwen", "ZAI"))
    else:
        path = tmp_path / "config.toml"
        path.write_text(path.read_text().replace(".com/", ".com.example.org/"))
    with pytest.raises(ValueError):
        worker.configure(tmp_path, tmp_path, selected, rules["local_origin"])


def test_local_catalog_required_only_for_delegation(client, tmp_path):
    client("local")
    assert client("route", fails=True)["action"] == "hold"
    assert client("route", "--operation", "acceptance")["action"] == "inline"
    result = client(
        "route", "--operation", "planning", "--risk", "high", "--local-only", fails=True
    )
    assert result["action"] == "hold" and "selection" not in result
    assert (
        client("route", "--operation", "planning", "--risk", "high")["action"]
        == "escalate"
    )
    assert client("stats")["local"] == {}


@pytest.mark.parametrize("when", ["before", "during"])
@pytest.mark.parametrize("change", [{"mode": "default"}, {"pause": "next"}])
def test_local_draft_revocation(when, change, tmp_path, monkeypatch):
    from contextlib import nullcontext

    import session_worker as worker

    job = dict(mode="local", status="running", attempt=1)
    state = dict(mode="local", jobs={"packet": job})
    sent = []

    def external(*args, on_start=None):
        if when == "before":
            state.update(change)
        if on_start:
            on_start()
        sent.append(args[2])
        state.update(change)
        return dict(answer="untrusted", usage=dict(input_tokens=42, output_tokens=4))

    monkeypatch.setattr(worker, "launch", external)
    reply = worker.attempt(
        tmp_path,
        lambda: nullcontext(state),
        {"mode": "local"},
        {},
        "packet",
        b"fixture",
        0,
    )
    assert sent == ([] if when == "before" else [b"fixture"])
    assert reply["action"] == "hold" and "answer" not in reply
    assert job["status"] == "failed"
    if when == "during":
        assert state["local_totals"]["input_tokens"] == 42


@pytest.mark.parametrize(("selected", "other"), [("local", "glm"), ("glm", "local")])
def test_provider_specific_controls_do_not_change_other_mode(client, selected, other):
    def submit(prompt):
        event = dict(
            hook_event_name="UserPromptSubmit", session_id="fixture-a", prompt=prompt
        )
        client("hook", data=json.dumps(event))

    client(selected)
    submit(f"Выключи режим {other}")
    assert client("status") == dict(mode=selected, pause=False)
    submit(f"Выполни эту задачу без {other}")
    assert client("status") == dict(mode=selected, pause=False)
    submit(f"Выполни эту задачу без {selected}")
    assert client("status")["pause"] == "next"
    submit(f"Выключи режим {selected}")
    assert client("status") == dict(mode="default", pause=False)
    client(selected)
    submit("$session-mode pause")
    assert client("status")["pause"] == "next"
    submit("$session-mode default")
    assert client("status") == dict(mode="default", pause=False)


@pytest.mark.parametrize(("selected", "other"), [("local", "glm"), ("glm", "local")])
def test_hookless_provider_controls(client, selected, other):
    current = client(selected)
    assert client("default", "--if-mode", other) == current
    assert client("pause", "--if-mode", other) == current
    assert client("pause", "--if-mode", selected)["override_next_task"]
    assert client("status") == current
    assert client("default", "--if-mode", selected)["mode"] == "default"
    client(selected)
    assert client("pause")["override_next_task"]
    assert client("default")["mode"] == "default"


@pytest.mark.parametrize(
    "kind",
    [
        "header",
        "nested",
        "url",
        "query",
        "pem",
        "session",
        "escaped",
        "token",
        "allow",
        "utf8",
        "cookie",
        "short",
        "command",
        "basic",
        "camel",
    ],
)
def test_payload_guard_rejects_sensitive_text(kind):
    import session_worker as worker

    marker = "synthetic-marker"
    samples = dict(
        header="Authorization: Bearer " + marker,
        nested=json.dumps({"log": json.dumps({"password": marker})}),
        url="https://example:" + marker + "@example.invalid/",
        query="?api_key=" + marker,
        pem="-----BEGIN " + "OPENSSH PRIVATE KEY-----",
        session="session_id: " + marker,
        escaped='{"pass' + r'\u0077ord": "' + marker + '"}',
        token="github = gh" + "p_" + "xyz000abc123" * 3,
        allow="gitleaks:" + "allow",
        utf8="пароль: " + marker,
        cookie="Cookie: name=" + marker,
        short="pwd=" + marker,
        command="--password " + marker,
        basic="Proxy-Authorization: Basic " + marker,
        camel="clientSecret=" + marker,
    )
    assert not worker.safe_payload(samples[kind].encode())


@pytest.mark.parametrize("problem", ["timeout", "missing", "error"])
def test_scanner_fails_closed(monkeypatch, problem):
    import session_worker as worker

    def scanner(command, **kwargs):
        assert command[0] == "/usr/bin/gitleaks" and "--pipe" in command
        assert kwargs["cwd"] == "/" and set(kwargs["env"]) == {"PATH"}
        assert kwargs["stdout"] == kwargs["stderr"] == subprocess.DEVNULL
        if problem == "missing":
            raise FileNotFoundError
        if problem == "timeout":
            raise subprocess.TimeoutExpired(command, 5)
        return subprocess.CompletedProcess(command, 2)

    monkeypatch.setattr(worker.subprocess, "run", scanner)
    assert not worker.safe_payload(b"ordinary internal notes")


def test_clean_private_input_preserves_unicode():
    import session_worker as worker

    assert worker.safe_payload(json.dumps({"log": "Тесты прошли ✅ 🎉"}).encode())
    assert not worker.safe_payload(bytes([255]))
    assert not worker.safe_payload(b"binary\x00input")


def test_basic_documentation_and_http_authorization_are_distinct():
    import base64

    import session_worker as worker

    for title in (
        "# Basic usage",
        "# Basic installation instructions",
        "Basic arithmetic operations",
    ):
        assert worker.safe_payload(title.encode())
    for pair in (b"example:fixture", b"fixture:synthetic"):
        value = base64.b64encode(pair)
        assert not worker.safe_payload(b"Basic " + value)
        assert not worker.safe_payload(b"basic " + value.rstrip(b"="))
    assert not worker.safe_payload(b"Authorization: Basic " + b"fixture")


def test_unicode_documentation_preserves_worker_receipt():
    import session_worker as worker

    answer = "Basic İstanbul documentation"
    events = [
        {"type": "item.completed", "item": {"type": "agent_message", "text": answer}},
        {"type": "turn.completed", "usage": {"input_tokens": 42}},
    ]
    reply = worker.receipt_for(
        "\n".join(map(json.dumps, events)).encode(), "fixture", True
    )
    assert reply["answer"] == answer
    assert reply["usage"]["input_tokens"] == 42


def test_profile_auto_is_revocable_and_explicit_off_wins(client, tmp_path):
    setup_local(tmp_path)
    assert client("status")["mode"] == "default"
    marker = tmp_path / "delegation" / "default-mode"
    marker.write_text("auto\n")
    marker.chmod(0o600)
    event = {
        "hook_event_name": "SessionStart",
        "session_id": "fixture-a",
        "source": "startup",
    }
    assert "auto" in str(client("hook", data=json.dumps(event)))
    assert client("route", "--operation", "extraction")["mode"] == "local"
    marker.chmod(0o644)
    assert client("route")["action"] == "inline"
    marker.chmod(0o600)
    assert client("status")["mode"] == "auto"
    client("default")
    assert client("hook", data=json.dumps(event)) == {}
    assert client("status")["mode"] == "default"
    client("auto")
    assert client("route", "--operation", "fix", "--edit")["command"] == "work"
    assert (
        client("route", "--skill", "git-finish", "--edit", fails=True)["action"]
        == "hold"
    )
    assert (
        client("route", "--operation", "extraction", "--offline", fails=True)["action"]
        == "hold"
    )
    assert client("route", "--override")["action"] == "inline"
    assert client("route", "--local-only")["mode"] == "local"
    assert client("route", "--risk", "high")["action"] == "escalate"
    assert client("route", "--operation", "review")["action"] == "independent"


def test_auto_feedback_does_not_count_delivery_as_acceptance(
    client, tmp_path, monkeypatch
):
    setup_profile(tmp_path)
    fake = tmp_path / "codex"
    fake.write_text("""#!/usr/bin/python3
import json
print(json.dumps(dict(type="item.completed",item=dict(type="agent_message",text="answer"))))
print(json.dumps(dict(type="turn.completed",usage=dict(input_tokens=42,output_tokens=4))))
""")
    fake.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    client("auto")
    reply = client(*RUN, data="public fixture")
    assert client("stats")["outcomes"] == {"unrated": 1}
    client("feedback", reply["receipt"], "rejected")
    assert client("stats")["outcomes"] == {"rejected": 1}
    client("feedback", reply["receipt"], "accepted", "--verified", fails=True)
    assert client("route", *RUN[1:5], fails=True)["action"] == "hold"
    assert client("route", "--operation", "fix")["action"] == "delegate"


def test_auto_budget_preserves_controls(client):
    client("auto")
    default = client("route", "--operation", "planning", "--risk", "medium")
    tight = client(
        "route", "--operation", "planning", "--risk", "medium", "--weekly-used", "85"
    )
    assert tight["budget"] == "conserve" and tight["skip_optional_drafts"]
    assert tight["selection"] == default["selection"]
    assert tight["control"] == default["control"] == "review"
    client("route", "--weekly-used", "nan", fails=True)


def test_auto_profile_rejects_link_and_preserves_task_pause(client, tmp_path):
    client("status")
    marker = tmp_path / "delegation" / "default-mode"
    target = tmp_path / "other"
    target.write_text("auto\n")
    target.chmod(0o600)
    marker.symlink_to(target)
    assert client("status")["mode"] == "default"
    event = dict(hook_event_name="UserPromptSubmit", session_id="fixture-a")

    def submit(prompt):
        return client("hook", data=json.dumps(dict(event, prompt=prompt)))

    submit("$session-mode auto")
    submit("$session-mode pause")
    submit("example")
    assert client("route")["action"] == "inline"
    submit("new task")
    assert client("route")["action"] == "delegate"
    submit("Выключи режим GLM")
    assert client("status")["mode"] == "default"


def test_auto_uncertain_failure_not_retried_and_second_failure_holds(
    client, tmp_path, monkeypatch
):
    setup_profile(tmp_path)
    fake = tmp_path / "codex"
    fake.write_text("#!/bin/sh\necho launch >> launches\nexit 1\n")
    fake.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    client("auto")
    client(*RUN, data="first", fails=True)
    client(*RUN, "--retry", data="first", fails=True)
    assert client("stats")["workers"]["attempts"] == 1
    client(*RUN, data="second", fails=True)
    client(*RUN, data="third", fails=True)
    assert client("stats")["workers"]["attempts"] == 2


def test_auto_offline_only_holds_worker_boundary(client):
    client("auto")
    for operation, action in [("command", "inline"), ("review", "independent")]:
        result = client("route", "--operation", operation, "--offline")
        assert result["action"] == action
    client(
        "run",
        "--offline",
        "--allow-zai",
        "--data",
        "synthetic",
        data="fixture",
        fails=True,
    )
    assert not client("stats")["workers"]
