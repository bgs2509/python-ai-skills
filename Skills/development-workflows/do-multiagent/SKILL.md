---
name: do-multiagent
description: >
  Coordinate a dependency graph of development changes across isolated Git
  worktrees with one controller for the Beads tracker and local integration.
  Use for an approved draft or Beads queue when the user requests parallel
  workers. Use do-feature for one change and do-autopilot for sequential work.
argument-hint: "[draft | issue IDs | --ready | --resume <plan>] [--max-parallel <count>] [--auto-approve|-y | --ask]"
---

# Coordinate parallel development changes

Read the [procedure contract](contract.json), the
[governing development and approval policy](../../../shared/AGENTS.md#dev-project-workflow-dev-projects-only)
and the applicable project instructions. Require a development project and verify the intended
local target branch. One controller owns Beads writes and the integration queue. Workers and
reviewers return results or holds to the controller.

Carry [session delegation](../../../shared/codex-qwen.md#session-delegation) and any stricter
limits into each assigned change. Delegate bounded planning drafts where eligible. Let
`do-feature` resolve its own phases. Keep scheduling, integration and approvals here.

## Prepare a graph and explicit write scopes

1. For a draft use [Inline procedure: plan preparation](../procedures/prepare-plan.md).
   Review intended behavior, issue dependencies, stable plan order and acceptance checks.
   Obtain explicit acceptance of the breakdown before starting execution. Issue IDs and
   `--ready` select from current Beads state. Require an accepted scope and a stable plan order
   for selected issues. On `--resume`, use the existing plan and verify the actual state before
   any new dispatch.
2. Inspect each intended change and record the exact repository-relative write paths,
   including existing registries, generated outputs, shared instructions and dependent schema
   changes. Include derived paths only where their production is authorized. Serialize
   overlapping scopes and dependency changes. An uncertain path, authority or owner holds
   the affected work. Require disjoint write sets across concurrent assignments, including
   existing reservations. Recheck actual writes against the assignment before integration.
   Use [local code navigation](../../../shared/code-navigation.md) to check for interface conflicts
   across disjoint paths. Verify Codebase Memory leads before changing the approved plan.
   Bind Serena to each worker's own worktree. For complex reviews verify a fresh Graphr
   snapshot against the actual candidate, including after rebasing.
3. Before dispatch, surface material forks across the selected queue and obtain the user's
   decisions for affected issues. For one materially unresolved decision [Invoke procedure: decision analysis](../../decision-support/best-research/SKILL.md),
   then [Invoke procedure: recommendation presentation](../../decision-support/best-recommend/SKILL.md).
   For several, [Invoke procedure: decision questions](../../decision-support/best-questions/SKILL.md).
   Apply the [governing preference policy](../../../shared/AGENTS.md#questions-and-numbers).
   Hold an affected issue until the user resolves its fork. Obtain explicit acceptance of
   material breakdown changes and retain unaffected evidence. Breakdown
   approval and preference evidence do not carry authority for single-change gates.

## Admit and dispatch ready work

1. After breakdown approval, or on `--resume`, [reconcile the approved issue graph](../../../shared/worktree-lifecycle.md#reconcile-the-approved-issue-graph)
   before reading readiness. For existing issue IDs or `--ready`, reconcile the selected
   queue without creating tickets or dependencies from that selection.
2. Read the actual Beads graph and ready set. Use the
   [read-only ready-work selector](../../../scripts/select_ready_work.py) with the
   [shared scheduling snapshot](../../../shared/worktree-lifecycle.md#select-ready-work)
   to validate acyclicity and select dispatch candidates in stable plan order. Set `limit`
   to the number of available verified worker slots within `--max-parallel` and the client
   capacity. A failed or held predecessor blocks its dependents; disjoint ready work can proceed.
3. Before each dispatch, recheck readiness, reserve the verified paths and claim the issue.
   Register the separate Git worktree under the
   [shared worktree lifecycle](../../../shared/worktree-lifecycle.md#record-a-run).
   Pin the source ref, worktree, target, observed tip, base and plan revisions, accepted scope,
   available capabilities, verification commands, deadline and attempt budget. Require a
   verified worker assignment and identity. The controller controls reassignment and retries.
4. For each admitted issue, [Invoke procedure: single change](../do-feature/SKILL.md) within its
   assignment. Ask the single-change coordinator for a decision on each applicable gate. Supply
   its current artifact revision, evidence and verified authority. Forward `--ask` and other
   restrictions. Forward opt-in only for an eligible gate in its authorized scope. An unsupported
   option or pending decision is a hold for the controller to surface to the user. Advance only
   after the actual decision. Apply the [expanded-scope procedure](../do-feature/reference.md#gate-decisions-and-resume)
   when risk, interfaces or scope change. Retire affected earlier authority and preserve unaffected
   evidence. Quality, destructive, push and external authorizations remain separate.
5. Use [Inline procedure: verified execution](../../python-development/testing/verification.md#verify-execution)
   to inspect each actual result and rerun required checks independently. Require current
   independent review of the authorized change. Workers do not write Beads or the main
   integration branch. Stop affected work when observed paths or ownership differ from the
   assignment. Request correction only within the recorded attempt and deadline limits.

## Integrate, reassess and finish

1. The controller takes one eligible proposal at a time in stable plan order. Use the shared
   [verified integration and recovery procedure](../../../shared/worktree-lifecycle.md#verify-integration-and-release-dependents).
   Recheck each proposal against the new base after an earlier integration. Stage the combined
   result and verify it before advancing the authorized destination. Preserve both source states
   if a combined check fails. Resolve conflicts through the approved scope and current review.
2. Close an issue only after verifying the actual destination and combined checks. Confirm
   Beads closure, then reassess affected successors. Preserve unaffected evidence. If a scope
   or dependency changes, obtain the applicable approval before updating the plan or Beads.
   Archived plans and previous wave reports are historical evidence.
3. On interruption, suspend dispatch, resolve actual worker and reviewer state and inspect the
   worktree inventory, current Git refs and Beads before taking another effect. Report the
   verified disposition for every issue, sources and destinations, checks and any retained
   worktrees or pending approvals. Apply the authorized cleanup and finalization rules from the
   shared lifecycle and governing Git policy.
