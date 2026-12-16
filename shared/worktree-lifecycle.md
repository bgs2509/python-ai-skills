# Shared Git Worktree Lifecycle

The coordinator owns each branch and worktree from creation through verified integration and cleanup. The same procedure applies whether an implementer works inline, runs in another client, or uses a delegated model. A linked checkout on its own only establishes a directory–branch association. Establish release from the controller or an explicit user confirmation before deleting an unregistered checkout.

## Reconcile the approved issue graph

1. After breakdown approval and before reading readiness, the coordinator establishes the
   approved issue graph in the intended repository's Beads store. Use the same step on resume.
   A preview ends before tracker changes. With existing issue IDs or `--ready`, check the
   identities and current dependencies within the selected scope. The selection grants no
   authority to create issues or change dependencies. Resume under the original source of
   authority and any explicitly accepted plan revisions.
2. Validate the approved dependency order and persist a distinct stable reference for each item in
   the existing plan or resume record before making any tracker changes. Reuse an issue only
   after confirming its identity, scope and ownership. For an approved missing issue, use
   `bd create --external-ref` with the stable reference, then verify the resulting issue ID
   and scope in Beads and record the mapping. If resuming or the creation receipt was lost,
   look up that exact reference across issue statuses with `bd list --all --limit 0 --external-ref`.
   Create only after confirming absence in the correct store and that no previous create is
   still pending. Hold the affected item if the lookup fails, matches multiple issues,
   maps two plan items to one issue, or disagrees with the recorded identity or approved
   ownership. A title match alone is insufficient.
3. Resolve approved edges to the verified issue IDs. Read the stored edges and reuse those
   already verified. Add only missing authorized blocking edges through `bd dep add`, with
   the dependent ID first and the predecessor ID second. Confirm the stored direction and
   type and reread the scoped graph before selecting ready work. Hold affected work on
   unexpected dependencies, missing endpoints, cycles or conflicting ownership until
   resolved under the applicable approval. Independent work may proceed only with a complete
   verified dependency graph for that work. Leave unrelated issues and dependencies intact.

## Select ready work

For a sequential or parallel schedule, the main coordinator writes Beads and serializes
integration. Keep intended behavior, stable issue order and acceptance criteria in the accepted
plan. Read current Beads dependencies and readiness. Verify actual Git and review evidence
before marking predecessors complete for dispatch. Archived breakdowns, reports, an issue
status alone or an equivalent patch cannot prove current acceptance.

Run the [read-only selector](../scripts/select_ready_work.py) with `python3 -B` and a JSON object
on standard input. Build the snapshot from current observations using these fields:

| Field | Observation |
| --- | --- |
| `plan` | Ordered list of scoped issue IDs from the accepted plan. |
| `dependencies` | Object mapping each issue ID to its current Beads blocking predecessor IDs. Include a record for each referenced predecessor, also when it is outside the planned work. |
| `beads_ready` | List of scoped IDs currently ready in Beads after checking claims and status. |
| `verified_closed` | IDs confirmed closed in Beads with verified acceptance in the current target history. |
| `reserved` | IDs whose assignment, proposed result or unresolved effect still reserves write paths, including stopped owners awaiting reconciliation. |
| `held` | IDs with unresolved scope, authority, ownership, failure or evidence. Keep reservations for any such issue that can still affect other work. |
| `write_sets` | Object mapping IDs to explicit canonical repository-relative file paths. Account for all authorized derived writes and both paths of a move. Omit an unknown set. An empty set requires verified read-only scope. |
| `limit` | Available dispatch slots after accounting for active or possibly active assignments. |

The selector rejects incomplete dependency records, cycles, duplicate JSON keys and competing
reservations. It emits `dispatch` in stable plan order and `blocked` with reasons for unselected
pending items. If an issue appears closed and ready, held or reserved, it holds that issue and
affected dependents pending reconciliation. A previously accepted issue also needs current
verification of its blocking predecessors throughout the dependency chain. A reservation with
unknown paths prevents safe overlap checks. Validate repository identity and resolve physical
path aliases and symlinks before supplying write paths. Recheck issue state, ownership and
scope before each claim and assignment. The output supplies candidates only. A single coordinator serializes
claims and reservations, and retains them until actual effects and ownership are reconciled.

## Record a run

Resolve this reference to its versioned file. Use `scripts/git-worktree-state.py` from the directory containing the reference. The helper uses native Git without changing refs or worktrees. `record` writes only local metadata under `worktree-runs/` in the repository's Git common directory. A single coordinator serializes writes and cleanup for its run. Workers return results to that coordinator.

