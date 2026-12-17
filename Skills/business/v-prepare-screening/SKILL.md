---
name: v-prepare-screening
description: >-
  Use when the session is in ML_CAREER_2026 and the user asks to prepare for an upcoming recruiter screening call — pitch, tailored questions, §10 record. Skip post-screening debriefs and technical-interview prep.
---

# v-prepare-screening

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../shared/codex-qwen.md#skill-execution-modes).

Prepare for an **upcoming recruiter screening call** in ML_CAREER_2026. The screening has not happened yet — keep all text in future tense; never write as if the call already took place.

## Inputs (read first)

Read the current project `AGENTS.md` before using these inputs. Use only a verified isolated worktree for writes.

1. The current master vacancy document, including §10 (preparation log) — the single source for the vacancy's status, time and conditions.
2. Raw correspondence: the recruiter's messages and the invitation (call time, format, participants, links).
3. The correct owner's legends for experience claims. Take vacancy facts from the verified master and its sources.
4. `docs/shared/call_prep_page_rules.md` — the common call-prep page rules; this skill does not duplicate them.

## Procedure

1. Extract from the invitation: date and time, format (phone/video), who is on the call, and any agenda the recruiter stated. Preserve this contact/action context verbatim in the draft.
2. Draft a short pitch (30–60 seconds spoken) strictly from legend-confirmed experience; anything not confirmed by a legend is marked as a hypothesis, never stated as fact.
3. Draft 3–6 tailored questions for the recruiter (process steps, decision timeline, conditions such as compensation and work format), each grounded in the master's time and conditions sections. If a question needs a specific missing fact (company, context), apply the [Inline procedure: research the vacancy](../v-research/SKILL.md) in read-only mode unless saving the research separately is explicitly authorized.
4. Link every draft item to its source: the related correspondence items and §10 entries.
5. Record the preparation in §10 of the master document. In direct mode, also update the required HTML call-prep page exactly per the shared rules file.
6. In direct mode, follow the shared page rules for detailed correspondence. Use both HTML templates to link the Russian chronology from the call summary and contact history. Verify that each link opens the correct section in a new tab and that the dated bullet points link back to the original messages.
7. Produce nothing intended for external sending — all output stays internal draft material.

## Prohibitions

- No unsupported company or role details; every specific claim must trace to a project file or to `v-research` output.
- No pretense that contact happened beyond what the recorded correspondence shows.
- Do not restate common rules already defined in `docs/shared/call_prep_page_rules.md`.
