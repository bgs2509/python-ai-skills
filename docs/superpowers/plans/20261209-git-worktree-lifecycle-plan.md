# Git Worktree Lifecycle Implementation Plan

> For agentic workers: use `subagent-driven-development` or `executing-plans` after the design and execution scope are approved. Run the phases in order and track implementation in Beads.

**Goal** — Account for every branch and linked worktree created for a run. Remove eligible local branches and worktrees, and report a concrete reason for each one retained.

**Architecture** — The session coordinating the work records each worktree before dispatch, verifies the result before integration, and hands the run inventory to `/git-finish`. `/git-branch` uses the same Git checks for independent repository review. One shared procedure defines ownership, integration evidence, authorization, and cleanup order.

**Tools** — Git worktrees and refs, Python standard library, pytest, and the repository's existing skill validators.

## Phase 1 — Reproduce the failure and agree on the contract

1. Use `tg-video-downloader` as the read-only reference case. The December 8, 2026 run deleted `fix/branch-media-resubmission` and `chore/branch-finish-media-resubmission` and left 17 stage branches. Qwen ran in the worktrees. The coordinating session created the branches and performed integration and cleanup. The lifecycle applies to every executor.
2. Before changing the skills, run both existing workflows against temporary Git repositories. The `/git-finish` scenario creates an integration branch and delegated branches, copies the delegated changes with `git cherry-pick`, and asks the coordinator to finish its work. Record every deletion attempt, retained worktree and final claim. The `/git-branch --report` scenario includes a clean worktree whose run has ended. Record whether the report distinguishes a linked directory from an active executor. Use these scenarios for before-and-after checks under `writing-skills`.
3. Use a single local inventory per coordinating run and repository. Put it under `worktree-runs/` in the canonical Git common directory returned by `git rev-parse --path-format=absolute --git-common-dir`. This also works when the initiating checkout is a linked worktree. Give each run an opaque identifier. For each stage store its task reference, full Git ref, absolute worktree path, expected tip commit, assignment state, and target ref. After verification, store the accepted source tip, integration method and resulting destination commit where known. Record cleanup results and reasons in the same inventory. The coordinating session writes the inventory atomically and workers report results to it.
4. Define the following eligibility rules in the proposed shared reference `claude-home/worktree-lifecycle.md`.

   | Evidence | Outcome |
   |---|---|
   | Current checkout, base branch, locked worktree, running executor or a worktree still assigned for use | Keep and report the condition. |
   | Linked worktree without ownership evidence | Review its Git state. For deletion, require the user to confirm the worktree is no longer in use or the coordinator to confirm release. |
   | Uncommitted tracked changes, untracked files, or a Git operation in progress | Keep the worktree and report the condition. For ignored files that could be lost with the directory, report the finding and obtain a preservation or removal decision. |
   | Released clean worktree, expected tip confirmed, branch tip reachable from the verified base | Eligible for normal local cleanup within the authorized scope. |
   | Released clean worktree, tip outside the base history, every commit patch-equivalent to a base commit | Show that changes were transferred under different commit IDs. Require explicit confirmation for `git branch -D` on the named branch. |
   | Changes accepted after editing, combining commits, or resolving conflicts, with patch equivalence missing | Use the recorded source and destination commits to review the resulting changes. Keep the branch until that review and the applicable deletion confirmation are recorded. |
   | Missing evidence, a changed tip, or a Git check that failed | Keep and report the exact reason. Existing explicit discard procedures in `git-branch` still apply to branches the user chooses to abandon. |

5. Before any authorized deletion, recheck the branch tip, worktree registration and cleanliness, confirmed release, and destination commit. Serialize cleanup in the coordinator. Remove each linked worktree with `git worktree remove`, verify it is gone, then use `git branch -d` or the explicitly authorized `git branch -D`. If removal stops partway, preserve the remaining ref and record the step that succeeded. Repeat runs inspect current Git state before retrying. Keep remote operations within the existing rules of each skill.

## Phase 2 — Record run ownership and share Git checks

**Change set** — `claude-home/worktree-lifecycle.md`, a proposed `claude-home/scripts/git-worktree-state.py` with adjacent `test_git_worktree_state.py`, and `Makefile` to collect the new tests in `make test`.

