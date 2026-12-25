"""Codex thread preferences and dispatch for authorized worker assignments."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Any

if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from resolve_route import (
    DEFAULT_REGISTRY,
    Policy,
    read_object,
    require,
    session_route,
    validate_policy,
    work_eligible,
)

Json = dict[str, Any]
MODES = ("glm", "local", "auto")
COMMANDS = {
    "покажи режим сессии": ("status", None),
    "покажи статистику glm": ("stats", None),
    **{f"включи режим {mode}": (mode, None) for mode in MODES},
    **{f"выключи режим {mode}": ("default", mode) for mode in MODES},
    **{f"выполни эту задачу без {mode}": ("pause", mode) for mode in MODES},
}
CONTROL = (*MODES, "default", "status", "stats", "pause")
GUIDE = Path(__file__).resolve().parents[1] / "shared/codex-qwen.md"


def home(*, resolve: bool = True) -> Path:
    path = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    return path.resolve(strict=True) if resolve else path


def state_path(thread: str | None) -> Path:
    if not isinstance(thread, str) or not thread.strip():
        raise ValueError("Missing Codex thread")
    key = hashlib.sha256(thread.encode()).hexdigest()
    directory = home() / "delegation"
    directory.mkdir(mode=0o700, exist_ok=True)
    require(
        not directory.is_symlink()
        and directory.stat().st_uid == os.getuid()
        and not directory.stat().st_mode & 0o077,
        "Unsafe state directory",
    )
    return directory / (key + ".json")


def profile_auto(directory: int) -> bool:
    """An opt-in belongs to the private profile, never to the project or prompt."""
    try:
        fd = os.open(
            "default-mode",
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=directory,
        )
        with os.fdopen(fd, "rb") as source:
            meta = os.fstat(fd)
            return (
                stat.S_ISREG(meta.st_mode)
                and meta.st_uid == os.getuid()
                and meta.st_nlink == 1
                and not meta.st_mode & 0o077
                and source.read(6) == b"auto\n"
            )
    except OSError:
        return False


@contextmanager
def locked(path: Path) -> Iterator[Json]:
    """Serialize short state updates only. Never hold a lock across inference."""
    directory = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        require(not path.is_symlink(), "Invalid state path")
        state = read_object(path.read_bytes(), "state") if path.exists() else {}
        before = json.dumps(state)
        if state.get("inherited") or "mode" not in state:
            if profile_auto(directory):
                state.update(mode="auto", inherited=True)
            elif state.pop("inherited", False):
                state.pop("mode", None)
                state.pop("pause", None)
        if state.get("jobs"):
            from session_worker import reconcile

            reconcile(state, path.parent)
        yield state
        after = json.dumps(state)
        if before != after:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                tmp.write(after.encode())
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(tmp.name, path)
            os.fsync(directory)
    finally:
        os.close(directory)


def status(state: Json) -> Json:
    return {"mode": state.get("mode", "default"), "pause": state.get("pause", False)}


def add_outcomes(state: Json, result: Json) -> None:
    counts: dict[str, Counter[str]] = {"glm": Counter(), "local": Counter()}
    for job in state.get("jobs", {}).values():
        if job.get("category") and job["status"] == "completed":
            counts[job["mode"]][job.get("outcome", "unrated")] += 1
    total = counts["glm"] + counts["local"]
    if total or result["mode"] == "auto":
        result.update(outcomes=total, by_worker=counts)


def control(state: Json, command: str) -> Json:
    if command in (*MODES, "default"):
        state.pop("inherited", None)
        state.update(mode=command, pause=False)
    if command == "pause" and state.get("mode") in MODES:
        state["pause"] = "next"
    result = status(state)
    if command == "stats":
        add_outcomes(state, result)
        result["workers"] = state.get("totals", {})
        if "local_totals" in state or result["mode"] == "local":
            result["local"] = state.get("local_totals", {})
        result["in_flight"] = sum(
            x["status"] == "running" for x in state.get("jobs", {}).values()
        )
    return result


def prompt_command(prompt: str) -> tuple[str, str | None]:
    prompt = prompt.strip().casefold().rstrip(".!")
    if prompt.startswith("$session-mode "):
        verb = prompt.removeprefix("$session-mode ").strip()
        return (verb if verb in CONTROL else ""), None
    return COMMANDS.get(prompt, ("", None))


def hook(event: Json) -> Json:
    name = event["hook_event_name"]
    require(name in {"SessionStart", "UserPromptSubmit"}, "Unknown hook")
    prompt = event.get("prompt", "") if name == "UserPromptSubmit" else ""
    command, target = prompt_command(prompt)
    reset = name == "SessionStart" and event.get("source") in {"clear", "fork"}
    with locked(state_path(event.get("session_id"))) as state:
        if reset and not state.get("inherited"):
            if state:
                control(state, "default")
            return {}
        return hook_response(name, prompt, command, target, state)


def hook_response(
    name: str, prompt: str, command: str, target: str | None, state: Json
) -> Json:
    if prompt and not command and state.get("pause"):
        state["pause"] = "current" if state["pause"] == "next" else False
    if target and state.get("mode") not in (target, "auto"):
        command = "status"
    result = control(state, command)
    return hook_context(name, command, result)


def hook_context(name: str, command: str, result: Json) -> Json:
    if not command and result["mode"] not in MODES:
        return {}
    context = f"Codex delegation state {json.dumps(result)}. "
    if command:
        context += (
            "Session control handled. Report this state only. No worker was started."
        )
    elif result["pause"]:
        context += f"Skip {result['mode'].upper()} for this task."
    else:
        context += (
            f"Apply {GUIDE} section Session delegation before substantive work, including "
            "ordinary prompts and all skill phases. Route before loading files. "
            "Use route --edit for checked changes. Prefer session_mode.py work for eligible "
            "authorized assignments. Keep approvals, privacy and independent review in force."
        )
    return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": context}}


def operation_for(skill: str, operation: str | None) -> str:
    if skill == "prompt":
        return operation or "analysis"
    require(bool(re.fullmatch(r"[a-z0-9-]+", skill)), "Invalid skill")
    paths = list(
        (DEFAULT_REGISTRY.parents[1] / "Skills").glob(f"*/{skill}/contract.json")
    )
    require(len(paths) == 1, "Unknown skill")
    if skill == "session-mode":
        return "control"
    return operation or read_object(paths[0].read_bytes(), "contract")["operation"]


def feedback(state: Json, args: argparse.Namespace) -> Json:
    """Record the coordinator's independent disposition, not a worker verdict."""
    job = state.get("jobs", {}).get(args.receipt, {})
    require(
        job.get("category")
        and job.get("status") == "completed"
        and "outcome" not in job,
        "Expected an unrated delivery in this conversation",
    )
    if args.outcome == "accepted":
        require(args.verified, "Independent verification required")
        if "turns" in job:
            require(job.get("delivery_verified"), "Verify handoff before acceptance")
    job["outcome"] = args.outcome
    return {"recorded": args.outcome}


