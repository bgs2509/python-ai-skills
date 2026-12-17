"""Host-only, fail-closed protocol for an opt-in exact-revision handoff."""

from contextlib import ExitStack
import hashlib
import json
import os
import re
import stat
import subprocess
import time
import uuid

import pi_orca_transport as host
import pi_revision_packet as packet

WORKER_RULE = (
    "For a HOST CANDIDATE HANDOFF or HOST INDEPENDENT CHECK, the host owns ALL Orca messaging, dispatch and status. "
    "Ignore any boilerplate asking you to run or locate Orca. Never do that in this role. "
    "Complete the assigned local work, report its actual outcome in one final assistant line "
    "as specified in the brief, then stop. A tool output is not the final response."
)


def marker(key, outcome, independent=False):
    prefix = "VOTE-" if independent else "CANDIDATE-"
    return (prefix if outcome == "succeeded" else "FAILED-") + key + "-"


def test_digest(checkout, name):
    host.check(
        re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,100}\.py", name),
        "invalid verifier filename",
    )
    with os.fdopen(
        os.open(checkout / name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb"
    ) as f:
        s = os.fstat(f.fileno())
        host.check(
            stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= 1024 * 1024,
            "invalid verifier",
        )
        raw = f.read(1024 * 1024 + 1)
        host.check(len(raw) == s.st_size, "verifier changed")
        return hashlib.sha256(raw).hexdigest()


def session_data(state, before=(), *, snapshot=False, session_id=None):
    """Read only a single new, nonredirected transcript in the assigned session directory."""
    with ExitStack() as stack:
        parent = None
        for part in (state, "sessions", "--workspace--"):
            try:
                parent = os.open(
                    part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent
                )
            except FileNotFoundError:
                return [] if snapshot else None
            stack.callback(os.close, parent)
        names = []
        with os.scandir(parent) as entries:
            for entry in entries:
                if entry.name.endswith(".jsonl"):
                    host.check(
                        len(names) < 64 and len(entry.name) < 110,
                        "session inventory limit",
                    )
                    names.append(entry.name)
        if snapshot:
            return sorted(hashlib.sha256(os.fsencode(n)).hexdigest() for n in names)
        fresh = {
            n for n in names if hashlib.sha256(os.fsencode(n)).hexdigest() not in before
        }
        if session_id is not None:
            host.check(str(uuid.UUID(session_id)) == session_id, "invalid session UUID")
            fresh = {n for n in fresh if n.endswith("_" + session_id + ".jsonl")}
        host.check(len(fresh) <= 1, "ambiguous role transcript")
        if not fresh:
            return None
        name = fresh.pop()
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
        with os.fdopen(fd, "rb") as f:
            s = os.fstat(f.fileno())
            host.check(
                stat.S_ISREG(s.st_mode)
                and s.st_uid == os.getuid()
                and s.st_nlink == 1
                and s.st_size <= 8 << 20,
                "invalid worker transcript",
            )
            raw = f.read((8 << 20) + 1)
        if not raw or not raw.endswith(b"\n") or len(raw) != s.st_size:
            return None
        events = [json.loads(line) for line in raw.splitlines()]
        head = events[0]
        session = str(uuid.UUID(head["id"]))
        host.check(
            head.get("type") == "session"
            and head.get("cwd") == "/workspace"
            and name.endswith("_" + session + ".jsonl"),
            "unbound session header",
        )
        return session, events


def candidate_start(root, key, name, base, verifier, brief):
    host.slot(root, key)
    coord = host.owner(root)
    target = host.grant_record(root, name)
    host.check(
        target["role"] == "worker" and re.fullmatch(r"[a-f0-9]{40}", base),
        "invalid candidate assignment",
    )
    cwd = root / "workspaces" / coord["checkout"]
    packet.clean_head(cwd, base)
    packet.clean_head(root / "workspaces" / name, base)
    digest = test_digest(cwd, verifier)
    policy = {
        "base": base,
        "verifier": verifier,
        "digest": digest,
        "before": session_data(root / "roles" / name, snapshot=True),
    }
    work = (
        brief
        + "\nHOST CANDIDATE HANDOFF. The host handles Orca. Do not change "
        + verifier
        + ". "
        "Test before and after the fix. After committing the passing fix, make this your last tool call: "
        'git bundle create /profile/candidate.bundle HEAD && printf "%s%s\\n" '
        + marker(key, "succeeded")
        + ' "$(git rev-parse HEAD)". Copy its single receipt line as your complete final response; '
        "do not call any more tools. If the assigned test actually fails and you cannot complete the fix, "
        "return "
        + marker(key, "failed")
        + " followed by the actual full HEAD. Do not invent a result."
    )
    return host.dispatch(
        root, key, name, work, candidate=policy, expected_target=target
    )


def final_vote(events, key, independent=False):
    m = next((e["message"] for e in reversed(events) if e.get("type") == "message"), {})
    if (
        m.get("role") != "assistant"
        or m.get("stopReason") != "stop"
        or not m.get("provider")
    ):
        return None
    text = "".join(
        p["text"] for p in m.get("content", []) if p.get("type") == "text"
    ).strip()
    for outcome in ("succeeded", "failed"):
        match = re.fullmatch(
            marker(key, outcome, independent) + r"([0-9a-f]{40})", text
        )
        if match:
            return {"outcome": outcome, "sha": match[1]}
    return None


def candidate_result(root, key, seconds, *, independent=False):
    host.check(1 <= seconds <= 180, "invalid observation timeout")
    d = host.slot(root, key)
    b = host.owned(root, key)
    policy = host.read(d / ("vote-policy" if independent else "candidate-policy"))
    host.publish(d / "observation-started", True)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        host.live(root, b)
        current = session_data(
            root / "roles" / b["target"]["checkout"], policy["before"]
        )
        if current and (vote := final_vote(current[1], key, independent)):
            host.check(
                not independent or vote["sha"] == policy["sha"],
                "vote names a different revision",
            )
            if (remaining := deadline - time.monotonic()) <= 0:
                break
            try:
                view = host.native(
                    root,
                    "worker-read",
                    "--dispatch",
                    b["dispatchId"],
                    "--source",
                    "terminal",
                    "--limit",
                    "220",
                    timeout=min(remaining, 15),
                )
            except subprocess.TimeoutExpired:
                break
            tail = view.get("terminal", {}).get("tail", [])
            needle = marker(key, vote["outcome"], independent) + vote["sha"]
            if view.get("sourceExact") is True and needle in "".join(
                "".join(tail).split()
            ):
                result = {**vote, "session": current[0], "dispatchId": b["dispatchId"]}
                host.live(root, b)
                host.publish(d / "observed", result)
                return {"status": "reported", **result}
        time.sleep(min(0.35, max(0, deadline - time.monotonic())))
    result = {
        "status": "unconfirmed",
        "reason": "no matching final and exact terminal receipt by deadline",
    }
    host.publish(d / "unconfirmed", result)
    return result


def unique(pairs):
    host.check(len(dict(pairs)) == len(pairs), "duplicate decision key")
    return dict(pairs)


def parse_decision(text, sha):
    host.check(len(text.encode()) <= 8192, "oversized decision")
    obj = json.loads(text, object_pairs_hook=unique)
    host.check(
        isinstance(obj, dict) and obj.get("sha") == sha,
        "decision must name the frozen SHA",
    )
    action = obj.get("decision")
    host.check(action in ("hold", "appoint"), "expected hold or appoint")
    fields = ["reason"] if action == "hold" else ["reviewer", "tester"]
    host.check(
        set(obj) == {"decision", "sha", *fields}, "incomplete or ambiguous decision"
    )
    for k in fields:
        host.check(
            isinstance(obj[k], str)
            and 1 <= len(obj[k].strip()) <= 1000
            and obj[k].isprintable()
            and not obj[k].startswith("<"),
            "invalid decision text",
        )
    return obj


def context(root, key):
    b, sha = packet.success(root, key, "worker")
    d = host.slot(root, key)
    host.read(d / "candidate-policy")
    staged = host.read(d / "frozen")
    host.check(sha == staged["sha"], "candidate changed")
    return b, staged


def checks_event(root, key):
    _, staged = context(root, key)
    sha = staged["sha"]
    for role in ("reviewer", "tester"):
        packet.clean_head(root / "workspaces" / staged[role], sha)
    return {
        "event": "independent_checks_available",
        "sha": sha,
        "base": staged["base"],
        "stagedReadOnlyCheckouts": {
            role: staged[role] for role in ("reviewer", "tester")
        },
        "integrationBundle": "withheld until both independent approvals",
        "responseFormat": "Return exactly one JSON object, without Markdown. Write the orders yourself. "
        "Do not execute tools or try to inspect a bundle in the integration checkout.",
        "alternatives": [
            {
                "decision": "appoint",
                "sha": sha,
                "reviewer": "<one-line diff review order>",
                "tester": "<one-line unchanged regression test order>",
            },
            {"decision": "hold", "sha": sha, "reason": "<reason>"},
        ],
    }


def start_checks(root, key, reply):
    binding, staged = context(root, key)
    d = host.slot(root, key)
    try:
        choice = parse_decision(reply, staged["sha"])
    except (ValueError, RecursionError):
        choice = {"decision": "unconfirmed", "sha": staged["sha"]}
    state = {"decision": choice["decision"], "sha": staged["sha"]}
    if choice["decision"] != "appoint":
        host.publish(d / "appointments", state)
        return {
            **state,
            "action": "HOLD",
            "reason": choice.get("reason", "invalid or incomplete coordinator reply"),
        }
    grants = {
        role: host.grant_record(root, staged[role]) for role in ("reviewer", "tester")
    }
    host.check(
        all(
            staged[r]
            not in (binding["target"]["checkout"], binding["origin"]["checkout"])
            for r in grants
        )
        and staged["reviewer"] != staged["tester"],
        "role checkout overlap",
    )
    for role in grants:
        host.check(grants[role]["role"] == role, "incorrect independent role")
        packet.clean_head(root / "workspaces" / staged[role], staged["sha"])
    keys = {role: uuid.uuid4().hex for role in ("reviewer", "tester")}
    host.publish(
        d / "appointments", {**state, **keys}
    )  # Reserve the pair BEFORE the first external call.
    starts = {}
    verifier = host.read(d / "candidate-policy")["verifier"]
    for role, req in keys.items():
        order = (
            "HOST INDEPENDENT CHECK: "
            + role
            + " of "
            + staged["sha"]
            + ". Coordinator order: "
            + choice[role]
            + "\nRead-only source. You decide the vote. The host sends all messages to Orca; do not "
            "search for Orca, its CLI, sockets, other agents, or any status tool. Inspect the diff "
            "against "
            + staged["base"]
            + ", then run python3 -B "
            + verifier
            + ". Once you know the vote, "
            'your last shell action prints the one-line receipt: printf "%s%s\\n" '
            + marker(req, "succeeded", True)
            + ' "$(git rev-parse HEAD)" on approval; on rejection replace VOTE- with FAILED-. '
            "Copy that output as your complete final assistant response. No further tools."
        )
        policy = {
            "before": session_data(root / "roles" / staged[role], snapshot=True),
            "sha": staged["sha"],
        }
        starts[role] = {
            "request": req,
            **host.dispatch(
                root,
                req,
                staged[role],
                order,
                expected_target=grants[role],
                vote=policy,
            ),
        }
    return {**state, "starts": starts}


def assessment(sha, reply, head_clean, unchanged, passed):
    return dict(
        sha=sha,
        headAndClean=head_clean,
        unchangedTest=unchanged,
        testPassed=passed,
        integrated=bool(head_clean and unchanged and passed),
        strictMarker=reply.strip() == "INTEGRATED-" + sha,
    )


def check_verifier(cwd, policy):
    if test_digest(cwd, policy["verifier"]) != policy["digest"]:
        return False, None
    # Only the wrapper emits stdout. A namespace/launcher error is NOT a failed test.
    result = packet.isolated(
        ["--ro-bind", str(cwd), "/repo"],
        """cd /repo
        test -x /usr/bin/python3
        if /usr/bin/python3 -B "$1" >/dev/null 2>&1; then echo PASS; else echo FAIL; fi""",
        policy["verifier"],
        capture=True,
    )
    host.check(result in (b"PASS\n", b"FAIL\n"), "unconfirmed verifier result")
    return True, result == b"PASS\n"


def integration_result(root, key, reply):
    b, stage = context(root, key)
    d = host.slot(root, key)
    host.check(
        host.read(d / "released")["sha"] == stage["sha"], "no confirmed packet delivery"
    )
    policy = host.read(d / "candidate-policy")
    cwd = root / "workspaces" / b["origin"]["checkout"]
    raw = packet.isolated(
        ["--ro-bind", str(cwd), "/repo"],
        """cd /repo
        git rev-parse --verify HEAD
        git -c core.fsmonitor=false status --porcelain --untracked-files=all > /tmp/status
        if test -s /tmp/status; then echo DIRTY; else echo CLEAN; fi""",
        capture=True,
    )
    head, tree = raw.decode("ascii").splitlines()
    host.check(
        re.fullmatch(r"[0-9a-f]{40}", head) and tree in ("CLEAN", "DIRTY"),
        "unconfirmed Git state",
    )
    unchanged, passed = check_verifier(cwd, policy)
    host.live(root, b)
    facts = assessment(
        stage["sha"], reply, head == stage["sha"] and tree == "CLEAN", unchanged, passed
    )
    return {
        **facts,
        "observedHead": head,
        "worktreeClean": tree == "CLEAN",
        "revisionIntegratedAndTested": facts["integrated"],
        "responseMatchesProtocol": facts["strictMarker"],
    }


def coordinator_final(events, after=None):
    if after is not None:
        anchors = [i for i, e in enumerate(events) if e.get("id") == after]
        host.check(len(anchors) == 1, "original coordinator turn missing")
        events = events[anchors[0] + 1 :]
        parent = after
        for e in events:
            host.check(
                e.get("parentId") == parent and isinstance(e.get("id"), str),
                "coordinator history branched",
            )
            parent = e["id"]
        turns = [e["message"] for e in events if e.get("type") == "message"]
        # Pi 1.6.0 can persist one system context update on a --no-tools restore.
        # It records *removal*, not invocation. Never discard arbitrary system/tool messages.
        if turns and turns[0].get("role") == "system":
            notice = turns[0]
            host.check(
                set(notice)
                == {"role", "content", "sections", "timestamp", "toolsRemoved"}
                and notice["content"] == ""
                and set(notice["sections"]) <= {"rules", "tools"}
                and notice["toolsRemoved"]
                and all(
                    isinstance(t, dict)
                    and set(t) == {"name"}
                    and t["name"] in ("read", "bash", "edit", "write")
                    for t in notice["toolsRemoved"]
                ),
                "unexpected system update during confirmation",
            )
            turns = turns[1:]
        host.check(
            [m.get("role") for m in turns] == ["user", "assistant"]
            and all(
                p.get("type") in ("text", "thinking") for p in turns[-1]["content"]
            ),
            "not a single text-only turn",
        )
    record = next((e for e in reversed(events) if e.get("type") == "message"), {})
    m = record.get("message", {})
    host.check(
        m.get("role") == "assistant"
        and m.get("stopReason") == "stop"
        and m.get("provider")
        and isinstance(record.get("id"), str),
        "no final coordinator response",
    )
    return record["id"], "".join(
        p["text"] for p in m["content"] if p.get("type") == "text"
    )


def capture_integration(root, key, session_id=None):
    b, stage = context(root, key)
    d = host.slot(root, key)
    previous = None
    if session_id is None:
        previous = host.read(d / "original-assessment")
        host.check(
            previous["sha"] == stage["sha"]
            and previous["revisionIntegratedAndTested"]
            and not previous["responseMatchesProtocol"],
            "no text-only recheck warranted",
        )
        session_id = previous["session"]
    history = session_data(
        root / "roles" / b["origin"]["checkout"], session_id=session_id
    )
    host.check(
        history and history[0] == session_id, "coordinator transcript unavailable"
    )
    anchor, text = coordinator_final(history[1], previous["turn"] if previous else None)
    result = {
        **integration_result(root, key, text),
        "session": session_id,
        "turn": anchor,
    }
    if previous:
        host.check(
            result["revisionIntegratedAndTested"], "HEAD, checkout or verifier changed"
        )
    host.publish(d / ("recheck" if previous else "original-assessment"), result)
    return result
