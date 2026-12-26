---
name: do-autopilot
description: >
  Coordinate a draft or request that decomposes into several dependent development
  changes for sequential implementation. Use when the user requests end-to-end
  execution of several changes in one repository or invokes do-autopilot. Use
  do-feature for one change and do-multiagent for independent parallel work.
argument-hint: "[draft path or description | --resume <plan>] [--target-repo <path>] [--budget <fraction>] [--poll-interval <seconds>] [--dry-run] [--auto-approve|-y | --ask]"
---

# Coordinate a sequential development plan

Read the [procedure contract](contract.json), the
[governing development and approval policy](../../../shared/AGENTS.md#dev-project-workflow-dev-projects-only)
and the applicable project instructions. The main coordinator owns Beads writes and the
local integration queue. A worker or reviewer returns evidence to that coordinator.

Carry [session delegation](../../../shared/codex-qwen.md#session-delegation) and any stricter
limits into each assigned change. Delegate bounded planning drafts where eligible. Let
`do-feature` resolve its own phases. Keep scheduling, integration and approvals here.

## Intake and plan

1. Resolve the one target repository from `--target-repo`, the existing run record on
   `--resume`, or the current checkout. For execution require `project_type: dev` in the
   project instructions and verify the intended local target branch. `--dry-run` may produce a
   breakdown preview outside a development project. It has no tracker or Git effects.
2. Use [Inline procedure: plan preparation](../procedures/prepare-plan.md). Split the goal into
   changes small enough for independent review and record stable order, issue references, intended
   behavior, dependencies, explicit write paths and acceptance checks. Use `--budget` as a
   fraction of the effective context window per change. It defaults to `0.6` and is limited
   to `0.3` through `0.7`, subject to project limits. The plan describes the intended work and
   order. Current Beads dependencies and verified integration evidence control readiness.
3. For one materially unresolved decision [Invoke procedure: decision analysis](../../decision-support/best-research/SKILL.md),
   then [Invoke procedure: recommendation presentation](../../decision-support/best-recommend/SKILL.md).
   For several [Invoke procedure: decision questions](../../decision-support/best-questions/SKILL.md).
   Apply the [governing preference policy](../../../shared/AGENTS.md#questions-and-numbers).
   Obtain explicit acceptance of a new breakdown and of material changes to it. Record the
   accepted revision and preserve earlier decisions for unaffected work. A preference or a
   breakdown approval grants no approval for an individual change.

## Admit and run one change

1. After breakdown approval, or on `--resume`, [reconcile the approved issue graph](../../../shared/worktree-lifecycle.md#reconcile-the-approved-issue-graph)
   before reading readiness. End a `--dry-run` at the breakdown preview.
2. Read the current Beads dependency graph and ready set. Use the
   [read-only ready-work selector](../../../scripts/select_ready_work.py) with the
   [shared scheduling snapshot](../../../shared/worktree-lifecycle.md#select-ready-work).
   Set `limit` to one when there is no active sequential assignment and zero while one may
   still be running. Use the first eligible item in stable plan order. A held predecessor
   holds its dependents. An independently ready item can proceed when ownership and write
   paths are verified.
   Apply [local code navigation](../../../shared/code-navigation.md) before dispatch when a change
   affects consumers. After integration refresh the affected Codebase Memory evidence
   before planning the next change. Keep the Beads readiness check independent.
3. Before dispatch, confirm current issue state and reserve the actual write paths, including
   authorized derived paths. Claim the issue and register the source ref and worktree through the
   [shared worktree lifecycle](../../../shared/worktree-lifecycle.md#record-a-run). Pin
   the source ref, worktree, target, observed tip, base and plan revisions, accepted scope,
   verification commands, deadline and attempt budget. Resolve an unknown owner or change to
   authorized paths before proceeding.
4. [Invoke procedure: single change](../do-feature/SKILL.md) with one scoped request. Ask the
   single-change coordinator for the decision on each applicable gate and pass its current
   artifact revision, evidence, restrictions and verified authority. Forward `--ask` as a
   restriction. Forward opt-in only for an eligible gate in its authorized scope. An
   unsupported option or pending decision is a hold for the main coordinator to surface to
   the user. Advance only after the actual decision. Use the [expanded-scope procedure](../do-feature/reference.md#gate-decisions-and-resume)
   when an assumption or interface changes. Retire affected earlier authority and preserve
   unaffected evidence. Keep quality, destructive, push and external authorizations separate.
5. Apply the [code principles](../../python-development/code-quality/principles.md) when
   diagnosing or reviewing a scoped repair. Check the returned scope, Git state and evidence
   independently via [Inline procedure: verified execution](../../python-development/testing/verification.md#verify-execution).
   Follow [verified integration and recovery](../../../shared/worktree-lifecycle.md#verify-integration-and-release-dependents).
   Retry within the recorded attempt and deadline limits, from an observed state. Suspend
   dispatch on interruption and reconcile before continuing. Use the same accepted plan and
   run reference on resume. When waiting for an assigned change, observe Beads at the
   `--poll-interval` (default 30 seconds) and hold at the recorded deadline or after four hours
   without a relevant transition, whichever comes first. Read Git and assignment evidence
   alongside status before advancing. Archived breakdowns and prior reports are historical evidence.

## Finish and reassess

1. For each change, run the full project suite on the combined candidate before advancing
   the target. Use `make total-test` when defined and a verified equivalent full-project
   gate otherwise. Hold if required checks fail or their equivalent cannot be verified.
   Close an issue only after verifying the actual destination and combined checks, and read
   the current Beads state to confirm closure. Refresh affected successors after each accepted
   integration. For a changed dependency or scope, update the affected plan and Beads entries
   under the applicable approval. Keep evidence for unchanged items.
2. Run the required final checks on the actual local destination. [Invoke procedure: full audit](../../audit-and-progress/full-audit/SKILL.md)
   with `--ai` and verified capabilities. Record the current audit evidence. Address critical
   findings within the authorized scope and applicable single-change gates, then repeat the
   audit before closing the plan. Track residual lower-severity findings as follow-up Beads
   issues. Bound corrective test and audit attempts by the earlier of the recorded limits and
   three attempts per failing check. Hold on a missing tool, exhausted retry budget or
   unresolved critical finding.
3. Reconcile all assignments and integration receipts before reporting completion. Report
   each issue's verified disposition, source and destination revisions, current checks and
   any retained worktrees or pending approvals. Apply the authorized cleanup and finalization
   rules from the shared lifecycle and governing Git policy.
