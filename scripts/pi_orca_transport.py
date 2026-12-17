#!/usr/bin/python3 -I
"""Local host-side transport for an explicitly installed Orca acceptance profile."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pi_isolated_launch as gate  # noqa: E402

ORCA = "/usr/bin/orca-ide"
COORDS = ("dispatchId", "taskId", "runId", "terminal")


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def publish(path, value):
    """Publish complete JSON exactly once. A concurrent request cannot replace it."""
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream)
        os.link(temp, path)
    finally:
        os.unlink(temp)


def read(path):
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as f:
        s = os.fstat(f.fileno())
        check(
            stat.S_ISREG(s.st_mode)
            and s.st_uid == os.getuid()
            and not s.st_mode & 0o077,
            "unsafe control record",
        )
        data = f.read(8193)
        check(len(data) <= 8192, "oversized control record")
        return json.loads(data)


def slot(root, key):
    check(re.fullmatch(r"[a-f0-9]{32}", key), "expected 32-character request id")
    return root / "control" / key


def terminal(root):
    term = os.environ.get("ORCA_TERMINAL_HANDLE", "")
    check(
        os.environ.get("ORCA_USER_DATA_PATH") == str(root / "desktop")
        and re.fullmatch(r"term_[a-zA-Z0-9_-]{1,100}", term),
        "not a terminal of the assigned desktop",
    )
    return term


def grant_record(root, name):
    check(re.fullmatch(r"[A-Za-z0-9_-]+", name), "invalid checkout name")
    _, rev, role = gate.checkout_assignment(root, root / "workspaces" / name)
    return {"checkout": name, "role": role, "revision": list(rev)}


def owner(root):
    for directory in (
        root,
        root / "control",
        root / "grants",
        root / "roles",
        root / "workspaces",
    ):
        s = directory.lstat()
        check(
            directory == directory.resolve()
            and stat.S_ISDIR(s.st_mode)
            and s.st_uid == os.getuid()
            and not s.st_mode & 0o077,
            "unsafe control directory",
        )
    policy = read(root / "policy.json")
    pins = read(root / "pins.json")
    check(
        policy.get("hostTransport") is True
        and policy.get("roleGrants") is True
        and all(
            name in pins
            for name in (
                "bin/pi_orca_transport.py",
                "bin/pi_revision_packet.py",
                "bin/pi_handoff_protocol.py",
            )
        ),
        "transport not enabled in this installation",
    )
    cwd = Path.cwd()
    check(cwd.parent == root / "workspaces", "not a coordinator checkout")
    result = grant_record(root, cwd.name)
    check(result["role"] == "coordinator", "not a coordinator assignment")
    return {**result, "terminal": terminal(root)}


def outcome_fields(outcome, sha):
    check(
        outcome in ("succeeded", "failed") and re.fullmatch(r"[a-f0-9]{40}", sha),
        "expected a terminal outcome and full commit id",
    )
    return {"outcome": outcome, "sha": sha}


def argv(*args):
    return [ORCA, "orchestration", *args, "--environment", "local", "--json"]


class StartRefused(ValueError):
    """Allowlisted facts from Orca's negative receipt; never store prose or task content."""

    def __init__(self, reply, exit_code):
        super().__init__("native worker-start did not confirm readiness")
        fields = reply["result"] if isinstance(reply.get("result"), dict) else {}
        error = reply["error"] if isinstance(reply.get("error"), dict) else {}
        self.facts = {"cliExit": exit_code}
        if error.get("code") == "selector_not_found":
            self.facts["code"] = "selector_not_found"
        if fields.get("failedStage") in (
            "agent_readiness",
            "setup",
            "terminal_create",
            "agent_launch",
        ):
            self.facts["failedStage"] = fields["failedStage"]
        if fields.get("state") in ("failed", "outcome_unknown"):
            self.facts["state"] = fields["state"]
        try:
            self.facts["coordinates"] = coordinates(fields)
        except (KeyError, ValueError):
            pass


