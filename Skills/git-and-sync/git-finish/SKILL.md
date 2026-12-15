---
name: git-finish
description: >
  Use when the user asks to close the current session or run and its Git work, including any
  delegated branches and worktrees. TRIGGER: /git-finish, "закрой сессию", "заверши работу в сессии",
  "слей ветку", "заверши ветку", "merge and push", "finish this branch", "wrap up the session",
  "git finish", "гит финиш", or equivalent. Supersedes
  superpowers:finishing-a-development-branch. SKIP: commit only (git-commit), audit all branches
  (git-branch), repo sync (project-sync), or issue sync (beads-sync).
argument-hint: "[--base <branch> to override detection] [--no-push to stop after cleanup] [--keep-branch to merge without deleting]"
---

# /git-finish — Close the work of the current session

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes). Read the [shared worktree lifecycle](../../../claude-home/worktree-lifecycle.md) for run inventories, evidence, and cleanup order.

> **Docs and plans → merge → delete → push → verdict.** Docs and plans always run, and
> always first. The verdict is always the last line.
> Worker/utility skill: it does NOT auto-transition to other skills.

## The two guarantees

1. **Phase 1 runs first once the invocation arguments are accepted.** Bring the
   documentation and plans up to date on the base branch, in detached HEAD, with a dirty
   tree, outside Git, and with any accepted flags. Repository state and later stop
   conditions never skip this phase. A session that ends with stale plans leaves the
   next session to act on a description of work that no longer matches the code.
2. **The run ends with an uppercase verdict** (Phase 6) — on success AND on every stop.
   A run that stops without a verdict looks the same as a run that was cut off.

## Why the order is the contract

Docs first, so the documentation change is part of the history that gets merged and
pushed, not an orphan commit made afterwards. Push last, so the remote only ever receives
a state that is already merged, already verified and already cleaned up. Pushing the
work branch first inverts this: the remote gains a branch that must be deleted later, and
a half-finished branch on the remote is what other machines will pull.

**Calling this skill IS the explicit push authorization** the global Git Push Policy
requires for the base-branch push in the repositories explicitly in scope. Remote branch deletion requires separate approval.
`--no-push` skips both push operations. Apply these rules with every executor.

## Waiting for delegated execution and recovering from failure

Use a process the calling session can poll while it runs. Keep sanitized command start
and completion events, exit codes, retry messages, and the reason reported for each
error. Keep the final agent message and the `turn.completed` or `turn.failed` event.

1. **Monitor the process.** Poll at short intervals and honor any deadline the user
   supplied. Follow the shared recovery procedure for quiet runs and retryable failures.
2. **Verify the result.** A completed workflow requires `turn.completed`, a successful
   process exit, and a Phase 6 verdict as the final line. Before reporting a success
   verdict, independently verify the Git result. Relay a verified workflow stop with
   its Phase 6 stop verdict.
3. **Recover from an execution failure.** Follow the shared takeover rule when the
   executor is unavailable, the run fails, or the required completion evidence is
   missing. Confirm the process stopped and check the repository. Check the remote
   if a push may have started. If recovery is blocked, report the last confirmed
   phase and the reason, then end with the Phase 6 stop verdict.

## Phase 1: Documentation and plans (ALWAYS, FIRST)

### 1.1 Inventory what the session did

Use the session record and the selected run inventory to identify what this session did. Cross-check both against Git. Collect from the conversation:

1. Files created, edited or deleted, and the commits made.
2. Plans written or followed — plan files (`docs/superpowers/plans/*.md`, `plan.md`,
   `docs/development-plan.xml`, specs), with the step the session reached in each.
3. bd issues created, claimed, worked on or discovered.
4. The harness task list, if one was used (`TaskList`).

First identify the intended run and scope per repository. Include each coordinator branch,
delegated branch and temporary integration branch recorded for that run. Use the shared
inspector with the selected run identifier, verified base ref, and repository path per
repository. Discover inventories with the shared `runs` command when the session record does
not identify one. When several runs could be the requested run, report the ambiguity and ask
which one the user means before operating on any of their branches. A missing inventory
preserves the single-branch workflow. Report any known additional worktrees with unverified
ownership instead of counting them as cleaned up. An unreadable or malformed selected
inventory is a blocker for its repository and cannot be treated as missing.

