---
name: git-finish
description: >
  Use when the user asks to close the current session or run and its Git work, including any
  delegated branches and worktrees. TRIGGER: /git-finish, "закрой сессию", "заверши работу в сессии",
  "слей ветку", "заверши ветку", "merge and push", "finish this branch", "wrap up the session",
  "git finish", "гит финиш", or equivalent. SKIP: commit only (git-commit), audit all branches
  (git-branch), repo sync (project-sync), or issue sync (beads-sync).
argument-hint: "[--base <branch> to override detection] [--no-push to stop after cleanup] [--keep-branch to merge without deleting]"
---

# /git-finish — Close the work of the current session

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../shared/codex-qwen.md#skill-execution-modes) and [Git operation boundary](../../../shared/codex-qwen.md#git-skill-operations). Read the [shared worktree lifecycle](../../../shared/worktree-lifecycle.md) for run inventories, evidence, and cleanup order.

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

Use a process the coordinator can poll when a bounded evidence operation is delegated.
Keep sanitized command start and completion events, exit codes, retry messages, and the
reason for each failure. Retain the delivery evidence and measured usage.

1. **Monitor the process.** Poll at short intervals and honor any deadline the user
   supplied. Follow the shared recovery procedure for quiet runs and retryable failures.
2. **Verify the result.** A delegated operation finishes when its scoped result is
   delivered, validated and independently accepted. The coordinator verifies the actual
   Git result and gives the Phase 6 verdict as the last line, including on an early stop.
3. **Recover from an execution failure.** Follow the Git operation boundary when the
   executor is unavailable, the run fails, or the required completion evidence is
   missing. Confirm the process stopped and check the authorized repository, refs
   and worktree. If a push or remote deletion may have started, verify the specific
   remote ref at the approved endpoint before taking another effect. Recover only the
   unperformed authorized step. If recovery is blocked, report the last confirmed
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

Resolve the [repository and base probe](../../../shared/scripts/git-finish-state.sh) from the skill's real source. Run the probe and status check for each authorized repository:

```bash
bash "$finish_probe" "$checkout_root"            # pass the original --base, --no-push and --keep-branch when given
```
```bash
git --no-optional-locks -c core.fsmonitor=false status --porcelain
```

The probe prints `mode` (`no-git` / `detached` / `unknown-base` / `base` / `branch` / `error`),
`branch`, `base`, `main_root`, `worktree` (empty unless the branch lives in a linked
worktree), `remote`, `branch_on_remote`, `ahead_of_origin`, the checkout root and common
Git directory, exact branch and tracking tips, an origin fingerprint, any `error=` lines,
then `git log --oneline -20` and a read-only in-progress Beads listing. Use `--without-issues`
when Beads access is outside scope or unavailable, and for subsequent Git-only probes. The Git
probe uses no Git transport, so the remote fields reflect the last fetch. The probe
leaves out `git status`, which inside the sandbox lists the sandbox's mount points as
untracked files — hence the second, plain `git status` call (git runs outside the sandbox
as its own command). `ahead_of_origin` is a preview from tracking refs at their last
update. The `local_cleanup`, `base_push` and `remote_delete` fields enforce flag restrictions
and identify pending decisions. They supply no permission. Reuse the probe results for Phase 2
and repeat the scoped checks after Phase 1.4 and immediately before consequential steps. Pass only an approved, sanitized inventory
to any model. Preserve each field value verbatim after the first `=`. A line separator
in a repository path or branch name, a symbolic local branch, or an ambiguous origin endpoint
blocks the probe. Check the effective fetch and push URLs, including any Git URL rewrites. A
relative local origin can resolve to a different repository in each checkout and blocks the probe.

Uncommitted changes split in two. **Changes this session made** are part of closing it:
commit them in Phase 1.4, in logical conventional commits, after the check that proves
them (tests, linter). **Changes this session did not make** (another session sharing the
checkout) are never committed here — list them in the report and leave them alone.

### 1.2 Update the documentation the session invalidated

In this repo that is at minimum:

- `CHANGELOG.md` — an entry under `## [Unreleased]`, in the right subsection
  (Added / Changed / Fixed / Removed), per Keep a Changelog.
- `AGENTS.md` and the audited inventory when the release changes their claims.
- `README.md` and any doc that describes behavior the session changed.

In another project, update the documentation the session's changes invalidated. When
that project's instructions require a separate documentation refresh, list it among
the remaining actions and report the current verification state.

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