def native(root, *args, brief=None, timeout=65):
    p = subprocess.run(
        argv(*args),
        cwd=root,
        input=brief or "",
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    reply = json.loads(p.stdout)
    check(isinstance(reply, dict), "invalid native reply")
    if args[0] == "worker-start" and reply.get("ok") is False:
        raise StartRefused(reply, p.returncode)
    check(reply.get("ok") is True, "native request refused or unconfirmed")
    return reply["result"]


def prefix(term):
    return "pane-" + hashlib.sha256(term.encode()).hexdigest() + "-"


def coordinates(result):
    values = {k: result[k] for k in COORDS}
    check(
        all(
            isinstance(v, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", v)
            for v in values.values()
        ),
        "missing or invalid native identity",
    )
    return values


def start_title(key):
    return "Pi request " + key


def dispatch(
    root, key, name, brief, *, candidate=None, expected_target=None, vote=None
):
    origin = owner(root)
    target = grant_record(root, name)
    check(
        expected_target is None or target == expected_target,
        "target grant changed before dispatch",
    )
    check(target["role"] in ("worker", "reviewer", "tester"), "not a dispatch target")
    check(
        0 < len(brief.strip())
        and len(brief.encode()) <= 8192
        and all(c.isprintable() or c in "\t\r\n" for c in brief),
        "invalid task brief",
    )
    d = slot(root, key)
    d.mkdir(mode=0o700)  # Even an ambiguous start consumes the request id.
    publish(d / "origin", origin)
    if candidate is not None:
        publish(d / "candidate-policy", candidate)
    if vote is not None:
        publish(d / "vote-policy", vote)
    publish(
        d / "target", target
    )  # Correlate a lost reply; this is not a native receipt or binding.
    try:
        result = native(
            root,
            "worker-start",
            "--worktree",
            "path:" + str(root / "workspaces" / name),
            "--from",
            origin["terminal"],
            "--agent",
            "pi",
            "--task-title",
            start_title(key),
            "--spec-file",
            "-",
            "--timeout-ms",
            "30000",
            brief=brief,
        )
    except StartRefused as exc:
        publish(d / "refusal", exc.facts)
        raise
    coords = coordinates(result)
    publish(
        d / "native", coords
    )  # Survives a failed registration; never auto-start again.
    check(
        result.get("state") == "ready" and result.get("mode") == "terminal",
        "not a ready terminal",
    )
    panes = list((root / "control").glob(prefix(coords["terminal"]) + "*"))
    check(len(panes) == 1, "no unique live pane registration")
    check(
        read(panes[0] / "identity") == target
        and grant_record(root, name) == target
        and owner(root) == origin,
        "grant changed during dispatch",
    )
    publish(
        d / "binding",
        {
            "request": key,
            "origin": origin,
            "target": target,
            "pane": panes[0].name,
            **coords,
        },
    )
    return coords


def live(root, binding):
    target, origin = binding["target"], binding["origin"]
    check(
        grant_record(root, target["checkout"]) == target
        and grant_record(root, origin["checkout"])
        == {k: v for k, v in origin.items() if k != "terminal"},
        "assignment changed since dispatch",
    )


def observe(root, binding):
    show = native(root, "worker-show", "--dispatch", binding["dispatchId"])
    check(coordinates(show) == coordinates(binding), "native dispatch identity changed")
    rows = native(root, "task-list", "--run", binding["runId"])
    if isinstance(rows, dict):
        rows = rows["tasks"]
    states = [
        r.get("status") or r.get("state")
        for r in rows
        if binding["taskId"] in (r.get("id"), r.get("taskId"))
    ]
    check(len(states) == 1, "no unique native task")
    return {"dispatchState": show.get("state"), "taskState": states[0]}


def inspect_start(root, key):
    """Read the originating pane's current Run. Never create a receipt, restore rights or retry."""
    d = slot(root, key)
    origin = read(d / "origin")
    target = read(d / "target")

    def authorize():
        check(
            owner(root) == origin and grant_record(root, target["checkout"]) == target,
            "not the original coordinator and target assignments",
        )

    authorize()
    refusal = read(d / "refusal") if (d / "refusal").exists() else {}
    unknown = {
        "startObservation": "unconfirmed",
        **{k: v for k, v in refusal.items() if k != "coordinates"},
    }
    try:
        inventory = native(root, "task-list", "--brief", "--full", timeout=10)
        rows = inventory["tasks"]
        check(
            isinstance(rows, list)
            and len(rows) == inventory["count"]
            and not inventory.get("legacyReadOnly")
            and all(isinstance(r, dict) for r in rows),
            "incomplete native inventory",
        )
        matches = [r for r in rows if r.get("task_title") == start_title(key)]
        check(len(matches) == 1, "no unique task in the current Run")
        task = matches[0]
        check(
            task["created_by_terminal_handle"] == origin["terminal"]
            and task["run_id"] == inventory["runId"],
            "task correlation mismatch",
        )
        ids = coordinates(
            dict(
                taskId=task["id"],
                runId=task["run_id"],
                dispatchId=task["dispatch_id"],
                terminal=task["assignee_handle"],
            )
        )
        show = native(root, "worker-show", "--dispatch", ids["dispatchId"], timeout=10)
        check(coordinates(show) == ids, "dispatch correlation mismatch")
        saved = (
            read(d / "native")
            if (d / "native").exists()
            else refusal.get("coordinates")
        )
        if saved is None:
            panes = list((root / "control").glob(prefix(ids["terminal"]) + "*"))
            check(
                len(panes) == 1 and read(panes[0] / "identity") == target,
                "unconfirmed target pane",
            )
        else:
            check(saved == ids, "different native receipt")
        check(
            show["state"]
            in (
                "ready",
                "failed",
                "outcome_unknown",
                "succeeded",
                "stopped",
                "starting",
            )
            and task["status"]
            in ("pending", "ready", "dispatched", "completed", "failed", "blocked"),
            "unknown state",
        )
        result = {
            **unknown,
            "startObservation": "identified",
            **ids,
            "dispatchState": show["state"],
            "taskState": task["status"],
        }
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        result = {**unknown, "reason": "native lookup incomplete or inconsistent"}
    authorize()
    return result


def owned(root, key):
    b = read(slot(root, key) / "binding")
    check(
        b["request"] == key and owner(root) == b["origin"],
        "not the originating coordinator pane and assignment",
    )
    return b


def finish(root, key, outcome, sha):
    fields = outcome_fields(outcome, sha)
    b = owned(root, key)
    d = slot(root, key)
    live(root, b)
    candidate = (d / "candidate-policy").exists()
    if candidate or (d / "vote-policy").exists():
        import pi_revision_packet as packet

        observed = read(d / "observed")
        check(
            all(
                observed.get(k) == v
                for k, v in {**fields, "dispatchId": b["dispatchId"]}.items()
            ),
            "no matching worker final",
        )
        if outcome == "succeeded" and candidate:
            import pi_handoff_protocol as flow

            checkout = root / "workspaces" / b["target"]["checkout"]
            packet.clean_head(checkout, sha)
            check(
                flow.check_verifier(checkout, read(d / "candidate-policy"))
                == (True, True),
                "worker verifier changed or did not pass",
            )
    pane = root / "control" / b["pane"]
    check(read(pane / "identity") == b["target"], "no live bound pane")
    before = observe(root, b)
    check(before["dispatchState"] == "ready", "dispatch is not ready for completion")
    publish(
        d / "intent", fields
    )  # Never replay an intent on a timeout or process loss.
    publish(pane / "request", key)
    deadline = time.monotonic() + 25
    while not (d / "sent").exists():
        check(time.monotonic() < deadline, "send unconfirmed; inspect native state")
        live(root, b)
        time.sleep(0.1)
    check(read(d / "sent") is True, "send unconfirmed; inspect native state")
    after = observe(root, b)
    expected = "completed" if outcome == "succeeded" else "failed"
    check(
        after == {"dispatchState": outcome, "taskState": expected},
        "native outcome unconfirmed",
    )
    verified = {**coordinates(b), **fields, **after}
    publish(d / "verified", verified)
    return verified


class Pane:
    """Runs on the host in the actual Pi pane. Never reads the transcript or task text."""

    def __init__(self, root, revision, stack):
        self.root = root
        self.terminal = terminal(root)
        self.identity = grant_record(root, Path.cwd().name)
        check(self.identity["revision"] == list(revision), "stale pane assignment")
        self.path = Path(
            stack.enter_context(
                tempfile.TemporaryDirectory(
                    dir=root / "control", prefix=prefix(self.terminal)
                )
            )
        )
        publish(self.path / "identity", self.identity)
        self.output = stack.enter_context(tempfile.TemporaryFile())
        self.process = self.slot = None
        self.consumed = False
        stack.callback(self.close)

    def close(self):
        if self.process is not None and self.process.poll() is None:
            self.process.kill()
            self.process.wait()

    def poll(self):
        if self.process is not None:
            if self.process.poll() is not None or time.monotonic() >= self.deadline:
                self.close()
                self.output.seek(0)
                try:
                    ok = (
                        self.process.returncode == 0
                        and json.loads(self.output.read(8192)).get("ok") is True
                    )
                except ValueError:
                    ok = False
                publish(self.slot / "sent", ok)
                self.process = None
            return
        if self.consumed or not (self.path / "request").exists():
            return
        self.consumed = True
        key = read(self.path / "request")
        self.slot = slot(self.root, key)
        b = read(self.slot / "binding")
        check(
            (b["request"], b["pane"], b["target"], b["terminal"])
            == (key, self.path.name, self.identity, self.terminal),
            "request does not belong to this pane",
        )
        live(self.root, b)
        vote = outcome_fields(**read(self.slot / "intent"))
        self.deadline = time.monotonic() + 18
        self.process = subprocess.Popen(
            argv(
                "send",
                "--type",
                "worker_done",
                "--from",
                self.terminal,
                "--task-id",
                b["taskId"],
                "--dispatch-id",
                b["dispatchId"],
                "--outcome",
                vote["outcome"],
                "--subject",
                "Assignment result",
                "--body",
                self.identity["role"] + " " + vote["sha"],
            ),
            cwd=self.root,
            stdin=subprocess.DEVNULL,
            stdout=self.output,
            stderr=subprocess.DEVNULL,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="op", required=True)
    for op in (
        "dispatch",
        "finish",
        "status",
        "inspect-start",
        "freeze",
        "release",
        "candidate-start",
        "candidate-result",
        "vote-result",
        "checks-event",
        "start-checks",
        "integration-result",
        "capture-integration",
        "recheck-integration",
    ):
        cmd = commands.add_parser(op)
        cmd.add_argument(
            "request_id", help="caller-generated UUID in lowercase hex, no hyphens"
        )
        if op in ("dispatch", "candidate-start"):
            cmd.add_argument(
                "checkout",
                help="assigned checkout name; read the work order from stdin",
            )
            if op == "candidate-start":
                cmd.add_argument("base")
                cmd.add_argument(
                    "verifier", help="unchanged top-level Python test file"
                )
        elif op == "capture-integration":
            cmd.add_argument("session_id", help="original coordinator Pi UUID")
        elif op in ("candidate-result", "vote-result"):
            cmd.add_argument("--seconds", type=int, default=90)
        elif op == "finish":
            cmd.add_argument("outcome", choices=("succeeded", "failed"))
            cmd.add_argument("sha")
        elif op in ("freeze", "release"):
            if op == "freeze":
                cmd.add_argument("base")
            cmd.add_argument(
                "reviewer",
                help="new checkout name for freeze; reviewer request id for release",
            )
            cmd.add_argument(
                "tester",
                help="new checkout name for freeze; tester request id for release",
            )
    args = parser.parse_args()
    root = HERE.parent
    if args.op == "dispatch":
        return dispatch(
            root, args.request_id, args.checkout, sys.stdin.buffer.read(8193).decode()
        )
    if args.op in (
        "candidate-start",
        "candidate-result",
        "vote-result",
        "checks-event",
        "start-checks",
        "integration-result",
        "capture-integration",
        "recheck-integration",
    ):
        import pi_handoff_protocol as flow

        if args.op == "candidate-start":
            return flow.candidate_start(
                root,
                args.request_id,
                args.checkout,
                args.base,
                args.verifier,
                sys.stdin.buffer.read(8193).decode(),
            )
        if args.op in ("candidate-result", "vote-result"):
            return flow.candidate_result(
                root,
                args.request_id,
                args.seconds,
                independent=args.op == "vote-result",
            )
        if args.op in ("capture-integration", "recheck-integration"):
            return flow.capture_integration(
                root, args.request_id, getattr(args, "session_id", None)
            )
        if args.op == "checks-event":
            return flow.checks_event(root, args.request_id)
        reply = sys.stdin.buffer.read(8193).decode()
        check(len(reply.encode()) <= 8192, "oversized response")
        if args.op == "start-checks":
            return flow.start_checks(root, args.request_id, reply)
        return flow.integration_result(root, args.request_id, reply)
    if args.op == "inspect-start":
        return inspect_start(root, args.request_id)
    if args.op == "finish":
        return finish(root, args.request_id, args.outcome, args.sha)
    if args.op in ("freeze", "release"):
        import pi_revision_packet as packet

        if args.op == "freeze":
            return packet.freeze(
                root, args.request_id, args.base, args.reviewer, args.tester
            )
        return packet.release(root, args.request_id, args.reviewer, args.tester)
    d = slot(root, args.request_id)
    check(owner(root) == read(d / "origin"), "not the originating coordinator")
    check(
        (d / "native").exists(),
        "start outcome unknown; inspect native workers, do not replay",
    )
    return observe(root, read(d / "native"))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        print(json.dumps(main()))
    except FileExistsError:
        sys.exit("Transport refused: request already consumed; do not replay")
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as exc:
        # Never echo untrusted task content, provider settings or raw runtime diagnostics.
        reason = str(exc) if type(exc) is ValueError else type(exc).__name__
        sys.exit("Transport refused: " + reason)
