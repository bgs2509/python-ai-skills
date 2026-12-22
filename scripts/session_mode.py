"""Codex thread preferences and dispatch for authorized worker assignments."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
from collections.abc import Iterator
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
MODES = ("glm", "local")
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


@contextmanager
def locked(path: Path) -> Iterator[Json]:
    """Serialize short state updates only. Never hold a lock across inference."""
    directory = os.open(path.parent, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        require(not path.is_symlink(), "Invalid state path")
        state = read_object(path.read_bytes(), "state") if path.exists() else {}
        before = json.dumps(state)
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


def control(state: Json, command: str) -> Json:
    if command in (*MODES, "default"):
        state.update(mode=command, pause=False)
    if command == "pause" and state.get("mode") in MODES:
        state["pause"] = "next"
    result = status(state)
    if command == "stats":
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
    if name == "SessionStart" and event.get("source") in {"clear", "fork"}:
        with locked(state_path(event.get("session_id"))) as state:
            if state:
                control(state, "default")
        return {}
    with locked(state_path(event.get("session_id"))) as state:
        if prompt and not command and state.get("pause"):
            state["pause"] = "current" if state["pause"] == "next" else False
        if target and target != state.get("mode"):
            command = "status"
        result = control(state, command)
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
            "ordinary prompts and do-feature. Prefer session_mode.py work for eligible "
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


def resolve(args: argparse.Namespace, state: Json, policy: Policy) -> Json:
    mode = state.get("mode")
    if mode not in MODES or state.get("pause") or args.override:
        return {
            "action": "inline",
            "reason": "use caller policy without session delegation",
        }
    if args.local_only and mode != "local":
        return {"action": "inline", "reason": "local work only"}
    operation = operation_for(args.skill, args.operation)
    decision = session_route(
        policy, operation, args.risk, args.signal, local=mode == "local"
    )
    if args.local_only and decision["action"] == "escalate":
        return {"action": "hold", "reason": "local expert required"}
    if mode == "local" and decision["action"] == "delegate":
        from session_worker import local_selection

        try:
            decision["selection"] = local_selection(home(), policy)
        except (ValueError, KeyError, TypeError, RecursionError, OSError):
            return {"action": "hold", "reason": "Invalid or unavailable Spark catalog"}
        decision["mode"] = mode
        if args.local_only:
            decision["local_only"] = True
    if args.command == "route" and work_eligible(args.skill, operation, decision):
        decision["work_eligible"] = True
    return {"skill": args.skill, "operation": operation, "risk": args.risk, **decision}


def parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in (*CONTROL, "hook"):
        sub = commands.add_parser(name, allow_abbrev=False)
        if name in ("default", "pause"):
            sub.add_argument("--if-mode", choices=MODES)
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
        if name in ("run", "work"):
            destinations = sub.add_mutually_exclusive_group()
            destinations.add_argument("--allow-zai", action="store_true")
            destinations.add_argument("--allow-local", action="store_true")
            sub.add_argument("--data", choices=["public", "synthetic", "private"])
            sub.add_argument("--private-approved", action="store_true")
            sub.add_argument("--retry", action="store_true")
        if name == "prepare":
            sub.add_argument("--data", choices=["public", "synthetic"], required=True)
        if name in ("work", "prepare"):
            sub.add_argument("--manifest", required=True)
        if name == "work":
            sub.add_argument("--verify", action="store_true")
    return parser.parse_args()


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
    if args.command in CONTROL:
        with locked(path) as state:
            target = getattr(args, "if_mode", None)
            if target and target != state.get("mode"):
                return status(state)
            if args.command == "pause":
                # Without a hook there is no turn boundary to expire persistent state.
                return {**status(state), "override_next_task": True}
            return control(state, args.command)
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
    if args.command == "prepare":
        from session_work import prepare

        require(
            local and work_eligible(args.skill, route["operation"], route),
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
    verifying = args.command == "work" and args.verify
    allowed = args.allow_local if local else args.allow_zai
    require(
        (verifying or allowed) and args.data,
        "Matching destination and data class required",
    )
    require(
        args.data != "private" or (not local and args.private_approved),
        "Private data denied or missing approval",
    )
    if args.command == "work":
        require(work_eligible(args.skill, route["operation"], route), "Ineligible work")
        require(
            args.data != "private" and not args.private_approved, "Private work denied"
        )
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
