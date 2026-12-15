---
name: do-feature
description: >
  Orchestrator for the development lifecycle of shipped code: Discovery → Brainstorming → GRACE → Planning → Execution → Review → Finish.
  Combines Superpowers (process), GRACE (structure), Beads (tracking).
  TRIGGER when: the task is level 1 (full mode) or level 2 (--lite) in the task-level table of ~/.claude/CLAUDE.md "Dev-project workflow".
  SKIP when: the task is level 0 or 3–5 in that table.
argument-hint: "[описание фичи или задачи] [--lite] [--auto-approve|-y | --ask]"
---

# Feature Development Workflow — Orchestrator

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

> Full lifecycle: intent analysis → design → contracts → planning → TDD execution → review → commit.
> This skill CONTROLS all transitions. Sub-skills do NOT auto-transition.
> This file holds the control logic only. Per-step execution details live in `reference.md`
> (same directory) — read the section for the step you are executing, not the whole file.

## Flags

Parsed from `argument-hint` / invocation args; first match wins:

| Flag | Effect |
|------|--------|
| `--auto-approve`, `-y` | USER APPROVAL gates (Steps 3, 5, 10; with `--lite` the lite-plan gate) and the Step 11 advisory deviation gate are auto-approved **when the risk × evidence matrix below passes**; `high`-risk gates always fall back to interactive. Announce "Gate auto-approved (--auto-approve)" and continue. |
| `--ask` | Force interactive gates even if a standing `feedback` memory (check `bd memories auto-approve`) says auto-approve. |
| *(none)* | Resolve via memory: if a `feedback` memory blanket-approves gates for this project → auto-approve; else → ask. |

