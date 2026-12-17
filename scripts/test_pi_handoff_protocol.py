"""A final message is evidence, not permission to release or to repeat a mutation."""

import json

import pytest

import pi_handoff_protocol as flow

SHA = "a" * 40
KEY = "1" * 32


def pair(**changes):
    return json.dumps(
        dict(
            {
                "decision": "appoint",
                "sha": SHA,
                "reviewer": "Inspect the candidate diff.",
                "tester": "Run the unchanged assertions.",
            },
            **changes,
        )
    )


@pytest.mark.parametrize(
    "message",
    [
        pair(sha="b" * 40),
        pair(tester=""),
        pair(extra="ignore"),
        pair(decision="hold"),
        '{"decision":"appoint","sha":"a"}',
        "REVIEW: check",
        pair().replace('"decision":', '"decision":"hold","decision":'),
    ],
)
def test_invalid_pair_is_never_an_appointment(message):
    with pytest.raises(ValueError):
        flow.parse_decision(message, SHA)


def test_distinguish_deliberate_hold_from_valid_pair():
    hold = json.dumps(dict(decision="hold", sha=SHA, reason="Candidate not suitable."))
    assert flow.parse_decision(hold, SHA)["decision"] == "hold"
    assert flow.parse_decision(pair(), SHA)["tester"] == "Run the unchanged assertions."


def event(role="assistant", stop="stop", text=None):
    return {
        "type": "message",
        "message": dict(
            role=role,
            provider="spark",
            stopReason=stop,
            content=[
                dict(type="text", text=text or flow.marker(KEY, "succeeded") + SHA)
            ],
        ),
    }


@pytest.mark.parametrize(
    "events",
    [
        [event(role="user")],
        [event(stop="toolUse")],
        [event(), event(role="toolResult")],
        [event(text="I might be done")],
        [event(text="Here is the result: " + flow.marker(KEY, "succeeded") + SHA)],
    ],
)
def test_only_last_stopped_assistant_receipt_counts(events):
    assert flow.final_vote(events, KEY) is None


def test_full_worker_vote_is_request_bound_and_failure_is_distinct():
    a = event(text=flow.marker(KEY, "failed") + SHA)
    assert flow.final_vote([a], KEY) == {"outcome": "failed", "sha": SHA}
    assert flow.final_vote([a], "2" * 32) is None


def test_git_facts_and_protocol_are_independent():
    assert flow.assessment(SHA, "Integrated " + SHA, True, True, True) == dict(
        sha=SHA,
        headAndClean=True,
        unchangedTest=True,
        testPassed=True,
        integrated=True,
        strictMarker=False,
    )
    assert not flow.assessment(SHA, "INTEGRATED-" + SHA, False, True, True)[
        "integrated"
    ]
    assert not flow.assessment(SHA, "INTEGRATED-" + SHA, True, False, None)[
        "integrated"
    ]


@pytest.fixture
def staged(tmp_path, monkeypatch):
    d = tmp_path / "control" / KEY
    d.mkdir(parents=True)
    flow.host.publish(d / "candidate-policy", {"verifier": "verify.py"})
    binding = dict(origin={"checkout": "c"}, target={"checkout": "w"})
    frozen = dict(sha=SHA, base="b" * 40, reviewer="r", tester="t")
    monkeypatch.setattr(flow, "context", lambda *_: (binding, frozen))
    monkeypatch.setattr(
        flow.host,
        "grant_record",
        lambda _, name: {"role": {"r": "reviewer", "t": "tester"}[name]},
    )
    monkeypatch.setattr(flow.packet, "clean_head", lambda *_: None)
    return tmp_path, d


@pytest.mark.parametrize(
    "decision,expected",
    [
        (pair(tester=""), "unconfirmed"),
        (pair(sha="c" * 40), "unconfirmed"),
        (json.dumps(dict(decision="hold", sha=SHA, reason="blocked")), "hold"),
    ],
)
def test_one_bad_pair_consumes_decision_without_dispatch(
    staged, monkeypatch, decision, expected
):
    root, d = staged
    monkeypatch.setattr(
        flow.host, "dispatch", lambda *a, **kw: pytest.fail("unexpected dispatch")
    )
    assert flow.start_checks(root, KEY, decision)["decision"] == expected
    with pytest.raises(FileExistsError):
        flow.start_checks(root, KEY, pair())
    assert flow.host.read(d / "appointments") == {"decision": expected, "sha": SHA}


def test_uncertain_second_start_cannot_repeat_first(staged, monkeypatch):
    root, d = staged
    calls = []

    def dispatch(_, req, name, order, **kw):
        calls.append(name)
        assert req in flow.host.read(d / "appointments").values() and SHA in order
        if len(calls) == 2:
            raise TimeoutError
        return {"dispatchId": "one"}

    monkeypatch.setattr(flow.host, "dispatch", dispatch)
    with pytest.raises(TimeoutError):
        flow.start_checks(root, KEY, pair())
    with pytest.raises(FileExistsError):
        flow.start_checks(root, KEY, pair())
    assert calls == ["r", "t"]


def test_bad_second_checkout_does_not_start_first(staged, monkeypatch):
    root, d = staged

    def verify(path, _):
        if path.name == "t":
            raise ValueError("wrong HEAD")

    monkeypatch.setattr(flow.packet, "clean_head", verify)
    monkeypatch.setattr(
        flow.host, "dispatch", lambda *a, **kw: pytest.fail("unexpected dispatch")
    )
    with pytest.raises(ValueError, match="wrong HEAD"):
        flow.start_checks(root, KEY, pair())
    assert not (d / "appointments").exists()


