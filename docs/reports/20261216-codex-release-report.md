# Codex release rehearsal

**The selected Codex profile was activated on 16 December 2026.**
The [observation record](20261216-codex-handover-report.md#live-observation)
distinguishes the installation from the earlier rehearsal. No write to a
remote or user application was authorized. The following pins
identify the release even after subsequent documentation changes.

| Item | Exact identity |
|---|---|
| Previous checkout | `1b8226b4c49163da1f75f3a7145771d3af66919e` |
| Candidate commit | `e2aa6317d3c15be35efff7c856e5be198f62ae54` |
| Candidate Git tree | `626c76f33df777ac52dafe448f4f1641000f2eb7` |
| Skills Git tree | `d54ade95966f6b2421ecca9d85d801f7fc6755de` |
| Registry SHA-256 | `72a1439f0b5d671a17e64008bd1038b5ceb68b33fb4c7161004eaae842212f1b` |
| Shared instructions SHA-256 | `97e1a91c7e7b7758025486fe9d96bd21694048063b15817e571742157625a140` |
| Project hook definitions SHA-256 | `c917b58b4e2c9f9e790db653f52894f1cba068ba0f1bb486cec333083ed43055` |

The range contains 17 commits and 332 changed paths with rename detection.
Verify the installer before launch. Compare the source tree, registry and
instructions before each installation. Keep the dedicated release checkout
read-only for the clients and run the test suites in a separate copy.
Retain the previous checkout at the recorded physical path throughout observation.

## Rehearsal and authorized scope

The development checkout contains bytecode left by tests. Its preview held
on an untracked cache. Its location inside the current Codex profile is a
separate conflict. A clean checkout also rejected an overlapping target.
The proposed source path existed only in a temporary mount during preview.
The real profiles were mounted read-only. Recompute the preview from an
independent checkout pinned outside all target profiles before proceeding.

| Proposed destination | Replace | Retire | Apply authority |
|---|---:|---:|---|
| Selected Codex profile | 57 links | 15 links | Applied once under the 17:01 Europe/Istanbul approval |
| Optional Pi profile | 57 links | 15 links | Excluded from the first activation |

Each replacement set contains the global instruction link and 56 managed
skills. The [retirement evidence](20261216-codex-retirement-report.md)
identifies the exact delta from 71 skills. The private destination inventory
recorded in `python-ai-skills-jpj.14` lists all 144 current and proposed
paths. Its SHA-256 is `c8a4f174d637302af4b98ed05fd1e4fc41a6d7b0636e849d44f2a3cdf1c98861`.
No managed path conflicted in that projection. Leave unrelated registrations
untouched. External Superpowers discovery can still inject conflicting
instructions. A different Codex profile alone did not isolate them. Use a
separate home and profile or hold until that conflict is resolved under
separate authority. Recheck the selected profile if its path changes.

## Rehearsal evidence

1. A clean Codex install created 57 links. A clean pair created 114 links.
   Repeating either made zero changes. Upgrading both previous profiles
   replaced 114 links and retired 30 links. Rollback restored the original
   link identities. Renewing the upgrade produced the same expected targets.
   Disabled Pi stayed untouched. Missing Pi did not block Codex. Invalid
   selections, aliases, unproven ownership and concurrent writers held.
2. Interrupting the installer process after each individual link move covered
   258 upgrade points and 258 reversal points. For each cut the test checked
   the partial layout, rejected a new apply, recovered the previous links,
   checked a second recovery, renewed the upgrade and checked a zero-change
   repeat. It also checked unrelated entries. This tests process interruption.
   Storage failure and power loss remain unmeasured.
3. New isolated Codex and Pi clients each discovered all 56 managed names
   with descriptions and exact source paths. Concurrent old and new Codex
   clients retained 71 and 56 names respectively across two discovery checks.
   A stale skill revision and a stale policy digest each held before execution.
   Fresh pins delivered a synthetic answer in one attempt. Reconciliation
   after verification did not execute it again.
4. An offline loopback responder exercised real Codex startup, ordinary turns,
   compaction and resume. Six requests carried the expected tools and project
   markers. Trust checks covered five project handlers and a separate
   `SessionStart` fallback in the disposable user profile. The modified
   project `PreToolUse` handler lost trusted status. Restoring its original
   definition restored trust. Three inert forbidden Git requests were
   blocked and a status request was allowed. Follow the
   [startup checks](20261216-codex-startup-report.md) for effective hooks and
   the separate review of profile settings.
5. The client executed a document edit, a bounded edit with a failing then
   passing check, a high-risk design hold, a Git report with unchanged refs
   and index, and a synthetic vacancy batch continuation. The inline batch
   used nine checks covering receipts, overlap alerts and uncertain effects.
   Both variants of the two-profile batch with the offline adapter passed
   separately in a disposable Linux environment. Nested execution inside
   this client's workspace sandbox held. Its temporary root exposed a Git
   marker and a separate root still could not start a nested network namespace.
   Keep the nested adapter ineligible there. These checks used synthetic
   responses and provide no live provider or autonomous model quality evidence.

## Release checks and fixes

The first rehearsal exposed two installer defects. A checkout with edited
resources could report the committed revision. Historical arguments could
override an active receipt after an operator replaced a link. The installer
now compares the index and actual release inputs with the committed tree
and uses the active receipt for that profile. A new review also found that
Python could load stale bytecode after a same-size change. A separate clean
release checkout is required. The installer leaves unexpected files in place.

On the corrected revision, the local `make ci` target passed all 1,584 tests in
743.651 seconds including the installed Pi packages. Independent collection
matched every test identity. The contract check covered 56 skills and 168
dependencies. A missing resource identified the referring skill. The clean
installation sequence with default Python settings left no bytecode in the
release. Interrupted operations remained recoverable without accepting a
dirty source for a new installation.

## Activation and recovery

1. Obtain the operator's release window, exact source and Codex destination,
   trust and settings scope and permitted first write. Keep Pi outside that
   decision. Drain existing writes or preserve separate release-pinned sessions.
   Reconcile unresolved operations before changing links. Keep both checkouts,
   the private receipts and the pre-change profile definitions.
2. Follow the [installer procedure](../../README.md#upgrade-or-recover-an-installation).
   Compare the read-only preview with the authorized inventory including
   previous-root and revision evidence. A changed target, missing resource,
   competing registration or unknown owner blocks the switch.
3. After an authorized apply, start a new client. Verify discovery, source
   digests, instructions, negative hook controls, Git authority and read-only
   route previews. Hold writes if any check fails. Observe only the approved
   first case and preserve the original operation reference on interruption.
4. Run `recover` for an interrupted transaction with the original profile
   selection. A late Pi conflict preserved both profiles and blocked even a
   Codex-only apply until the joint transaction was reconciled. Preserve an
   intervening writer's file and obtain a resolution for the affected path.
   Use `rollback` for a completed installation. Verify previous targets and
   repeat discovery in a fresh process. Reverse approved hook changes
   separately as described in the startup checks. Reconcile business effects
   against authoritative data before resuming any task.

The [release decision table](../superpowers/plans/20261215-codex-migration-plan.md#recovery-decision-table)
covers unresolved effects and wider failures. Retain recovery records while any
session or unresolved operation depends on either revision.
