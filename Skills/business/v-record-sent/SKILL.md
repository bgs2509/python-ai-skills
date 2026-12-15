---
name: v-record-sent
description: >-
  Use when the user provides evidence that a vacancy reply in ML_CAREER_2026 was already sent and the sent message must be recorded: the exact body and attachment bytes go to the vacancy outbox/, and §8.4 gets date, channel, and links only. Never sends, never converts drafts.
---

# v-record-sent

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Record a sent vacancy reply in ML_CAREER_2026. This skill only records evidence of a message that was already sent; it never sends anything.

## Preconditions

1. Read the current `AGENTS.md` at runtime and verify the session runs inside the isolated ML_CAREER_2026 project worktree; stop and report if it does not.
2. Never send, reply, or forward any message, and never convert a pending draft into a sent record — recording happens only on user-supplied evidence of an actual send.
3. Keep all external channels untouched: no external sending or reply without explicit user permission.

## Steps

1. Collect the evidence: the sent message text, its attachments, and the send date/channel stated by the user.
2. Locate the vacancy master and the vacancy's `outbox/` directory.
3. Establish idempotency identity from Message-ID, send time, or content hash when available; if an identical sent record already exists, stop and report it instead of duplicating.
4. Write the exact sent body and the actual attachment bytes into the vacancy `outbox/` (preserving original filenames). Message content and attachments never go into the master.
5. Update §8.4 of the master with the send date, the channel, and explicit links to those outbox files only — no body text, no bytes.
6. Never overwrite a prior sent file: if the target filename exists, stop and ask the user.

## Validation

- Re-read §8.4: date and channel present, every link resolves to an existing file in `outbox/`.
- Confirm the pending draft is still pending and no previously sent file was modified.
- Confirm the master contains no message body and no attachment bytes.

## Modes

- Direct mode: perform the updates through the project's sanctioned update path only.
- **Invoked from `v-update-all`:** if this function changed data, return the changed sources, the master dependencies touched, and any open issues to the caller for **one** final synchronization. Do not run a separate sync of your own; the caller owns the single final synchronization pass.