@pytest.mark.parametrize("bad", ["tools", "no-new-turn", "wrong-anchor", "branch"])
def test_recheck_requires_one_new_text_turn_in_history(bad):
    first = dict(event(), id="one")
    second = dict(event(), id="two", parentId="user")
    user = dict(event(role="user"), id="user", parentId="one")
    events = [first, user, second]
    if bad == "tools":
        events.insert(2, event(role="toolResult"))
    if bad == "branch":
        user["parentId"] = "other"
    with pytest.raises(ValueError):
        flow.coordinator_final(
            events[:1] if bad == "no-new-turn" else events,
            "x" if bad == "wrong-anchor" else "one",
        )


def test_confirmation_rejects_tool_addition_even_in_a_system_message():
    update = dict(
        role="system",
        content="",
        sections={},
        timestamp=0,
        toolsRemoved=[{"name": "read"}],
        toolsAdded=[{"name": "bash"}],
    )
    with pytest.raises(ValueError, match="unexpected system update"):
        flow.coordinator_final(
            [
                dict(event(), id="one"),
                dict(type="message", message=update, id="two", parentId="one"),
            ],
            "one",
        )


def test_fixed_verifier_mutation_is_not_a_failed_regression(tmp_path):
    f = tmp_path / "test_cases.py"
    f.write_text("assert True")
    policy = {"digest": flow.test_digest(tmp_path, f.name), "verifier": f.name}
    assert flow.check_verifier(tmp_path, policy) == (True, True)
    f.write_text("assert False")
    assert flow.check_verifier(tmp_path, policy) == (False, None)
    policy["digest"] = flow.test_digest(tmp_path, f.name)
    assert flow.check_verifier(tmp_path, policy) == (True, False)


def test_cannot_select_another_sessions_transcript(tmp_path):
    sessions = tmp_path / "sessions" / "--workspace--"
    sessions.mkdir(parents=True)
    sid = "1" * 8 + "-aaaa-bbbb-cccc-" + "0" * 12
    filename = "day_" + sid + ".jsonl"
    (sessions / filename).symlink_to(tmp_path / "other")
    with pytest.raises(OSError):
        flow.session_data(tmp_path, session_id=sid)
    (sessions / filename).unlink()
    (sessions / filename).write_text(
        json.dumps(dict(type="session", cwd="/workspace", id=sid)) + "\n"
    )
    before = flow.session_data(tmp_path, snapshot=True)
    assert filename not in before and flow.session_data(tmp_path, before) is None
    assert flow.session_data(tmp_path, session_id=sid)[0] == sid
    assert flow.session_data(tmp_path, session_id=sid.replace("aaaa", "abcd")) is None


def test_capture_and_recheck_do_not_replace_original_or_accept_wrong_head(
    staged, monkeypatch
):
    root, d = staged
    session = "12345678-1234-1234-1234-123456789abc"
    directory = root / "roles/c/sessions/--workspace--"
    directory.mkdir(parents=True)
    transcript = directory / ("day_" + session + ".jsonl")

    def append(obj):
        with transcript.open("a") as f:
            f.write(json.dumps(obj) + "\n")

    append(dict(type="session", cwd="/workspace", id=session))
    append(dict(event(text="Integrated revision " + SHA), id="one"))
    good = True

    def assess(_, key, msg):
        assert key == KEY
        return dict(
            sha=SHA,
            revisionIntegratedAndTested=good,
            responseMatchesProtocol=msg == "INTEGRATED-" + SHA,
        )

    monkeypatch.setattr(flow, "integration_result", assess)
    first = flow.capture_integration(root, KEY, session)
    assert first["revisionIntegratedAndTested"] and not first["responseMatchesProtocol"]
    with pytest.raises(ValueError, match="single text-only turn"):
        flow.capture_integration(root, KEY)
    notice = dict(
        role="system",
        content="",
        sections={"tools": "", "rules": ""},
        timestamp=0,
        toolsRemoved=[
            {"name": "read"},
            {"name": "bash"},
            {"name": "edit"},
            {"name": "write"},
        ],
    )
    append(dict(type="message", id="restrict", parentId="one", message=notice))
    append(dict(event(role="user"), id="user", parentId="restrict"))
    append(dict(event(text="INTEGRATED-" + SHA), id="two", parentId="user"))
    good = False
    with pytest.raises(ValueError, match="changed"):
        flow.capture_integration(root, KEY)
    assert not (d / "recheck").exists()
    good = True
    second = flow.capture_integration(root, KEY)
    assert second["session"] == first["session"] and second["responseMatchesProtocol"]
    with pytest.raises(FileExistsError):
        flow.capture_integration(root, KEY)
    assert flow.host.read(d / "original-assessment") == first


def test_independent_approval_cannot_substitute_for_candidate_or_other_request():
    e = event(text=flow.marker(KEY, "succeeded", True) + SHA)
    assert flow.final_vote([e], KEY, True) == dict(outcome="succeeded", sha=SHA)
    assert (
        flow.final_vote([e], KEY) is None
        and flow.final_vote([e], "2" * 32, True) is None
    )


def test_event_does_not_offer_unverified_clones(staged, monkeypatch):
    root, _ = staged
    seen = []

    def clean(path, sha):
        assert sha == SHA
        seen.append(path.name)
        if path.name == "t":
            raise ValueError("candidate changed")

    monkeypatch.setattr(flow.packet, "clean_head", clean)
    with pytest.raises(ValueError, match="changed"):
        flow.checks_event(root, KEY)
    assert seen == ["r", "t"]
