# Single-change procedure details

The [entry procedure](SKILL.md) owns route selection, risk and approval criteria. Read the
section for the current stage. Keep current decisions and evidence in the issue or appropriately
linked project artifacts.

## Start and preflight

1. Inspect the worktree and applicable instructions. Establish the base revision, allowed paths,
   acceptance criteria, risk and ownership of tracker and Git writes. Reuse an existing assigned
   Beads issue. Create and claim the issue when authorized and needed. Keep the request and its
   constraints in the issue and note each accepted gate. If the caller owns issue or Git writes,
   return the evidence and requested operation to that caller.
2. Confirm the repository's commit-time hooks and required lint, tests and other validators. Record
   the lint baseline and any authorized existing failures. Missing required checks or hooks stop
   advancement until the project resolves the hold. Apply project-specific artifact, validation
   and documentation requirements where they govern this change. Use existing requirements and
   their maintained sources, including where the project generates artifacts.
3. When `.sentrux/rules.toml` is present, collect the full violation list from `sentrux check .`
   and the project's required metrics baseline. Ask before accepting an existing rule violation
   as baseline. Use the CLI's actual rule results. A metrics scan or truncated rule sample alone
   cannot establish a passing rule check.

## Discovery

Trace the request through the normal entry points and actual source. Record current behavior,
user intent, functional and nonfunctional requirements, excluded scope, dependencies,
constraints, risk and open questions. Reproduce a reported bug when possible and capture the
observed behavior. Stop for unresolved intent, missing scope or conflicting authority. The
discovery gate accepts the requirements, authorized scope and the inspected source revision.

## Design

Inspect actual contracts and callers within scope. Record the chosen boundary, material
alternatives and their consequences, interfaces and constraints, representative input and output,
compatibility and failure recovery. Preserve unaffected application requirements and keep traceable
references to the maintained source for each changed requirement. Resolve changed requirements with
the user before relying on them. Check current APIs for libraries touched by the design under the
project's documentation policy. Create a decision record when a decision requires durable
justification. The design gate accepts this decision and the assumptions that support it.

## Plan

Use the shared planning procedure and the [code principles](../../python-development/code-quality/principles.md).
Record the intended boundaries, dependency order, allowed paths, rollback and expected evidence
for each material requirement. Use source references, examples and test intent. Write the actual
test and implementation in their source files during execution. Record remaining gaps and hold
on uncovered requirements or unsupported required tools. Record the immutable plan revision and
the observed identities of all material contributors. The plan gate approves implementation
against that plan and scope.

In lite mode, keep the short approach, affected paths, checks, rollback and risk justification
in the issue. Capture enough of the current behavior to show that the selected checks can detect
the intended change. Record the lite plan's revision and contributors. Approve this record at
the single `lite-plan` gate before editing implementation files.

## Gate decisions and resume

Pass the active invocation's approval arguments and intent, current gate, risk, evidence
classification, evidence reference, artifact revision and pending authorizations to the
read-only preview.
Use `comprehension` for discovery, `planning` for design and either plan gate, and
`implementation` for a deviation. Supply scoped opt-in only after verifying its source,
gate and revision. Unsupported or absent approval evidence cannot authorize a transition.
Use the preview's approval decision only for the evaluated gate. A preview grants no launch
authority. When the gate needs interaction, record the user's decision and the artifact it
covers before continuing. For any subsequent route preview after a manual decision, retain
that approval as a separate coordinator record. Never encode a manual receipt as automatic opt-in.

On resume, compare the actual source, artifacts, scope, check evidence and any observed effects
with the recorded decisions. Keep unaffected evidence. If a change raises risk or introduces
a contract in lite mode, stop implementation and return to full discovery, design and plan.
If a full-mode requirement, boundary or assumption changes, reopen the earliest affected gate
and each dependent gate.

For material expansion, including escalation from lite, stop implementation. Close the prior
invocation and keep its arguments, typed intent and decisions in the issue history.
Preserve restrictions and an active `--ask` when evaluating the new scope. Send only approval
inputs authorized for the new invocation. Exclude retired approval flags, standing opt-in or
manual approvals from the expanded-scope request, including `--auto-approve`, `-y` and their
typed intent equivalents. Prepare the new scope and its evidence. At the first affected gate,
hold until the user supplies fresh authority for the expanded scope. A fresh explicit decision
can authorize that gate. Fresh opt-in authorized for the new scope is evaluated using the
current gate, risk and evidence.

Only a non-material deviation can use the advisory deviation gate. For a medium or high
deviation, the coordinator requires interaction even if the preview matrix would allow
automatic approval. Use an interactive preview when consistent with the invocation. Otherwise
hold for the user and retain the original arguments. A low deviation may use the matrix
with new evidence and valid opt-in.
Quality, destructive-operation, push and external-effect authority remain separately enforced.

## Execution