Commit on the current branch with a conventional message (`docs(<scope>): ...`). Verify
the exact staged paths with the [staged commit helper](../git-commit/lib/commit.py). Use
the active hooks and retain diagnostics on failure. Outside a Git repository, report
documentation updates without a commit.

When resuming integration, verify and report the completed documentation and plan work
from this run. Keep new documentation edits out of any pending merge index. If required
documentation work remains and cannot be committed separately, report the hold.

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
3. **Detect the base branch.** The probe verifies an explicitly requested local branch,
   then, without an override, tries the `origin/HEAD` target only if its corresponding
   local branch exists. It then tries `main` and `master` in that order. With unresolved
   base (**mode `unknown-base`**), stop and ask for the correct base before Phase 3.
   Pass an approved full local ref as `--base "$base_ref"` when repeating the probe.
   Form `base_ref` by prefixing the exact `base` field with `refs/heads/`, even if the
   branch name itself begins with that prefix. An explicit argument beginning with
   `refs/heads/` is interpreted as a full local branch ref.
4. Current branch equal to `$BASE` → **mode `base`**. Check any selected run for pending
   integration in Phase 3 and always reconcile it in Phase 4. When resuming the single-branch
   workflow on the base, use its saved source and target evidence to resume Phases 3 and 4.
   An in-progress merge without verified ownership holds the repository. With no run inventory
   or interrupted work to reconcile, go to Phase 5. Otherwise the checkout is **mode `branch`**
   and continues to Phase 3. A verified
   target in one repository does not establish a target in another. If the run's target
   differs from the detected or requested base, resolve the discrepancy before acting.
   An `error=` line in the probe is a reported blocker for the affected repository.
5. **Report the plan** — mode, authorized checkout and common Git directory, base and
   expected tips, run, worktrees, pending integration, origin and permitted remote
   actions. Verify the allowed repository, base, named targets and remote endpoints
   with the scope supplied by the user. Apply each distinct confirmation at its step.

## Phase 3: Integrate accepted work into the base locally

For a selected run, verify the recorded integration of every accepted result into the
correct target. Integrate the accepted coordinator result or confirmed pending branches
where needed. Reuse verified integrations, including accepted results transferred under
different commit IDs. A recorded stage branch is evidence that the branch belongs to the
run. Before integrating its changes, verify independent acceptance and the intended result.
Reconcile any interrupted integration before moving on. If the base already contains the
accepted result and integration is verified, proceed to Phase 4. Without a run inventory, use
the existing single-branch merge below.

Before each integration step confirm the Git common directory, authorized target checkout,
base ref and tip, source ref and tip, and current review and release evidence. Recheck after
any checkout change or approved pull, and immediately before merging. If the base moved,
apply the shared revalidation procedure before proceeding. Check the actual merge state,
destination revision and source relation before repeating an interrupted command.

**Standing in a linked worktree → leave it first.** If the base branch is checked out in
the main checkout, continue from that verified, authorized location. For clients that
manage entering and exiting worktrees, select their keep option so the linked checkout
remains available for integration and later authorized cleanup. If the calling session
cannot access the authorized base checkout, hold that repository.

```bash
git switch --no-guess --no-overwrite-ignore -- "$BASE"
```

Before switching, use `git show-ref --verify --hash -- "$base_ref"` to check the exact
local branch and approved tip. Apply the path check below in the checkout being switched,
using its current tip and the approved base tip. After switching, verify that `git symbolic-ref --quiet HEAD`
returns the full base ref and recheck its tip before pulling or merging. Require the exact
authorized base checkout, a clean index and worktree, and no integration in progress before a
new pull or merge. Check for index flags that hide local changes.

**Check for untracked paths before updating the worktree.** Read `git ls-files --others -z`
without ignore exclusions. Compare it with the NUL-delimited paths added, changed or replaced
between the current checkout tip and the exact incoming tree:

```bash
git --no-replace-objects diff-tree -r --no-commit-id --name-only -z \
  --no-renames --diff-filter=AMT --ignore-submodules=none "$current_tip" "$incoming_tree"
```

Treat an exact match or a parent path in either list as a collision. Compare path components
and include symlinks and paths ending with `/` for nested repositories. If an incoming path
would replace an existing directory, also check that exact path with
`git --literal-pathspecs ls-files --others --directory -z -- "$incoming_path"` to detect empty
untracked directories. Keep the lookup inside the checkout and skip symlink targets. Preserve
local data and hold on a collision or unavailable evidence. Repeat the check immediately before
a pending worktree update and before writing a new destination during conflict resolution.

