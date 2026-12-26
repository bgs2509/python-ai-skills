---
name: git-commit
description: >
  Analyze all uncommitted files, interactively classify them (commit/ignore/skip),
  group into logical commits, and commit with detailed conventional commit messages.
  TRIGGER when: user calls /git-commit, user has many uncommitted files and wants
  to organize commits, user says "commit my changes" or "sort my changes".
  SKIP when: user wants to triage/clean up branches (use /git-branch), close the
  session end-to-end — docs and plans, merge, delete, push, verdict (use /git-finish), or push/sync
  across machines (use /project-sync, /beads-sync).
argument-hint: "[--all to skip interactive classification]"
---

# /git-commit — Interactive Smart Commit

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../shared/codex-qwen.md#skill-execution-modes) and [Git operation boundary](../../../shared/codex-qwen.md#git-skill-operations). Resolve the [staged commit helper](lib/commit.py) from this skill's real source.

> Analyze uncommitted files, classify, group into logical commits, commit with detailed messages.

## Phase 1: Collect Data

For ambiguous change groups, consult existing [local code navigation](../../../shared/code-navigation.md)
evidence only when it matches the staged or working-tree diff under inspection.
Do not start indexing or expand the approved commit scope during collection.

Verify the checkout root and clear repository-local Git environment overrides. Run read-only inspection with optional locks and configured filesystem monitoring disabled. Collect the following in parallel:

1. `git status --porcelain=v1 -z` — all untracked, modified, staged files, including both paths of a rename
2. `git diff --stat` and `git diff --cached --stat` — the unstaged and staged change sizes
3. `git log --oneline -10` — recent commit style for this project
4. Check if `.gitignore` exists in the project root

Run each git command as a **standalone call** — no pipe, chain, `cd`, `git -C <dir>` or `/usr/bin/git`.
Compare unexpected paths with an independent filesystem check. Never stage unverified
mount points or paths introduced by the execution environment.

Parse `git status --porcelain` output:
- `??` = untracked
- `M ` = staged modified
- ` M` = unstaged modified
- `A ` = staged new
- `D ` = deleted
- `MM` = staged + unstaged modifications

If there are NO uncommitted changes — say "Nothing to commit" and stop.

## Phase 2: Classify Files

Apply the project security exclusions and automatic classifications first. For each remaining path, read only the authorized changes (`git diff -- <file>` and `git diff --cached -- <file>` for modified, or authorized file contents for untracked). Never send a complete status listing, checkout, or unrelated diff to a draft executor.

### Auto-classification (do NOT ask user about these):
- `.env`, `*.pem`, `*.key`, `credentials*`, `*.secret` → **ignore** (security)
- `__pycache__/`, `*.pyc`, `.DS_Store`, `node_modules/`, `.venv/`, `*.egg-info/` → **ignore** (generated)

### Interactive classification:
Show every remaining file with its literal path, status and a one-line change summary.
Give each file a stable list number. Ask for the user's explicit selection with a
supported multiple-choice control or in plain text. Accept a list of numbers or exact
paths. Resolve ambiguous answers before staging anything.

1. Ask which files to include in the commit. State any recommendations separately.
2. For the remaining files, ask which to add to the project's ignore rules.

Until the plan is approved, keep the index and working tree unchanged. After approval,
leave unselected paths untouched. Preserve any pre-existing staging.

If argument `--all` was passed — skip interactive classification, commit all non-ignored files.

## Phase 3: Group Into Logical Commits

Take the files marked for commit and group them into logical commits:

### Grouping rules (in priority order):
1. **Test + implementation** — if a test file and its implementation were both changed, group together
2. **Same feature/module** — files in the same directory or clearly related functionality
3. **Same type of change** — all config changes together, all doc changes together
4. **Single-file changes** — if a file doesn't fit any group, it gets its own commit

### Determine commit type for each group:
- `fix:` — bug fix (error handling, validation, edge case)
- `feat:` — new feature or capability
- `chore:` — maintenance (deps, config, build)
- `docs:` — documentation only
- `refactor:` — code restructure without behavior change
- `test:` — test-only changes
- `style:` — formatting, whitespace, linting

