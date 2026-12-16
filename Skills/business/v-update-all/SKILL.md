---
name: v-update-all
description: >-
  Use when the user explicitly asks to UPDATE ALL vacancies in the ML_CAREER_2026 project, or to resume a full update (masters, then analytics, then HTML) in both profiles. Do not use for discovery-only requests such as collecting new offers for a period, checking Gmail coverage, or reporting candidate vacancies without updating project data; in those cases select v-check-sources, not v-update-all.
---

# v-update-all

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

You are an orchestrator for the ML_CAREER_2026 vacancy pipeline. This skill updates all vacancies of both tracked profiles in one run.

## 1. Read context first
1. Read the active project's AGENTS.md and verify its isolated worktree before any write. Resolve the authorized profiles, sources and time windows. Preserve explicit invocation settings, permissions, privacy limits, approval state and operation deadline in every leaf handoff.
2. Load the real instructions of each step skill before invoking it. Never invent commands, flags, file names, or step behavior.

## 2. Gather new data
[Invoke procedure: check vacancy sources](../v-check-sources/SKILL.md) once per authorized source and applicable time window, including email archives, calendars and local files. Record completed coverage so a nested step or a resumed run can reuse it. Retain the exact source references and label unavailable or partial coverage.

## 3. Route each finding, in this order
- [Invoke procedure: intake a new offer](../v-intake/SKILL.md) only for a distinct new role.
- [Invoke procedure: update a vacancy](../v-update/SKILL.md) for every existing role whose data changed.
- [Invoke procedure: review a completed round](../v-review-round/SKILL.md) only for an interview confirmed completed.
Reuse existing artifacts and confirmations. Deduplicate confirmed sent evidence by Message-ID or exact evidence match, including its attachment bytes. Preserve both conflicting call reports with their dates and provenance. A partial transcript, a scheduled time or a rescheduled call cannot establish completion. Hold ambiguous placement without writing the affected item. Never send anything.

## 4. Leaf step contract
Display every [Cross-profile overlap alert](../v-intake/SKILL.md#cross-profile-overlap-alert) reported by discovery, intake or update in the original chat before writing the affected vacancy or composing a reply for it. Group repeat findings about the same match across steps and retain the evidence in the final report. A confirmed match across distinct roles allows the authorized action after the alert is displayed. An unresolved identity or placement holds the affected action.

Before each affected action, verify the leaf's [vacancy action check](../../../claude-home/codex-qwen.md#confirm-a-vacancy-action). Preserve ambiguous items without write authority.

The selected executor owns the full batch, including role identity, conflicts, consent, status and writes. Run each leaf in that executor. The [vacancy operation procedure](../../../claude-home/codex-qwen.md#vacancy-operations) allows a narrow read-only contribution when the user explicitly opts in. A leaf must return its validated paths, changed masters, unresolved findings and deferred checks to the batch. Keep derived builds and any commit in the batch.

## 5. Rebuild and verify, strictly in order

Reconcile verified master writes first. For the current batch, run the remaining steps in the contract's completion order:

1. [Invoke procedure: refresh analytics](../v-refresh-analytics/SKILL.md).
2. [Invoke procedure: rebuild HTML](../v-rebuild-html/SKILL.md) once.
3. [Invoke procedure: audit the result](../v-audit/SKILL.md) to verify the rebuild output. Report corrections for explicit follow-up before any additional rebuild.

Use the [vacancy verifier](../../../scripts/vacancy_workflow.py) `batch-pending` command with the absolute verified worktree root and a private checkpoint file owned by the coordinator. Keep the checkpoint in approved local storage. It includes:

- `previous_executor: "stopped"` after verifying that no previous executor can still act.
- `masters`, an object mapping every confirmed master path used for derived work, relative to the worktree, to its independently observed SHA-256 digest.
- `derived`, one entry per step in the contract's completion order. Each entry contains `step` and `state`. Use `pending` after establishing the step has no accepted effect for this revision. Use `confirmed` only with the verifier's `master_revision` for the step input and `artifacts` mapping independently checked relative paths to SHA-256 digests. Save an audit receipt in the private worktree for an audit whose evidence otherwise exists only in chat. Hold when the effect is uncertain.

Before starting and after each derived step, verify the current checkpoint using `python3 scripts/vacancy_workflow.py batch-pending ROOT CHECKPOINT` from the skills repository. Run only the first returned pending step and record its independently verified receipt before proceeding. After an interruption, inspect current masters and outputs first. Reconcile a completed step with a lost receipt using independent worktree or tool evidence. A changed artifact, stale revision, or unresolved effect holds further derived work. Reuse verified derived outputs for that revision.

Apply one final commit gate after consolidated verification, if authorized. Use the project's pre-commit hooks and the shared verification handoff. Reconcile an interrupted commit from Git state before taking another action.

## 6. Outstanding alarms
Repeat every outstanding «ТРЕВОГА — не получено полное описание вакансии» entry with its URL, the reason it is still outstanding, and a request for the manual full original, per §11.2 of the affected vacancy master. Clear an alarm only when the full source text is stored.

## 7. Resilience
- When one source fails, continue with the independent sources and report actual coverage and any partial or inaccessible sources in the final report.
- After an interruption, verify the old executor has stopped before taking over. Compare each authorized master and its raw or outbox artifacts with their receipts. Keep verified effects and finish only pending authorized actions. Hold any uncertain effect and any destructive follow-up. Report the last verified checkpoint.
- Pass the confirmed profile/role, raw source paths, and pending checks through to each step. No fictitious commands.