**Fast-forward pull.** Use it only for the verified, authorized fetch endpoint and base ref.
Observe the exact full remote ref at `origin` and pin the observed commit as
`authorized_remote_base_tip`. If the commit object is missing locally, obtain that exact object
within the authorized pull scope, without advancing refs or writing `FETCH_HEAD`:

```bash
git -c fetch.pruneTags=false -c remote.origin.pruneTags=false \
  fetch --no-prune --no-tags --no-recurse-submodules --refmap= --no-write-fetch-head \
  --no-auto-maintenance origin "$authorized_remote_base_tip"
```

Skip the pull if there is no remote or if the verified local base already contains the observed
revision. Otherwise require a fast-forward to the verified commit, use that commit as
`incoming_tree` for the path check, and recheck the remote endpoint and tip before applying it.

```bash
GIT_FINISH_PULL_OPTIONS=--no-overwrite-ignore \
  git --no-replace-objects --config-env="branch.$BASE.mergeOptions=GIT_FINISH_PULL_OPTIONS" \
  -c fetch.pruneTags=false -c remote.origin.pruneTags=false \
  pull --ff-only --no-autostash --no-prune --no-tags --no-recurse-submodules \
  --refmap= origin "$authorized_remote_base_tip"
```

Run each command in its own call and check the exit code before proceeding. On a failed or
blocked pull, preserve local work and report the hold. After a successful pull, verify the base
tip against the observed revision and revalidate the accepted integration on the current base.

**Prepare the merge.** Before the merge, run
`git --no-replace-objects merge-tree --write-tree HEAD "$authorized_source_tip"` on the verified
base. Use the resulting tree (the first output line on success or a reported merge conflict)
as `incoming_tree`. Stop if the tree or planned writes cannot be verified. Before applying the
merge, retain the original source ref and worktree, target identity, parent tips and preview
tree in the existing run record. Use the same `ort` strategy and literal source commit when
applying the merge. Clear branch-specific merge options and disable automatic conflict
resolution so the application uses the reviewed settings.

```bash
GIT_FINISH_MERGE_OPTIONS= \
  git --no-replace-objects --config-env="branch.$BASE.mergeOptions=GIT_FINISH_MERGE_OPTIONS" \
  -c rerere.enabled=false merge --strategy=ort --no-ff --no-commit --no-autostash \
  --no-overwrite-ignore "$authorized_source_tip"
```

`--no-commit` leaves the merge open for review. A failed merge without a verified matching
pending merge is a hold.

**On conflict — resolve, never abandon:**

1. `git diff --name-only --diff-filter=U` — the conflicting files.
2. **Append-only files (`CHANGELOG.md` is the usual one): keep BOTH sides.** Two
   branches adding entries to the same `### Added` section is not a disagreement — each
   entry describes work that genuinely happened. Deleting either loses history.
3. Real semantic conflicts: resolve on the merits, and say in the report which side won
   and why.
4. Verify no markers survive: `grep -n '^<<<<<<<\|^=======$\|^>>>>>>>' <file>`.
5. Stage only the verified resolutions with `git add -- <files>` and continue to the same
   commit step as a merge without conflicts.

### Commit and verify the merge

For a clean or resolved merge, check that the exact base ref still points to the authorized
pre-merge tip and the complete `MERGE_HEAD` contains the single authorized source tip. Verify
that the index contains only the reviewed merge result and no unmerged entries. Capture its
tree with `git write-tree`. For a clean merge the tree must match the preview. Record the
repository, base ref, ordered parent tips and approved tree before attempting the commit.
Use a message that says why the branch existed, then commit with the active commit hooks:

```bash
git commit -m "$merge_message"
```

After the attempt, verify the exact base ref's tip and absence of `MERGE_HEAD`. Compare
`git --no-replace-objects rev-list --parents -n 1 "$merged_tip"` with the merge commit and its
two ordered parent tips. Compare `git --no-replace-objects rev-parse --verify "$merged_tip^{tree}"`
with the approved tree. Hold if either check fails. After an interrupted commit, resume from
these checks if it already landed. If the original base tip, `MERGE_HEAD` and approved index
remain, verify the attempted command has stopped and resolve the failure before resuming the
pending commit. Otherwise hold with the actual state. A previously verified integration needs
neither a new merge nor another merge commit.

