---
name: v-draft-reply
description: >-
  Use when the session is in ML_CAREER_2026 and the user asks to draft an answer to a recruiter for one existing vacancy. Covers composing the draft only — not sending, not intake, not a full vacancy update.
---

# Draft a Reply to a Recruiter (v-draft-reply)

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

**Trigger:** the user asks to draft an answer to a recruiter about one existing vacancy in ML_CAREER_2026. Do not trigger for new vacancies (that is `v-intake`), for sending messages, or for a full vacancy update unless the user asks.

## Steps

1. **Read the project `AGENTS.md`** first and follow its rules for this project.
2. **Confirm the vacancy identity:** resolve the single existing vacancy the reply concerns (by its master record or an unambiguous reference from the user). If more than one vacancy could match, ask instead of guessing.
3. **Check both profiles** against the contact log and records. Apply [Cross-profile overlap alert](../v-intake/SKILL.md#cross-profile-overlap-alert) before composing the draft. Verify that the vacancy project is in its isolated worktree before writing anything.
4. **Compose the draft using only approved sources:** role facts and the owner's approved legends. Every factual claim in the draft (dates, numbers, technologies, experience) must trace to these sources.
5. **Check duplicates:** check for a draft for the same source message and material; do not overwrite an accepted or sent draft.
6. **Write one marked draft** into `outbox/` (one file, marked as a draft). Do not send anything and do not change any `sent` status or marker.
7. **Preserve unrelated accepted changes:** touch only the new draft file; never revert or rewrite other accepted drafts or records.
8. **Update references if the project requires:** if the project's convention requires refreshing the master record or derived files affected by adding a draft (for example an index or status field), apply exactly that minimal update — but do not run a full vacancy update unless the user asks for one.

## Unknowns

If any detail needed for the reply is unknown (a fact not present in role facts or legends, an ambiguous request, an unverifiable claim): **ask the user, or explicitly mark the gap inside the draft/issue.** Never invent facts, dates, or numbers.
