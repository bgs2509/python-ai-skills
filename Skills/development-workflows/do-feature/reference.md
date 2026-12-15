# do-feature — Reference (Step Details)

> Full version per the repo convention (ADR-001: SKILL.md short + reference.md full).
> Control logic — flags, risk × evidence matrix, Model Routing Matrix, Pre-dispatch Protocol,
> orchestrator rules — lives in `SKILL.md`. This file holds per-step execution details.
> Read the section for the step you are executing; do not load the whole file into a worker prompt.

## Step 1: bd create

**Dispatch:** inline (no subagent)

Invoked with an existing bd id (`/do-feature <bd-id>`, e.g. after the fresh-session offer) →
`bd show <bd-id>` and `bd update <bd-id> --claim` instead of creating a new epic; continue
from the first step whose artifact (spec, plan, commit) is missing. Otherwise:

```bash
bd create --title="Feature: {name}" --type=epic --priority=2 \
  --description="<the user's request, verbatim, plus any decisions already stated in this conversation>"
```

The description is what a fresh session resumes from (the fresh-session offer in SKILL.md
Pre-dispatch), so it carries the request itself, not a generic label.

## Step 2: DISCOVERY

**Goal:** Understand the REAL intent, find blind spots, extract FR/NFR.

### Pre-dispatch (orchestrator, inline — MUST complete before the subagent dispatch)

Runs at the orchestrator per the Pre-dispatch Protocol in `SKILL.md`. The research subagent
NEVER executes this part — its STOP gates require user interaction, which subagents cannot do.

1. **Preliminary risk triage** — classify `risk: low|medium|high` per the criteria in
   `SKILL.md ## Flags`, from the feature request + `knowledge-graph.xml` (no research needed).
   This value drives Adaptive Depth below. Discovery later confirms or raises it in the
   artifact's `risk:` line. Escalation is upward-only (see Pre-dispatch Protocol).
2. **Pre-commit infrastructure check:**
   - `git config --get core.hooksPath` returns a path AND that path/pre-commit is executable,
     OR `.pre-commit-config.yaml` exists at repo root with `pre-commit` binary available.
   - If neither — STOP and prompt user: "Pre-commit hooks are not configured for this repo
     (Pre-commit Policy in ~/.claude/CLAUDE.md). Set up before continuing? (yes / skip with reason)".
   - Skip this check entirely if a previous do-feature run in this repo already verified it
     (recorded in epic notes) and the hooks config is unchanged.
3. **Lint baseline:** run the project's lint target (`make lint`, or `uv run ruff check`) and
   record the current error count in Discovery notes. Drift in lint count during the feature
   must be addressed in the same PR.
4. **Sentrux quality baseline (mandatory if `.sentrux/rules.toml` exists in repo):**
   - **Rule violations — use the CLI, NOT the MCP tool.** Run `sentrux check .` (no flags exist;
     exit 1 on any violation; ~3 s on a 1600-file repo). Record the full violation LIST, not just
     the count.
     `mcp__sentrux__check_rules` MUST NOT be used as the gate: the free edition checks only a
     handful of the rules defined in `.sentrux/rules.toml` and reports `pass: true` regardless of
     the rest, disclosing the limit only inside a `truncated` sub-object. Measured on Sensedar
     2026-08-21 at one commit: MCP `{"pass": true, "rules_checked": 3, "total_rules_defined": 39,
     "violation_count": 0}` against CLI `32 rules checked, 5 violation(s) found`. A gate that
     cannot fail is not a gate.
   - **Metrics baseline.** Run `mcp__sentrux__scan` and persist its JSON to
     `.sentrux/baselines/{bd_id}.json` (gitignored, per-clone — local evidence only, never cite
     the path to someone on another machine). There is NO CLI equivalent that writes that file:
     `sentrux scan` takes no flags and opens a GUI. The nearest CLI is `sentrux gate --save`,
     which writes its own `.sentrux/baseline.json` of aggregate metrics only (quality_signal,
     coupling_score, cycle_count, god_file_count, hotspot_count, complex_fn_count, max_depth,
     total_import_edges, cross_module_edges) — it carries no rule violations, so it cannot serve
     the hard gate above.
   - Record in Discovery notes: `quality_signal_before`, top bottleneck (e.g. `modularity Q=...`),
     and the violation LIST from `sentrux check .`. If you also record `rules_pass / rules_fail`
     from the MCP scan, label them as the truncated sample they are.
   - **Hard gate:** if `sentrux check .` reports any violation — STOP and prompt user: "Sentrux
     rule violation already present: <full list>. Known regression — allow as starting baseline?
     (yes / fix-first / cancel)". If the user allows it, record the accepted LIST, because a
     later count comparison cannot tell "fixed one, introduced another" from "nothing changed".
   - If `.sentrux/rules.toml` is absent — skip Sentrux preflight silently (project not onboarded).

