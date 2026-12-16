"""User-level Beads fallback for a separately verified Codex project registration."""

import hashlib
import json
import os
import sys
import tomllib
from pathlib import Path


def project_delivers(project: Path, digest: str, trusted_hash: str) -> bool:
    """Suppress only the exact, approved project handler in this profile."""
    cwd = Path.cwd()
    if not project.is_absolute() or not cwd.is_relative_to(project):
        return False
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    config = tomllib.loads((home / "config.toml").read_text())
    markers = config.get("project_root_markers", [".git"])
    if not isinstance(markers, list) or not all(
        isinstance(name, str) and name and name == Path(name).name and name != ".."
        for name in markers
    ):
        return False
    # A nested Beads database alone does not start a new Codex project.
    if cwd != project and not any((project / marker).exists() for marker in markers):
        return False
    while cwd != project:
        if any((cwd / marker).exists() for marker in markers):
            return False
        cwd = cwd.parent
    hooks = project / ".codex/hooks.json"
    raw = hooks.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        return False
    group = json.loads(raw)["hooks"]["SessionStart"][0]
    handler = group["hooks"][0]
    if (
        handler["type"] != "command"
        or handler["command"] != "bd codex-hook SessionStart"
        or group["matcher"] != "startup|resume|clear"
    ):
        return False
    local = tomllib.loads((hooks.parent / "config.toml").read_text())
    key = f"{hooks}:session_start:0:0"
    state = config["hooks"]["state"][key]
    return (
        local["features"]["hooks"] is True
        and config["projects"][str(project)]["trust_level"] == "trusted"
        and state.get("enabled", True) is True
        and state["trusted_hash"] == trusted_hash
    )


def main() -> None:
    if len(sys.argv) == 4:
        try:
            if project_delivers(Path(sys.argv[1]), sys.argv[2], sys.argv[3]):
                return
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
            # Missing or changed evidence must preserve the original user hook.
            pass
    os.execvp("bd", ["bd", "prime", "--hook-json"])


if __name__ == "__main__":
    main()
