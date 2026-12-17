#!/usr/bin/python3 -I
"""Start only a previously installed Spark acceptance desktop. Never issues grants."""

import hashlib
import json
import os
from pathlib import Path
import stat
import sys


def main(root, args):
    if args not in ([], ["--acceptance-ui-pipe"]):
        raise ValueError("unexpected desktop arguments")
    if args and not all(stat.S_ISFIFO(os.fstat(fd).st_mode) for fd in (3, 4)):
        raise ValueError("acceptance observation requires inherited pipes")
    if root != root.resolve(strict=True):
        raise ValueError("profile must be canonical")
    for name in ("", "bin", "roles", "workspaces", "grants", "home", "desktop", "run"):
        p = root / name
        s = p.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o077:
            raise ValueError("private directory required")
    pins = {}
    files = [
        "pins.json",
        "start",
        "bin/pi",
        "bin/pi_isolated_launch.py",
        "policy.json",
        "instructions.md",
    ]
    for name in files:
        with os.fdopen(
            os.open(root / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
        ) as f:
            s = os.fstat(f.fileno())
            mode = (
                0o500
                if name in ("start", "bin/pi", "bin/pi_orca_transport.py")
                else 0o400
            )
            if (
                not stat.S_ISREG(s.st_mode)
                or s.st_uid != os.getuid()
                or stat.S_IMODE(s.st_mode) != mode
            ):
                raise ValueError("unsafe launcher installation")
            if name == "pins.json":
                pins = json.load(f)
            elif pins.get(name) != hashlib.file_digest(f, "sha256").hexdigest():
                raise ValueError("installation pin mismatch")
            if name == "policy.json":
                f.seek(0)
                if json.load(f).get("hostTransport") is True:
                    control = (root / "control").lstat()
                    if (
                        not stat.S_ISDIR(control.st_mode)
                        or control.st_uid != os.getuid()
                        or control.st_mode & 0o077
                    ):
                        raise ValueError("unsafe host control directory")
                    files.extend(
                        (
                            "bin/pi_orca_transport.py",
                            "bin/pi_revision_packet.py",
                            "bin/pi_handoff_protocol.py",
                        )
                    )
    env = {
        "HOME": str(root / "home"),
        "PATH": f"{root}/bin:/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "SHELL": "/bin/bash",
        "ORCA_INSTANCE_ID": root.name,
        "ORCA_USER_DATA_PATH": str(root / "desktop"),
        "XDG_RUNTIME_DIR": str(root / "run"),
        "XDG_CONFIG_HOME": str(root / "home/.config"),
        "XDG_CACHE_HOME": str(root / "home/.cache"),
        "XDG_DATA_HOME": str(root / "home/.local/share"),
    }
    os.umask(0o077)
    os.chdir(env["HOME"])
    os.execve(
        "/usr/bin/xvfb-run",
        [
            "xvfb-run",
            "-a",
            "/opt/Orca/orca-ide",
            f"--user-data-dir={root}/desktop",
            "--disable-gpu",
            *(["--remote-debugging-pipe"] if args else []),
        ],
        env,
    )


if __name__ == "__main__":
    try:
        main(Path(__file__).resolve().parent, sys.argv[1:])
    except (OSError, ValueError) as exc:
        sys.exit("Orca startup refused: " + str(exc))