1. Choose one opaque run ID, such as a UUID, and keep it in the existing task or resume record. Create or attach the intended branch and worktree, then register them before giving a worker or reviewer access. For a branchless disposable checkout, keep its path in the coordinator's task state and use the same release and cleanliness checks before removing it. An implementation branch requires a full `refs/heads/` ref. A temporary integration branch also belongs in the run inventory.

   ```bash
   python3 "$worktree_state" --repo "$repo" record --run "$run" \
     --ref "$ref" --task "$task" --target "$base_ref" --worktree "$path" \
     --tip "$observed_tip" --state assigned
   ```

   Omit `--worktree` for a branch created without a separate checkout. Record the observed full commit ID. The target is the final intended local branch, even when changes pass through an integration branch first. Use the same run ID with an explicit repository path in each authorized repository. For scheduled work, pre-create or attach and register the source ref and worktree before dispatch. Hold the assignment if the launcher cannot accept a pre-registered checkout. An already-running executor retains ownership until the coordinator verifies it has stopped.

2. Verify that the assigned worker and reviewer have stopped, and that any other authorized users of the checkout have stopped. If either role was never launched, verify that it has no active assignment. Record the current tip as `released` and save both stop observations with the assignment. A result alone cannot establish that its producer stopped. A changed tip requires explicit reassignment or a new release. For reassignment verify the previous owners have stopped, check the current registration, and record `assigned` with the current tip before giving access. Reassignment clears prior integration and cleanup evidence. A different task or target needs a separate assignment and clear ownership before proceeding.

   ```bash
   python3 "$worktree_state" --repo "$repo" record --run "$run" \
     --ref "$ref" --tip "$observed_tip" --state released
   ```

3. Verify the integrated output for any method. Record the accepted source commit, integration method, and destination commit that contains the accepted work. The helper verifies the destination commit is reachable from the recorded target ref. For `merge` it also verifies the source is reachable from the destination. With rewritten history, verify the accepted change in the destination tree. Keep the original source ref until this evidence can be checked after integration.

   ```bash
   python3 "$worktree_state" --repo "$repo" record --run "$run" \
     --ref "$ref" --tip "$observed_tip" --accepted-source "$observed_tip" \
     --destination "$destination_commit" --method "$integration_method"
   ```

4. Pass each authorized repository path and its run ID to the coordinating session's finalization. Use this evidence when work resumes after interruption. List inventories and inspect from the intended base checkout. Explicitly select a run rather than inferring ownership from branch names, paths, or timestamps.

   ```bash
   python3 "$worktree_state" --repo "$repo" runs
   python3 "$worktree_state" --repo "$repo" inspect --base "$base_ref" --run "$run"
   python3 "$worktree_state" --repo "$repo" inspect --base "$base_ref"
   ```

   Omitting `--run` lists all local branches for repository review and includes detached checkouts under `unassociated_worktrees`. Selected-run inspection includes recorded branches whose refs disappeared and still reads all inventories to report other owners. For separate targets, inspect against each target. Compare `base`, `base_tip`, the branch `tip`, `record.target` and `record.tip`. Check `recorded_worktree`, `recorded_path_exists`, `tip_changed`, `inventory_errors`, branch and checkout `errors`, and all owner states. A recorded integration with `integration_on_base: false` needs review even if an earlier run recorded a destination commit. Validate separately that the target is appropriate for the user's request.

## Verify integration and release dependents

1. Reconcile from the last accepted destination before taking another effect. Inspect the
   selected run, actual source and target refs, worktree registration and ownership, current
   plan and Beads status. Verify the stopped worker and reviewer, current release and review
   receipts, and actual changed paths. Missing ownership, a missing source that was not
   verified as cleaned up, or a stale tip holds the affected work. Leave the owned worktrees
   and surviving refs available. Disjoint independent work may continue after reconciliation.
2. Take proposals in stable plan order within the currently eligible queue. Verify the
   reviewed plan, source tip and base immediately before integration. If the base moved,
   compare the proposed change against the new base, recompute affected review coverage and
   recheck the combined result. If you cannot prove current coverage, obtain review of the
   complete authorized range. Resolve conflicts only within the accepted write scope. A
   behavioral change invalidates affected review and acceptance evidence. Obtain fresh
   approval for a material scope change before doing that work.