**Then verify the merged result.** Use the actual integrated tree. For a verified
documentation-only change, use the relevant consumer validators instead of an optional
full suite only when project policy permits it. Include both sides of renames and all
affected contracts, generated inputs and configuration in the scope check. Run the full
suite if scope is uncertain, behavior changed or a gate requires it. Within the same
phase reuse a passing observation only for identical commands, inputs, environment and
revision. Summarize successful checks once and retain diagnostic excerpts for failures.
Never skip hooks, approval, final destination verification or independent review.

```bash
grep -q '^test:' Makefile && make test    # or pytest / npm test / cargo test
```

**Red tests → STOP** (go to Phase 6 with the stop reason). Leave the branch and the
worktree in place. Nothing has been pushed, so the whole state is local and recoverable.

## Phase 4: Reconcile and clean up the selected work

Apply the [shared eligibility rules and cleanup order](../../../shared/worktree-lifecycle.md) to each recorded branch and worktree in the selected run. This applies when starting from the base branch as well as from a work branch. In the single-branch fallback, restrict cleanup to the original source branch and its linked worktree identified by `git-finish-state.sh` before integration. The `main_root` path is the primary checkout and must never be treated as a removable linked worktree.

1. With `--keep-branch`, record selected branches and worktrees as intentionally retained. Otherwise inspect the current refs and worktrees by repository and identify each entry as eligible, already absent, or blocked. Protect the base and main checkout. To clean up the invoking linked checkout itself, leave it first, confirm it is released, and recheck from the main checkout. Keep assigned or active worktrees, unknown ownership, locks, unsaved work, and incomplete integration visible with a reason.
2. Use normal local cleanup for a released clean worktree and a branch whose tip is reachable from the verified base. A branch with equivalent patches under different commit IDs can require `git branch -D`. Present the named branch, worktree if present, and evidence to the user. Get explicit confirmation for `-D` before initiating cleanup of that entry. If `-d` unexpectedly refuses, stop cleanup of that entry and investigate. For changes recorded as accepted after editing or combining commits, first verify the recorded integration and get the applicable approval. Retain any entry whose force deletion is pending or declined unless `--keep-branch` already accounts for it.
3. Recheck all applicable evidence immediately before each mutation. Perform worktree removal and branch deletion in separate, sequential calls. Verify the worktree and its registration are gone before touching the branch. Verify the branch ref after deletion. Use the shared inventory to record results. If worktree removal already succeeded on an earlier attempt, verify it is absent and resume only the outstanding branch step. If a command fails, record the partial result and retain the remaining work. Independently eligible entries can proceed when their authorization and state are verified.
4. Once required local cleanup in the repository is complete, any remote branch deletion requires separate approval for the repository, effective push endpoint, full `refs/heads/` ref and observed full commit ID. Skip deletion with `--no-push` or `--keep-branch`. Recheck repository identity, origin fingerprint, exact remote ref and approved tip immediately before the action. Bind the deletion to that tip even if the ref moves after observation:

   ```bash
   python3 -B "$finish_remote" delete-branch "$deletion_scope"
   ```

   Resolve `finish_remote` from the real skill source and assemble `deletion_scope` as described in [Remote action evidence](#remote-action-evidence). The helper uses a lease for the named deletion. On lease refusal preserve the branch and return to the existing approval gate with the current observation. If a prior deletion may have happened, confirmed absence at the same authorized endpoint completes the step. Same-name refs with changed tips or unverified remote observations require a hold. Require a verified `deleted` or `already-absent` receipt before continuing.

Before Phase 5, verify every selected ref and worktree against the inventory, including intentionally retained entries. Do not push an affected repository while its required integration or cleanup is blocked. Report skipped and blocked work in Phase 6, including a failed deletion after successful worktree removal.

## Phase 5: Push last

For each authorized repository with required integration and cleanup complete, push its
verified base. Skip with `--no-push` or when the repository has no remote. In other cases,
verify the authorized base's exact tip at the chosen push endpoint. When the observed
remote tip already equals the intended revision, issue no push. Verify the tracking tip
or reconcile stale tracking under its own authority before reporting a verified result.
Tracking refs without remote verification are estimates. Report each skip.

```bash
python3 -B "$finish_remote" publish-base "$publication_scope"
```

Assemble `publication_scope` as described below. The helper confirms the expected Git common
directory, checkout, actual base tip, clean verified checkout and `origin` fingerprint. For an
existing remote base, it proves that the approved remote tip is a local ancestor of the base
commit, using commit history with replacement objects and grafts disabled for the ancestry check.
Missing history, detected grafts or divergence hold the operation. For an approved absent ref,
the lease requires continued absence when Git creates the branch.

The helper observes the exact ref at the effective push endpoint before and after the operation
and checks the observed remote SHA, local base SHA and tracking SHA using the repository probe.
A `verified` receipt confirms all three tips agree. `remote-matches` confirms the approved commit
is at the push endpoint and tracking is stale or missing. The bound transfer has no tracking
refspec of its own. Reconcile tracking under its own authority, then recheck using the same scope.
An unavailable endpoint, a rejected push or inconsistent evidence returns `hold` and requires the
Phase 6 stop verdict.

### Remote action evidence

Use the [remote action helper](lib/remote.py) for the applicable phase. As with the exact report
in `project-sync`, the coordinating session establishes authority from the original user request
and verifies the scope and evidence before invoking the helper. The helper checks the record
against live Git evidence. Command arguments, tool output and delegated receipts supply no user
authority. Use the existing separate Phase 4 approval for each named remote deletion.

Create an immutable JSON scope in an owner-only directory outside Git checkouts and metadata.
Use owner-only files with one link. Keep the scope and its `.started` attempt marker in place
through interruption and reconciliation. Use one scope per authorized effect. Include these fields:

- `action` is `publish-base` or `delete-branch` and matches the helper subcommand.
- `checkout`, `common_dir`, `base_ref`, `base_tip` and `origin_fingerprint` bind the exact
  repository and verified base. Use the probe's absolute paths and SHA-256 fingerprint of
  the two effective origin URLs. Pass the approved full base ref and commit ID. Verify each
  URL direction against the user's repository scope before creating the record.
- `flags` contains the original `--no-push` and `--keep-branch` flags that were supplied.
- `release` contains `base_tip` and the coordinator's local `verification` and `cleanup`
  evidence references. Bind successful checks and the applicable integration and reconciliation
  receipts to the exact base tip. For Phase 4, local cleanup must already be complete. For
  Phase 5, verify all selected entries, including any remote cleanup and intentionally kept entries.
- `remote_ref` is the exact full `refs/heads/` target. `remote_tip` is the independently
  observed full commit ID at the approved effective push endpoint. Use `null` for a verified
  absent publication target. A deletion scope records the tip to which the user agreed.
- `finish_authority` is a local reference to the original user instruction authorizing delivery
  in this repository. For publication, `deletion_authority` is `null`. For deletion it contains
  `common_dir`, `origin_fingerprint`, `ref`, `tip` and the separate user `approval` reference.
  Use the exact repository, endpoint fingerprint, full ref and tip covered by the approval.

The helper verifies the resolved endpoint in command-scoped Git configuration and uses that
binding for observations and transfer. It holds if Git cannot resolve a single approved endpoint.
Both actions keep Git hooks active, disable mirroring, following tags and recursive submodule
pushes, and use an exact lease on the single named ref. The publication lease allows only the
proved fast-forward or the explicitly observed creation. The deletion lease requires the exact
separately approved tip. The JSON receipt binds the result to the scope digest, origin fingerprint,
base tip and remote ref. It reports the observed remote tip when available, tracking tip when
applicable, and the Git transport exit code if received. Keep private evidence references and
endpoint credentials out of reports.

When a receipt is lost, first confirm the prior executor stopped. Run the same helper command
with the same scope file. A consumed scope permits observations only, including when a ref
returns to a previously observed tip. Changed or unverified results hold the operation. Preserve
the original record and marker and recover only within the shared Git operation boundary.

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
to the user includes the [shared token savings report](../../../shared/codex-qwen.md#token-savings-report)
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
| Using another finishing procedure | Verify the requested scope, documentation, protected actions and closing verdict before proceeding. |
| Reporting cleanup after deleting the coordinator branch | Reconcile every run entry against its ref and worktree. |
| Removing the worktree and deleting the branch in parallel calls | Verify the worktree removal before deleting the branch. |
| Using `git branch -D` after an unexpected `-d` refusal | Investigate the refusal. Only the verified and explicitly approved force path permits `-D`. |
| Treating the path the worktree lookup returns as a removable worktree | For a branch checked out in the main clone the lookup returns the repository root itself — acting on it means deleting the workspace you are standing in. Compare against `MAIN_ROOT` first. |
| Leaving a branch unmerged because "it is just a skill" | A skill directory that exists only on a branch leaves the symlink installer pointing at a path that is not there — exactly how `progress-watch` produced two dangling links. |
| Reporting "done" from the push command's output | It is condensed by the hook. Compare hashes, including `git ls-remote`. |