**Scope of auto-approval:** only the three USER APPROVAL gates (3, 5, 10) — with `--lite`, the one lite-plan gate — and the Step 11 *advisory* deviation gate. Auto-approve does NOT bypass:
- Hard quality gates (Sentrux rule violations in Steps 2 & 12, lint baseline drift)
- Pre-commit / git hooks
- Destructive operations listed in global CLAUDE.md (force-push, rm -rf, drop table, etc.) — still require explicit confirmation
- Apply the [governing preference policy](../../../claude-home/CLAUDE.md#questions-and-numbers) to options that require a user preference. Preference scoring grants no approval, waives no verification gate, and leaves high-risk decisions interactive.

### Auto-approve precondition — risk × evidence matrix

Even with `--auto-approve` (or memory override), each gate is auto-approved **only if** the produced artifact passes the matrix below. Otherwise — fall back to interactive: agent writes `Auto-approve fallback: <reason>. Approve? (yes / changes needed)` and waits.

**Risk classifier.** Classification happens twice, same criteria both times:
1. **Preliminary (owner: orchestrator, timing: Pre-dispatch Protocol, before Step 2)** — classified inline from the feature request + `knowledge-graph.xml`, no research needed. Drives Adaptive Depth in Step 2.
2. **Final (owner: Discovery/Design artifact)** — the agent writes one line in the artifact: `risk: low|medium|high` with one-sentence justification, confirming or raising the preliminary value. **Escalation is upward-only:** final > preliminary → deepen/re-run the affected phases at the greater depth; final < preliminary → completed work is not redone.

Criteria:
1. `low` — ≤1 module touched, reversible, no DB schema change, no public-API breaking change, no security/auth surface
2. `medium` — 2–3 modules OR one new module, no breaking API, no migration
3. `high` — cross-cutting (≥4 modules), breaking public API, DB migration, security/auth/permissions change, any irreversible op

**Evidence classifier** (computed from the artifact's YAML frontmatter + body):
1. `strong` — ALL of:
   - ≥1 best-practice source cited (Context7 query result, official docs URL, existing project pattern with `file:line`, or industry ADR/standard)
   - `open_questions: []` (empty) in frontmatter
   - Brainstorming/discovery converged to one dominant option (others violate the code principles in `~/.claude/skills/code-quality/principles.md` or are explicitly rejected with reason)
   - No new ADR-candidate detected on this step (no architectural fork)
2. `weak` — any of the above missing

**Decision matrix:**

| Risk \ Evidence | strong | weak |
|---|---|---|
| `low` | auto-approve | auto-approve + log open question in `bd update <epic> --notes` |
| `medium` | auto-approve | **fallback to ask** (spawn `/best-questions` if open questions ≥ 1) |
| `high` | **fallback to ask** (flag has no effect) | **fallback to ask** (flag has no effect) |

**Boundary with Sentrux (Step 12):** this matrix is a *design-time* gate (Steps 3/5/10/11). Sentrux is a *post-execution* hard quality gate (Step 12). They are orthogonal: passing auto-approve does NOT exempt Step 12, and Sentrux failure cannot be silenced by `--auto-approve`.

### Lite mode (`--lite`, task level 2)

For shipped code with risk `low` and no contract, public API or DB schema change (level 2 in `~/.claude/CLAUDE.md` → "Dev-project workflow"). `--lite` combines with the approval flags above. It runs Step 1 and Pre-dispatch items 1–2, then:

1. **Lite plan** (inline, no subagent) using the [Inline procedure: plan preparation](../procedures/prepare-plan.md), written to the bd issue notes: the approach in 2–5 sentences, the files to touch, the tests to write first, and `risk: low` with a one-line justification. No `discovery.md`, `design.md` or plan file.
2. **[USER APPROVAL] — lite plan.** The only gate. The approval flags and the risk × evidence matrix apply as at Step 10; evidence is `strong` when the plan cites the project pattern it follows (`file:line`) and leaves no open question.
3. **Step 11** uses the [Inline procedure: verified execution](../../python-development/testing/verification.md#verify-execution) in the main session. The plan-deviation rule still applies.
4. **Steps 12 and 13** as in full mode, with these inputs: the external review covers the whole commit range of the task; in `reviewer-prompt.md` `{DISCOVERY}`, `{DESIGN}` and `{PLAN}` carry the lite plan text and `{PHASE_VERDICTS}` is `none`. `grace-reviewer` and `grace-refresh` run only in a GRACE project (one with `docs/knowledge-graph.xml`).

Steps 2–10 are skipped. **Escalation:** if the risk turns out `medium`/`high`, or a contract, public API or DB schema has to change, stop and restart in full mode from Step 2, keeping the lite plan as input.

## Overview

This workflow combines:
- **Beads** — task tracking (bd create/close, formula, dependencies)
- **Superpowers** — process skills (brainstorming, writing-plans, TDD, code-review, verification)
- **GRACE** — structural integrity (contracts, knowledge graph, verification plan)
- **Custom skills** — decision support, ADR, and code-quality review as needed. Use domain guidance only for affected boundaries.

## Model Routing Matrix (SSoT for routing)

Per-step model dispatch optimizes cost and wall-clock vs a single-model baseline without sacrificing quality on critical decisions or review coverage. Evidence and A/B methodology: `docs/adr/ADR-002-model-routing-ab-validation.md`.

**This matrix is the single source of truth for routing, expressed as TIERS, not fixed model names.** Step Details reference it and MUST NOT restate models. The Agent tool has NO `thinking` parameter — reasoning depth is steered only by prompt wording in the dispatch.

**Boundary with the model registry (no overlap):** this matrix owns *which tier a step needs*. `~/.claude/model-registry.json` (repo: [model registry](../../../claude-home/model-registry.json)) owns *which model serves a tier or role*, with launch flags, timeouts and fallback order. Neither file restates the other's zone.

### Outward-dispatch fork (which CHANNEL, before which tier)

The matrix below answers *which tier*. Before applying it, answer a prior question: **does this unit of work leave the Anthropic pool at all?** The Agent tool cannot reach another pool, so every `Agent(...)` row spends the scarce quota by construction — which is why a pipeline that only ever dispatches inward can never save it (journals 2026-09-22: 17 sessions, ~1400 tool calls, zero outward delegation).

Ask, per unit of work, in this order:

1. **Does it need Anthropic-level judgement?** Design, contracts, security, root-cause debugging, anything the user will approve at a gate → **Agent tool**, apply the matrix, stop here. Quality on external pools is unmeasured (Phase C cancelled), so judgement work never leaves.
2. **Is the output consumed directly by this conversation as reasoning?** (open questions to resolve inline, a design the orchestrator must weigh) → **Agent tool**: the runner returns a file, not a participant.
3. **Does the delegate need tools mid-flight?** (iterative grep→read→edit loops, MCP servers) → **Agent tool**: the runner is a one-shot call with a task file in and a result file out.
4. **Otherwise — bulk or mechanical with a written spec:** mass reading and inventory, drafting docs/tests from a finished spec, format-only or rename passes, corpus annotation → **outward**: `~/.claude/scripts/model-run.sh --role executor --task <file> --out <file>` (`--role batch` when nothing is waiting on it; `--role researcher` for web research with sources). Verify the result yourself — Trust = 0% is not relaxed by delegation.

Per-step defaults: Steps 2, 4, 7, 8 always inward (judgement). Step 12 code review always outward via `--role reviewer` (ADR-003: plans by Anthropic, review by GPT/GLM; Anthropic only as the registry's logged last resort). Step 6 and Step 11 workers are the realistic outward candidates, decided per unit of work by the four questions above, not blanket-assigned. Log an outward dispatch in the Step 11 audit trail the same way a tier exception is logged.

**Tiers:** `top` (frontier reasoning, Mythos-class) · `strong` (deep reasoning, high cost) · `mid` (structural/codegen work) · `cheap` (mechanical/navigation). The tier→model mapping is **not written here** — it lives in the registry's `tiers` block (`claude-home/model-registry.json`), set by user decision 2026-08-28 and unchanged since. Read it from there; a copy on this line would drift.

**Long-prompt warning:** since the `haiku` alias resolved to Haiku 5.5 (verified 2026-10-13) every current tier holds 1M, but the `cheap` tier bills prompts over 100k tokens at 5× its base rate. Keep cheap-tier steps under 100k tokens of context; a step that needs more belongs on `mid`.

**Orchestration = opus.** Every `inline` row in the matrix (Step 1 `bd create`, USER APPROVAL gates, Step 11 controller, Step 13 Finish) runs in the main session, not in a subagent — its model is the session model, `opus` via `settings.json` `model` (same user decision). Do not dispatch a subagent just to change the orchestrator's model.

**Revalidation rule:** when the Agent tool's model lineup changes (new family), re-map tiers to the nearest equivalents and open a `bd` issue to revalidate the A/B numbers in ADR-002 against the new lineup. The current 4-tier mapping is not A/B-revalidated on quality: `python-ai-skills-4f4` was closed 2026-10-14 as superseded by the per-stage routing re-measure in `python-ai-skills-8of.8`. Until revalidated, keep routing by tier — do not default to a single model "because it's newest."

| Step | Dispatch | Tier | Rationale |
|------|----------|------|-----------|
| 1. `bd create` | inline | — | CLI |
| 2. Discovery | research subagent (returns artifact + open questions) | top | requirements insight depth (caregiver, liability, PII) benefits from the frontier tier |
| 3. USER APPROVAL — requirements | inline | — | gate |
| 4. Brainstorming | research subagent (returns design options + trade-offs) | top | architectural fork, trade-offs; user decision 2026-10-13 (discovery and architecture only on the top tier) — not A/B-validated, ADR-002 measured `strong` here; re-measure `python-ai-skills-8of.8` |
| 5. USER APPROVAL — design | inline | — | gate |
| 6. GRACE Ask | `Agent(model=<cheap>, subagent_type="general-purpose")` | cheap | graph sync (writes) + navigation |
| 7. GRACE Plan | `Agent(model=<top>, subagent_type="general-purpose")` | top | module architecture + contracts is the highest-leverage design step |
| 8. Q&A Contracts | analysis subagent; Q&A run inline by orchestrator | mid | ambiguity extraction from contracts |
| 9. Writing Plans | `Agent(model=<mid>, subagent_type="general-purpose")` | mid | decomposition into TDD steps |
| 10. USER APPROVAL — plan | inline | — | gate |
| 11. Execution — controller | inline (orchestrator, per grace-execute) | — | queue + ExecutionPackets |
| 11. Execution — workers | one subagent per phase batch | mid | **default mid, not cheap** (ADR-002) |
| 11. Execution — escalation | re-dispatch stuck step alone | one tier up | on 2 consecutive test fails on the step's current tier |
| 11. Execution — trivial | optional | cheap | only rename / format / mechanical |
| 12. Review | `model-run.sh --role reviewer` + `~/.claude/skills/do-feature/reviewer-prompt.md`, in a temporary worktree | registry `reviewer` role | external review matched 8/9 of the Anthropic review and found 2 defects it missed (ADR-003) |
| 13. Finish | inline | — | mechanical: commit + refresh + close |

### Escalation rule (Step 11)

1. **Default — mid-tier worker per phase batch.** Mid tier is the validated baseline (ADR-002).
2. **Escalate one tier up on 2 consecutive test fails.** If the same step fails its TDD cycle twice in a row, the controller extracts that step from the batch and re-dispatches it *alone* one tier above its current tier (`cheap`→`mid`→`strong`→`top`; `top` is the ceiling — after 2 fails there, stop and surface to the user). After it produces a passing implementation, subsequent steps return to the step's default tier. Failure to escalate after 2 fails is a workflow defect — the controller MUST track per-step fail counts.
3. **Cheap tier only for trivial mechanical steps.** Pure rename, format-only changes, mass find-replace, mechanical comment updates. Anything that requires reasoning about types, control flow, or library APIs — stay on mid tier.
4. **Context7 / new-library steps stay on mid tier.** Do NOT downgrade to cheap when a Context7 trigger fires (the 4 triggers listed in Step 11, reference.md).
5. **Escalate immediately on context overflow — do not wait for the 2-fail counter.** A worker that returns a context-limit error (`Prompt is too long`, or an HTTP 400 on input size) has not failed a test, so rule 2 never fires and the step would otherwise die silently. Every current Anthropic tier holds 1M (registry `context_tokens`), so a larger tier does not help: re-dispatch at once with a smaller context — split the batch, pass file excerpts instead of whole files.

### Audit trail — exceptions only

Log to `bd update <epic> --notes` **only routing exceptions and gate events**: escalation above a step's default tier, downgrade to cheap, auto-approved gates (format: `Gate <N> auto-approved: risk=<low|medium|high>, evidence=strong. Source: <citation>.`), fallback-to-ask (with reason and the eventual user decision), and plan deviations. Default matrix routing is NOT logged — it is derivable from this file's git history. Milestone notes per step (`Discovery done`, `Design done`, `Plan ready`) remain mandatory.

## Research Subagent Pattern (Steps 2, 4, 8)

Subagents can NEVER interact with the user — their final message returns to the orchestrator. Every step that needs user input follows this split:

1. **Subagent** does the heavy research/design and returns: the draft artifact + a structured `open_questions` list (each question with 2–4 options and a one-line recommendation).
2. **Orchestrator** resolves open questions with the user inline. Default format — light Q&A: question + options + one-line why, **without** re-running research (context was already gathered by the subagent). For a single material fork with unresolved evidence, [Invoke procedure: decision analysis](../../decision-support/best-research/SKILL.md), then [Invoke procedure: recommendation presentation](../../decision-support/best-recommend/SKILL.md). For multiple unresolved architectural forks, [Invoke procedure: decision questions](../../decision-support/best-questions/SKILL.md) with the gathered evidence.
3. If the answers change the artifact → re-dispatch the subagent with the decisions for rework.

## Pre-dispatch Protocol (orchestrator, inline — before the Step 2 dispatch)

The orchestrator runs this block itself, BEFORE dispatching the Discovery subagent. It is never
delegated: both STOP gates below require user interaction, which subagents cannot do.

0. **Fresh-session offer** — every orchestrator request re-reads this session's whole context
   (measured 2026-10-13 over 37 runs: median 19 requests per run, 246k tokens each; 180k already
   at the start). When the session already carries a long conversation unrelated to this
   feature, make the offer right after Step 1 has created or claimed the bd issue, so the id
   exists and the request is recorded in it: `/clear`, then `/do-feature <bd-id>` — Step 1
   then claims that issue instead of creating a new one (reference.md, Step 1). Continue here
   when the user prefers.
1. **Preliminary risk triage** — classify `risk: low|medium|high` per the criteria in `## Flags`
   from the feature request + `knowledge-graph.xml`. This drives Adaptive Depth in Step 2;
   Discovery confirms or raises it (upward-only escalation — see the risk classifier above).
2. **Preflight** — verify the repo is fit to develop in (exact commands: reference.md, Step 2 Pre-dispatch):
   - pre-commit infrastructure alive — else STOP prompt (Pre-commit Policy)
   - lint baseline recorded — drift must be addressed in the same PR
   - Sentrux baseline captured if `.sentrux/rules.toml` exists — a currently-FAIL architectural
     rule is a STOP prompt (allow-as-baseline / fix-first / cancel)

## The Flow

```
Pre-dispatch: risk triage + preflight (orchestrator, inline)
Step 1:  bd create (epic)
Step 2:  DISCOVERY (sequential-thinking + best + WebSearch)
Step 3:  [USER APPROVAL] — FR/NFR/Scope
Step 4:  BRAINSTORMING (brainstorming + ST + Context7 + Q&A if needed)
Step 5:  [USER APPROVAL] — design
Step 6:  GRACE ASK (grace-refresh + grace-ask)
Step 7:  GRACE PLAN (grace-plan + Context7 + principles.md)
Step 8:  Q&A CONTRACTS (analysis subagent + inline Q&A + adr if significant)
Step 9:  PREPARE PLAN (step tasks and requirements-to-evidence mapping)
Step 10: [USER APPROVAL] — implementation plan
Step 11: EXECUTION (controller per grace-execute + sonnet workers + TDD)
Step 12: REVIEW (grace-reviewer full-integrity + external code review via model-run.sh --role reviewer + verification-before-completion)
Step 13: FINISH (git-commit meta + grace-refresh + adr if new + report if major + changelog if major + bd close)
```

**Step-by-step details:** [Inline procedure: full workflow steps](reference.md). Step 12 follows the [Inline procedure: code review](../../python-development/code-quality/reference/review.md) and uses the [reviewer task template](reviewer-prompt.md) with the [legacy review launcher](../../../claude-home/scripts/model-run.sh).

For worktrees created directly during execution or review, the Step 11 or Step 12 controller follows the [shared worktree lifecycle](../../../claude-home/worktree-lifecycle.md) before dispatch. In Step 13, reconcile the inventory with Git and pass the repository paths, run identifiers and retained entries with reasons to the caller or an authorized `/git-finish` invocation. Use the same handoff if execution stops early.

## SSoT Documents

| Document | SSoT for | Created at | Format |
|----------|----------|------------|--------|
| Discovery Report | Requirements (FR/NFR, risks, scope, best practices) | Step 2 | Markdown (+ auto-generated XML) |
| Design Document | Solution (approach, data model sketch, UX flow) | Step 4 | Markdown (+ auto-generated XML) |
| MODULE_CONTRACTs | Formal module spec (PURPOSE, INPUTS, OUTPUTS, DEPENDS) | Step 7 | Python headers |
| knowledge-graph.xml | Module map + dependencies | Step 7 | XML |
| verification-plan.xml | Tests, traces, log anchors | Step 7 | XML |
| Implementation Plan | Step-by-step tasks with TDD and code | Step 9 | Markdown |
| ADR files | Architectural decisions | Step 8/13 | Markdown |

## Auto-Generated XML Rule

Discovery and Brainstorming write prose + YAML frontmatter in markdown. **Step 2 and Step 4 Output sections in `reference.md` list `requirements.xml`/`technology.xml` as step products — this means "the step's frontmatter causes them to exist", NOT "write them by hand."** XML counterparts (`docs/requirements.xml`, `docs/technology.xml`) are **auto-generated** from frontmatter via:
- pre-commit hook (primary — blocks commit on drift)
- Claude PostToolUse hook (convenience — regenerates immediately after Edit/Write)
- CI check (safety net — verifies on PR)

This eliminates dual-write drift while keeping both human-readable prose (markdown) and agent-parseable structure (YAML frontmatter → XML). **Never edit XML counterparts manually — edit the markdown frontmatter and let the hooks regenerate.**

Required frontmatter keys in `discovery.md` and `design.md`:
- `open_questions:` — a YAML list, empty (`[]`) when all questions are resolved. The auto-approve evidence classifier reads this key; a missing key counts as `weak` evidence.
- `context7_verified:` (design.md only) — a YAML list of `library==version` entries confirmed via Context7 during Steps 4 or 7. The Step 10 evidence check reads this key to compute the "every external library Context7-verified" criterion; a missing key or an unlisted library used in the plan counts as `weak` evidence.

## Orchestrator Rules

1. **This workflow controls ALL transitions.** Sub-skills do NOT auto-transition (enforced by global Skill Hierarchy in `~/.claude/CLAUDE.md` — workers and utilities MUST NOT auto-transition to other skills).
2. **USER APPROVAL gates:** Steps 3, 5, 10 are mandatory (`--lite`: the one lite-plan gate) and are never skipped on the agent's own initiative. Step 11 has one advisory gate on plan deviation. Auto-approval is allowed ONLY with explicit user opt-in (`--auto-approve` flag or standing feedback memory) AND a passing risk × evidence matrix — see `## Flags` and the gate exception in `~/.claude/CLAUDE.md`. `high`-risk gates always fall back to interactive regardless of flag.
3. **Pre-dispatch Protocol is orchestrator-owned.** Risk triage and preflight run inline before the Step 2 dispatch — never inside a subagent (its STOP gates need the user).
4. **Beads tracking:** Update epic notes at each major milestone. Cross-reference `bd_id` in `plan.md` and XML artifacts (universal key across three planning SSoT zones).
5. **md → xml automation:** Discovery and Brainstorming write prose + YAML frontmatter in `discovery.md` / `design.md`. XML (`requirements.xml`, `technology.xml`) auto-generated via pre-commit hook + Claude PostToolUse hook + CI check. Never edit XML manually.
6. **SSoT discipline:** One artifact per concern (see the Documentation SSoT rules in `~/.claude/CLAUDE-APPENDIX.md` → Dev-project rules). No duplication between documents.
7. **Adaptive depth:** In full mode all 13 steps apply. Depth scales with the risk classifier (preliminary value from Pre-dispatch; see reference.md, Step 2); steps MUST NOT be skipped — only lightened. The only sanctioned skip is `--lite` (see `### Lite mode`).
8. **Per-step model routing follows the Model Routing Matrix** (the single SSoT for routing, expressed as tiers). Dispatch via `Agent(model=...)` mapped from the current tier. Only exceptions are audited via `bd update <epic> --notes` (see `### Audit trail`).
9. **Subagents never talk to the user.** All user interaction happens inline at the orchestrator — see `## Research Subagent Pattern`.
10. **Commit authority.** The user invoking `do-feature` IS explicit authority for the workflow's own commits — Step 11 per-step TDD commits and Step 13 meta commits — satisfying the Beads Conservative-profile bar of "unless explicitly asked" (mirrors how `--auto-approve` is legalized in `~/.claude/CLAUDE.md`). This authority is scoped to local commits only and **never** extends to `git push` — that always requires a separate explicit request.
