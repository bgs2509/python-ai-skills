---
name: beads-sync
description: >
  Verify that the local beads/Dolt issue state is committed and pushed to the
  remote, then synchronize it. Report-first: diagnose drift read-only, show a
  report, and push only after explicit confirmation. Companion to /git-commit
  (which is git-only and never pushes). TRIGGER when: user calls /beads-sync,
  user wants to confirm beads issues are synced to remote, user says "push beads",
  "sync beads", "are my issues pushed", or after a work session that changed
  bd issues. Do NOT use for committing source code — that is /git-commit.
argument-hint: "[--check to diagnose only, never push] [--yes to skip the confirmation gate]"
---

# /beads-sync — Verify & Sync Beads/Dolt to Remote

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.
Resolve the [store inspector](lib/store.py) from this skill's real source.

> Diagnose the beads/Dolt sync state, report drift, and push to the remote on
> confirmation. The authoritative manual gate when git hooks may not have fired.

## Why this exists

Beads stores issues in a local Dolt database. Sync to the remote is supposed to
happen via git hooks (`pre-push`, `post-merge`) that call `bd hooks run`, but
those hooks are not always wired into the **active** `core.hooksPath`, and they
can time out. This skill is the source-of-truth reconciler: it does not trust
that a hook fired — it checks and synchronizes explicitly, idempotently.

## Arguments

- `--check` — diagnose and report only; **never** commit or push (pure read-only).
- `--yes` — skip the confirmation gate; commit+push immediately after the report.
- (no arg) — **default**: diagnose → report → ask for confirmation → sync.

## Phase 1: Collect diagnostics (READ-ONLY)

Use the exact authorized repository root. Run `python3 -B "$store_inspector" "$checkout_root"`.
The inspector uses read-only `bd where`, `bd dolt show`, `bd dolt status` and
`bd dolt remote list`. Confirm the actual Beads store, supported Dolt engine,
database and configured remote. For an explicitly approved store redirect, pass
its physical directory with `--store`. A missing store, unrecognized mode,
unreachable engine or unresolved remote stops sync. Report what was observed and
what remains unknown. Diagnosis leaves issue data, storage configuration and Git
state unchanged. Within the same verified repository, inspect hook wiring:

1. `git rev-parse --path-format=absolute --git-path hooks` — the active hooks directory.
2. List the active hooks directory and check whether `pre-push`, `post-merge`,
   `prepare-commit-msg` contain the marker `BEGIN BEADS INTEGRATION`
   (e.g. `grep -l "BEGIN BEADS INTEGRATION" <activeHooksDir>/* 2>/dev/null`).
3. Check `hooks/` in the verified Beads store for the same marker (the Beads-managed source).

### Embedded-mode constraint (IMPORTANT)

`bd doctor` is **not supported in embedded Dolt mode** — do NOT call it for
verification; it returns an error, not a sync status. Rely only on the commands
above. Exact "ahead/behind N commits" is not reliably available in embedded mode:
the authoritative reconciliation is the `bd dolt commit` + `bd dolt push` step
itself, plus the post-sync re-verify. Do not claim a precise pending count you
cannot read — say "unknown until sync" instead.

## Phase 2: Build the report

Assess and present, with no mutations yet:

1. **Engine** — up / embedded / unreachable (Fail-Fast: if unreachable, stop and
   report; nothing else is meaningful).
2. **Remote** — show each configured Dolt remote's name and sanitized destination. The
   report's URL digest detects destination changes. With no configured remote, report the
   hold and give the `bd dolt remote add` hint. Select a remote explicitly when multiple exist.
3. **Hook wiring** — compare active hooks dir vs `.beads/hooks/`:
   - If the active `pre-push`/`post-merge`/`prepare-commit-msg` lack the
     `BEGIN BEADS INTEGRATION` marker → **WARN**: beads git-hook integration is
     not wired into the active `core.hooksPath`, so auto-sync on push/merge will
     not fire. State that `/beads-sync` must be run manually, and point to the
     follow-up issue for fixing the wiring (do NOT fix it here).
4. **Sync intent** — what the sync step will do: `bd dolt commit` (flush any
   pending working-set changes) then `bd dolt push --no-adopt --remote <name>` to
   the configured destination. Use Beads evidence for the issue-store outcome, independent
   of any Git commit, push or hook result.

Report format (no tables — terminal/Telegram friendly):

