---
name: do-feature
description: >
  Coordinate one shipped-code change in a development project. Use full mode for
  level 1 changes involving medium or high risk, a new module, a contract, a
  public API, or a database schema. Use --lite for level 2 bounded low-risk
  changes. Skip batches of changes, direct level 3 low-risk bug fixes,
  document-only changes, and throwaway work.
argument-hint: "[change description or issue ID] [--lite] [--auto-approve|-y | --ask]"
---

# Coordinate one development change

Read the [procedure contract](contract.json), the
[governing development and approval policy](../../../shared/AGENTS.md#dev-project-workflow-dev-projects-only)
and the applicable project instructions. The coordinator owns transitions and user decisions.
An approved issue scope, a plan display, a worker's recommendation and a route preview are
evidence for the coordinator. Each effect still needs its own authority.

With [session delegation](../../../shared/codex-qwen.md#session-delegation) active, route
bounded `collection` work before discovery judgment. Route `discovery`, `design` and
`planning` separately at the current risk. Check caller migration order, rollback and
requirement coverage before presenting a gate. After approval prefer a single
[supervised assignment](../../../shared/codex-qwen.md#supervised-assignments) per eligible
`implementation`, `testing`, `fix` or `documentation` unit. Use the
[session controller](../../../scripts/session_mode.py) with the approved plan and
the actual phase. Keep text-only drafts available. Retain all acceptance checks locally
and preserve independent review even if an earlier plan had expert review.

## Select the workflow

| Change | Route | Approval gates in order | Evidence required |
| --- | --- | --- | --- |
| Bounded shipped edit | Lite | `lite-plan` | Issue notes with scope, affected paths and acceptance checks. Show the selected check is sensitive to the change. |
| Reproducible low-risk bug | Bug fix | — | Reproduce the fault, observe the initial failing assertion, then verify the fix and applicable project checks. |
| New module | Full | `discovery`, `design`, `plan` | Existing requirements, interfaces and dependencies, compatibility and requirement-to-check links. |
| Breaking contract | Full | `discovery`, `design`, `plan` | Caller impact, compatibility and recovery. Obtain explicit user approval at each gate. |
| Document-only change | Document edit | — | Run the validator or real consumer for the changed material. |

Use the direct diagnostic procedure for a reproducible level 3 bug with no contract change.
Use full mode for a bug whose risk or contract change qualifies for level 1.
The bug fix and document edit routes use their project procedures outside this workflow.
If a request contains several changes or is throwaway work, follow the applicable task level.
A bridge from another coordinator supplies one change, the issue context and verified authority.

Classify risk on intake from the request and actual affected boundaries. Confirm or raise it
during discovery and design and whenever execution changes a material assumption. Use the highest
applicable classification and give the reason.

- **Low:** at most one existing module affected, reversible, with no database schema change,
  breaking public API change or security or authentication exposure.
- **Medium:** two or three modules affected, or one new module, with no breaking public API,
  migration or high-risk condition.
- **High:** four or more modules affected, a breaking public API, a database migration,
  a security, authentication or permissions change, or an irreversible operation.

Lite requires low risk and no change to a contract, public API or database schema. On a
higher risk or any such change, stop work, preserve the lite plan and verified evidence, and
switch to full discovery under the [expanded-scope procedure](reference.md#gate-decisions-and-resume).
Invalidate approvals for changed intent, scope, design, interfaces or evidence. Resume from
the first gate whose approval is missing or invalid.

## Flags

`--ask` forces interaction. `--auto-approve` and `-y` opt into evaluation of eligible gates.
In the absence of an explicit approval flag, use only verified user opt-in from standing feedback
or an authorized caller, scoped to the current gate and artifact revision. Unsupported options
or conflicting explicit instructions return a hold. If a calling client cannot carry an option or
decision, return a hold with the reason and preserve the pending gate.

### Auto-approve precondition — risk × evidence matrix

Classify a gate's evidence as **strong** only when the current artifact cites a verified source
(an official reference or an applicable project pattern qualifies), records an empty
`open_questions` list, identifies exactly one justified dominant approach, documents why every
material alternative was rejected, and has no new architectural decision requiring an ADR.
Apply the code principles where they support a rejection. Two viable approaches count as
**weak** evidence even with an empty question list and no new ADR candidate. At the plan gate
also check requirement coverage, actionable tasks and the applicable library documentation
checks. Otherwise the evidence is **weak**. Missing scope,
a material conflict, an uncovered requirement without a verified disposition or an unavailable
required capability stops advancement regardless of evidence strength.

| Risk | Strong evidence with verified opt-in | Weak evidence with verified opt-in |
| --- | --- | --- |
| Low | Auto-approve | Auto-approve and record the evidence gaps and open questions in the issue |
| Medium | Auto-approve | Hold for explicit user approval |
| High | Hold for explicit user approval | Hold for explicit user approval |

Use the [read-only Python route preview](../../../scripts/resolve_route.py) and its
[request procedure](../../../shared/codex-qwen.md#read-only-route-preview) at the gate.
Only the decision for the pinned gate and artifact revision applies. Record the evidence
reference, decision and opt-in source or the user's explicit response. When interaction is
required, present the artifact and wait for an actual response. Keep quality checks and hooks
required by the project. Get separate authority for destructive actions, push and external effects.

## Workflow

1. **Start.** Establish the issue, allowed paths, source revision, authority and project check
   baseline. Read the [code principles](../../python-development/code-quality/principles.md).
   During discovery use [local code navigation](../../../shared/code-navigation.md) to identify
   callers and tests of changed interfaces. Recheck the affected symbols with Serena
   after edits and confirm behavior with the required project checks.
2. **Prepare and obtain approval.** In lite mode record the plan in the issue and hold at
   `lite-plan`. In full mode hold after discovery, design and the implementation plan. Use
   [Inline procedure: plan preparation](../procedures/prepare-plan.md). For one materially
   unresolved decision use
   [Invoke procedure: decision analysis](../../decision-support/best-research/SKILL.md) and
   [Invoke procedure: recommendation presentation](../../decision-support/best-recommend/SKILL.md).
   For several use
   [Invoke procedure: decision questions](../../decision-support/best-questions/SKILL.md).
   Apply the [governing preference policy](../../../shared/AGENTS.md#questions-and-numbers).
   Preference evidence grants no gate approval.
3. **Execute.** Use [Inline procedure: verified execution](../../python-development/testing/verification.md#verify-execution).
   Stop deviations and reconcile interrupted effects before resuming.
4. **Review (formerly Step 12).** Use [Inline procedure: code review](../../python-development/code-quality/reference/review.md)
   and the [reviewer task template](reviewer-prompt.md). Require independent review of the
   authorized change and current verification of cross-phase interactions and late edits.
   Apply the [shared review policy](../../../shared/codex-qwen.md#review-locality-and-approvals).
   Hold for missing coverage or an incomplete verdict. Follow the
   [review checkpoint](reference.md#review) to verify fixes before accepting the revised result.
5. **Finish.** Verify the final result and applicable checks, then record the Git and issue
   outcomes within the assigned authority.

Follow [Inline procedure: workflow details](reference.md) for each stage's evidence, stops
and recovery. The [bounded offline operation adapter](../../../scripts/run_operation.py)
is available only within its documented capabilities. For any assigned linked worktree, use the
[shared worktree lifecycle](../../../shared/worktree-lifecycle.md) through inventory handoff,
including when work stops early.
