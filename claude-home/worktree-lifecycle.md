# Shared Git Worktree Lifecycle

The coordinator owns each branch and worktree from creation through verified integration and cleanup. The same procedure applies whether an implementer works inline, runs in another client, or uses a delegated model. A linked checkout on its own only establishes a directory–branch association. Establish release from the controller or an explicit user confirmation before deleting an unregistered checkout.

## Record a run

Resolve this reference to its versioned file. Use `scripts/git-worktree-state.py` from the directory containing the reference. The helper uses native Git without changing refs or worktrees. `record` writes only local metadata under `worktree-runs/` in the repository's Git common directory. A single coordinator serializes writes and cleanup for its run. Workers return results to that coordinator.

1. Choose one opaque run ID, such as a UUID, and keep it in the existing task or resume record. Create or attach the intended branch and worktree, then register them before giving a worker or reviewer access. For a branchless disposable checkout, keep its path in the coordinator's task state and use the same release and cleanliness checks before removing it. An implementation branch requires a full `refs/heads/` ref. A temporary integration branch also belongs in the run inventory.

   ```bash
   python3 "$worktree_state" --repo "$repo" record --run "$run" \
     --ref "$ref" --task "$task" --target "$base_ref" --worktree "$path" \
     --tip "$observed_tip" --state assigned
   ```

   Omit `--worktree` for a branch created without a separate checkout. Record the observed full commit ID. The target is the final intended local branch, even when changes pass through an integration branch first. Use the same run ID with an explicit repository path in each authorized repository. An already-running executor retains ownership until the coordinator verifies it has stopped. If the launcher creates a checkout only at dispatch, pre-create and register the checkout when supported. Otherwise register the returned checkout immediately and treat it as assigned until verified release.

2. Verify that every worker and reviewer using the checkout has stopped, then record its current tip as `released`. Reassignment records `assigned` with the current tip and clears prior integration and cleanup evidence. A native Git branch can be reused only after checking who already has it assigned.

   ```bash
   python3 "$worktree_state" --repo "$repo" record --run "$run" \
     --ref "$ref" --tip "$observed_tip" --state released
   ```

3. Verify the integrated output. Record the accepted source commit, integration method, and destination commit that contains the accepted work. The helper verifies the destination commit is reachable from the recorded target ref. Keep the original source ref until this evidence can be checked after integration.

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

## Recheck and clean up

Apply the invoking skill's authorization and flags. `/git-branch --report` uses read-only inspection. Existing remote and push policies remain the authority for remote operations. Announce only observed outcomes.

| Evidence | Decision |
| --- | --- |
| Base ref, current checkout, main checkout, locked checkout, assigned owner, known active executor or unresolved ownership | Retain. A manual cleanup of an unregistered checkout requires explicit confirmation that it is no longer in use and the invoking skill's deletion authorization. |
| Tracked edits, untracked files, Git operation in progress, or status or inventory error | Retain and report the condition. Resolve the cause and inspect again before proceeding. |
| `index_flags` contains `assume-unchanged` or `skip-worktree` | Retain. Git status can hide edits in entries with these flags. Review the affected files and verify their preservation or restore ordinary status checks before considering removal. |
| Ignored files or directories | Retain until the user separately confirms removal of those artifacts or their preservation is verified. Record the decision, then recheck for additional files. |
| Recorded path still exists but is detached, on another branch, no longer registered or owned by another run | Retain and resolve the discrepancy. A missing ref alone is insufficient to say its worktree was removed. |
| Released, clean, expected tip unchanged, `relation: merged` | When authorized, normal removal with `git branch -d` is eligible after worktree removal. |
| Released, clean, expected tip unchanged, `relation: equivalent` | Show that equivalent patches were found in the base history. Git patch comparison ignores whitespace, and later commits may have changed or reverted the result. Check the current destination before relying on its contents, then get explicit confirmation of `-D` for the named branch. |
| `relation: unmatched` or `unknown`, or changed base or tip since confirmation | Preserve it pending review. For accepted changes that were adapted or combined, review the recorded source and destination against the verified target before seeking explicit `-D` confirmation. Follow `git-branch`'s existing approved discard process when the user explicitly chooses to abandon unmatched work. |

For each authorized cleanup, start from the intended base checkout or an authorized checkout outside the worktree being removed. Run native Git without repository-local environment variables that redirect the repository, index or worktree. `git rev-parse --local-env-vars` identifies those variables. Reinspect immediately before acting and compare the current tip, base tip, registration, path and release evidence with the evidence used for authorization. If any change affects eligibility or the user's approval, stop that branch. Issue commands serially.

1. If a separate worktree exists, run `git worktree remove "$path"`. Use normal removal. Verify the registration and path are gone before touching the ref. A failed removal leaves the ref available. An interrupted attempt that already removed the worktree can resume with ref verification.
2. Verify the branch still points to the authorized tip and the destination has not changed. For normal cleanup run `git branch -d -- "${ref#refs/heads/}"`. Only with explicit named force-deletion approval run `git branch -D -- "${ref#refs/heads/}"`. Never treat a refusal from `-d` as permission for `-D`.
3. Reinspect and record the actual outcome. Verify both ref and worktree absence before reporting `deleted` or `already_absent`. A retained or partially removed entry gets `kept` or `blocked` and a reason. Reconcile all entries before the final verdict and any authorized push.

   ```bash
   python3 "$worktree_state" --repo "$repo" record --run "$run" \
     --ref "$ref" --outcome "$outcome" --reason "$reason"
   ```
