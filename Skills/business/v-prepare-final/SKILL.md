---
name: v-prepare-final
description: >-
  Use when the session is in ML_CAREER_2026 and the user brings an upcoming hiring manager, team, or final-round interview (not a technical assessment) for a tracked vacancy and needs call preparation. Skip completed-round reviews and recruiter screening preparation.
---

# v-prepare-final

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Prepare for an upcoming interview with the hiring manager, the team, or a final-round interviewer — NOT a technical assessment.

## Trigger

Use when the session is in ML_CAREER_2026 and the user brings a scheduled or announced next interview (hiring manager / team / final round) for a tracked vacancy: a new invitation, a message with interview details, or "prepare me for the call with X".

## Sources (read before writing anything)

Read the current project `AGENTS.md` before using the sources below.

1. The current vacancy master — its §10 (interview log) and the whole master.
2. The original correspondence and the interview invitation itself (dates, format, named participants, company-side agenda).
3. The verified role legend and owner legend of the project.
4. `docs/shared/call_prep_page_rules.md` — common format rules for prep pages and records. Do NOT duplicate them here or in the output; follow them.

Rules: no unsupported details. Anything not found in these sources is stated as a hypothesis or asked to the user, never invented.

## Boundaries

- Confirm the interview type (hiring manager / team / final) and the date boundary before drafting. If the type is unclear and changes the preparation, ask for clarification. Label an unknown date as unconfirmed and continue preparing from the available evidence.
- Apply the [Inline procedure: research the vacancy](../v-research/SKILL.md) only when a specific fact is missing. Keep it read-only unless the user separately authorizes saving research.
- Writes go into a verified separate worktree, never the live checkout.

## Steps

1. Gather the sources above; record what is verified vs missing.
2. Follow `docs/shared/call_prep_page_rules.md` for the prep page: agenda and stakeholders exactly as verified from the invitation.
3. Prepare decision/outcome examples: for each expected question, a concrete outcome tied to the owner's verified experience, plus questions the owner should ask about job expectations.
4. Record the preparation in the vacancy master's §10 (entry with date, interview type, sources used).
5. In direct mode, update the required HTML per the common rules.
6. Nothing is sent externally: no emails, no messages to the company.

## Output

- Link §10 of the master from the prep record/page.
- Report: what was verified, what was delegated to `v-research`, what remains a hypothesis.
