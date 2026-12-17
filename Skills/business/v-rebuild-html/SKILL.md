---
name: v-rebuild-html
description: >-
  Use when the ML_CAREER_2026 project needs its current HTML snapshots rebuilt after a vacancy was added, updated, or migrated; the active project's AGENTS.md is the authority for snapshot paths and hashes. Skip requests to recalculate analytics or edit vacancy masters.
---

# Rebuild vacancy HTML snapshots

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../shared/codex-qwen.md#skill-execution-modes).

## When to use

Rebuild the current HTML views of the vacancy master in the `ML_CAREER_2026` project after a vacancy has been added, updated, or migrated. The active project's `AGENTS.md` is the authority for which HTML snapshots exist, their exact master paths, and their hashes.

## Interview preparation scope

For a preparation-only request, run only this section. Resolve the correct owner, vacancy and round in the active project. Use `docs/shared/call_prep_page_rules.md` for archive rules. Keep old files and links intact.

1. For each affected round apply [Inline procedure: verify preparation](../v-validate-preparation/SKILL.md). Require both source review and the successful `scripts/build_call_prep.py PATH/manifest.yaml --check` result. Report gaps and any blocking issue. Return now for read-only mode. Without a verified manifest, report the missing preparation inputs to the caller.
2. On direct release run `uv run --frozen python -B scripts/build_call_prep.py PATH/manifest.yaml` once from the verified isolated project worktree. Only an explicit request to correct one uniquely identified snapshot permits adding `--correct NAME`. A reschedule or routine refresh creates a new dated release. Preserve the other file during correction.
3. Check both local pages offline, both chronology links in new tabs, the original message anchors and return links, the actual answer and Context Copy values, the release metadata and archived file hashes. Report both paths and verification results to the §10 owner. A failed or partial pair is never current. Do not update the master here.

## Vacancy overview scope

1. Read `AGENTS.md` first and resolve the exact master path and expected SHA-256 hash for every snapshot. Never hardcode paths that the project instructions do not state.
2. Rebuild the current snapshot with `render_current_snapshot` from `scripts/vacancy_master_migration.py`.
3. For affected prep/correspondence pages apply the interview preparation section above once per round. Handle the bilingual site separately as specified by `AGENTS.md`. A batch owns one downstream pass. Avoid a duplicate release for a §10-only change.
4. Rebuild the overview with `scripts/build_vacancies_overview.py`.
5. Consume the current refreshed funnel data as-is. Do not recalculate analytics and do not rewrite the archive.
6. Validate each output: snapshot SHA-256 against the bytes of its exact current master, no file-name collisions, working internal links, correct dates, and preserved source timecodes.
7. Work in a verified separate worktree; never mutate the primary checkout.

## Scope limits

- A direct invocation ends at locally confirmed HTML; nothing is published externally.
- When called from a full update run, perform exactly one scheduled downstream pass and stop.
- A missing mobile or locale target affects only the dependent page; other pages are still validated and reported.
- Do not invent CLI flags; use only the flags documented by the scripts.
