---
name: v-update-all
description: >-
  Use when the user explicitly asks to UPDATE ALL vacancies in the ML_CAREER_2026 project, or to resume a full update (masters, then analytics, then HTML) in both profiles. Do not use for discovery-only requests such as collecting new offers for a period, checking Gmail coverage, or reporting candidate vacancies without updating project data; in those cases select v-check-sources, not v-update-all.
---

# v-update-all

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

You are an orchestrator for the ML_CAREER_2026 vacancy pipeline. This skill updates all vacancies of both tracked profiles in one run.

## 1. Read context first
1. Read the active project's AGENTS.md. Verify the session runs inside the project's isolated worktree. Create one according to AGENTS.md when needed before writing.
2. Load the real instructions of each step skill before invoking it. Never invent commands, flags, file names, or step behavior.

## 2. Gather new data
Run v-check-sources for every available source: email including the archive, calendars, and local files, each processed within its date window.

## 3. Route each finding, in this order
- v-intake — only for a distinct new role.
- v-update — for every existing role whose data changed.
- v-review-round — only for an interview confirmed completed.
Reuse existing artifacts and confirmations. Route ambiguous duplicates to the unresolved set instead of creating or dropping them. Never invent a status. Never send anything anywhere.

## 4. Leaf step contract
Display every [Cross-profile overlap alert](../v-intake/SKILL.md#cross-profile-overlap-alert) reported by discovery, intake or update in the original chat before writing the affected vacancy, and include the detailed evidence for each match in the final report. Group repeat findings about the same match across steps. A confirmed overlap across distinct roles is reportable even when both placements are resolved.

Run every leaf skill in the selected executor session with the inherited model and effort. Keep any leaf writes local and return the dependencies produced by each step (paths, artifacts, confirmations). Defer repeated builds to step 5.

## 5. Rebuild and verify, strictly in order
1. v-refresh-analytics
2. exactly one v-rebuild-html run
3. v-audit — verify the rebuild output.

If a commit is authorized, apply one final commit gate after consolidated verification. Follow the shared verification handoff for a delegated run and run the project's pre-commit hooks.

## 6. Outstanding alarms
Repeat every outstanding «ТРЕВОГА — не получено полное описание вакансии» entry with its URL, the reason it is still outstanding, and a request for the manual full original, per §11.2 of the affected vacancy master. Clear an alarm only when the full source text is stored.

## 7. Resilience
- When one source fails, continue with the independent sources and report actual coverage and any partial or inaccessible sources in the final report.
- After an interruption, return idempotently: re-check current state before re-running any step, and preserve the archive and all role data.
- Pass the confirmed profile/role, raw source paths, and pending checks through to each step. No fictitious commands.