def auto_route(
    args: argparse.Namespace, state: Json, operation: str, decision: Json
) -> Json:
    category = f"{args.skill}/{operation}/{args.risk}"
    if args.risk == "high":
        return {"action": "hold", "reason": "High risk requires coordinator review"}
    from session_worker import rejected

    if not getattr(args, "verify", False) and rejected(state, category):
        return {"action": "hold", "reason": "Rejected category requires manual review"}
    return {**decision, "session_mode": "auto", "category": category}


def advise(
    args: argparse.Namespace, operation: str, decision: Json, state: Json
) -> Json:
    """Budget affects optional work only. Never change recipients or review requirements."""
    if work_eligible(args.skill, operation, decision):
        decision["work_eligible"] = True
    if args.edit and not decision.get("work_eligible"):
        return {"action": "hold", "reason": "No supervised edit for this phase"}
    decision["command"] = "work" if args.edit else "run"
    if decision.get("session_mode") == "auto":
        budget_advice(args, state, decision)
    return decision


def budget_advice(args: argparse.Namespace, state: Json, decision: Json) -> None:
    recent = [
        job
        for job in state.get("jobs", {}).values()
        if job.get("category") == decision["category"]
        and job["mode"] == decision["mode"]
    ][-5:]
    if args.weekly_used is not None:
        require(0 <= args.weekly_used <= 100, "Invalid weekly usage")
    decision["budget"] = "conserve" if (args.weekly_used or 0) >= 80 else "normal"
    decision["accepted"] = sum(job.get("outcome") == "accepted" for job in recent)
    if decision["budget"] == "conserve":
        decision["skip_optional_drafts"] = True