### Dispatch (research subagent)

**Dispatch:** per Model Routing Matrix; interaction per Research Subagent Pattern.

**Tools:** `mcp__sequential-thinking__sequentialthinking` + WebSearch

**Scope note:** Discovery researches the PROBLEM space only (best practices, common mistakes,
requirements) — it does NOT generate solution approaches. Generating and comparing 2–3 architecture
approaches belongs to Step 4. The coordinator controls decision analysis and presentation at the Research Subagent Pattern in `SKILL.md`. Running solution-space research twice — once here, once in Step 4 —
duplicates the most expensive work and, worse, happens before the Step 3 requirements gate, so a
scope change at that gate throws it away. If Discovery surfaces an obvious prior-art pattern already
in the project, cite it (`file:line`) as evidence — don't design around it yet.

**Adaptive depth** (driven by the preliminary risk from Pre-dispatch; steps are never skipped —
only their depth scales, per global rule "lightweight content per step"):
- `low` → ST 3–4 thoughts; skip WebSearch when the pattern already exists in the project (cite `file:line` as evidence)
- `medium` → ST 6–8 thoughts; WebSearch only for unfamiliar areas
- `high` → full protocol: ST up to 12 thoughts + WebSearch

**Process:**
1. **Phase 1 — Intent Analysis** (sequential-thinking):
   - What user said literally
   - What they MEAN (real business goal)
   - What assumptions they make unconsciously
   - What they DIDN'T say but should have
   - Blind spots — what could go wrong
   - Stakeholders — who is affected

2. **Phase 2 — Best Practices Research** (WebSearch, depth per risk):
   - WebSearch: "best practices for [task type]"
   - WebSearch: "common mistakes when implementing [task type]"
   - Industry patterns and anti-patterns (problem-space only — no solution comparison here)

