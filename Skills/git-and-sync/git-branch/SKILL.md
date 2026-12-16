---
name: git-branch
description: >
  Use when the user calls /git-branch or asks to audit or clean up repository branches,
  compare branches with the base branch, or review stale linked worktrees. For closing a
  specific session or run, use git-finish. For committing changes, use git-commit.
argument-hint: "[--report for read-only inspection] [--stale-days N (default 30)] [--include-remote to report remote-tracking branches]"
---

# /git-branch — Branch Triage & Cleanup

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes) and [Git operation boundary](../../../claude-home/codex-qwen.md#git-skill-operations). Read the [shared worktree lifecycle](../../../claude-home/worktree-lifecycle.md) for evidence, eligibility, and cleanup order. This skill reports before acting and does not auto-transition to other skills.

## Phase 1 — Collect evidence

1. Confirm the physical checkout root and Git common directory. Stop outside a working tree. Read `git branch --show-current` and identify the main checkout and the checkout from which the user invoked this skill. Protect both checkouts. Clear repository-local Git environment overrides for each native check and disable optional index locks and configured filesystem monitoring for inspection. With `--report`, record exact refs and worktree registrations before and after the report. Compare the bytes and presence of tracked files and the index in each inspected accessible checkout. Report evidence you could not verify and hold any write.
2. Detect the base from `git symbolic-ref --quiet refs/remotes/origin/HEAD`. Convert an existing `refs/remotes/origin/<name>` target to `refs/heads/<name>` and verify the local branch exists with `git show-ref --verify --hash`. If unavailable, check for `main` and `master`. If the base is still ambiguous or missing, use `git for-each-ref` and `git worktree list --porcelain -z` for the local inventory and mark integration unknown. Ask which base to use only when continuing toward deletion. The diagnosis makes no ref changes.
3. Resolve the [shared inspector](../../../claude-home/scripts/git-worktree-state.py) relative to this skill's real source. Run `python3 -B "$inspector" --repo "$repo" inspect --base "$base_ref"` against the intended project. Use the full base ref. With no run selected, inspect all local branches and worktrees. Use run inventories and explicit coordinator evidence to determine whether a worktree is assigned, released, or of unknown ownership. A linked checkout establishes the location of a worktree. Determine active use independently.
4. Check each linked worktree against the shared protection rules, including local changes, index flags that hide edits, ignored artifacts, unfinished Git operations, and locks. Include detached worktrees separately. Check branch tip, ancestry, and patch equivalence against the verified base. Record errors or ambiguous ownership with the affected branch. An empty or failed Git result does not prove a branch is safe to remove.
5. Collect metadata for each branch. The current branch's local changes are relevant to its own status and do not block inspection of other branches.
   ```bash
   git for-each-ref \
     --format='%(refname)%00%(committerdate:relative)%00%(committerdate:iso8601)%00%(upstream)%00%(upstream:track)%00%(authorname)' \
     refs/heads/
   ```
   Read the fields using NUL bytes within each Git output record. Use complete ref names when matching rows.
6. With `--include-remote`, list the exact local tracking refs and their symbolic targets with `git for-each-ref --format='%(refname)%00%(symref)' refs/remotes/`. With authority to contact the verified `origin`, `git remote prune origin --dry-run` can show which tracking refs have stale remote counterparts. Under local-only restrictions or when that read fails, report freshness as unverified. If the base is the only local branch, report that finding and any relevant worktree or remote evidence.

## Phase 2 — Classify and report

Report each local branch once, in the first applicable group below. Include its worktree path and ownership evidence when present, local changes, integration status, last commit date and age, and whether commits appear unpushed based on the available upstream comparison. Put evidence that prevents cleanup alongside the affected branch.

1. **Protected or blocked** — base branch, a branch in the invoking checkout or main checkout, an active or assigned worktree, a locked or locally modified worktree, an unfinished Git operation, a symbolic branch ref, a changed tip, or failed Git checks. Confirm an explicit disposition before removing a worktree that contains ignored artifacts. Preserve ambiguous state and explain the missing evidence.
2. **Merged by ancestry** — the tip is reachable from the verified base. A branch without a checkout or with a clean released linked worktree is a candidate for `git branch -d`.
3. **Equivalent patches in the base history** — the original tip is outside the base history and Git found equivalent patches for all compared commits. Verify any claim that the current base still contains the accepted changes. A branch without a checkout or with a clean released linked worktree may be proposed for explicitly approved `git branch -D`.
4. **Unmatched changes** — identify commits that Git did not find in the base. If the run recorded integration after changes to the patch, review the source and destination commits before proposing deletion. For unverified integration, use commit age and upstream status to describe likely activity or potential abandonment as hypotheses. An unmerged branch younger than 7 days or with apparently unpushed work is likely active by default. An old unmerged branch is potentially abandoned after `--stale-days` (default 30 days). Throwaway names such as `tmp/*`, `scratch/*`, `wip/*`, and names ending in `-bak` or `-old` support the report. Require explicit permission to discard unmerged work.

Linked worktrees of unknown ownership can be described in the appropriate group, but stay out of the list of proposed deletions until the user confirms each is no longer in use or the coordinator provides release evidence. Recent commits and missing upstream tracking alone cannot override verified release, prove activity, or invalidate independently verified integration evidence.

With `--report`, finish after the grouped report and the identity and byte comparisons. The invocation is read-only and needs no confirmation questions. If refs, checkout bytes or index bytes moved during the report, label the affected evidence stale and give the observed reason. Format the report as a list, without tables. Distinguish blocked worktrees, eligible worktrees and branches, and remote-tracking refs.

## Phase 3 — Obtain explicit confirmation and clean up

1. Present the exact branch and, where applicable, worktree paths to be removed. Ask which entries the user approves. The ordinary recommendation is clean released entries merged by ancestry. For a worktree of unknown ownership, establish release first, then request deletion confirmation.
2. Explain before any force deletion that `-D` removes the original branch ref and its unique commit history even when equivalent patches exist elsewhere. Obtain explicit confirmation for `-D` per named branch. For unpushed commits, warn about data loss and obtain a second explicit confirmation before force-deleting. For an unmatched change, the approval must cover either the reviewed integration or abandonment of the work.
3. Execute [shared cleanup](../../../claude-home/worktree-lifecycle.md) from outside the linked worktree. Recheck evidence before acting. Verify worktree removal before deleting the branch, and verify both afterward. Recheck the approved full local ref with `git show-ref --verify --hash`. Derive the branch name by removing the leading `refs/heads/` once. Use `git branch -d -- "$branch_name"` for ancestry and stop on unexpected refusal. Use `git branch -D -- "$branch_name"` only for the separately approved force path. Report partial cleanup and the remaining ref if deletion fails after removal of the worktree.
4. Report exactly what was deleted, already absent, kept, or blocked. Include the reason for each retained item and distinguish verified Git results from the user's unexercised approvals.

Remote refs stay report-only. `--include-remote` expands inspection only. When the report calls for a remote deletion command, show `git push origin --delete "$remote_ref"` with the exact branch ref under `refs/heads/` at the verified origin. A symbolic tracking ref supplies no deletion target. This skill never executes a push or commits local changes.