Run the [repository and base probe](../../../claude-home/scripts/git-finish-state.sh) and status check for each authorized repository:

```bash
~/.claude/scripts/git-finish-state.sh .            # add --base <branch> when given
```
```bash
git status --porcelain
```

The probe prints `mode` (`no-git` / `detached` / `unknown-base` / `base` / `branch`),
`branch`, `base`, `main_root`, `worktree` (empty unless the branch lives in a linked
worktree), `remote`, `branch_on_remote`, `ahead_of_origin`, any `error=` lines, then
`git log --oneline -20` and `bd list --status=in_progress`. It runs inside the Bash
sandbox and never touches the network, so the remote fields reflect the last fetch, and
it leaves out `git status`, which inside the sandbox lists the sandbox's mount points as
untracked files — hence the second, plain `git status` call (git runs outside the sandbox
as its own command). `ahead_of_origin` is a preview only: Phase 1.4 may add commits, and
Phase 5 recounts before pushing. Every separate call at the end of a long session
re-reads the whole context (measured 2026-10-13: 12 requests per run at ~400k tokens
each), so reuse the probe results for Phase 2.

Uncommitted changes split in two. **Changes this session made** are part of closing it:
commit them in Phase 1.4, in logical conventional commits, after the check that proves
them (tests, linter). **Changes this session did not make** (another session sharing the
checkout) are never committed here — list them in the report and leave them alone.

### 1.2 Update the documentation the session invalidated

In this repo that is at minimum:

- `CHANGELOG.md` — an entry under `## [Unreleased]`, in the right subsection
  (Added / Changed / Fixed / Removed), per Keep a Changelog.
- `AGENTS.md` — skill catalog rows, grouped lists and **counters** (`CLAUDE.md` is a symlink to it; Edit refuses the link).
- `claude-home/CLAUDE.md` — the global counters, when the skill set changed.
- `README.md` and any doc that describes behavior the session changed.

In another project, apply the same test: which document now states something the code
no longer does. In a GRACE project whose module boundaries changed, say in the report
that `grace-refresh` is due — this skill does not run it (no auto-transition).

**Verify every counter against the filesystem, never against the old number.** In `python-ai-skills`, use the same depth as the installer; in another repository, use its own discovery rule:

```bash
find Skills -mindepth 3 -maxdepth 3 -type f -name SKILL.md | wc -l
```

### 1.3 Bring the session's plans up to date

1. **Plan files** — mark the steps the session completed as done; for a step done
   differently than planned, write "deviated, see commit `<hash>`" (global SSoT drift
   rule: execution drift → the commit wins); leave unfinished steps open and visible.
2. **bd** — `bd close <id> --reason="..."` for finished issues; `bd update <id>
   --notes="..."` for issues still in progress, with where the work stopped;
   `bd create` for every leftover the session found but did not do.
3. **Harness task list** — it is a within-session scratchpad and records nothing; any
   task still open in it that must outlive the session goes into bd.

### 1.4 Commit and report

Commit on the current branch with a conventional message (`docs(<scope>): ...`), hooks
NOT bypassed. Outside a git repo nothing is committed.

Then report, as a numbered list, every document and plan **updated**, and every one
**checked and found current**. Silence is indistinguishable from having skipped the
phase.

## Phase 2: Mode (read-only)

Use the `git-finish-state.sh` output of Phase 1.1 for checkout mode and base detection.
The detected checkout mode is independent of whether the run inventory contains branches
that still need integration or cleanup. Apply these rules per authorized repository.

1. `git rev-parse --is-inside-work-tree` fails → **mode `no-git`**: go to Phase 6.
2. `git branch --show-current` empty → **mode `detached`**: report it and go to Phase 6.
   A selected run whose entries still require action is blocked until the coordinator
   resumes it from an authorized checkout.