3. **Phase 3 — Requirements Extraction** (sequential-thinking):
   - FR — what system MUST do
   - NFR — performance, security, scalability, observability. Every FR and NFR names its source
     (the user's request, a measured risk, an existing contract); one without a source goes to LATER —
     a best practice found by research is not a source on its own (YAGNI)
   - Constraints — what CANNOT change
   - Dependencies — what it affects, what it breaks
   - Risks — what could go wrong + mitigations
   - Scope boundaries — IN / OUT / LATER

**Output:**
- `docs/superpowers/specs/YYYYMMDD-{feature}-discovery.md` (markdown for human)
- `docs/requirements.xml` (auto-generated from frontmatter — do NOT write manually)
- Structured `open_questions` returned to the orchestrator (resolved with the user before the Step 3 gate)
- Beads: `bd update <epic> --notes="Discovery done. N FR, N NFR, N risks. See docs/..."`

## Step 3: [USER APPROVAL]

**Dispatch:** inline (no subagent)

Present Discovery Report to user. Ask: "Approve FR/NFR and scope? (yes / changes needed)"
- If changes → update Discovery Report + requirements.xml → re-present
- If approved → proceed to Step 4

**Auto-approve handling:** if `--auto-approve` is active (flag or memory) → run risk × evidence matrix (see `SKILL.md ## Flags`). On `auto-approve` outcome — announce decision + log to Beads notes + proceed. On `fallback to ask` — write the fallback reason and ask interactively.

## Step 4: BRAINSTORMING

**Goal:** Design the solution for approved requirements.

**Dispatch:** per Model Routing Matrix; interaction per Research Subagent Pattern.

**Tools:** `superpowers:brainstorming` + `sequential-thinking` + `Context7`

**Process:**
1. Subagent reviews Discovery Report and compiles remaining Open Questions → orchestrator resolves them with the user (one at a time, light Q&A)
2. Subagent reads `~/.claude/skills/code-quality/principles.md` and designs the solution with ST (2–3 architecture approaches, trade-offs) and returns options with a recommendation. KISS and YAGNI first: at least one approach is the smallest change that meets the approved FR/NFR, and every layer, option or abstraction beyond it names the requirement that needs it
3. Orchestrator presents options to user inline, user chooses
4. Re-dispatch: subagent details the chosen approach — data model sketch, API sketch, UX flow, module map
5. Context7 — verify library APIs if involved (inside the subagent). Append each confirmed
   `library==version` to the `context7_verified:` frontmatter list in `design.md` — this is the
   artifact the Step 10 evidence check reads (see SKILL.md Auto-Generated XML Rule).
6. Remaining questions → orchestrator light Q&A; genuine ADR-candidates → `/best-questions`

**Output:**
- `docs/superpowers/specs/YYYYMMDD-{feature}-design.md` (markdown for human, `context7_verified:` frontmatter)
- `docs/technology.xml` (auto-generated from frontmatter — do NOT write manually)
- Beads: `bd update <epic> --notes="Design done. Approach: [name]. See docs/..."`

**NOT in Design Document (lives in Discovery Report):** FR/NFR, risks, scope — reference only.

## Step 5: [USER APPROVAL]

**Dispatch:** inline (no subagent)

Present Design Document. Ask: "Approve design? (yes / changes needed)"

**Auto-approve handling:** same matrix as Step 3. Note: any new ADR-candidate in the design (architectural fork) automatically makes `evidence = weak` and — combined with `risk ≥ medium` — forces fallback to ask.

## Step 6: GRACE ASK

**Goal:** Understand current project state before planning.

**Dispatch:** per Model Routing Matrix (`general-purpose` — the step writes graph updates during refresh, so a read-only agent type does not fit).

**Tools:** `grace-refresh` (targeted or full, by actual drift) → `grace-ask`

**Process:**
1. `grace-refresh` — sync knowledge-graph.xml with actual code
2. `grace-ask` — "What modules will feature X affect? What contracts exist? Any similar logic?"

**Output:** Context for GRACE Plan (no new documents).

## Step 7: GRACE PLAN

**Goal:** Formalize design into contracts, graph, verification plan.

**Dispatch:** per Model Routing Matrix.

**Tools:** `grace-plan` + `Context7` + `~/.claude/skills/code-quality/principles.md`

**Process:**
1. `grace-plan` — creates/updates MODULE_CONTRACTs, knowledge-graph.xml, development-plan.xml, verification-plan.xml
2. `Context7` — verify library APIs for contract INPUTS/OUTPUTS. Append each confirmed
   `library==version` to `design.md`'s `context7_verified:` frontmatter list (same key Step 4 writes).
3. Validate contracts against `~/.claude/skills/code-quality/principles.md` — read the file; do not invoke the `code-quality` skill (it forks into a subagent). A contract field, parameter or dependency no FR needs is removed
4. If diagnostics or redaction change, apply the [Inline procedure: logging guidance](../../python-development/logging/SKILL.md) within the affected boundary. Preserve trace anchors when the active project requires them.

**Output:**
- Updated MODULE_CONTRACTs in source files
- Updated `docs/knowledge-graph.xml`
- Updated `docs/development-plan.xml`
- Updated `docs/verification-plan.xml`

## Step 8: Q&A CONTRACTS

**Goal:** User validates contracts, resolves architectural decisions.

**Dispatch:** per Model Routing Matrix; interaction per Research Subagent Pattern.

**Tools:** analysis subagent + `adr` (if significant); `/best-questions` only for ADR-candidates

**Process:**
1. Subagent produces a compact summary of ALL contracts and identifies ambiguities / trade-offs → returns a structured question list
2. Orchestrator runs Q&A **only on architectural forks** (not every contract). Default — light inline Q&A (question + 2–4 options + one-line why, no re-research: context was gathered in Steps 2/4/7). Full `/best-questions` ONLY for genuine ADR-candidates.
3. ADR for significant decisions → `docs/adr/ADR-NNN-*.md`
4. Update contracts based on decisions (re-dispatch)
5. `grace-refresh` (targeted) — **only if contracts actually changed** in this step

**Output:** Updated contracts, ADR files (if any).

## Step 9: WRITING PLANS

**Goal:** Translate contracts into step-by-step implementation tasks.

**Dispatch:** per Model Routing Matrix.

**Process:**
1. Apply the [Inline procedure: plan preparation](../procedures/prepare-plan.md) to the approved Design Document and current contracts. Include contract boundaries, dependency order, any project-required trace checks and ADR decisions. Describe the minimum intended changes instead of embedding complete test and implementation bodies.
2. Before the plan approval gate, confirm every FR/NFR and contract has a planned check or a recorded gap, every task identifies its permitted files, and no placeholder can be mistaken for an implementation step. Apply the [code principles](../../python-development/code-quality/principles.md) to the proposed changes.

**Output:**
- `docs/superpowers/plans/YYYYMMDD-{feature}-plan.md` (SSoT for execution)
- Beads: `bd update <epic> --notes="Plan ready. N tasks. See docs/..."`

## Step 10: [USER APPROVAL]

**Dispatch:** inline (no subagent)

Present implementation plan. Ask: "Approve plan and start coding? (yes / changes needed)"

**Auto-approve handling:** same matrix. Risk inherits from the design (Step 5). Evidence = `strong` only if the plan's self-review checklist (FR/NFR coverage, no placeholders, every contract has tasks) passes and every external library in the plan was Context7-verified during Steps 4 or 7.

## Step 11: EXECUTION

Use the [Inline procedure: verified execution](../../python-development/testing/verification.md#verify-execution) for each approved step and return its criterion-level evidence to the controller.

**Goal:** Implement the plan with TDD discipline.

**Ownership:** the orchestrator **is the controller** per `grace-execute`: it parses the plan + XML artifacts once, builds the execution queue and an ExecutionPacket per step, and applies graph/verification deltas returned by workers. Workers never own the queue. For independent task groups → `grace-multiagent-execute` (parallel waves, same controller model).

**Dispatch:** per Model Routing Matrix — one mid-tier worker per **phase batch** (a GRACE phase, or a sub-stage split per the Plan Sizing rule (`~/.claude/CLAUDE-APPENDIX.md` → Dev-project rules): one coherent file set within 40–60% of the model's effective window). The worker receives the ExecutionPackets of all steps in the batch and executes them sequentially. Escalation and cheap-tier downgrade — per `### Escalation rule` in `SKILL.md`.

**CRITICAL:** the markdown plan is the SSoT for execution; XML artifacts serve structural integrity checks.

**TDD discipline:** each step executes the plan's pre-written RED → GREEN cycle with REAL runs: write the failing test from the plan → run it, verify it fails → implement from the plan → run, verify it passes → refactor. The executor *executes and verifies* the plan's TDD cycle — design discovery already happened at plan time; any divergence goes through the deviation gate.

**Context7 triggers in Execution** (4 triggers requiring `resolve-library-id` + `query-docs`):
- First contact with a library in current session
- Version bump vs design-phase decision
- Unknown / unfamiliar method name
- Library error in tests

When following an approved plan with pre-verified APIs — Context7 not required.

**Advisory gate — deviation detection:**
If any step diverges from the approved plan (new module not in plan, different approach than designed, unexpected dependency, a function, parameter, option or layer beyond the approved scope), the worker MUST NOT proceed silently and MUST NOT ask the user directly (it can't) — it pauses that step and returns the deviation to the controller. The controller classifies it via the risk × evidence matrix:
- `low + strong` (e.g. rename within one module, add log anchor matching `logging` rules) → auto-approve, one-line flag in commit body: `Deviation auto-approved: <reason>`.
- `low + weak` → auto-approve + log open question.
- `medium / high` → **always ask the user**, regardless of flag. Destructive deviations (delete module not in plan, change DB schema, drop API) are `high` by definition.

**Process:**
1. Controller reads plan, builds execution queue + ExecutionPackets (each carries the path `~/.claude/skills/code-quality/principles.md`), presents the queue (per grace-execute)
2. Worker, for each step in its batch:
   - TDD cycle from the plan: RED → verify fail → GREEN → verify pass → REFACTOR
   - Context7 check on any of the 4 library triggers (see above)
   - Deviation check vs plan — return to controller if diverged
   - Implement log anchors per contract
   - **Self-check against the packet (no extra dispatch):** matches contract? within write scope? log anchors present? tests pass? nothing beyond the plan scope (excess-code check of `~/.claude/skills/code-quality/principles.md`)?
   - Commit: `<type>(<MODULE_ID>): <description>`
   - Return graph/verification delta proposals to the controller
3. Controller, at each phase boundary: apply accumulated graph/verification deltas + dispatch a scoped `grace-reviewer` review of the phase
4. Stuck steps (2 consecutive TDD fails) → controller extracts and escalates per `### Escalation rule` in `SKILL.md`

**Commit format:** Conventional Commits + GRACE MODULE_ID as scope. Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `perf`, `build`, `ci`. Example: `feat(M-VOICE-STT): add Whisper transcription pipeline`.

## Step 12: REVIEW

Follow the [Inline procedure: code review](../../python-development/code-quality/reference/review.md) when assembling the review packet and interpreting the result.

**Goal:** Verify quality before finalizing.

**Dispatch:** outward, per Model Routing Matrix — the code review runs on a non-Anthropic model through `model-run.sh --role reviewer` (registry order: GPT first, GLM on failure, Anthropic last as a logged fallback). Plans and designs stay on Anthropic; only the review leaves. Decision and evidence: `docs/adr/ADR-003-external-review-step-12.md` (supersedes the Step 12 part of ADR-002).

**Tools:** `grace-reviewer` (full-integrity) + `~/.claude/skills/do-feature/reviewer-prompt.md` + `~/.claude/scripts/model-run.sh --role reviewer` + `superpowers:verification-before-completion`

**Code review procedure (orchestrator, inline):**
1. Create a throwaway tree at the reviewed commit: `git worktree add --detach <tmp>/review-wt HEAD` — the reviewer's Bash may write in its working directory, so only a separate tree guarantees the real one stays untouched.
2. Fill `~/.claude/skills/do-feature/reviewer-prompt.md` into a task file: `{RANGE}` (the feature's commits), `{FEATURE}`, `{BD_ID}`, `{FILES}`, `{DISCOVERY}`/`{DESIGN}`/`{PLAN}` paths, `{PHASE_VERDICTS}` (Step 11 phase-review summary), `{PRINCIPLES}` (the contents of `~/.claude/skills/code-quality/principles.md`) and `{REVIEW_PROCEDURE}` (the contents of the linked review procedure). Inline both resources so the reviewer receives them with the bounded packet.
3. From inside the worktree run `~/.claude/scripts/model-run.sh --role reviewer --task <task> --out <review.md> --expect '^(READY|READY WITH FIXES|NOT READY)$'` (runs up to 30 min; run it in the background and WAIT for it to finish before step 4 — removing the worktree under a running reviewer breaks the review). Exit 0 = a review was delivered to `<review.md>`; exit 1 = every reviewer failed (stop and tell the user); exit 2 = usage error. A codex reviewer's answer is its final message only (the runner's answer file), not its log.
4. After the runner has exited: `git worktree remove --force <tmp>/review-wt` (always, whatever the exit code).
5. If the journal line of the answering attempt names an Anthropic model, log it as a routing exception (`bd update <epic> --notes`).
6. Verify EVERY finding yourself (read the code or reproduce) before fixing it — Trust = 0% applies to the external reviewer exactly as to any delegate. Unverifiable findings stay labelled HYPOTHESIS and are not acted on silently.

**Scope (tiered review — do not re-review what phase reviews already covered):** Step 11 already
runs a scoped `grace-reviewer` at each phase boundary — small-diff review catches more defects and
is the industry-validated model (Google, Linux kernel tiered review). Step 12 does NOT re-review
code already passed by a phase review. Its scope is:
1. `grace-reviewer` full-integrity — contracts match code? Graph synced? Verification plan fulfilled?
   (This is an artifacts/graph check, not a code re-review — always runs in full.)
2. Code review via the external reviewer (procedure above), scoped to:
   - deltas since the last phase-boundary review (e.g. Step 12-time fixes, review responses)
   - cross-phase integration seams (interfaces between phase batches)
   - FR/NFR coverage across the whole feature (a phase review can't see this)
3. `verification-before-completion` — a discipline, not a separate agent: run ALL tests, read the output, prove it works. Evidence before claims.

**Sentrux postflight (mandatory if baseline was captured in Step 2):**
- Run `mcp__sentrux__scan` and persist to `.sentrux/results/{bd_id}.json` (gitignored, per-clone).
  `sentrux scan --json` does not exist — `scan` takes no flags and opens a GUI.
- Run `sentrux check .` again and diff its violation LIST against the list recorded in Step 2.
  This is the authoritative rule comparison; the MCP tool's `rules_fail` is a truncated sample
  (see Step 2 pt 4) and cannot be used here.
- Compare to `.sentrux/baselines/{bd_id}.json`:
  - `Δ quality_signal = signal_after − signal_before`
  - `new_rule_violations` = entries present in the CLI list now and absent in Step 2's list.
    Compare LISTS, never counts: a count is unchanged when one violation is fixed and another
    introduced, which is the case you most need to catch.
  - `Δ modularity_Q`, `Δ cohesion`, top movers (file/module level)
- **Hard gate (rule violations):** any new entry in the CLI violation list → STOP. Two paths to proceed:
  - Fix the violation in this feature (preferred), then re-scan.
  - Document via ADR (`adr` skill) explaining why the new architectural coupling is intentional, AND mark the accepted regression: `bd label add <epic> regression-accepted` — the epic is then closed in Step 13 with `--reason="see ADR-NNN"`.
- **Soft gate (signal drop):** `Δ quality_signal < −100` → WARNING. Two paths to proceed:
  - Address the regression in this feature.
  - Document via ADR + `bd label add <epic> regression-accepted` (close reason in Step 13: `see ADR-NNN`). The Δ MUST appear in the completion report (Step 13).
- **No gate (improvement / minor drift):** `Δ quality_signal ≥ −100` AND `new_rule_violations == 0` → proceed silently, but include the Δ in the Step 13 completion report.
- If a hard or soft gate fired, append the full Sentrux diff (signal, rules, top movers) to `docs/reports/YYYYMMDD-{feature}-report.md`; otherwise a one-line Δ summary in the report suffices.

## Step 13: FINISH

**Goal:** Commit remaining changes, update docs, close task.

**Dispatch:** inline (no subagent) — mechanical commit + refresh + close

**Tools:** `git-commit` + `grace-refresh` + `adr` (if new decisions) + `report` (if major) + `bd close`

**Process:**
1. `grace-refresh` (targeted, scoped to modules touched since the last Step 11 phase-boundary sync
   — typically just the Step 12 review fixes, since Step 11 already applied per-phase deltas as it
   went. Run `grace-refresh` **full** only if wider drift is suspected, e.g. review fixes touched
   modules outside the original plan scope.) — final sync of graph and verification plan
2. `adr` — if new architectural decisions were made during coding
3. `report` (if major feature) — completion report to `docs/reports/`
4. Update the project changelog (`CHANGELOG.md` per Keep a Changelog, or the path configured in the project's CLAUDE.md) — if the project maintains one (major features)
5. `git-commit` — commit remaining meta files (ADR, report, changelog, graph updates)
   - Commit format: `<type>(<short-name>):` Conventional Commits. Examples: `docs(changelog): add voice feature section`, `chore(knowledge-graph): refresh after M-VOICE changes`, `docs(adr): ADR-042 Whisper model selection`
6. `bd close <epic> --reason="Feature complete"` — or, when a Sentrux regression was accepted in Step 12: verify the `regression-accepted` label is set and close with `--reason="see ADR-NNN"`

## Quick Reference: What Creates What

| Step | Skill | Creates/Updates |
|------|-------|-----------------|
| 2 | Discovery | discovery.md, requirements.xml |
| 4 | Brainstorming | design.md, technology.xml |
| 7 | GRACE Plan | MODULE_CONTRACTs, knowledge-graph.xml, development-plan.xml, verification-plan.xml |
| 8 | Q&A | Updated contracts, ADR files |
| 9 | Writing Plans | plan.md (SSoT for execution) |
| 11 | Execution | Source code, tests, grace commits |
| 13 | Finish | Meta commits, report, changelog |
