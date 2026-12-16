#!/usr/bin/env python3
"""Hold an exclusive audit-loop lock for the lifetime of an owned process."""

import fcntl
import os
import sys
from pathlib import Path

AUDIT_DIRECTORY = Path("docs/audit-loop")


def main() -> int:
    if sys.argv[1:] != ["hold"]:
        print("usage: lock.py hold", file=sys.stderr)
        return 2

    AUDIT_DIRECTORY.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(AUDIT_DIRECTORY, os.O_RDONLY | os.O_DIRECTORY)
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("ERROR: audit-loop already running in this checkout", file=sys.stderr)
            return 2
        print("ok", flush=True)
        sys.stdin.read(1)
        return 0
    finally:
        os.close(descriptor)


if __name__ == "__main__":
    sys.exit(main())
