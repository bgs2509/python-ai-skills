---
name: projects-sync
description: >
  Sync ALL git repositories discovered on the gpu-1 VPS across three points:
  gpu-1 ↔ GitHub (hub) ↔ this machine. Discovers repos on the remote, then runs
  the same per-repo sync core as /project-sync over each. Report-first and
  user-invoked. TRIGGER when: user calls /projects-sync, user wants to sync
  every repo on the VPS, "sync all repos on gpu-1", bulk cross-machine sync.
  For a SINGLE repo (the current one) use /project-sync instead.
argument-hint: "[discovery-root on gpu-1, default $HOME] [--check] [--with-artifacts] [--yes]"
---

# /projects-sync — Sync all repositories on the VPS

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Resolve the [shared project sync engine](../project-sync/lib/sync.py) relative to this skill's real source. Use [Inline procedure: project-sync](../project-sync/SKILL.md) for all per-repository diagnostics, confirmations, actions, and verification.

1. Show the authorized discovery root. Run `python3 -B "$sync_engine" discover gpu-1 "$discovery_root"`, or omit the root to use `$HOME` on `gpu-1`. Report the discovered repositories and any discovery failure. A failed discovery is incomplete coverage, even if some paths were already observed.
2. Diagnose each discovered checkout at its exact root. Match a local checkout by the verified GitHub repository identity. If a candidate path matches but the origin, branch or identity cannot be verified, report the ambiguity and hold its effects. Deduplicate matching sources by checkout and repository identity, and obtain a choice when more than one checkout could act on the same target ref.
3. Show a report for the entire scoped set before any action. Include evidence and blockers per repository. `--check` ends after discovery and diagnosis. `--yes` has the same limited meaning as in the per-repository procedure, including the requirement for explicit push authority. It does not cover repository creation, divergence, dirty files or artifacts.
4. With authority, follow the shared engine for the affected repository states:
   - **On both machines** — move tracked changes through GitHub. Use separate verified actions for each checkout, including the fast-forward-only pull from GitHub on `gpu-1`.
   - **Only on `gpu-1`** — synchronize between the server checkout and GitHub. Use the explicit private creation and publication approval if it has no `origin`. Keep it server-only, without cloning it locally.
   - **Only on the local machine** — leave it outside the set discovered on `gpu-1`.
5. With `--with-artifacts`, obtain exact paths and the separate transfer confirmation per repository. Apply the same checks for the ignored source and effective receiving destination and the same dry-run as for a single repository.
6. Report repositories synchronized, created, skipped, held or failed, with their reasons and verified results. A failed check, command, or incomplete receipt holds the affected repository. Continue independent repositories only where their identity, evidence and authority are complete.
