---
name: project-sync
description: >
  Sync the CURRENT git repository (cwd) across three points: this machine ↔
  GitHub (hub) ↔ gpu-1 VPS. Hybrid topology — code travels through GitHub
  (hub-and-spoke), gitignored artifacts travel via rsync. Bidirectional.
  Report-first: diagnose read-only, show a report, act only after confirmation.
  TRIGGER when: user calls /project-sync, user wants to push/pull the current
  repo across machines, "sync this repo", "sync to gpu-1". For ALL repos on the
  VPS at once use /projects-sync instead. For local-only commits use /git-commit.
argument-hint: "[--check diagnose only] [--with-artifacts] [--yes skip confirmation]"
---

# /project-sync — Sync the current repository

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Use this skill only on request, for the current repository. Both machines exchange tracked files through GitHub. The separate artifact transfer accepts approved Git-ignored files only. Either machine can supply Git changes.

## Identify and report

1. Resolve the [shared sync engine](lib/sync.py) from this skill's real source. Run `python3 -B "$sync_engine" diagnose "$checkout_root"` for each selected checkout. Use the same versioned engine on the authorized host for its selected repository. Identify both physical checkout roots, Git common directories and branch refs. A path or directory name alone proves no remote repository match.
2. Show the report before any action. Include each endpoint's branch, observed tip, GitHub repository identity, tracking tip, ahead and behind counts, dirty paths, and blockers. The engine diagnoses locally without fetching or pruning. Label counts as relative to the available tracking ref. A detached checkout, failed inspection, an index flag that can hide tracked edits, unresolved upstream or mismatched origin is blocked. If the optional remote-side diagnosis is unavailable, state which machine was checked and hold effects that require the missing evidence.
3. If permitted, run `verify-remote "$checkout_root"` with the exact report on stdin to read the selected remote ref and verify the current origin and checkout. Compare its tip to the reported tracking revision. A stale report requires fresh evidence before an action. A tracking update via `fetch "$checkout_root"` takes the exact report and separate permission for one full remote-ref to local tracking-ref mapping. The engine ignores other configured fetch mappings. Re-diagnose and report after fetching. Implicit fetch, pruning and automatic repairs of broken upstreams are outside the diagnosis.

## Apply the approved actions

Report proposed action, source, destination and repository identity for each effect. Apply authority to the specific endpoints and observed state. For `fetch`, `pull`, `push` and `create`, pass the current approved diagnostic JSON to the shared engine on stdin. The engine rechecks repository and origin identity before acting. Re-diagnose the affected endpoints and verify the exact ref after each step.

- **`up_to_date`** — when the current remote tip and both applicable checkouts agree, report the verified match. A cached match alone is reported as local evidence.
- **`behind`** — use `pull "$checkout_root"` to run a fast-forward-only Git pull through the verified GitHub origin and revision. The engine holds the pull if the incoming writes would replace an untracked or ignored path, including a file in a directory the update would replace. Apply this on `gpu-1` for the server-side update after the hub contains the approved changes.
- **`ahead`** — with explicit push authority for the named repository, branch and destination, use `push "$checkout_root"`. On an uncertain result, inspect the remote ref and local state and hold any repeat until the effect is known. A confirmed accepted remote ref requires no second push.
- **`dirty` or `diverged`** — show the actual paths or divergence and ask how to proceed. Preserve existing choices to commit, set aside work, rebase, merge, or skip as applicable. Never force-push automatically. An otherwise remote-less checkout with local edits still requires this decision.
- **`no_remote`** — obtain separate approval for a private GitHub repository at the exact `owner/name` and for its initial publication. Use `create "$checkout_root" "$approved_repository"` only under that approval. Verify the resulting origin and published branch. A partial create or interrupted publication must be reconciled before any repeat.

If the two checkout histories have different pending changes, report their relation to each other and the verified hub. Keep independent failures attached to their repository so the other scoped work can continue where its own prerequisites are met.

## Flags and artifact transfer

- `--check` displays diagnosis only and stops before actions, even with `--yes`.
- `--yes` skips the ordinary repeat confirmation for a clean, verified `behind` or `ahead` action when the user has already authorized that exact operation. It grants no additional push, repository creation, divergence resolution or artifact authority.
- `--with-artifacts`, or a specific artifact request, proposes separate transfer after tracked work. Ask for the exact repository-relative source, authorized physical receiving checkout and absolute destination on `gpu-1`. Resolve the matching versioned engine on the receiver. Run `artifact "$checkout_root" "$artifact"` to verify Git ignores the entire source. The receiving checkout must independently classify the effective destination as ignored and free of tracked content or path aliases. Each path must belong to its approved checkout, including when a separate repository exists under an ignored directory.

With authority to preview the named transfer, run:

```bash
python3 -B "$sync_engine" transfer "$checkout_root" "$artifact" gpu-1 "$destination" \
  --destination-root "$receiving_checkout" --destination-engine "$receiving_engine" --dry-run
```

Show the itemized dry run, the physical sender checkout and artifact, the destination host, and the receiving checkout and exact `receiver.target` before seeking transfer approval. A source directory with a trailing slash transfers its contents into the destination. For a file or directory into an existing destination directory, the report includes the appended source name. Pass the approved `receiver` object unchanged on stdin when repeating the same command without `--dry-run`. The object binds both checkout identities, the exact source and destination arguments, the receiving engine version, and the effective receiving target. The engine rechecks the approved destination at receiver startup. Run a fresh preview if the evidence is missing or any of those details change. Report each result.
