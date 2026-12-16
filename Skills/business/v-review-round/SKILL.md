---
name: v-review-round
description: >-
  Use when scoped to ML_CAREER_2026 and asked to review one completed interview round for a vacancy using an existing transcript, recording, or written feedback. Skip preparation for a future interview and comparison across rounds.
---

# v-review-round

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Review one completed round in a single vacancy profile. The scope may be a recorded summary, written feedback, or an existing transcript; the goal is to extract verified evidence, not to create a call that did not occur.

## Start

Read the active `AGENTS.md` first. Resolve the vacancy and round across all profiles, then identify the round by the profile's vacancy identifier and round number. Do not infer which profile owns the round from a similar title alone. Confirm the scope before editing anything.

## Evidence and sources

Use an existing verified transcript when present. Apply the [Inline procedure: transcribe the confirmed recording](../v-transcribe/SKILL.md) only when a recording is confirmed for the same vacancy and round and its transcript is missing; do not use it for unrelated audio or as a general fallback. If no matching transcript exists, work from verified written feedback or the existing recording summary and state that limitation.

Separate these categories explicitly:

1. **Employer request**: what the employer asked, proposed, or required.
2. **Candidate factual answer**: what the candidate actually said or provided, without adding interpretation.
3. **Advice**: recommendations, coaching, or suggested improvements.
4. **Feedback**: evaluation of the candidate's performance or communication.
5. **Agreements**: commitments, next steps, and agreed follow-up.

Cite the source for each category, such as the transcript file and timecode, feedback document section, or meeting record. When a source is unavailable, mark the claim as unverified rather than filling the gap from context.

## Exclusions

Never infer that a call happened from an expired invitation, a calendar entry, or a reminder. An invitation may show intent, availability, or scheduling, but it does not prove participation. Require a transcript, recording summary, written feedback, or another explicit record before treating a round as completed.

## Update boundary

Use the [vacancy action check](../../../claude-home/codex-qwen.md#confirm-a-vacancy-action) before a write, after confirming the role, evidence and any required alert.

Apply the [Inline procedure: update the resolved vacancy](../v-update/SKILL.md) only for changes confirmed by the selected evidence and within the approved update scope. Do not copy advice into factual-answer fields, do not turn feedback into an agreement, and do not add next-round material that the evidence does not support. Retrieve a missing description only within an independently authorized description update for the same vacancy. Retain relevant §10 next-round materials when they are confirmed by the source and belong to the current round review.

## Worktree and sync

Use a verified isolated worktree for the review. In direct mode, sync only the affected paths. When using `v-update-all`, return stable changed paths and open issues so the final synchronization happens once. Do not send messages, emails, invitations, or external updates, and do not duplicate existing records.
