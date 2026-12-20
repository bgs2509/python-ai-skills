# Supervised GLM execution in Codex

**Implementation plan P1 · 20 December 2026 · Beads `python-ai-skills-jwe`**

**Goal.** Let GLM complete a bounded task through one GPT dispatch. GPT defines the scope and checks, then reviews the result. The target is a fivefold reduction in GPT tokens on comparable accepted work.

**Authority.** The owner approved discovery D1 and design D2, recorded in Beads and [ADR-007](../../adr/ADR-007-supervised-glm-execution.md). Start implementation only after explicit approval of P1. That approval covers repository implementation and offline verification. Live ZAI calls, transfer of private material, installation, push and deployment are outside that approval. Keep the high-risk [single-change procedure](../../../Skills/development-workflows/do-feature/SKILL.md) and its independent review.

**Revisions.** Match these inputs before implementation. Keep the plan digest and approval receipt in Beads. Reopen the affected gate on material drift.

- Source `a79d62ea7f9fed21c65c164f5d06cb96524eb415`
- D1 `8657993679bdbab5ccd75dee84ce2a099ad2a66f57eb69dd473e86e9e632be7c`
- D2 `c1d61bd3c539899196f4ca9dfa69f9bc3053ea2d2d4db535258376e07add8efc`
- Registry `904d57cc69724740af89ecb0bd1c3914b7b6cb5d92903284bdbdfe8e284fb03c`

The planning route requested OpenAI `gpt-6.3-astra` at `high`. The current Codex session reported that model at `xhigh`. The coordinator prepared P1 locally. No GLM inference contributed to the plan.

## What one assignment looks like

For a synthetic rounding defect, the coordinator selects `calc.py` and an immutable Python check named `rounding_cases`. Only `calc.py` may change. The controller builds the snapshot and hashes locally. GLM reads the file, submits a replacement and requests the check. A failing case goes directly back to GLM. After a successful correction the controller returns a local patch, its revision, the check result and usage. GPT reviews the patch against the current source and verifies the result before acceptance.

The working copy stays untouched throughout that exchange. A change to the checker, an attempt to read an undeclared file or a change to the approved base stops delivery.

## Ordered changes and acceptance evidence

Implement in order with one writer for shared paths. Each step depends on the preceding checks. Start each new boundary with a failing assertion that identifies the missing behavior. Record the command, revision, outcome and unresolved evidence in Beads. All checks below describe expected results.

Use the existing Python 3.11+ standard library, pytest, isolated Codex transport and Bubblewrap. The installed Bubblewrap 0.9.0 help and the existing isolation tests confirm the primitives used by the current runner. No new package, provider endpoint or provider API is required. Recheck any new interface against its documentation before use.

### 1. Select the execution path · C1

Extend [the controller](../../../scripts/session_mode.py), [the resolver](../../../scripts/resolve_route.py) and [the registry](../../../shared/model-registry.json). Add `work` alongside the existing `run` command. Keep the current registry binding for GLM Flash and its effort. The controller selects the eligible path before GPT reads the full task context.

- Permit an ordinary prompt or an eligible `do-feature` implementation, testing, fix or documentation phase with a bounded assignment and a delegation decision. Check both the caller and the actual operation. Keep text-only drafts on `run`.
- Enforce session state, risk, explicit overrides and skill boundaries at dispatch. Preserve Git, vacancy, approval, escalation and independent review rules. A denied assignment cannot fall through to a more permissive runner.
- Extend `scripts/test_session_mode.py`. Exercise the CLI and hooks with the mode enabled, disabled, paused, overridden and restricted to local work. Assert zero launches for ineligible combinations. Recheck existing draft results and counter shapes.

**Proof.** Run `python3 -B scripts/resolve_route.py validate` and `python3 -m pytest -q scripts/test_session_mode.py scripts/test_routing_acceptance.py`.

### 2. Admit a bounded snapshot · C2

Add `scripts/session_work.py` for the controller-owned work loop and `scripts/test_session_work.py` for its tests. Reuse the path and file operations in [operation_io.py](../../../scripts/operation_io.py). Pass the bounded objective on standard input and a coordinator-owned, versioned manifest through `--manifest`. Resolve local paths only in the controller.

- Bind the job to its objective, base and applicable plan revisions, registry digest, skill, operation, risk, provider selection, data permission, file hashes, writable targets, immutable check IDs and limits. Derive the snapshot from approved files. Pass only approved aliases and content to the model.
- Require explicit ZAI authority and an approved synthetic or public data class for the objective, inputs and feedback. Reject private work even when an existing draft flag would allow it. Keep authorization metadata and checker code outside model control.
- Reject protected or noncanonical paths before reading them. Reject links, non-regular files, duplicate targets, writable checkers, undeclared outputs and stale bytes. Pin new targets as absent. Recheck input and policy revisions before sending data and before delivery.

**Proof.** Run `python3 -m pytest -q scripts/test_session_work.py`. Use a fake provider with a launch counter and fixtures for every denial. Check that the host tree is unchanged, forbidden content never enters a packet and stale input blocks the next turn.

