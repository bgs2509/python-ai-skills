---
name: do-autopilot
description: >
  Coordinate a draft or free-form request that decomposes into dependent changes
  for sequential implementation. Use when the user requests end-to-end execution
  of multiple dependent changes or explicitly invokes /do-autopilot. Use
  do-feature for one change and do-multiagent for independent parallel waves.
argument-hint: "<path-to-draft.md | free-form prompt>"
---

# /do-autopilot — Draft → Auto-Chained Feature Workflows

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

> Universal autopilot. Input: any draft. Output: implemented feature, committed, tested, audited, documented.
> Cycle: chunk → approve breakdown → for each chunk run do-feature → total-test (fix ALL bugs)
> → after Finish auto-reassess remaining chunks → continue → final full-audit --ai (fix CRITICAL) → done.

## 0. Scope and Boundaries

1. **Applies only to dev-projects** (`project_type: dev` in project CLAUDE.md). Life-projects exempt.
2. **Orchestrator role** — the caller controls the sequence and collects a result or hold at each step.
3. **Single source of truth for breakdown state** — `docs/superpowers/plans/<epic-slug>/breakdown.xml`
   (created by this skill). Beads issues mirror it 1:1.
4. **Cross-reference key** — `bd_id` per chunk. Same key in `breakdown.xml`, `step-NN-plan.md`, Beads,
   and commit trailers.

## 1. Inputs

1. Mandatory: a draft. Either:
   - path to a markdown/text/xml file under the project, OR
   - free-form prompt describing the goal (skill will materialise an internal `draft.md` first).
2. Optional flags:
   - `--budget <0..1>` — context-window utilisation per chunk (default `0.6`, clamped to `[0.3, 0.7]`).
   - `--dry-run` — produce breakdown only, do not start execution loop. Skips the project-guard
     check below (allows running from research/life zones to preview the chunking).
   - `--resume <epic-slug>` — pick up an interrupted run.
   - `--target-repo <path>` — explicit dev-repo path when the draft lives in a different (research)
     location than the implementation target.

## 1a. Project Guard (Phase 0)

Runs before INTAKE. Goal: refuse execution loop in non-dev contexts; warn in dry-run.

1. Resolve **target repo**:
   - if `--target-repo <path>` provided → use it,
   - else if `--resume <epic-slug>` → use the repo recorded in `breakdown.xml`,
   - else → use `$PWD`.
2. Resolve **target CLAUDE.md**: walk up from target repo until first `CLAUDE.md` is found.
3. Read frontmatter / explicit declaration:
   - `project_type: dev` → proceed.
   - `project_type: life` OR no `project_type` field at all OR file marked as research/life-zone
     (e.g. comment "НЕ dev-проект", "Karpathy LLM Wiki") →
     - in `--dry-run`: print warning `[guard] target is non-dev — dry-run preview only, execution
       loop would refuse here` and continue,
     - otherwise: HALT, invoke `best-questions` with the framed question
       "Target repo is not a dev-project. Provide `--target-repo <path>` to a dev-repo, or confirm
       you want to bootstrap a new dev-repo at <suggested-path>." and wait.
4. If guard halted and the user supplies `--target-repo` on retry, restart from Phase 0.

## 2. The Loop

