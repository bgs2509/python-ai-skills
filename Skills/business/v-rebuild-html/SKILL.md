---
name: v-rebuild-html
description: >-
  Use when the ML_CAREER_2026 project needs its current HTML snapshots rebuilt after a vacancy was added, updated, or migrated; the active project's AGENTS.md is the authority for snapshot paths and hashes. Skip requests to recalculate analytics or edit vacancy masters.
---

# Rebuild vacancy HTML snapshots

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

## When to use

Rebuild the current HTML views of the vacancy master in the `ML_CAREER_2026` project after a vacancy has been added, updated, or migrated. The active project's `AGENTS.md` is the authority for which HTML snapshots exist, their exact master paths, and their hashes.

## Procedure

1. Read `AGENTS.md` first and resolve the exact master path and expected SHA-256 hash for every snapshot. Never hardcode paths that the project instructions do not state.
2. Rebuild the current snapshot with `render_current_snapshot` from `scripts/vacancy_master_migration.py`.
3. Rebuild the conditional pages — prep/correspondence and the bilingual site — only where `AGENTS.md` specifies them.
4. Rebuild the overview with `scripts/build_vacancies_overview.py`.
5. Consume the current refreshed funnel data as-is. Do not recalculate analytics and do not rewrite the archive.
6. Validate each output: snapshot SHA-256 against the bytes of its exact current master, no file-name collisions, working internal links, correct dates, and preserved source timecodes.
7. Work in a verified separate worktree; never mutate the primary checkout.

## Scope limits

- A direct invocation ends at locally confirmed HTML; nothing is published externally.
- When called from a full update run, perform exactly one scheduled downstream pass and stop.
- A missing mobile or locale target affects only the dependent page; other pages are still validated and reported.
- Do not invent CLI flags; use only the flags documented by the scripts.