3. **Detect the base branch.** Do NOT trust `origin/HEAD` alone — in a repo where it was
   never configured, `git rev-parse --abbrev-ref origin/HEAD` exits non-zero and prints
   the literal string `origin/HEAD`, and `git symbolic-ref --short
   refs/remotes/origin/HEAD` fails with "is not a symbolic ref". Both were observed in
   this very repository. Detection order:
   ```bash
   BASE=$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's#^origin/##')
   [ -z "$BASE" ] && for b in main master; do
       git show-ref --verify --quiet "refs/heads/$b" && BASE=$b && break
   done
   ```
   `--base` was passed → it wins. Still empty → **mode `unknown-base`**: STOP and ask the
   user for the base branch; never continue to Phase 3 without one. Never hardcode
   `master`: the user may say "master" while the repo's base branch is `main`.
4. Current branch equal to `$BASE` → **mode `base`**. Check any selected run for pending
   integration in Phase 3 and always reconcile it in Phase 4. With no run inventory, go to
   Phase 5. Otherwise the checkout is **mode `branch`** and continues to Phase 3. A verified
   target in one repository does not establish a target in another. If the run's target
   differs from the detected or requested base, resolve the discrepancy before acting.
   An `error=` line in the probe is a reported blocker for the affected repository.
5. **Report the plan** — mode, base, run and repositories in scope, tracked branches and
   worktrees, pending integration, and any remote branch action that needs separate approval.

## Phase 3: Integrate accepted work into the base locally

For a selected run, verify the recorded integration of every accepted result into the
correct target. Integrate the accepted coordinator result or confirmed pending branches
where needed. Reuse verified integrations, including accepted results transferred under
different commit IDs. A recorded stage branch is evidence that the branch belongs to the
run. Before integrating its changes, verify independent acceptance and the intended result.
If the base already contains the accepted result, proceed to Phase 4 without repeating the
merge. Without a run inventory, use the existing single-branch merge below.

**Standing in a linked worktree → leave it first.** The base branch is checked out in
the main clone, so `git checkout "$BASE"` fails inside the worktree. A session that
entered the worktree with `EnterWorktree` is also fenced into it: the harness refuses
`cd <main clone> && git …` until the session leaves. Call `ExitWorktree` with
`action: "keep"` (load its schema via ToolSearch first if it is deferred) — `keep`, never
`remove`: the branch is not merged yet. The session returns to the main clone; run
Phases 3–5 from there. Without `EnterWorktree`, plain `cd "$MAIN_ROOT"` is enough.

```bash
git checkout "$BASE"
git pull --ff-only          # skip when there is no remote
git merge --no-ff --no-commit <branch>
```

`--no-commit` leaves the merge open so conflicts are resolved and inspected before
anything is recorded.

**Run these one per Bash call and read each exit code before the next.** A failed
`git pull --ff-only` (no credentials in the sandbox, diverged base) → STOP and report;
merging onto a base that was never synced is how a later push gets rejected. Observed
2026-10-13: the pull died on `could not read Username`, results arrived out of order,
and the merge went ahead as if the pull had succeeded.

**On conflict — resolve, never abandon:**

1. `git diff --name-only --diff-filter=U` — the conflicting files.
2. **Append-only files (`CHANGELOG.md` is the usual one): keep BOTH sides.** Two
   branches adding entries to the same `### Added` section is not a disagreement — each
   entry describes work that genuinely happened. Deleting either loses history.
3. Real semantic conflicts: resolve on the merits, and say in the report which side won
   and why.
4. Verify no markers survive: `grep -n '^<<<<<<<\|^=======$\|^>>>>>>>' <file>`.
5. `git add <files>` and commit the merge with a message that states *why* the branch
   existed, not just that it was merged.

**Then verify the merged result** — the tree about to be published is a tree no test has
ever run on:

```bash
grep -q '^test:' Makefile && make test    # or pytest / npm test / cargo test
```

**Red tests → STOP** (go to Phase 6 with the stop reason). Leave the branch and the
worktree in place. Nothing has been pushed, so the whole state is local and recoverable.

## Phase 4: Reconcile and clean up the selected work