During breakdown, use the [Inline procedure: plan preparation](../procedures/prepare-plan.md) to pin scopes and checks. For each approved chunk, [Invoke procedure: single change](../do-feature/SKILL.md). Before advancing, use the [Inline procedure: verified execution](../../python-development/testing/verification.md#verify-execution) to validate actual outputs. At Phase 6, [Invoke procedure: full audit](../../audit-and-progress/full-audit/SKILL.md) for the applicable findings and verification evidence.

```
Phase 1  INTAKE        — load draft, detect type, extract goal/constraints
Phase 2  CHUNKING      — compute window budget, split into N chunks by Plan-Sizing rule
Phase 3  BREAKDOWN     — emit breakdown.xml + step-NN-plan.md skeletons + bd issues (epic + N tasks)
Phase 4  [APPROVAL]    — apply gate policy in §5
Phase 5  EXECUTION LOOP for chunk K = 1..N:
         5.1  invoke /do-feature <bd-id-K>
              (apply the inner workflow gate policy in §5)
         5.2  on do-feature Finish — auto-hook fires REASSESS step
         5.3  REASSESS — re-read closed chunks' decisions, regenerate tail (K+1..N), diff vs old tail
         5.4  if tail materially changed → write tail-diff to reassess/<UTC-ts>-tail-diff.md,
              resolve the advisory gate under §5 before continuing
         5.5  TOTAL-TEST GATE — run `make total-test` in target repo. **Mandatory:
              fix EVERY failing test and error to green — no chunk advances while any
              test fails, errors, or is skipped/xfail'd just to pass. Fix ALL bugs.**
              - if exit 0 (zero failures, zero errors) → proceed
              - if exit ≠ 0 → enter fix-loop:
                  a. analyse failures (read full output, group by root cause)
                  b. apply best-practice fix (root cause, not symptom; no test-skipping;
                     no `--no-verify`; follow CLAUDE.md "Root-cause over symptom" rule)
                  c. re-run `make total-test`
                  d. repeat (a-c) until exit 0 OR after 3 unsuccessful iterations halt
                     and invoke `best-questions` with the failure summary
              - log every iteration into `breakdown.xml/<total-test-log>` with bd_id_K
              - commit fixes as `fix(<MODULE_ID>): total-test post-chunk-<K> repairs` with
                bd_id trailer; quality gates (lint, grace lint, pre-commit) MUST pass
         5.6  CONTEXT CLEAR — emit `/clear` (or equivalent context reset) before chunk K+1.
              Persist all state required for resume into `breakdown.xml/<run-state>`
              (current K, epic_slug, target_repo, last_commit_sha, total-test status)
              so the next chunk starts from a clean window using `--resume <epic-slug>`.
         5.7  K := K + 1
Phase 6  CLOSE
         6.1  FULL-AUDIT GATE — run `full-audit --ai` in target repo (read-only audit):
              - read the emitted `docs/reports/<date>-audit.md`
              - fix ONLY findings full-audit classifies as **CRITICAL** (Summary CRITICAL
                count + `## AI deep code analysis` → `### Critical`). Root-cause fixes only;
                no symptom patches, no test-skipping, no `--no-verify`
              - leave MIDDLE / MINOR findings untouched → file each as a follow-up bd issue
              - re-run `full-audit --ai`; repeat until report shows **0 CRITICAL** OR after
                3 fix iterations halt and invoke `best-questions` with the residual summary
              - if `full-audit` exits 1 for a missing tool / pre-flight refusal (NOT a critical
                finding) → halt, surface the setup defect, do NOT enter the fix-loop
              - commit fixes as `fix(<MODULE_ID>): critical audit findings <epic-slug>` with
                the epic bd_id trailer; quality gates (lint, grace lint, pre-commit) MUST pass
         6.2  close epic, run /grace-refresh, /git-commit meta, write report
```

## 3. Decision protocol

1. Frame the unresolved decision against the approved scope. For one material decision [Invoke procedure: decision analysis](../../decision-support/best-research/SKILL.md), then [Invoke procedure: recommendation presentation](../../decision-support/best-recommend/SKILL.md). For multiple unresolved questions, [Invoke procedure: decision questions](../../decision-support/best-questions/SKILL.md) with the available evidence.
2. Use the [governing preference policy](../../../claude-home/CLAUDE.md#questions-and-numbers) to determine whether a preference can be selected. Record the decision, reasons, evidence and outstanding authority in `breakdown.xml/<decisions>`.
3. Preference scoring cannot authorize a change, waive a verification gate, or override high risk. For a required approval follow §5. Keep the affected step paused when a decision or approval remains open.

## 4. Reassess Trigger — Beads-Polling (primary) + optional Stop-hook

The Claude Code harness does not expose a stable "Skill finished" event, so the auto-reassess
trigger is implemented via **Beads-status polling** as the primary mechanism. The settings.json
`Stop`-hook is an optional accelerator, not a requirement.

### 4.1 Primary: Beads-polling

1. After invoking `/do-feature <bd-id-K>` in Phase 5.1, the orchestrator records:
   - `epic_slug`, `bd_id_K`, `started_at_utc`, `prev_status`.
2. Polls `bd show <bd-id-K>` every 30s (configurable via `--poll-interval`):
   - status transition `in_progress → closed` AND a new commit on the working branch with trailer
     `bd_id: <bd-id-K>` → REASSESS triggered (Phase 5.2).
   - status `blocked` or `failed` → halt loop, see §9 failure handling.
   - timeout > 4h with no transition → halt, ask user via `best-questions`.
3. On transition: read `bd show --json <bd-id-K>` for decisions/comments, run `git log -1
   --format=%B HEAD` for commit body, feed both into Phase 5.3 reassess input.
4. State persisted to `breakdown.xml/<run-state>` so `--resume` picks up exactly where polling
   stopped.

### 4.2 Optional accelerator: `Stop` hook

If a project wants near-zero-latency reassess instead of 30s polling:

1. Use the `update-config` skill to add a `Stop` hook in `~/.claude/settings.local.json`:
   - matcher: a sentinel text the orchestrator instructs the inner do-feature to print on
     Finish, e.g. `[do-autopilot-finish:<epic_slug>:<bd_id>]`.
   - command: writes a marker file `state/do-autopilot/<epic_slug>/<bd_id>.done`.
2. Polling loop watches both Beads status AND the marker dir; whichever triggers first wins.
3. Hook is registered at Phase 4 (after approval) via `update-config`, removed at Phase 6 via
   the same skill. `try/finally` guarantees removal on abort.
4. **The hook is purely an accelerator**; if it fails to fire (matcher mismatch, settings.json
   conflict), polling still works.

### 4.3 Hook leak recovery

On `/do-autopilot` startup, scan `~/.claude/settings.local.json` for hooks tagged with the
`do-autopilot` marker. For each hook whose `epic_slug` does not appear in
`docs/superpowers/plans/*/breakdown.xml` with status≠closed → delete via `update-config`.

## 5. Approval gates

Use the [governing approval policy](../../../claude-home/CLAUDE.md#dev-project-workflow-dev-projects-only) for the breakdown and advisory tail changes. Preserve any explicit project-scoped preferences and authorization only where the policy permits. Apply the single-change risk and evidence matrix to each gate's actual artifact and record the reason in `breakdown.xml/<approvals>`. The inner workflow owns its gates.

Before resolving the breakdown gate, report the chunk order, dependency and scope evidence, budget, decisions, open questions, and the path to the written breakdown summary. Write the tail diff before resolving its advisory gate. Hold the affected work whenever approval is outstanding. Linters, tests, and commit hooks remain required.

## 6. Per-Chunk Guarantees (delegated to do-feature)

Use the [code principles](../../python-development/code-quality/principles.md) when diagnosing and reviewing a scoped repair.

For every chunk the inner `do-feature` is responsible for, and `/do-autopilot` MUST verify
on Finish:

1. Step plan in `docs/superpowers/plans/.../step-NN-plan.md` exists and matches breakdown.xml.
2. Result is **user-verifiable** — concrete artifact (file diff, test output, runnable command) listed
   in chunk's `verification` block.
3. **Documentation updated** — at minimum: relevant `AGENTS.md` (`CLAUDE.md` is a symlink to it), `requirements.xml`/`technology.xml` if
   frontmatter changed, `knowledge-graph.xml` via `grace-refresh` if module boundaries moved.
4. **Commit** present, Conventional Commits + GRACE MODULE_ID scope, contains `bd_id` trailer.
5. **Quality gates green:** project linters (ruff/format/mypy), `grace lint`, full test suite for
   the chunk's scope. If the chunk was a bulk auto-edit — full project quality gate (per CLAUDE.md
   "After bulk auto-edits" rule). **Plus** the post-chunk `make total-test` gate (Phase 5.5)
   MUST exit 0 before the chunk is considered closed and before context is cleared.
6. **No bypass markers** — no `--no-verify`, no `SKIP=`, no disabled hooks.

If any check fails post-Finish — `/do-autopilot` rolls the chunk back to `in_progress` in Beads,
reopens it via `do-feature` Review path, does NOT advance K.

## 7. Chunking Rules

1. Use the **Plan Sizing — Context-Window Budget** rule from `~/.claude/CLAUDE-APPENDIX.md` → Dev-project rules as authoritative.
2. Estimate per chunk: files × avg-size + contracts + tests + logs + plan.md.
3. Default target = `0.6 × effective_window` for Opus 4.7 (effective ≠ nominal — subtract system
   prompt, skills, MCP tools, history overhead; assume ~70% of nominal as baseline).
4. Split boundary follows: stack / directory / SSoT-artifact / rule-set change. NOT file count.
5. If a chunk would land below `0.2 × effective_window` AND has tight logical coupling with neighbour
   — merge back. Goal: **fit, not fragment**.
6. Each chunk has explicit:
   - `inputs` (files it will read)
   - `outputs` (files it will create or modify)
   - `verification` (commands + expected outcome)
   - `depends_on` (bd_ids of prerequisite chunks)

## 8. Reassess Algorithm (Phase 5.3)

1. Re-read frontmatter / decisions / ADRs added by closed chunks 1..K.
2. For each remaining chunk K+1..N:
   - Re-evaluate `inputs`, `outputs`, `verification`, window-budget estimate.
   - Detect drift: changed library version, new contract, removed module, deferred decision now
     resolved, etc.
3. If drift is **structural** (changes outputs / dependencies / split boundary) — emit a tail diff,
   regenerate affected `step-NN-plan.md` files, update `breakdown.xml`, update Beads.
4. If drift is **cosmetic** (wording, ordering inside a chunk) — apply silently, log to
   `breakdown.xml/<reassess-log>`.
5. Material change → Phase 5.4 advisory gate.

## 9. Failure Handling

1. **Inner do-feature fails to proceed despite auto-approve** (e.g. `--auto-approve`
   unsupported and a gate physically blocks, or the workflow errors at a gate) → `/do-autopilot`
   halts loop, reports current K, leaves Beads state intact, exits with a resume hint
   (`/do-autopilot --resume <epic-slug>`).
2. **Tests / lint fail post-Finish** → see §6 rollback rule.
2a. **`make total-test` still failing after 3 fix iterations** (Phase 5.5) → halt loop, invoke
    `best-questions` with the failure summary, persist state for `--resume`. Do NOT advance K.
2b. **`full-audit --ai` still reports CRITICAL after 3 fix iterations** (Phase 6.1) → halt, invoke
    `best-questions` with the residual critical summary; do NOT close the epic. A missing-tool /
    pre-flight `exit 1` is a setup defect → surface it, do NOT enter the fix-loop.
3. **Unresolved decision or approval** → hold the affected step and follow §3 or §5.
4. **User aborts** (Ctrl-C / explicit "stop") → finalise current K (commit if mid-flight is safe,
   otherwise leave WIP branch), de-register hook, persist state to `breakdown.xml` for resume.
5. **Hook leaks** (skill aborted abnormally) → next `/do-autopilot` invocation detects stale hook
   in `settings.local.json` matching no live epic and removes it.

## 10. Outputs

After successful Phase 6:

1. Code merged on the working branch (not pushed — push only on explicit user request, per
   CLAUDE.md Git Push Policy).
2. `docs/superpowers/specs/<epic>/discovery.md` — synthesised from intake + decisions.
3. `docs/superpowers/specs/<epic>/design.md` — aggregated from chunk designs.
4. `docs/superpowers/plans/<epic>/breakdown.xml` — final state, all chunks status=closed.
5. `docs/superpowers/plans/<epic>/step-NN-plan.md` × N — final, may differ from initial due to reassess.
6. `docs/reports/YYYYMMDD-<epic>-report.md` — summary, decisions log, deviations, follow-ups.
7. `docs/adr/ADR-NNN-*.md` — for each accepted major engineering decision that needs a durable record.
8. Beads epic + chunks all closed; `bd dolt push` allowed (auto, per session-close protocol).
9. `docs/reports/<date>-audit.md` — final `full-audit --ai` report with **0 CRITICAL** findings;
   any residual MIDDLE / MINOR findings filed as follow-up bd issues.

## 11. Rules

1. Keep the approval receipt at each applicable gate under §5.
1a. **Always** run `make total-test` after each chunk (Phase 5.5) and fix **every** failing
    test/error to green (no skip/xfail-to-pass) with a root-cause best-practice fix before
    advancing. **Always** clear context (Phase 5.6) between chunks and resume via
    `--resume <epic-slug>` to keep each chunk in a fresh window.
1b. **Always** run `full-audit --ai` in Phase 6 before CLOSE and fix every finding it
    classifies as **CRITICAL** (root-cause) until the audit reports 0 critical. MIDDLE / MINOR
    findings are filed as follow-up bd issues, NOT fixed in this run. `full-audit` is read-only —
    it never edits code; `/do-autopilot` applies the fixes itself and re-audits to confirm.
2. **Never** skip linters / tests / grace-lint / commit hooks. Bypass = bug, fix root cause.
3. **Never** push code automatically.
4. **Always** verify subagent / inner-skill claims with an objective tool run (per CLAUDE.md
   "Trust = 0%" rule). The inner do-feature's "done" report is not sufficient evidence;
   `/do-autopilot` runs `git diff`, `make lint`, `pytest`, `grace lint` itself.
5. Record major accepted engineering decisions in an ADR.
6. **Always** keep `breakdown.xml` in sync with Beads (Beads wins on status drift, breakdown wins on
   structural drift — per CLAUDE.md SSoT table).
7. **Russian** for user-facing prose; **English** for code, commit messages, file names, XML keys.

## 12. Out of Scope (defer / reject)

1. Cross-repo orchestration — this skill operates within a single project root.
2. Multi-language stacks unless the inner do-feature already supports them in this project.
3. Automatic deployment / release. Stop at "merged on local branch".
4. Replacing `do-feature`. This skill is a **caller**, not a substitute.
5. Editing the user's CLAUDE.md / global rules. The skill reads them as authoritative.

## 13. Invocation Examples

```
/do-autopilot docs/Spec-WIKI/research/tech-spec-draft.md
/do-autopilot "implement a CSV importer for portfolio data per overview §4"
/do-autopilot docs/superpowers/specs/20260510-foo-discovery.md --budget 0.5
/do-autopilot --resume 20260510-ai-steward-wiki
/do-autopilot docs/draft.md --dry-run
```

## 14. Cross-References

- `~/.claude/CLAUDE.md` — Skill Hierarchy, USER APPROVAL Gates (summary); `~/.claude/CLAUDE-APPENDIX.md` → Dev-project rules — Plan Sizing, full gate text, SSoT table.
- `~/.claude/skills/do-feature/SKILL.md` — the inner orchestrator this skill drives.
- `~/.claude/skills/full-audit/SKILL.md` — read-only code+docs audit run in Phase 6 (critical-only fix gate).
- `mcp__sequential-thinking__sequentialthinking` — mandatory for every non-trivial decision.