def resolve(args: argparse.Namespace, state: Json, policy: Policy) -> Json:
    mode = state.get("mode", "default")
    if any((mode not in MODES, state.get("pause"), args.override)):
        return {
            "action": "inline",
            "reason": "use caller policy without session delegation",
        }
    if args.local_only and mode == "glm":
        return {"action": "inline", "reason": "local work only"}
    operation = operation_for(args.skill, args.operation)
    local = use_spark(args, mode, operation, policy)
    decision = session_route(policy, operation, args.risk, args.signal, local=local)
    if args.local_only and decision["action"] == "escalate":
        return {"action": "hold", "reason": "local expert required"}
    if decision["action"] == "delegate":
        decision = select_worker(args, state, operation, decision, local)
        if local and decision["action"] == "delegate":
            decision = spark_route(decision, policy, args.local_only)
    return {"skill": args.skill, "operation": operation, "risk": args.risk, **decision}


def use_spark(
    args: argparse.Namespace, mode: str, operation: str, policy: Policy
) -> bool:
    if mode != "auto":
        return mode == "local"
    simple = policy.registry["session_delegation"]["auto_local"]
    return args.local_only or (args.risk == "low" and operation in simple)


def select_worker(
    args: argparse.Namespace, state: Json, operation: str, decision: Json, local: bool
) -> Json:
    if (
        args.offline
        and args.command != "prepare"
        and not getattr(args, "verify", False)
    ):
        return {"action": "hold", "reason": "Both workers require network access"}
    if state["mode"] == "auto":
        decision = auto_route(args, state, operation, decision)
        if decision["action"] == "hold":
            return decision
        decision["mode"] = "local" if local else "glm"
    if args.command == "route":
        return advise(args, operation, decision, state)
    return decision


def spark_route(decision: Json, policy: Policy, restricted: bool) -> Json:
    from session_worker import local_selection

    try:
        decision["selection"] = local_selection(home(), policy)
    except (ValueError, KeyError, TypeError, RecursionError, OSError):
        return {"action": "hold", "reason": "Invalid or unavailable Spark catalog"}
    decision["mode"] = "local"
    if restricted:
        decision["local_only"] = True
    return decision


def parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in (*CONTROL, "hook"):
        sub = commands.add_parser(name, allow_abbrev=False)
        if name in ("default", "pause"):
            sub.add_argument("--if-mode", choices=MODES)
    outcome = commands.add_parser("feedback", allow_abbrev=False)
    outcome.add_argument("receipt")
    outcome.add_argument("outcome", choices=("accepted", "rejected"))
    outcome.add_argument("--verified", action="store_true")
    monitor = commands.add_parser("monitor", allow_abbrev=False)
    monitor.add_argument("--compare", action="store_true")
    for name in ("route", "run", "work", "prepare"):
        sub = commands.add_parser(name, allow_abbrev=False)
        sub.add_argument("--skill", default="prompt")
        sub.add_argument("--operation")
        sub.add_argument("--risk", choices=["low", "medium", "high"], default="low")
        sub.add_argument("--signal")
        sub.add_argument("--local-only", action="store_true")
        sub.add_argument("--override", action="store_true")
        sub.add_argument("--offline", action="store_true")
        if name == "route":
            sub.add_argument("--edit", action="store_true")
            sub.add_argument("--weekly-used", type=float)
        if name in ("run", "work"):
            destinations = sub.add_mutually_exclusive_group()
            destinations.add_argument("--allow-zai", action="store_true")
            destinations.add_argument("--allow-local", action="store_true")
            sub.add_argument("--retry", action="store_true")
        if name != "route":
            sub.add_argument(
                "--data",
                choices=["public", "synthetic", "private"],
                required=name == "prepare",
            )
            sub.add_argument("--private-approved", action="store_true")
        if name in ("work", "prepare"):
            sub.add_argument("--manifest", required=True)
        if name == "work":
            sub.add_argument("--verify", action="store_true")
    return parser.parse_args()