Apply the [shared eligibility rules and cleanup order](../../../claude-home/worktree-lifecycle.md) to each recorded branch and worktree in the selected run. This applies when starting from the base branch as well as from a work branch. In the single-branch fallback, restrict cleanup to the branch identified in Phase 1 and the linked worktree identified by `git-finish-state.sh`. The `main_root` path is the primary checkout and must never be treated as a removable linked worktree.

1. With `--keep-branch`, record selected branches and worktrees as intentionally retained. Otherwise inspect the current refs and worktrees by repository and identify each entry as eligible, already absent, or blocked. Protect the base and main checkout. To clean up the invoking linked checkout itself, leave it first, confirm it is released, and recheck from the main checkout. Keep assigned or active worktrees, unknown ownership, locks, unsaved work, and incomplete integration visible with a reason.
2. Use normal local cleanup for a released clean worktree and a branch whose tip is reachable from the verified base. A branch with equivalent patches under different commit IDs can require `git branch -D`. Present the named branch, worktree if present, and evidence to the user. Get explicit confirmation for `-D` before initiating cleanup of that entry. If `-d` unexpectedly refuses, stop cleanup of that entry and investigate. For changes recorded as accepted after editing or combining commits, first verify the recorded integration and get the applicable approval. Retain any entry whose force deletion is pending or declined unless `--keep-branch` already accounts for it.
3. Recheck all applicable evidence immediately before each mutation. Perform worktree removal and branch deletion in separate, sequential calls. Verify the worktree and its registration are gone before touching the branch. Verify the branch ref after deletion. Use the shared inventory to record results. If worktree removal already succeeded on an earlier attempt, verify it is absent and resume only the outstanding branch step. If a command fails, record the partial result and retain the remaining work. Independently eligible entries can proceed when their authorization and state are verified.
4. Once required local cleanup in the repository is complete, any corresponding remote branch deletion requires separate approval. With that approval and `--no-push` absent, use the existing `git push origin --delete <branch>` procedure within the authorized repository and verify the remote result.

Before Phase 5, verify every selected ref and worktree against the inventory, including intentionally retained entries. Do not push an affected repository while its required integration or cleanup is blocked. Report skipped and blocked work in Phase 6, including a failed deletion after successful worktree removal.

## Phase 5: Push last

For each authorized repository with required integration and cleanup complete, push its
verified base. Skip with `--no-push`, when the repository has no remote, or when there
is nothing to push (`git rev-list --count "origin/$BASE..$BASE"` is `0`). Report each skip.

```bash
git push origin "$BASE"
```

Then **verify from three sources**, because the push command's own output is the one
thing that cannot confirm itself:

```bash
git rev-parse "$BASE"; git rev-parse "origin/$BASE"; git ls-remote origin "refs/heads/$BASE"
```

All three must be the same hash. `git ls-remote` is the only one that asks the server.

**Rejected push → STOP** (go to Phase 6 with the stop reason). A rejection means the
remote moved; force-pushing is never this skill's decision.

## Phase 6: Verdict (ALWAYS, LAST)