```
## Beads sync report

Engine:   embedded (reachable)
Database: <name>
Remote:   <name> → <sanitized destination>

Hook wiring:
  active hooksPath: <path>
  beads integration in active hooks: NO  ← auto-sync on push won't fire
  (.beads/hooks/ has it; not wired into active path — see follow-up <bd-id>)

Plan on confirm:
  1) bd dolt commit   (flush pending issue changes into a Dolt commit)
  2) bd dolt push --no-adopt --remote <name>
```

If `--check` was passed → **stop here**. Print the report and exit. No mutations.

## Phase 3: Confirmation gate

Default (no `--yes`): after the report, ask
**"Commit and push beads to `<remote>`? (yes / no)"**

- **no** → stop, change nothing.
- **yes** → Phase 4.

If `--yes` was passed and the report identifies the authorized store and one intended
configured remote, skip the question and go to Phase 4. Resolve ambiguous destinations
first. `--check` takes precedence and ends after the report.

## Phase 4: Sync (only after confirm or `--yes`)

1. Repeat the inspector to confirm the same store, database and destination immediately
   before `bd -C "$checkout_root" --sandbox dolt commit`. Capture sanitized output. It reports either "committed N change(s)"
   or "nothing to commit" (idempotent — both are fine).
2. Recheck the approved store and remote identity and run
   `bd -C "$checkout_root" dolt push --no-adopt --remote "$remote_name"`. Capture sanitized output. On success it prints
   `Pushing to Dolt remote... / Push complete.` (the same text whether or not
   there was anything new — it is idempotent, success = exit 0). Use `--json`
   when you need machine-parseable output.
3. If interrupted after a possible effect, reconcile the local Dolt working set and
   the authorized remote using store-specific evidence. Freeze further writes if the
   effect remains uncertain. On a confirmed push failure:
   - Authentication error (Hosted Dolt) → report that `DOLT_REMOTE_USER` /
     `DOLT_REMOTE_PASSWORD` env vars are required; do NOT print or guess secrets.
   - Remote has diverged ("uncommitted changes in working set" / non-fast-forward)
     → do NOT auto `--force`. Report the divergence and suggest `bd dolt pull`
     first, then re-run `/beads-sync`. Only mention `--force` as an explicit,
     user-driven last resort.

## Phase 5: Re-verify & summary

1. After a confirmed successful push, recheck store and remote identity, then re-run
   the same named Dolt push once as the existing idempotency check. **Note:** `bd` (as of
   1.0.5) always prints `Pushing to Dolt remote... / Push complete.` on success —
   it does **not** emit an "everything up-to-date" string even when there is
   nothing new. So the proof of a synced state is that the re-run **exits 0 with
   no error**, not any specific phrase. Report "re-run clean (exit 0)" if that is
   the observed result. A healthy connection or a configured remote only establishes
   availability. Report incomplete verification if the selected Beads store's push
   result cannot be established.
2. Summary:

```
Done.
  bd dolt commit: <committed N | nothing to commit>
  bd dolt push:   <Push complete | error>
  re-verify:      re-run clean (exit 0, idempotent) ✓

Note: beads git hooks not wired into active hooksPath — run /beads-sync manually
until follow-up <bd-id> is resolved.
```

## Rules

1. **Report-first** — Beads changes require the confirmation or applicable `--yes`
   from Phase 3. `--check` stops before those steps.
2. **Receipt-based retry** — verify the actual store and effect before retrying an
   interrupted operation. Success requires exit 0 and a verified scope.
3. **Embedded-safe** — never call `bd doctor` for verification (unsupported in
   embedded mode). Never claim a pending-commit count you could not actually read.
4. **No secrets** — never print, log, or guess `DOLT_REMOTE_USER` /
   `DOLT_REMOTE_PASSWORD` or any credential.
5. **No auto-force** — never `bd dolt push --force` automatically; divergence is
   reported and resolved by the user (usually `bd dolt pull` first).
6. **Does NOT fix hook wiring** — detecting mis-wired `core.hooksPath` is in
   scope; repairing it is a separate, user-approved operation (follow-up issue).
7. **Stays out of git** — this skill touches the Dolt remote only. Source-code
   commits/pushes remain the job of /git-commit and explicit user requests.
8. **Fail-Fast** — unreachable engine or no configured remote → stop with a clear
   report; do not proceed to a meaningless push.

## Relationship to other skills

- `/git-commit` — git-only; classifies and commits source files; never pushes.
  Natural pairing: `/git-commit` for code, then `/beads-sync` for issue state.
- This skill is a **worker/utility**: it does not auto-transition to other skills.
