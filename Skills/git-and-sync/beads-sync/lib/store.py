"""Read the selected Beads store and identify its configured Dolt remotes."""

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from urllib.parse import urlsplit


class StoreHold(Exception):
    """The Beads store or the configured remote needs verification."""


def checkout_root(path: str) -> Path:
    root = Path(path).resolve(strict=True)
    redirects = subprocess.check_output(
        ["git", "rev-parse", "--local-env-vars"], text=True
    ).splitlines()
    env = {name: value for name, value in os.environ.items() if name not in redirects}
    observed = subprocess.check_output(
        ["git", "--no-optional-locks", "rev-parse", "--show-toplevel"],
        cwd=root,
        env=env,
        text=True,
        stderr=subprocess.PIPE,
    ).removesuffix("\n")
    if str(root) != observed:
        raise StoreHold("Select the exact checkout root")
    return root


def bd_json(root: Path, *command: str):
    result = subprocess.run(
        ["bd", "-C", str(root), "--readonly", "--sandbox", *command, "--json"],
        capture_output=True,
        check=False,
        timeout=30,
    )
    label = " ".join(command)
    if result.returncode:
        raise StoreHold(f"Beads {label} unavailable (exit {result.returncode})")
    response = json.loads(result.stdout)
    if command != ("dolt", "remote", "list") and (
        not isinstance(response, dict)
        or response.get("schema_version") != 1
        or response.get("error")
    ):
        raise StoreHold(f"Unrecognized Beads {label} evidence")
    return response


def remotes_for(root: Path) -> list[dict]:
    remotes = bd_json(root, "dolt", "remote", "list")
    if not isinstance(remotes, list):
        raise StoreHold("Unrecognized Dolt remote list")
    names = set()
    result = []
    for row in remotes:
        name, url = row["name"], row["url"]
        if (
            not isinstance(name, str)
            or not name
            or name in names
            or not isinstance(url, str)
            or not url
        ):
            raise StoreHold("A configured Dolt remote lacks a unique name or URL")
        names.add(name)
        parsed = urlsplit(url)
        result.append(
            {
                "name": name,
                "host": parsed.hostname,
                "url_sha256": hashlib.sha256(url.encode()).hexdigest(),
            }
        )
    return sorted(result, key=lambda row: row["name"])


def inspect_store(path: str, expected_store: str | None) -> dict:
    root = checkout_root(path)
    expected = (
        Path(expected_store).resolve(strict=True) if expected_store else root / ".beads"
    )
    location = bd_json(root, "where")
    if Path(location["path"]).resolve() != expected:
        raise StoreHold(
            "Beads resolved to a different store; verify the redirect or override"
        )
    config = bd_json(root, "dolt", "show")
    if config.get("backend") != "dolt" or not config.get("database"):
        raise StoreHold("Beads did not confirm a supported Dolt database")
    engine = bd_json(root, "dolt", "status")
    mode = engine.get("mode")
    if mode == "embedded":
        reachable = (
            config.get("embedded") is True and engine.get("data_dir_exists") is True
        )
    elif mode in {"server", "proxied-server"}:
        reachable = (
            config.get("embedded") is False and engine.get("server_running") is True
        )
    else:
        raise StoreHold("Unrecognized Dolt engine mode")
    if (
        not reachable
        or not engine.get("data_dir")
        or engine["data_dir"] != config.get("data_dir")
    ):
        raise StoreHold(
            "Dolt engine, reachability or data-directory evidence is unverified"
        )
    remotes = remotes_for(root)
    return {
        "status": "ready" if remotes else "hold",
        **({} if remotes else {"reason": "No configured Dolt remote"}),
        "root": str(root),
        "store": str(expected),
        "database_path": location["database_path"],
        "database": config["database"],
        "data_dir": engine["data_dir"],
        "mode": mode,
        "remotes": remotes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument(
        "--store", help="explicitly approved redirected Beads directory"
    )
    args = parser.parse_args()
    try:
        report = inspect_store(args.root, args.store)
    except StoreHold as error:
        print(json.dumps({"status": "hold", "reason": str(error)}))
        return 2
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        print(
            json.dumps(
                {
                    "status": "hold",
                    "reason": "Git or Beads diagnostics unavailable or malformed",
                }
            )
        )
        return 2
    print(json.dumps(report))
    return 0 if report["status"] == "ready" else 2


if __name__ == "__main__":
    raise SystemExit(main())
