---
name: v-set-status
description: >-
  Use when the session is in ML_CAREER_2026 and a dated change, pause, resume, or close must be recorded for exactly one existing vacancy; resolves that vacancy across all profiles before writing. Skip new offers and unconfirmed status inferred from silence or a scheduled call.
---

# v-set-status

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Resolve exactly one existing vacancy across all profiles before changing anything: search each profile's vacancy files for the single one the user names or the evidence points to. Zero matches or several matches mean stop and ask; never pick a candidate.

Authority and writes. Treat the active project's `AGENTS.md` as the shared authority for terminology, file layout, and conflict resolution; when sources disagree, follow what `AGENTS.md` prescribes. Perform all writes in a verified separate worktree, confirming the worktree path before editing.

Status changes. Apply a dated change, pause, resume, or close only on the basis of a confirmed event or the user's explicit decision. A non-answer (no reply) alone, or a scheduled interview that merely passed, never implies rejection, closure, or a completed call; record them as what happened and nothing more.

Evidence and records. Preserve primary evidence: exact quotes and their dates, appended to the record. Never overwrite past entries; history belongs in §12 of the vacancy master, and the current status in §9.

Finishing. For a direct operation, state the next step and run exactly one downstream sync. When invoked in caller mode, defer the derived sync to the caller.

Constraints. Do not depend on legacy skill names. Do not require the user to name a prior pause. Do not invent flags. Do not send any message.