1. Pin the approved change, base and plan revisions, criterion checks, deadline, attempt budget,
   effect class and permitted paths. One writer owns each path at a time. When the work is
   authorized inline, execute the shared verification procedure in the current session.
   Delegate only with a verified capability, scoped authority and worktree registration where
   applicable. Use the [offline operation procedure](../../../shared/codex-qwen.md#bounded-offline-operation)
   only for the isolated provider and local effects it actually supports. Require separate
   authority and observed capability for any other dispatch.
2. For a reproducible flaw, run the assertion before applying the fix and confirm it fails for
   the reported reason. For subtle invariants, changed public behavior or uncertain boundaries,
   verify an appropriate failing test first. Follow any stricter project test-first policy.
   For routine covered work, select checks with demonstrated sensitivity to the behavior.
   Validate instructions and generated artifacts with their actual consumer. Record uncovered
   behavior and whether required evidence is pending, failed or unavailable.
3. Verify new or changed APIs under the project's documentation policy. Recheck on first
   contact with a library, a version change, an unfamiliar method or a related test error.
   Record each affected path, exact command and outcome, revisions, known gaps, uncertainties,
   effects and any deviation. The coordinator inspects the actual changes and runs required
   checks independently of a worker's claims.
4. Stop on failure, an authorization boundary, unplanned effects or deviations. Before any
   retry, verify the previous executor has stopped or is harmlessly isolated. Reconcile
   uncertain effects against the authoritative system. Retry outstanding work only when
   authorized and when evidence and progress justify it within both the deadline and attempt
   budget. Continue from the last valid approval without restating unchanged work.

## Review

1. Freeze the authorized change and identify the complete range from its base through the
   candidate revision. Enumerate the affected paths and identify the approved plan. Bind
   review independence to this base, plan and change, including the observed identities and
   aliases of the coordinator, material planners, authors and prior reviewer attempts.
   Rebuild that history after material edits, resumptions or retries. Use the review operation
   of the read-only preview to check current identity evidence and exclusions.
   When the prospective attestation alone is unavailable, the coordinator may
   [preview a provisional candidate](../../../shared/codex-qwen.md#review-locality-and-approvals).
   Require verified contributor and prior attempt identities. Keep the candidate
   separate from permission to share material and from acceptance of its result.
2. Compare the entire authorized range with the union of current, verified phase receipts.
   A phase receipt must identify the applicable base, plan and candidate revision, covered
   paths and evidence. If coverage is missing, stale or uncertain, give the reviewer the
   complete authorized range. In every case verify requirements across phases, their
   interactions and edits made after any earlier review. Run checks that exercise the
   combined result. Recompute both coverage and planning exclusions after late edits.
3. Provide the bounded packet and the reviewer task template to an eligible independent
   reviewer through a separately authorized capability. Require a read-only review and
   preserve the packet and final result for independent verification. If the bounded offline
   adapter is used, declare the full `review.paths` and verified `phase_evidence`. Supply
   the structured answer and coverage required by that adapter. When all path receipts are
   current, its uncovered path list can be empty, while the review still verifies interactions,
   overall requirements and late edits against the frozen change. When any receipt is
   unproven, the adapter requires coverage of the full declared path list.
4. Accept only a complete `READY` result with verified findings, current coverage,
   reviewer independence and required checks. For the offline adapter, require
   [independent execution proof](../../../shared/codex-qwen.md#verify-a-delivered-review)
   for the actual prepared attempt and exact answer, including a reserve. Hold when
   provenance is unavailable or conflicts with the selection. A simulation qualifies
   only its synthetic case.
   Keep unresolved blockers with the file
   and line, evidence, impact and next check specified by the reviewer template. A
   `READY WITH FIXES` result holds completion. Include each next check in the required
   verification for the new candidate revision and bind actual results to that revision
   and final answer. After a negative code review, retain the original rejection and
   [reconcile all issues](../../../shared/codex-qwen.md#reconcile-a-rejected-change)
   on a new revision. Require a distinct read-only operation and full coverage of
   every current change path even when phase receipts are current. Exclude prior
   reviewers and require a fresh independent verdict. A malformed or missing
   answer remains held when the authorized attempts end.
   Retain the last verified checkpoint, blockers and next check for resumption.
5. Run the project lint and full test suite against the final revision. Resolve new lint
   failures and run all other applicable project checks.
   If a Sentrux baseline was required, repeat the CLI rule check and compare the complete
   before and after violation lists. Record both lists, the change in quality signal and any
   other required metrics. A new violation stops advancement. A quality signal drop greater
   than 100 points requires remediation or documented acceptance. For either accepted
   regression, obtain explicit approval, record the ADR reference, apply the
   `regression-accepted` issue label, include the comparison in the completion report and
   use the ADR reference in the issue close reason. Record the measured change in quality
   signal in the completion report even if neither threshold is reached.

## Finish

1. Prepare required change records and project artifacts. If this or any later edit changes
   the reviewed range, return to review for the new revision. Before committing, verify the
   final candidate against the latest authorization, required checks and independent verdict.
   Commit within the workflow's scoped local commit authority and project policy, with its
   normal hooks.
   A caller's restricted authority applies when it owns commits or issue updates.
2. Close the issue only after the verified result and required Git effects are recorded. List
   remaining gaps and separately authorized actions in the handoff. Leave a held issue open
   with the specific blocker and last verified state.
3. Reconcile the worktree inventory with Git and pass repository paths, run identifiers,
   retained entries and reasons to the caller or an authorized finisher. Verify that assigned
   workers and reviewers have stopped before releasing their worktrees. Require explicit
   authority for additional Git effects, including push, and for external publication.