Close the final message with a short numbered summary covering docs and plans updated,
integration, Git cleanup, push with the verified hash, and remaining bd work. For each
repository report every selected branch and worktree as deleted, already absent,
intentionally kept, or blocked. Include the reason for each retained item and verify each
claim against the current refs and worktree registrations. A missing or unreadable
inventory, a blocked required entry, or incomplete verification must be visible. In the
single-branch fallback, state which branch was closed. If the run's known branches
extend beyond verifiable scope, report that the broader run remains open. Include
the execution details required by the shared procedure. The agent presenting the result
to the user includes the [shared token savings report](../../../claude-home/codex-qwen.md#token-savings-report)
immediately before the verdict on success and on any stop. The verdict is the very last
line, in uppercase, in the user's language (Russian for this user):

- All applicable phases completed and all entries accounted for with required cleanup verified:
  ```
  **РАБОТА В СЕССИИ ЗАВЕРШЕНА**
  ```
  When a phase was skipped by a flag or by the mode (`--no-push`, `--keep-branch`, no
  remote, `no-git`, `detached`), the work is still finished. Name the skipped phase in
  the summary above the token savings report.
- Any stop condition fired:
  ```
  **РАБОТА В СЕССИИ НЕ ЗАВЕРШЕНА: <ПРИЧИНА В ВЕРХНЕМ РЕГИСТРЕ>**
  ```
  e.g. `**РАБОТА В СЕССИИ НЕ ЗАВЕРШЕНА: ТЕСТЫ ПОСЛЕ СЛИЯНИЯ КРАСНЫЕ**`.

Never print the "finished" verdict over a stop: an uppercase "finished" that is false is
worse than no verdict.

## Quick reference

1. **Phase 1** — ALWAYS: session inventory, docs updated, plans (files, bd, task list)
   brought up to date, committed, reported item by item.
2. **Phase 2** — mode: `no-git` / `detached` / `base` / `branch`; base-branch detection.
3. **Phase 3** — integrate accepted changes into base as needed and verify the resulting tree.
4. **Phase 4** — reconcile every selected run entry or the single-branch fallback, then verify worktree and branch cleanup.
5. **Phase 5** — push authorized repositories after required local cleanup, then verify hashes from three sources.
6. **Phase 6** — ALWAYS: summary, token savings report, then the uppercase verdict as the last line.

Red tests, a branch-deletion refusal, unconfirmed required cleanup, a rejected push or
a worktree that refuses removal end in the "НЕ ЗАВЕРШЕНА" verdict with the blocking reason.

## Common mistakes

| Mistake | Why it bites |
|---|---|
| Skipping Phase 1 because HEAD is on the base branch, or "nothing changed" | The guarantee is unconditional. "Nothing changed" is a finding Phase 1 reports item by item, not a reason to skip it. |
| Marking a plan step done because it was planned, not because it was done | Plan status follows the commits. A step done differently is "deviated, see commit X"; a step not done stays open. |
| Leaving leftover work only in the harness task list | It records nothing after the session. Anything that must survive goes into bd. |
| Committing another session's uncommitted changes | Only this session's work is closed here. Foreign changes are reported, never committed. |
| Ending without the verdict, or with "ЗАВЕРШЕНА" after a stop | Missing verdict looks like a cut-off run; a false one is worse. Stops end in "НЕ ЗАВЕРШЕНА: <ПРИЧИНА>". |
| Pushing the branch first "to be safe" | The remote gains a branch that must be cleaned up later, and other machines pull the half-finished state. Push last. |
| Trusting `origin/HEAD` to name the base branch | Unconfigured in this repo: one form exits non-zero printing `origin/HEAD`, the other fails with "is not a symbolic ref". Always keep the `show-ref` fallback. |
| Taking the user's word "master" literally | This repo's base branch is `main`. Detect it; do not transcribe it from the request. |
| Resolving a `CHANGELOG.md` conflict by picking one side | Both entries describe work that happened. Append-only files keep both. |
| Skipping tests because they were green on the branch | The merged tree is a tree nothing has tested yet. |
| Invoking `superpowers:finishing-a-development-branch` for "git finish" | It has no docs-and-plans phase, offers a Pull Request (against the Git Push Policy), never pushes on local merge and ends without a verdict. This skill supersedes it. |
| Reporting cleanup after deleting the coordinator branch | Reconcile every run entry against its ref and worktree. |
| Removing the worktree and deleting the branch in parallel calls | Verify the worktree removal before deleting the branch. |
| Using `git branch -D` after an unexpected `-d` refusal | Investigate the refusal. Only the verified and explicitly approved force path permits `-D`. |
| Treating the path the worktree lookup returns as a removable worktree | For a branch checked out in the main clone the lookup returns the repository root itself — acting on it means deleting the workspace you are standing in. Compare against `MAIN_ROOT` first. |
| Leaving a branch unmerged because "it is just a skill" | A skill directory that exists only on a branch leaves the symlink installer pointing at a path that is not there — exactly how `progress-watch` produced two dangling links. |
| Reporting "done" from the push command's output | It is condensed by the hook. Compare hashes, including `git ls-remote`. |