1. Implement only the shared inventory operations and read-only Git checks needed by the two Git skills and the coordinating workflows. The helper accepts an explicit repository path and run identifier for inventory operations. Inspection can list all local refs and worktrees without a run identifier. Preserve paths with whitespace via `git worktree list --porcelain -z`. Use full `refs/heads/` names, argument arrays, and explicit handling of Git exit codes. The existing `git-finish-state.sh` provides the initial repository and base-branch probe.
2. Return independent evidence for ref existence, tip drift, whether a worktree is linked or locked, local changes, and integration into the requested base. Compare ancestry using `git merge-base --is-ancestor <tip> <base>`. When ancestry fails, use `git cherry <base> <branch>` to distinguish equivalent patches from unmatched patches. Treat Git errors as unknown and carry the error into the report. An equivalent patch alone does not authorize removal.
3. Write pytest fixtures that create real temporary Git repositories with a local test author and add worktrees for the cases below. Cover identical branch names across two repositories, paths with spaces, a missing or malformed inventory, stale evidence after a new commit, and a failed Git query. Assert the resulting evidence and that inspection preserves refs and worktree contents.
4. Run `python3 -m pytest claude-home/scripts/test_git_worktree_state.py claude-home/scripts/test_git_finish_state.py -q`. Add the new test file to the existing script-test group in `Makefile`.

## Phase 3 — Make `/git-finish` close the whole run

**Change set** — `Skills/git-and-sync/git-finish/SKILL.md`.

1. In Phase 1, reconcile the explicit run inventory with Git in each authorized repository. Include coordinator branches, delegated branches and temporary integration branches. Keep the existing documentation update before integration. If several runs are known and the requested one is ambiguous, ask which run to close before deleting anything. If no inventory exists, retain the established single-branch behavior and report any known linked worktrees with unverified ownership.
2. In Phases 2–4, finish the verified inventory even when invoked from the base branch. First integrate and verify the accepted changes in the correct target. Apply the shared eligibility rules to every recorded worktree and branch. Use the existing `--keep-branch` to retain the selected run's branches and worktrees, and `--no-push` to stop without a push. Collect approval for any patch-equivalent branch that requires `-D` using the existing user handoff. A failed gate for one branch records a reason and preserves that branch. Continue with unrelated cleanup only when its eligibility and authorization are independently established.
3. In the final phase, verify the refs and worktree registrations again. Report each entry as deleted, already absent, intentionally kept, or blocked, with its reason. Reserve the existing uppercase success verdict for a run whose inventory is fully accounted for and whose required cleanup succeeded. An intentional `--keep-branch` request is an accounted outcome. Keep the existing order with push last where applicable.
4. Verify a single-branch close, a multi-worktree close from the base branch, a second repository, `--keep-branch`, `--no-push`, a blocked worktree and resuming after one worktree was removed but its branch remained.

## Phase 4 — Make `/git-branch` review linked worktrees and copied changes

**Change set** — `Skills/git-and-sync/git-branch/SKILL.md`.

1. In collection, check the status of each linked worktree, ownership and release evidence when available, ancestry, and patch equivalence. Treat a linked checkout as evidence of a directory associated with a branch. Establish current use separately. Report clean released worktrees as potential cleanup targets. Retain the protections for the main checkout, base branch, locked, assigned, and active worktrees.
2. In classification, distinguish branches merged by ancestry, branches whose patches are already represented in the base, and branches with unmatched patches. Report local changes independently. Recent commit dates are supporting context and cannot override confirmed release or prove an executor is active.
3. Keep `--report` read-only. In deletion mode, present the exact branch and worktree list and obtain the existing explicit approval. For patch-equivalent branches, explain that the branch has a different history and obtain confirmation for `-D` per named branch. For any worktree with unknown ownership, require explicit confirmation that it is no longer in use before presenting destructive actions. Reuse the shared cleanup order and verify each outcome before reporting it.

## Phase 5 — Connect the workflows that create or integrate worktrees

