---
name: v-update
description: >-
  Use when scoped to ML_CAREER_2026 and the user brings new evidence about an existing vacancy, including a recruiter message, a rescheduled call, a corrected description, or evidence of changed status. An explicit standalone request to record only a dated change of status uses v-set-status. New roles are never handled here; route them to v-intake. Skips legends, résumé and LinkedIn profiles.
---

# v-update

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

## Scope
Session is in ML_CAREER_2026 and the input is new evidence about an **existing** vacancy. A new role is never processed here: route it to `v-intake`.

## Resolve one target
1. Resolve **exactly one** requisition and **exactly one** profile according to the active project's `AGENTS.md`.
2. Identify the role beyond company + title: use the requisition identity and role details defined in `AGENTS.md` (team, level, recruiter thread).
3. When evidence introduces or changes a recruiter, employer or company represented by the recruiter, apply [Cross-profile overlap alert](../v-intake/SKILL.md#cross-profile-overlap-alert) before writing. Retain the alert in the caller handoff.
4. Ambiguous match → stop before any write and ask.

Before applying confirmed changes, use the [vacancy action check](../../../claude-home/codex-qwen.md#confirm-a-vacancy-action) for the resolved placement and any displayed overlap.

## Source precedence
- Never invent precedence. Defer to `AGENTS.md` → «Приоритет источников при расхождении сведений о вакансии».
- Hiring manager and direct recruiters rank ahead of the public listing.
- Compare dates within the same level of precedence. Keep the conflicting source and its date.
- Preserve conflicts: keep both values with their sources instead of overwriting one.

## Reschedule rule
When a call moves, both the old and the new date/time are **scheduled times**. Neither proves the call happened. Record both; never mark the call as completed on a reschedule.

## Evidence handling
1. Save the exact incoming material unchanged into `raw/` once confirmed.
2. Link facts and the next action chronologically in the vacancy master.
3. Missing or incomplete description → apply the [Inline procedure: retrieve the exact description](../v-fetch-description/SKILL.md) within the inherited scope; repeat the open-JD alert until the full original text is retrieved.
4. Repeated evidence is idempotent: the same input twice must not create duplicate records.
5. Ambiguous placement (which file or section a fact belongs to) → stop before any write.

## Confirmed outgoing material

A confirmed outgoing email is not incoming evidence; it is sent evidence and must be handled as such. Archive the actually sent message together with the original attachment bytes in the determined vacancy's outbox/ directory, using the original evidence or the sent export as the source. Record the send date, the channel, and the exact file links in master §8.4. A draft stays a draft and is never archived or counted as sent. Deduplicate against existing vacancy records by Message-ID or by exact evidence match. This supplement to the incoming raw handling makes no other changes: no external sending, no new vacancy folder, and no extra derived rebuilds in the caller batch.

## Workspace and sync
- Work in a verified isolated worktree.
- Direct mode: complete only the affected project sync.
- Caller mode: apply the confirmed writes, then defer one rebuild.

## Hard limits
- Do not send anything externally.
- Do not create a new vacancy folder. Use the existing vacancy's evidence directories and master according to AGENTS.md.
