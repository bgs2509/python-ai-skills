---
name: v-audit
description: >-
  Use when the user requests a two-way data audit in ML_CAREER_2026: compare raw intake, outbox, user-confirmed notes, legends, and other allowed evidence against the vacancy master and master back to those sources, then verify the derived snapshot. No broad trigger outside ML_CAREER_2026. Rebuilding derived outputs alone uses v-rebuild-html.
---

# v-audit — two-way data audit (ML_CAREER_2026)

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

## Runtime procedure

1. Read the current `AGENTS.md` section «Сквозная проверка данных вакансии», both owner profiles, and the canonical role. These define the audit contract.
2. Collect all allowed evidence: raw intake files, outbox messages, user-confirmed notes, legends, and any other evidence the contract allows.
3. Compare in both directions: evidence → master (is every confirmed fact present?) and master → evidence (is every master claim sourced?).
4. Check the current derived snapshot against its exact path and SHA-256. Report a stale overview, funnel or summary; re-render it only in authorized correction mode.
5. Verify unchanged history and recurring open alerts.

## Output

Split findings into two groups: consistent (no changes) and discrepancies found. For each discrepancy, give the evidence, the consequence (what a reader would get wrong), and the resolution class:

- **read-only discrepancy** — evidence recorded, no files changed;
- **corrected** — discrepancy confirmed and fixed in a verified separate worktree, only on explicit user request;
- **partial/blocked** — could not audit or correct; state the exact blocker.

## Correction policy

Default is read-only. Correct and re-render only confirmed affected artifacts, only with explicit user request, and only in a verified separate worktree. When invoked as the final step of v-update-all, verify the refreshed data and report any required correction for explicit follow-up. No external actions.