1. In `Skills/grace/grace-execute/SKILL.md`, require the coordinator to register stage worktrees before dispatch whenever the plan uses them, confirm release after worker and reviewer activity ends, and record accepted changes as part of step integration. Pass the inventory to completion.
2. In `Skills/grace/grace-multiagent-execute/SKILL.md`, apply the same procedure to worktrees created for waves. Record acceptance after successful integration checks and reconcile retained worktrees at the phase and run boundaries.
3. In `Skills/development-workflows/do-multiagent/SKILL.md`, connect the existing merge-and-delete step and resumable run state to the shared procedure. Keep the coordinator responsible for cleanup once a branch is integrated and released. Reconcile the inventory before final reporting, including after interrupted runs.
4. The installed `using-git-worktrees` and `subagent-driven-development` are local Superpowers files outside this repository's canonical skill tree. Make the registration and handoff rule durable with one pointer in `claude-home/CLAUDE.md` to the shared procedure. Apply the pointer in the managed skills above, including the path where Superpowers launches workers. For a separately maintained Superpowers source, the change belongs in its worktree-creation step and the final handoff from subagent-driven development. Verify these entry points using the installed copies without making in-place edits to them. Add a pointer in `do-feature` Finish for the path that created worktrees directly, so it hands off the same inventory instead of duplicating cleanup.

## Phase 6 — Verify the workflows and prepare rollout

1. Run these cases in temporary repositories. Capture before-and-after refs and `git worktree list --porcelain` for every case.

   | Setup | Expected outcome |
   |---|---|
   | Merge a released clean stage branch; close from the base branch | Both the branch ref and linked worktree disappear. |
   | Create a stage commit, diverge the base with a separate commit, then cherry-pick the stage commit | Report equivalent patches. Preserve the branch until force deletion is approved for that branch. |
   | Cherry-pick with conflict resolution that changes the patch | Report unmatched patches and require review of the integration evidence. |
   | Stage branches with tracked edits, untracked files, ignored artifacts, locks, active executors and unknown ownership | Preserve each unsafe worktree and state the actual reason. |
   | Advance a branch after the preflight or reassign it before execution | Abort cleanup for that branch and report changed state. |
   | Remove a worktree successfully, then simulate branch-deletion failure | Keep the ref, report partial progress, and allow a resume that handles only the remaining step. |
   | Run `/git-branch --report`, `/git-finish --keep-branch` and `/git-finish --no-push` | Respect all three contracts. A second run produces accurate outcomes for already absent entries. |
   | Two projects have a branch with the same name | Act only on the authorized repository and run. |

2. Validate changed managed skill manifests using `~/.codex/skills/.system/skill-creator/scripts/quick_validate.py`, run `make test`, and record the outcomes of the before-and-after skill scenarios. Verify that the canonical files are resolved through the installed skill paths and that the tools honor the rules in both default and delegated execution modes. Update `CHANGELOG.md` in the implementation commit.
3. After implementation, run `/git-branch --report` on `tg-video-downloader` and confirm the current state from Git. Treat this as a separate review of pre-existing branches. Use the inventory from that report to present any later cleanup for approval.

## Acceptance criteria

- Every branch created by a run has a verified integration and cleanup outcome, or a recorded reason for retention.
- The December scenario reports every stage branch, including when invoked from the base branch after changes were brought over with `git cherry-pick`.
- A branch associated with another active task, a worktree with unsaved changes, or a branch that changed after preflight is preserved.
- Explicitly authorized cleanup is repeatable and its final report matches Git.

## Execution record — December 9, 2026

- Commit `f13e4f0` implemented the shared inventory, both Git skills, and the managed coordinator handoffs. Beads issue `python-ai-skills-68z` is closed.
- The local suite passed 893 tests with 11 tests skipped. Disposable Git repositories verified cleanup of a clean merged branch, retention of a cherry-picked branch pending explicit force approval, and retention of a worktree with local edits.
- Read-only inspection of `tg-video-downloader` found 18 branches in linked worktrees and no run inventory for those checkouts. Branch refs and worktree registrations matched before and after the inspection.
- Verification of delegated completion in `balanced` mode remains open in `python-ai-skills-zal`. Both disposable read-only attempts timed out before producing a final report.
