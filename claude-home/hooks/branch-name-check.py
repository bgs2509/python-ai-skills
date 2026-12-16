"""Compatibility entry point for the legacy PreToolUse hooks."""

import datetime
import json
import os
import runpy
import sys
from pathlib import Path


def record_block(hook: str, kind: str) -> None:
    """Keep the legacy aggregate journal free of command and argument values."""
    path = Path.home() / ".claude" / "hook-stats" / "blocks.jsonl"
    record = {
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "hook": hook,
        "cwd": os.getcwd(),
        "kind": kind,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as journal:
            journal.write(json.dumps(record) + "\n")
    except OSError:
        pass


if __name__ == "__main__":
    guard = runpy.run_path(str(Path(__file__).resolve().parents[2] / "shared" / "git_guard.py"))
    legacy = "verify" if sys.argv[1:] == ["--no-verify"] else "branch"
    sys.exit(guard["main"](legacy, record_block))