### 3. Run the correction loop · C3

Reuse [session_worker.py](../../../scripts/session_worker.py) for isolated text calls. Validate each reply as a bounded request to read, replace, check, finish or report a blocker. Keep the candidate and a short progress summary across turns. Accept only declared paths and check IDs. Reject unknown actions, executable command strings and model-supplied verdicts.

Run the pinned Python checker with the candidate bytes through `operation_io.execute`. Use an isolated runtime without provider credentials, host checkout or network. Keep the [offline provider adapter](../../../scripts/run_operation.py) unchanged. Return only permitted, bounded failure details. Record the check ID, result and candidate digest locally. Invalidate previous results after every edit. Missing isolation, unsupported dependencies or incomplete checks block delivery.

**Proof.** Combine a scripted fake Codex process with the real Bubblewrap boundary. Exercise read → edit → failed check → correction → passed check → finish using one controller invocation. Verify that changing the candidate after a pass prevents handoff. Test denied actions, malformed responses, an unavailable sandbox and an immutable checker. Run `python3 -m pytest -q scripts/test_session_work.py scripts/test_run_operation.py`.

### 4. Bound retries and deliver evidence · C4 and C5

Use the existing session lock, lease and interruption handling. Hold a capacity slot for the assignment. Apply the registry timeout to the entire assignment, including checks and retries. The current policy allows 180 seconds and two launch attempts. Use the existing 128 KiB packet limit and add a pilot ceiling of 12 model turns to the registry. This permits an initial read, three edit-and-check cycles, a handoff and bounded follow-up reads. The manifest may reduce these limits. Continuations must preserve spent time and counters.

Distinguish a failed correction from a transport retry. The initial failing check starts the correction cycle. After two failed corrections, return the failure evidence to GPT through the existing escalation route. Stop earlier at any exhausted limit. Reconcile interrupted attempts before retrying confirmed failures. Never replay an uncertain effect automatically.

Record measured usage once per turn, including failures and retries. Keep missing counters explicitly unknown. Separate requested and observed models. Keep raw packets, transcripts and diagnostics out of thread totals. Revalidate mode, permission and scope before each turn and handoff.

Produce the patch locally from the approved snapshot and final candidate. Return a compact summary with changed paths, base and candidate revisions, check references, usage, elapsed time and blockers. Keep the artifact private and verify its digest before application. GPT checks applicability, inspects the delta and reruns the required checks. Only the coordinator may apply approved edits.

**Proof.** Run `python3 -m pytest -q scripts/test_session_mode.py scripts/test_session_work.py`. Test two failed corrections, deadline and turn limits, duplicate and concurrent jobs, pause, interruption, a provider change, missing counters and tampered results. Compare counters with the scripted turns. In a disposable tree, verify that the patch reconstructs exactly the tested bytes. Reject a changed base even when a patch would still apply cleanly.

### 5. Switch callers and verify distribution · C6

Wire the new suite into `Makefile` and the `routing-execution` hook in `.pre-commit-config.yaml`, including selection for the new source and tests. Verify hook selection in `scripts/test_commit_gates.py`. Keep existing checks enabled.

After the controller passes, update [session delegation](../../../shared/codex-qwen.md), the [session control skill](../../../Skills/development-workflows/session-mode/SKILL.md), the [development workflow](../../../Skills/development-workflows/do-feature/SKILL.md), their affected procedure contracts, `README.md` and `CHANGELOG.md`. Cover the normal dispatch, failure recovery and remaining authority boundaries. Keep existing controls and draft invocations usable. Exercise the installed layout in a disposable profile only.

**Proof.** Run `make check-skills`, `make test`, `make test-collection`, `pre-commit validate-config` and the applicable hooks. Use a fresh independent review of the final range, including the interaction between permissions, candidate revision and retries. Resolve findings and repeat invalidated checks before a local commit. Keep the full project test suite outside the worker's authority.

## Measurement and recovery · C7

Use offline fixtures to verify the accounting first. A live comparison requires separate authorization. Pair each task with a GPT-only control at the same base, starting context, GPT settings, requested result and acceptance checks. Include preparation, all GPT subagents, retries, recovery, verification and review. For each GPT call count input minus cached input plus output. Count each call once. Track cached input, GLM usage, elapsed time, rejected tasks and regressions separately.

For the same accepted task set, the target holds when five times the supervised GPT total is at most the control GPT total, with no loss of acceptance or new regressions. Report all failures. Missing counters or an unmatched baseline leave the savings unverified. For example, a control using 100,000 GPT tokens permits at most 20,000 GPT tokens in the supervised run. This example tests the calculation only.

On failure, stop the affected assignment, preserve the last verified evidence and return control to GPT. Release only confirmed inactive leases. Discard unapplied candidates within their authorized lifetime. For a release regression, restore the previous instructions and controller together from the verified revision under the applicable rollback authority. Keep installed profiles unchanged during this work.
