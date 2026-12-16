#!/usr/bin/env bash
# Legacy PreToolUse entry point. The shared guard owns branch naming policy.
exec /usr/bin/env python3 -I "$(dirname "$0")/branch-name-check.py"
