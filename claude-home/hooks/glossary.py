#!/usr/bin/env python3
"""Claude advisory glossary hooks and compatibility entry for copied Git hooks."""

import json
import sys
from pathlib import Path

# Compatibility profiles link this file or its parent to the source checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared"))
from glossary_check import (  # noqa: E402
    forbidden_latin_forms as forbidden_latin_forms,
    form_regex,
    load_glossary,
    log_record,
    project_root,
    run_staged,
    scan_text,
)

SECTION_MAX_LINES = 200
MEMO_MAX_CHARS = 8_000


def emit(event, context):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": context}}, ensure_ascii=False))


def memo_context(glossary, prompt):
    """The text a memo sends: the whole section, else the groups the prompt touches, else a pointer."""
    section = "\n".join(glossary.lines)
    if not glossary.pointed and len(glossary.lines) <= SECTION_MAX_LINES and len(section) <= MEMO_MAX_CHARS:
        return f"Project glossary from {glossary.path} (the only copy); use only the canonical terms in this answer:\n\n{section}"
    picked, total = [], 0
    for group in glossary.groups:
        if any(form_regex(term).search(prompt) for term in (group.canonical, *group.forms)):
            total += len(group.line) + 1
            if total > MEMO_MAX_CHARS:
                break
            picked.append(group.line)
    if picked:
        return (
            f"Project glossary {glossary.path}: {len(picked)} of {len(glossary.groups)} groups touched by this prompt "
            "(the file has the rest); use only the canonical terms:\n\n" + "\n".join(picked)
        )
    return (
        f"Project glossary: {glossary.path}, {len(glossary.groups)} groups, {len(glossary.lines)} lines. "
        "Read it before naming a thing; use only its canonical terms in this answer."
    )


def read_event():
    """The hook input: a JSON object, else None."""
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def run_memo(data):
    glossary = load_glossary(project_root(data.get("cwd") or ""))
    if glossary:
        emit("UserPromptSubmit", memo_context(glossary, data.get("prompt") or ""))
    return 0


def stop_context(glossary, findings):
    """The one-line correction request for the distinct forbidden forms of the last message."""
    forms = {}
    for finding in findings:
        forms.setdefault(finding.form, finding.canonical)
    listed = ", ".join(f"«{form}» → «{canonical}»" for form, canonical in forms.items())
    return (
        f"GLOSSARY {glossary.path}: these forms in your last message are forbidden synonyms of the project glossary: {listed}.\n\n"
        "The user has ALREADY READ that message. Do NOT repeat, rewrite or quote it; no paragraphs, no apology. "
        "Reply with exactly one line per form and nothing else:\n"
        "  Поправка к термину: «<form>» → «<canonical>»\n"
        "See ~/.claude/CLAUDE.md -> 'Explanation Protocol'."
    )


def run_stop(data):
    glossary = None if data.get("stop_hook_active") else load_glossary(project_root(data.get("cwd") or ""))
    findings = scan_text(data.get("last_assistant_message") or "", glossary) if glossary else []
    if findings:
        log_record({"cwd": data.get("cwd") or "", "mode": "stop", "glossary": glossary.path, "findings": [[f.form, f.canonical] for f in findings]})
        emit("Stop", stop_context(glossary, findings))
    return 0


HOOKS = {"memo": run_memo, "stop": run_stop}


def main(argv):
    mode = argv[1] if len(argv) > 1 else ""
    if mode == "--staged":
        return run_staged()
    if mode not in HOOKS:
        print("usage: glossary.py memo | stop | --staged", file=sys.stderr)
        return 2
    try:
        data = read_event()
        return HOOKS[mode](data) if data is not None else 0
    except Exception as exc:  # advisory hooks never fail a turn; the journal keeps the cause
        log_record({"mode": mode, "error": f"{type(exc).__name__}: {exc}"})
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