3. Keep the original source ref and build the proposed result against the checked base in a
   registered integration worktree or branch. Run the required combined checks on the actual
   result, including applicable project-wide gates. On a failure preserve the contributing
   source revisions and the proposed result for diagnosis and hold promotion. Recheck expected source and
   target tips immediately before advancing the authorized local target. Verify its actual
   destination revision and tree contents after advancement. Record the accepted source and
   actual destination as in step 3 of [Record a run](#record-a-run). An earlier isolated test
   or mechanical ancestry check alone cannot establish that the intended result still holds.
4. When a receipt was lost after a local commit, inspect the existing commit and exact changed
   paths and recover the missing checks without repeating a verified edit. When integration
   was interrupted, first inspect the actual destination and any Git operation in progress.
   If the destination already contains the intended result, verify that result and reconstruct
   any missing receipt before resuming. Verify both the accepted source and destination and
   rerun affected combined checks. If an operation is pending or the observed effect is
   ambiguous, freeze the affected entry until ownership and effect are known. Do not retry an
   uncertain commit, merge or closure.
5. After verifying the recorded integration and actual target, reread the issue. Close only
   an issue that still needs closure and confirm the resulting status in Beads. Recompute the
   ready set before releasing dependent issues. Retain unaffected evidence and carry forward
   the original deadline, attempt budget and unresolved holds. Use the existing plan or issue
   record and run inventory for resume evidence.

## Recheck and clean up

Apply the invoking skill's authorization and flags. `/git-branch --report` uses read-only inspection. Existing remote and push policies remain the authority for remote operations. Announce only observed outcomes.

Before removing any scheduled result's worktree or branch, verify both the release receipt for
the current source and the integration receipt identifying the accepted source and verified
destination. Apply this prerequisite for every branch relation, including equivalent patches
and adapted integrations, and when resuming interrupted cleanup. A missing, stale or
unverifiable receipt holds the remaining worktree and branch. Apply the existing approved
discard procedure for non-scheduled work as directed by the invoking skill.

| Evidence | Decision |
| --- | --- |
| Base ref, current checkout, main checkout, locked checkout, assigned owner, known active executor or unresolved ownership | Retain. A manual cleanup of an unregistered checkout requires explicit confirmation that it is no longer in use and the invoking skill's deletion authorization. |
| Tracked edits, untracked files, Git operation in progress, or status or inventory error | Retain and report the condition. Resolve the cause and inspect again before proceeding. |
| `index_flags` contains `assume-unchanged` or `skip-worktree` | Retain. Git status can hide edits in entries with these flags. Review the affected files and verify their preservation or restore ordinary status checks before considering removal. |
| Ignored files or directories | Retain until the user separately confirms removal of those artifacts or their preservation is verified. Record the decision, then recheck for additional files. |
| Recorded path still exists but is detached, on another branch, no longer registered or owned by another run | Retain and resolve the discrepancy. A missing ref alone is insufficient to say its worktree was removed. |
| Released, clean, expected tip unchanged, `relation: merged` | When authorized, normal removal with `git branch -d` is eligible after worktree removal. |
| Released, clean, expected tip unchanged, `relation: equivalent` | Show that equivalent patches were found in the base history. Git patch comparison ignores whitespace, and later commits may have changed or reverted the result. Check the current destination before relying on its contents, then get explicit confirmation of `-D` for the named branch. |
| `relation: unmatched` or `unknown`, or changed base or tip since confirmation | Preserve it pending review. For accepted changes that were adapted or combined, review the recorded source and destination against the verified target before seeking explicit `-D` confirmation. For non-scheduled work, follow `git-branch`'s existing approved discard process when the user explicitly chooses to abandon unmatched work. |

For each authorized cleanup, start from the intended base checkout or an authorized checkout outside the worktree being removed. Run native Git without repository-local environment variables that redirect the repository, index or worktree. `git rev-parse --local-env-vars` identifies those variables. Reinspect immediately before acting and compare the current tip, base tip, registration, path and required receipts with the evidence used for authorization. If any change affects eligibility or the user's approval, stop that branch. Issue commands serially.

1. If a separate worktree exists, run `git worktree remove "$path"`. Use normal removal. Verify the registration and path are gone before touching the ref. A failed removal leaves the ref available. An interrupted attempt that already removed the worktree can resume with ref verification.
2. Verify the branch still points to the authorized tip and the destination has not changed. For normal cleanup run `git branch -d -- "${ref#refs/heads/}"`. Only with explicit named force-deletion approval run `git branch -D -- "${ref#refs/heads/}"`. Never treat a refusal from `-d` as permission for `-D`.
3. Reinspect and record the actual outcome. Verify both ref and worktree absence before reporting `deleted` or `already_absent`. A retained or partially removed entry gets `kept` or `blocked` and a reason. Reconcile all entries before the final verdict and any authorized push.

   ```bash
   python3 "$worktree_state" --repo "$repo" record --run "$run" \
     --ref "$ref" --outcome "$outcome" --reason "$reason"
   ```