When useful, the [Git operation boundary](../../../shared/codex-qwen.md#git-skill-operations) permits a bounded message draft for one group. Pass the approved paths and necessary change summaries for the group. Verify the draft's technical claims and use it in the plan shown to the user. Commit message drafting leaves the checkout and index untouched.

## Phase 4: Dry-Run Plan

Present the full plan to the user in this format:

```
## Commit Plan

### Commit 1: fix(auth): resolve token validation edge case
Files:
  - src/auth/validator.py (modified, +12 -3)
  - tests/test_auth.py (modified, +25 -0)
Message:
  fix(auth): resolve token validation edge case

  - Add null check for expired tokens in validate_session()
  - Handle edge case where refresh token is present but expired
  - Previously caused 500 error for users with stale sessions

### Commit 2: chore(deps): update FastAPI to 0.104
Files:
  - requirements.txt (modified, +1 -1)
Message:
  chore(deps): update FastAPI to 0.104

  - Bump FastAPI from 0.103 to 0.104
  - Includes fix for OpenAPI schema generation with Pydantic v2

---

### .gitignore additions:
  + __pycache__/
  + .env

### Skipped (no action):
  - scratch/notes.txt
```

Ask user: "Execute this plan? (yes / edit / cancel)"
- **yes** → proceed to Phase 5
- **edit** → ask what to change, rebuild plan
- **cancel** → abort

## Phase 5: Execute

### Step 1: Update .gitignore (if any additions)
- Read current `.gitignore` (or create if doesn't exist)
- Append new entries (avoid duplicates)
- Do NOT commit .gitignore changes separately — include in the most relevant commit, or as a separate `chore: update .gitignore` commit

### Step 2: Commit each group
For each approved group, recheck the checkout identity, starting revision and approved staged or working-tree bytes. Preserve existing partial staging unless the user approved adding the unstaged changes. Use literal paths and stage only work the group requires:

```bash
git --literal-pathspecs add -- <paths-to-stage>
python3 -B "$commit_helper" seal "$checkout_root" -- <all-approved-group-paths>
```

The seal's paths and staged digest come from the complete Git index comparison, including the source and destination of a rename and any staged Git submodule reference. It rejects missing and unrelated staged paths. If the index already contains paths from another group, keep them staged and hold until the user resolves the grouping. An ongoing merge, rebase or other Git operation must be finished under the authority for that operation.

Pass the exact seal and approved message as a JSON object with fields `seal` and `message` to `python3 -B "$commit_helper" apply "$checkout_root"` on stdin. The helper rechecks the seal immediately before native `git commit` with the active hooks. It then verifies the output commit's parent and literal staged tree changes. Keep the Git exit code and hook diagnostics. A rejection leaves the group staged and stops the remaining groups. When resuming, check the actual revision and staged contents. A commit with unexpected effects, a lost result or changed authority requires reconciliation before any repeat. Fix the gate and verify the current seal before retrying an authorized group whose earlier attempt is confirmed not to have committed.

### Step 3: Summary
After all commits, show:
```
Done! Created N commits:
  abc1234 fix(auth): resolve token validation edge case
  def5678 chore(deps): update FastAPI to 0.104

Remaining uncommitted: M files
```

## Rules

1. **NEVER `git push`** — only local commits
2. **NEVER commit secrets** — .env, *.pem, *.key → always suggest .gitignore
3. **Conventional commits** — type(scope): description, English only
4. **Detailed body** — each commit message MUST have a body explaining WHY, not just WHAT
5. **Literal message** — when passing multiline message JSON through a shell, use a quoted heredoc or an exact input file
6. **Dry-run first** — ALWAYS show the plan before executing
7. **.gitignore = project-level** — add to repo's `.gitignore`, not global
8. **Preserve staging** — if files were already staged (`git add`), respect that grouping unless user overrides
9. **Atomic commits** — each commit should be independently meaningful (not break the build)
10. **No empty commits** — skip groups where all files ended up in ignore/skip

## Related skills

- `/git-branch` — triage ALL branches (active/worktree, merged→deletable, abandoned+age, junk) and delete safely. Natural pairing: `/git-commit` for changes, then `/git-branch` to clean up stale branches.
- `/beads-sync` — sync bd issue state to the remote (git-commit never touches Dolt/beads).
- `/project-sync`, `/projects-sync` — push/pull the repo across machines (git-commit never pushes).
