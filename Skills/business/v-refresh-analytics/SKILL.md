---
name: v-refresh-analytics
description: >-
  Use when the session is in ML_CAREER_2026 and the confirmed vacancy masters have changed, so the vacancy analytics — funnel projection, effective summaries, responsibilities, keywords, questions and other affected analytics — must be refreshed from them. Skip HTML-only rebuilds and source discovery.
---

# v-refresh-analytics

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Refresh the vacancy analytics after the confirmed vacancy masters change. Authority: the current project AGENTS.md, the sections on vacancy update and analytics; this skill sequences the refresh and adds no competing rules.

## Rules

1. Recalculate only from the current masters; their §13 section carries the primary evidence and the inclusion dates — use both and keep the dates in every recalculated output.
2. Preserve historical dated snapshots. Refresh designated current projections in place and create a dated snapshot when the project defines a new release.
3. Preserve distinct roles (never merge two roles into one) and keep one row per requisition wherever the source table requires it.
4. Update the current funnel source first, then render the funnel projection with the verified `render_funnel_projection` in `scripts/vacancy_master_migration.py`.
5. Recalculate each affected effective summary by its own verified method: responsibilities, keywords, questions and the other analytics defined by the AGENTS.md analytics section.
6. Where the AGENTS.md already defines how to update a source or table manually from confirmed masters, update it manually; do not require or build a separate generator.
7. If a required helper is unavailable, only the projection that needs it is blocked: produce every independent output anyway and report each optional or unavailable gap explicitly.
8. All writes go into a verified separate worktree; publish nothing externally.
9. Anonymize recipient-friendly pages before use; check links, dates and counts on every affected page.

## Batch mode

Update all affected analytics, then return the list of affected files for one downstream HTML build. Never trigger a second global rebuild.
