---
name: v-prepare-materials
description: >-
  Use when the user asks to prepare application materials for one specific vacancy in ML_CAREER_2026 — a CV tailored to the owner's legends, a cover letter, or references — as new draft artifacts. Distinct from drafting a short reply to a recruiter (a message, not a document), from ingesting a new vacancy into the master, and from updating vacancy records; those belong to their own functions.
---

# v-prepare-materials

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Prepare application materials for one specific vacancy: a CV tailored to the owner's legends, a cover letter, or references. Every output is a new **draft** artifact; this skill never sends anything.

## Inputs

- Target vacancy: an ID or title matching exactly one entry in the vacancy master.
- Material kind: CV, cover letter, or references (one or more).
- Anything the owner supplied for this vacancy (job text, recruiter requirements).

If the vacancy matches zero or several master entries, stop and ask; do not guess.

## Context (read first, every invocation)

1. Locate the current ML_CAREER_2026 working tree and read its `AGENTS.md`. It is the shared authority: file layout, raw/outbox separation, naming, commit and worktree rules, glossary. Follow it; this skill does not restate it.
2. Read the vacancy master entry for the target vacancy.
3. Read the legends file(s) named by `AGENTS.md` — the owner's canonical positioning statements that a tailored CV must trace back to.
4. Inventory existing artifacts for this vacancy and identify which were actually sent. Sent artifacts are frozen: never edit, rename, or overwrite them.

## Raw / outbox separation

- Raw sources (recruiter messages, master data, legends) are read-only here.
- New materials go only to the output location `AGENTS.md` designates for prepared materials; any file write uses the project's verified isolated Git worktree.
- Verify before writing: create a file only if it does not exist; edit only after reading current content.

## Procedure

1. Confirm the material kind and target vacancy against the master entry; state both back.
2. For a CV: build it from the legends and verified owner-provided facts only. Every claim traces to a legend line or a source artifact; when quoting or citing a source, keep the exact source line (or timecode, for recorded material) and its ownership (who said or provided it). No invented achievements, employers, or metrics.
3. For a cover letter: tie it to the vacancy's stated requirements from the master entry; same traceability rules as the CV.
4. For references: list only references the owner explicitly provided, with the details given; never construct contacts.
5. Designation: mark every produced file as a draft per the project convention in `AGENTS.md`. Never label a file sent. If a previously sent version exists, keep it byte-for-byte intact and place the new draft beside it.
6. Report only writes that actually happened, confirmed by listing the resulting files with absolute paths. A dry run or inspection step writes nothing and sends nothing — never claim otherwise.

## Boundaries

- Drafting a short reply to a recruiter (a message in a chat or email thread) is NOT this function. If the request is a short reply, stop and say it belongs to the reply-drafting function.
- No external sending, no consent requests, no account mutations (no job-board profile edits or logins).
- If the legends file, the master entry, or an existing sent artifact cannot be found or is ambiguous, stop and ask the owner.

## Outputs

- List of created/modified files with absolute paths and their draft designation.
- What was tailored, and which legend line or source line each key claim traces to.
- Open questions for the owner (missing references, unverified claims).

## Caller vs direct execution

- **Called from `v-update-all`:** if this step changed data, return changed sources (files touched), master dependencies (which master entries the materials rely on), and open issues, so the orchestrator can perform one final synchronization.
- **Executed directly:** complete the affected project updates yourself — apply the changes in the project worktree and finish per the project's conventions in `AGENTS.md` — before reporting.
