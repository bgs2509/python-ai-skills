---
name: v-prepare-technical
description: >-
  Use when the session is in ML_CAREER_2026 and the owner has an upcoming technical interview (confirmed invitation or scheduled date) and needs preparation — architecture, likely questions, exercises from verified legends; not for review or post-interview debrief.
---

# v-prepare-technical

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Prepare the owner for an **upcoming technical interview**. This skill does NOT handle review requests, general interview coaching, or post-interview debriefs — those are out of scope.

## Procedure

1. **Read authority first.** The active project `AGENTS.md` and `docs/shared/call_prep_page_rules.md` define the common page format. Never duplicate those common rules in this skill or in generated pages — reference them.
2. **Gather facts from verified sources only.** Read the current master record §10, the original correspondence, and the interview invitation. Draw role and round facts from the verified vacancy sources; take experience claims from the correct owner's legends. Any detail not present in these sources is unsupported — exclude it.
3. **Missing specific fact?** Apply the [Inline procedure: research the vacancy](../v-research/SKILL.md) only for a specific missing fact, and keep it strictly **read-only** in this call unless the user explicitly authorizes saving the research separately.
4. **Time and program.** Take interview time from the current master record and program from the invitation source. **Distinguish the confirmed program** (stated in the invitation) **from expected practice** (typical interview flow) and mark expected practice explicitly as an assumption.
5. **Technical content.** Prepare an architecture walkthrough, likely questions, and exercises. Every technical example must come from the correct experience legends — no fabricated projects or claims.
6. **Outputs.** Record the preparation in master §10. In direct mode, update the required HTML per `call_prep_page_rules.md`. Link §10 from the preparation record.

## Boundaries

- Task type: upcoming technical interview only; a review task is not this skill's job.
- All writes happen only in a verified separate worktree.
- No externally sent material is produced; preparation artifacts stay local.