def direct_control(args: argparse.Namespace, state: Json) -> Json:
    target = getattr(args, "if_mode", None)
    if target and state.get("mode") not in (target, "auto"):
        return status(state)
    if args.command == "pause":
        # Without a hook there is no turn boundary to expire persistent state.
        return {**status(state), "override_next_task": True}
    return control(state, args.command)


def execute(args: argparse.Namespace) -> Json:
    require(not os.environ.get("GLM_SESSION_WORKER"), "Worker recursion is forbidden")
    if args.command == "hook":
        return hook(read_object(sys.stdin.buffer.read(), "hook"))
    thread = os.getenv("CODEX_THREAD_ID") or os.getenv("CODEX_SESSION_ID")
    if args.command == "monitor":
        import session_monitor

        if args.compare:
            return session_monitor.compare(sys.stdin.buffer)
        return session_monitor.snapshot(home(resolve=False), thread)
    path = state_path(thread)
    if args.command in (*CONTROL, "feedback"):
        with locked(path) as state:
            if args.command == "feedback":
                return feedback(state, args)
            return direct_control(args, state)
    raw = DEFAULT_REGISTRY.read_bytes()
    policy = Policy(read_object(raw, "registry"), hashlib.sha256(raw).hexdigest())
    validate_policy(policy)
    with locked(path) as state:
        route = resolve(args, state, policy)
    if args.command == "route":
        return route
    return dispatch(args, route, policy, path)


def dispatch(args: argparse.Namespace, route: Json, policy: Policy, path: Path) -> Json:
    if route["action"] == "hold":
        return route
    require(route["action"] == "delegate", "No worker route for this operation")
    local = route.get("mode") == "local"
    require(
        (args.data == "private") == args.private_approved,
        "Private data requires explicit approval for the selected provider",
    )
    if args.command == "prepare":
        from session_work import prepare

        require(
            work_eligible(args.skill, route["operation"], route),
            "Ineligible preparation",
        )
        try:
            return prepare(args, route, policy)
        except (
            ValueError,
            KeyError,
            TypeError,
            RecursionError,
            OSError,
            subprocess.SubprocessError,
        ):
            return {
                "action": "hold",
                "reason": "Invalid or unavailable preparation scope",
            }
    verifying = getattr(args, "verify", False)
    allowed = args.allow_local if local else args.allow_zai
    offline = verifying and not any((args.allow_local, args.allow_zai))
    require(
        (offline or allowed) and args.data,
        "Matching destination and data class required",
    )
    if args.command == "work":
        require(work_eligible(args.skill, route["operation"], route), "Ineligible work")
        from session_work import work

        return work(home(), lambda: locked(path), route, policy, args)
    from session_worker import run

    return run(home(), lambda: locked(path), route, policy, args.retry)


if __name__ == "__main__":
    try:
        args = parse()
        if args.command == "work":
            # Run the same child cleanup for controller termination and Ctrl-C.
            signal.signal(signal.SIGTERM, signal.default_int_handler)
        result = execute(args)
    except (OSError, ValueError, TypeError, KeyError) as error:
        # Never echo provider output, raw prompts, or local identifiers on failure.
        reason = (
            str(error)
            if type(error) is ValueError
            else "Invalid or unavailable session input"
        )
        print(json.dumps({"action": "hold", "reason": reason}))
        sys.exit(2)
    print(json.dumps(result, ensure_ascii=False))
    blocked = result.get("action") == "hold"
    escalated = args.command == "work" and result.get("action") == "escalate"
    sys.exit(2 if blocked or escalated else 0)
