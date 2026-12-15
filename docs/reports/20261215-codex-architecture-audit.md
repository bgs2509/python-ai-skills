# Architectural audit of the Codex skill collection

**Snapshot** · 15 December 2026 · `main` · `a47f2cb3ccbc1333b1521aac1d927fcc6fb502cb` · epic `python-ai-skills-jpj` · retirement `python-ai-skills-eeo`

## Decision summary

Retain the public skill collection and move orchestration, resolution and verification onto a common Codex path. Begin with observable contracts, ownership-safe installation and a read-only model selector. A direct deletion of the 14 GRACE skills would break project generation, test expectations and workflow references. An immediate switch to the current registry would permit the planning model to approve its own work. Of the 24 findings, 5 are critical, 18 are middle severity and 1 is minor. Blocking risks A01–A05 must be contained before the affected cutovers.

[ADR-005](../adr/ADR-005-retire-grace-3.md) defines the retirement scope. [ADR-006](../adr/ADR-006-modular-codex-workflows.md) defines the target workflow. See the [migration plan](../superpowers/plans/20261215-codex-migration-plan.md) for execution order. This audit evaluates the collection, its runtime entry points and current-machine integrations. It makes no claim about the configuration of all application repositories or remote hosts.

### Reading guide

1. [Measured baseline](#measured-baseline) identifies what was executed and what remains uncertain.
2. [Dependency map](#dependency-map) separates runtime calls, data reads and lifecycle ownership.
3. [Findings](#ai-deep-code-analysis) assign stable identifiers to the defects and migration risks.
4. [Installation](#installation-skill-discovery-upgrade-and-rollback) and [routing](#model-selection-execution-paths-and-approval-boundaries) examine failure cases in depth.
5. [Inventory](#disposition-of-all-71-skills) maps every installed name to a source and proposed disposition.

## Measured baseline

The working tree was clean before the audit. Two read-only Codex analyses were run with `gpt-6.3-astra` and `xhigh`, independently covering installation and runtime selection. Both launches reported the requested model and effort. The findings were checked against this checkout and the measurements below. Shared skills, local profiles, Git history and generated artifacts are separate evidence classes. Historical results appear only with links to their conditions.

| Check | Observation | Interpretation |
|---|---|---|
| Tracked files | 434 paths, including 203 paths under `Skills/` | One source layout with seven topics. All 203 paths belong to a skill directory. |
| Entry parsing | 71 YAML headers parsed with matching names and nonempty descriptions. 7,079 lines and 462,538 bytes across entries. | These are on-disk sizes. They do not measure context tokens loaded per invocation. |
| Installed links | All 71 targets resolve to this checkout in each of Codex, Pi and the legacy Claude installation. | Source changes can affect subsequent invocations immediately. A clean checkout alone does not establish client compatibility. |
| Client discovery | Local Codex `skills/list` found all 71 enabled names with zero duplicates and zero discovery errors. Pi RPC `get_commands` found all 71 with extensions disabled. | New baseline for managed names. Other providers and user-installed additions are outside the managed set. |
| `make test` | 763 passes and 11 skips in the first suite, then 25, 12, 76 and 17 passes in the other suites. Total 893 passes and 11 skips. | The first suite requires the installed Pi packages for the live launcher cases. |
| Pi follow-up | `PI_TEST_PACKAGES=/home/bgs/.pi/agent/install/releases/1.6.0/node_modules python3 -m pytest scripts/test_pi_isolated_launch.py -q -rs` passed all 25 tests. | The separate run exercised all 11 skipped cases. Fourteen were repeats. Combined evidence covers 904 distinct test cases. |
| `pre-commit validate-config` | Exit 0. Active Git hook directory is controlled by Beads. | Seven configured checks have path filters. See the [hook inventory](2026-12-15-codex-hooks-and-tools.md). |
| Fresh generic audit | `bash Skills/audit-and-progress/full-audit/lib/run.sh` and the renderer returned exit 1. | The 30 recorded rows comprise 13 passes, 5 failures and 12 skips, including CLI placeholders and separately collected MCP results. The generic quality gate failed. The architecture review includes its failures and separate repository-specific checks. |
| Ruff | 35 findings, including 24 in `claude-home/scripts/test_git_worktree_state.py`. Formatting would change 79 of 85 Python files. | Separate inherited style debt from migration regressions. Inspect pytest fixture imports before changing them. |
| Mypy | Exit 2, no targets supplied. | No type-safety conclusion. The root lacks a top-level package or type-check configuration recognized by this driver. |
| Secret scanning and filename check | Both passed in the audit. | Continue the staged scanner. No credential contents are included here. |
| GRACE | Strict lint reported three missing documents. `grace lint --allowMissingDocs` checked 102 code files, zero governed files and zero XML files, with zero findings. | Repository-specific guidance makes the latter diagnostic optional. The strict result is a project-classification mismatch. |
| Docs drift and pin checks | Both returned success. The SSoT helper checks selected XML drift and timestamps. | Neither proves consistency of skill routing, caller paths or approvals. |
| Remaining generic checks | Unit, integration, two markup checks, complexity, maintainability, dead code, docstrings, dependency audit and total-test had no supported target or successful export. | No coverage percentage or dependency assurance follows. `make test` is the actual executable suite. |
| Beads | Generic doctor returned success while reporting unsupported embedded operation. Explicit artifact and pollution checks were clean. Conventions reported 20 of 27 open issues missing recommended sections, 25 issues inactive for at least 14 days and no orphans. | Tracker hygiene is a separate concern. Validate semantic output along with exit status. |
| Sentrux MCP | Local `sentrux mcp` answered scan, test gaps, DSM and Git statistics. Rules failed because `.sentrux/rules.toml` is absent. | No architecture-rule pass. The scan saw 430 files and 18 import edges. Its file graph excludes most procedural coupling. |
| Sentrux limits | 26 matrix nodes, 18 edges, one level break. The heuristic found 3 tested source files out of 339. Git statistics covered 207 commits over 90 days. | The heuristic is unsuitable for measuring this collection's test coverage. The import matrix is not a skill call graph. |
| History | No prior local audit history file existed. | No time-series conclusion. Temporary audit output and the generated history were excluded from deliverables. |

### Scope and reproducibility

Use the audited revision for source coordinates. Enumerate tracked paths with `git ls-files`. For each `Skills/*/*/SKILL.md`, parse the first YAML block, verify the directory name and description, count sibling resources recursively and resolve simple relative Markdown links against the source directory. Inspect invocation language separately. Inline Markdown excludes command strings, code spans, templates and prose. The entry scan found four direct relative Markdown links to other skill entries, all targeting the overlap section of `v-intake`. No missing local target was detected in that narrow scan. This cannot rule out stale command paths.

The [previous routing experiment](2026-12-15-spark-routing-evaluation.md) measured real runs and synthetic controls. It supports bounded local extraction, independent verification, compact web evidence and optional semantic navigation. Replaying live writes, publishing data, changing account settings and adopting a provider are outside the audit. No application data was migrated.

### Additional test coverage checks

A comparison of tracked Python test filenames with the explicit Makefile list found one omitted test module outside the skill-local suites. Running `python3 -m pytest claude-home/hooks/test_big_read_nudge.py -q` passed eight additional cases. The hook regression gate selects the entire hook test directory on matching changes. The default Makefile list omits this module. The baseline, Pi follow-up and this separate check together exercised 912 distinct passing cases. This count does not prove complete behavior coverage.

The 35 Ruff diagnostics break down into 24 F811 redefinitions, five F401 unused imports, four E741 ambiguous names, one E402 import-position issue and one F821 undefined name. The F811 cases share the imported pytest fixtures in `claude-home/scripts/test_git_worktree_state.py:10`. Verify fixture registration before removing an apparent unused import. The F821 case is independently reproducible. Calling `_state([[("a", "auto_applied")]])` from `Skills/audit-and-progress/audit-loop/tests/test_budget.py:10-19` raises `NameError` for `fp` at line 13. The file contains only the helper definition and no call to it. This explains how the normal budget tests can pass. The failing helper is test code. No production failure was established.

The coverage gap belongs to A10. Compare collected test identities across the actual entry points and explicitly classify integration-only cases. Treat the helper defect as baseline lint evidence and address it in a focused change. Avoid carrying an assumed target count into a new release.

### Evidence for client and service boundaries

The following observations summarize the linked machine-specific investigations. They were not all repeated for this document. Current skill discovery and the repository tests above are fresh. A host deployment must repeat the effective-client checks.

| Component | Evidence and architectural interpretation | Deployment constraint |
|---|---|---|
| Codex hooks | The [handler inventory](2026-12-15-codex-hooks-and-tools.md#effective-codex-hooks) found 19 eligible handlers. Four belong to this checkout and 15 to the user profile. Direct Beads probes returned identical startup context from two registrations. | Keep project restoration events. Deduplicate startup conditionally. Preserve the nine independently managed Orca events and document intake. Avoid silent global edits. |
| Git hooks | Five Beads wrappers and seven pre-commit checks have different selectors and owners. The copied bootstrap hook is a separate installation mechanism. | Test the active Git path, a clean bootstrap and a registry-only edit independently. A passing configuration parser does not exercise invocation or rejection. |
| Local Spark execution | The [paired trials](2026-12-15-spark-routing-evaluation.md#narrow-extraction-and-review) found 18 exact literal outputs in 18 presentations covering 12 distinct notes. Structured classification still mishandled planned calls in two of three ordered runs. The local alias and observed weights differ in naming. | Permit bounded evidence extraction with deterministic verification. Require separate checks for interpretation, write authority, identity and tool restrictions. No automatic quality inference from the advertised alias or token rate. |
| Public search | [Six known targets](2026-12-15-spark-routing-evaluation.md#retrieval-navigation-and-hook-checks) produced five matches per index and six across both. The first index was rate-limited once. Compact results preserved the matching URLs in these trials. | Separate retrieval from judgment. A recovered URL alone cannot validate a claim. Use a second index on gaps and keep private inputs out of public requests. |
| Semantic lookup | The first [language-server test](2026-12-15-codex-hooks-and-tools.md#code-navigation-probe) missed six calls until import paths were corrected. The [later Serena trial](2026-12-15-spark-routing-evaluation.md#retrieval-navigation-and-hook-checks) showed an initial delay of 8.65–9.60 seconds and a repeated lookup of 0.20–0.23 seconds. | Pilot repeated symbol work where correct roots and imports are verifiable. Keep text search for instructions, dynamic names and configuration. No always-on service follows from this sample. |
| Superpowers, TDD and domain design | The active workflow embeds a full package and a test order into multiple stages. This checkout supplies no matched causal experiment showing that all such steps help or hurt current models. | Remove unconditional orchestration dependencies. Preserve independent evidence and defect reproduction. Evaluate test selection by task risk. Retain domain modeling where actual domain boundaries require it. |

## Dependency map

The arrows below describe control or data consumption. They do not all denote automatic skill calls. The dotted relationship is a policy dependency that creates a cycle at the documentation level.

```mermaid
flowchart TD
    I[Installer] --> K[Skill folders]
    I --> U[Global instructions and host resources]
    U --> D[do-feature]
    A[do-autopilot] --> D
    B[do-multiagent] --> D
    D -. decision rule .-> A
    D --> G[GRACE planning and execution]
    D --> P[External Superpowers]
    D --> R[Role runner]
    R --> M[Model registry]
    V[Vacancy and Git entry points] --> Q[Shared Codex invocation procedure]
    Q --> M
    Q --> C[Codex executor]
    V --> W[Git and vacancy evidence]
    B --> T[Worktree lifecycle]
    T --> H[Git inspector and run records]
    F[git-finish] --> T
    N[python-init] --> X[GRACE glossary skeleton]
    O[Beads hooks] --> J[Pre-commit checks]
```

| Dependency type | Evidence and consequence | Target owner |
|---|---|---|
| Call | `do-autopilot` and `do-multiagent` both invoke `do-feature`. Their approval language differs. | The single-change coordinator decides the gate. Schedulers supply scope and opt-in. |
| Policy | `do-feature` refers back to the sequential scheduler's decision rule. `best-*` already uses shared analysis and formatting. | One policy per decision type. Separate approval authority from preference scoring. |
| State | Beads, plan files, breakdown XML and run records each contain state-like fields. A stale copy can reopen or repeat work. | Beads owns work status. Git owns refs. The approved plan owns intended behavior. Run records own assignments and observed effects. |
| Resources | The glossary template, model registry, Git helpers and project sync library are loaded through paths tied to a client. | Resolve installed skills to their actual tracked roots. Locate shared resources through one verified path. |
| Derived data | Discovery and design summaries under `docs/` are separate from GRACE application documents. The global appendix mentions commit-time regeneration, while the repository gate has no XML regeneration check. | Document one producer or archive summaries only after checking consumers. Avoid parallel editable specifications. |
| External environment | Superpowers is independently installed. Orca and MarkItDown register machine-local handlers. Pi isolation mounts selected resources. | Explicit client adapters and separately owned integrations. An installer may reconcile only its own destinations. |
| Tool boundary | `git-branch`, `git-finish` and parallel scheduling depend on current branch evidence. `v-update-all` owns the final analytics, render and audit sequence. | Shared read-only evidence procedures plus one authorized writer. Preserve child handoffs and user-visible holds. |

### Observed coupling beyond imports

- Of the 57 non-GRACE entries, 43 contain a literal Claude installation path or a relative reference into the shared `claude-home/` directory. This is a migration search set. Some links are already portable when resolved correctly.
- Twenty-five entries use the shared execution-mode procedure. The 22 vacancy skills and three Git skills rely on the same invocation contract. Four additional non-GRACE entries reference the shared Qwen document for other purposes.
- Nine non-GRACE entry files mention GRACE or its development artifacts. Some describe exclusions. The deeper scan also found references in review prompts, templates, scripts and tests. Deleting only matching names leaves consumers behind.
- The six agent definitions and `commands/pipeline.md` are separate from the 71 skills. The legacy document manager and supervisor depend on TASK numbering. The clean worker prompt relies on Claude guards. Preserve unique requirements before removing those entry points.
- `scripts/pi_isolated_launch.py`, `pi_spark_profile.py`, `pi_orca_transport.py`, `pi_revision_packet.py` and `pi_handoff_protocol.py` form a separate optional trust boundary. Keep explicit assignments, restricted mounts, exact-revision validation, revocation and single-writer transport. Their test coverage does not validate normal Codex discovery.
- `claude-home/housekeeping/`, the RTK configuration and the installation of the Git template have different lifecycle owners. Retiring a client should not erase a scheduled job's state or rewrite system-level defaults silently.

## AI deep code analysis

```json
[
  {"file":"scripts/install-claude-symlinks.sh","line":39,"severity":"critical","check_id":"ai-security","rule_id":"A01","message":"Ordinary instruction installation can replace an unmanaged destination."},
  {"file":"claude-home/model-registry.json","line":69,"severity":"critical","check_id":"ai-spec-conflict","rule_id":"A02","message":"The full reviewer list overlaps planning and the runner lacks a planner exclusion."},
  {"file":"Skills/development-workflows/do-autopilot/SKILL.md","line":204,"severity":"critical","check_id":"ai-spec-conflict","rule_id":"A03","message":"The sequential coordinator can synthesize approval when a flag is unsupported."},
  {"file":"claude-home/codex-qwen.md","line":32,"severity":"critical","check_id":"ai-security","rule_id":"A04","message":"Automatic caller takeover lacks a strict local-only exception and relies on manual reconciliation of effects."},
  {"file":"Skills/python-development/python-init/SKILL.md","line":44,"severity":"critical","check_id":"ai-arch-drift","rule_id":"A05","message":"Project initialization requires an asset inside the retiring family."},
  {"file":"scripts/install-claude-symlinks.sh","line":288,"severity":"middle","check_id":"ai-arch-drift","rule_id":"A06","message":"Installation enumerates present sources and has no GRACE retirement pass."},
  {"file":"claude-home/codex-qwen.md","line":26,"severity":"middle","check_id":"ai-arch-drift","rule_id":"A07","message":"Whole-invocation execution, legacy role chains and independent skill overrides disagree."},
  {"file":"claude-home/scripts/model-run.sh","line":181,"severity":"middle","check_id":"ai-test-gap","rule_id":"A08","message":"The generic answer matcher can accept an embedded verdict before a malformed final verdict."},
  {"file":"claude-home/scripts/model-run.sh","line":283,"severity":"middle","check_id":"ai-hygiene","rule_id":"A09","message":"An attempt can be journaled as successful before result delivery."},
  {"file":"Skills/audit-and-progress/full-audit/lib/run.sh","line":128,"severity":"middle","check_id":"ai-test-gap","rule_id":"A10","message":"The generic audit misses this project’s segmented tests and treats GRACE executable presence as project adoption."},
  {"file":"Skills/development-workflows/do-feature/reference.md","line":229,"severity":"middle","check_id":"ai-spec-conflict","rule_id":"A11","message":"The plan requires full implementation and test bodies before execution and depends on retired artifacts."},
  {"file":"Skills/audit-and-progress/audit-loop/SKILL.md","line":251,"severity":"middle","check_id":"ai-arch-drift","rule_id":"A12","message":"The documented parser consumes a JSON file without a defined final-answer extraction step."},
  {"file":".pre-commit-config.yaml","line":68,"severity":"middle","check_id":"ai-test-gap","rule_id":"A13","message":"Registry-only edits do not select the runner regression suite."},
  {"file":"Skills/business/v-update-all/SKILL.md","line":29,"severity":"middle","check_id":"ai-arch-drift","rule_id":"A14","message":"Nested vacancy operations inherit one model regardless of capability needs."},
  {"file":"claude-home/scripts/model-run.sh","line":138,"severity":"middle","check_id":"ai-arch-drift","rule_id":"A15","message":"Penalty updates use a read-modify-replace sequence without a shared update lock."},
  {"file":"claude-home/CLAUDE.md","line":63,"severity":"middle","check_id":"ai-doc-drift","rule_id":"A16","message":"Global instructions still require the retired workflow and duplicate stage policy."},
  {"file":".codex/hooks.json","line":31,"severity":"middle","check_id":"ai-hygiene","rule_id":"A17","message":"A user-level startup registration duplicates the project’s Beads context on this machine."},
  {"file":"scripts/test_install_claude_symlinks.py","line":95,"severity":"middle","check_id":"ai-test-gap","rule_id":"A18","message":"A literal inventory count couples discovery tests to the current release."},
  {"file":"Skills/audit-and-progress/plan-progress-page/SKILL.md","line":6,"severity":"middle","check_id":"ai-arch-drift","rule_id":"A19","message":"Progress reporting currently relies on Claude session data and an external publishing path."},
  {"file":"Skills/development-workflows/adr/SKILL.md","line":74,"severity":"minor","check_id":"ai-doc-drift","rule_id":"A20","message":"The decision template language conflicts with this repository’s English documentation rule."},
  {"file":"Skills/development-workflows/do-feature/SKILL.md","line":32,"severity":"middle","check_id":"ai-arch-drift","rule_id":"A21","message":"The single-change procedure reaches back into its sequential caller for decision policy."},
  {"file":"Skills/audit-and-progress/full-audit/lib/check_ai_section.py","line":51,"severity":"middle","check_id":"ai-test-gap","rule_id":"A22","message":"The audit validator accepts a JSON fence without checking finding schema or evidence."},
  {"file":"claude-home/hooks/test_principles_ssot.py","line":50,"severity":"middle","check_id":"ai-arch-drift","rule_id":"A23","message":"The principles test names retiring GRACE and agent consumers explicitly."},
  {"file":"Skills/development-workflows/do-feature/reference.md","line":311,"severity":"middle","check_id":"ai-arch-drift","rule_id":"A24","message":"The final code review relies on previous phase reviews."}
]
```

Critical findings block the affected rollout. Middle findings require tests or changes before the affected component is promoted. Minor findings can travel with documentation changes. The priority labels in the detailed sections refer to the order of work within that subsystem. Failure probes below are proposed unless the measurement is explicitly reported.

### Critical

- **[A01]** Ordinary instruction installation can replace an unmanaged destination. Evidence from `scripts/install-claude-symlinks.sh:39` — `rm -f "$linkpath"`. A destination outside repository ownership can lose data during a routine update. **Acceptance.** Create an unmanaged instructions file in a disposable Codex profile. Preserve its bytes and report the collision before any write.
- **[A02]** The full reviewer list overlaps planning and the runner lacks a planner exclusion. Evidence from `claude-home/model-registry.json:69` — `"models": ["gpt-sol-xhigh", "glm-5.3-high", "opus-xhigh"]`. A second profile or a different effort can still repeat the planning model. **Acceptance.** Force failure of the first independent reviewer. Every replacement must have a different verified underlying model.
- **[A03]** The sequential coordinator can synthesize approval when a flag is unsupported. Evidence from `Skills/development-workflows/do-autopilot/SKILL.md:204` — `programmatically responds "approve"`. A missing capability becomes an authorization that the user never supplied. **Acceptance.** Exercise high risk and weak evidence through each entry point. Every path must pause before changes.
- **[A04]** Automatic caller takeover lacks a strict local-only exception and relies on manual reconciliation of effects. Evidence from `claude-home/codex-qwen.md:32` — `the calling session automatically takes over, using its own model`. The adjacent reconciliation rule mitigates replay. It cannot authorize a change of data destination or prove that a machine enforced every check. **Acceptance.** Disconnect after a local write and before receipt delivery. Require reconciliation and prohibit remote fallback under local-only.
- **[A05]** Project initialization requires an asset inside the retiring family. Evidence from `Skills/python-development/python-init/SKILL.md:44` — `~/.claude/skills/grace-init/assets/glossary-section.md.template`. The remaining generator cannot locate this path after family retirement. **Acceptance.** Move the glossary skeleton and all consumers together. Generate a classified project and test valid and invalid staged text.

### Middle

- **[A06]** Installation enumerates present sources and has no GRACE retirement pass. Evidence from `scripts/install-claude-symlinks.sh:288` — `for home in "${skill_homes[@]}"`. A vanished source never enters this loop. The separate underscore migration excludes the 14 names. **Acceptance.** Test the old and new link sets in both directions. Protect unrelated files and renamed checkout targets.
- **[A07]** Whole-invocation execution, legacy role chains and independent skill overrides disagree. Evidence from `claude-home/codex-qwen.md:26` — `performs its nested skills in the same session with those settings`. This binds both evidence gathering and judgment to one session. **Acceptance.** Resolve typed operations through one registry while preserving inherited invocation restrictions.
- **[A08]** The generic answer matcher can accept an embedded verdict before a malformed final verdict. Evidence from `claude-home/scripts/model-run.sh:181` — `grep -qE -- "$EXPECT" "$answer"`. The match can occur inside an example or earlier message. **Acceptance.** A local grep probe accepted READY followed by INCOMPLETE. Require a unique terminal verdict and coverage evidence.
- **[A09]** An attempt can be journaled as successful before result delivery. Evidence from `claude-home/scripts/model-run.sh:283` — `journal "$MODEL" "$pool" "$runner" "$secs" "$outcome"`. A later delivery failure can leave misleading statistics. **Acceptance.** Simulate a failed destination move. Track delivery and acceptance separately under one deadline.
- **[A10]** The generic audit misses this project’s segmented tests and treats GRACE executable presence as project adoption. Evidence from `Skills/audit-and-progress/full-audit/lib/run.sh:128` — `skip "06-pytest-unit" "pytest unit + coverage" "$NO_SRC_REASON"`. This layout uses several test roots and lacks a conventional unit directory. **Acceptance.** Compare tool outcomes with the Makefile and replace generic-only detection for this layout.
- **[A11]** The plan requires full implementation and test bodies before execution and depends on retired artifacts. Evidence from `Skills/development-workflows/do-feature/reference.md:229` — `each task carries complete test code (RED)`. An exact implementation embedded in a plan duplicates the maintained source and raises regeneration cost. **Acceptance.** Use task boundaries and independent acceptance evidence. Verify a bug, a simple change and a public contract modification.
- **[A12]** The documented parser consumes a JSON file without a defined final-answer extraction step. Evidence from `Skills/audit-and-progress/audit-loop/SKILL.md:251` — `codex_parse.py docs/audit-loop/round-${N}.json`. The previous stage does not define a reliable producer of the named file. **Acceptance.** Capture one validated answer independently of diagnostics. Test empty, malformed and stale output.
- **[A13]** Registry-only edits do not select the runner regression suite. Evidence from `.pre-commit-config.yaml:68` — `files: ^claude-home/scripts/`. Only the script subtree matches this filter. **Acceptance.** Change only a fixture binding and demonstrate rejection of an unknown model or unsafe fallback.
- **[A14]** Nested vacancy operations inherit one model regardless of capability needs. Evidence from `Skills/business/v-update-all/SKILL.md:29` — `Run every leaf skill in the selected executor session with the inherited model and effort.`. A batch cannot safely distinguish extraction from conflict resolution by capability. **Acceptance.** Keep one write coordinator. Exercise a local extractor, a disputed identity and one final rebuild.
- **[A15]** Penalty updates use a read-modify-replace sequence without a shared update lock. Evidence from `claude-home/scripts/model-run.sh:138` — `mv "$tmp" "$PENALTIES"`. Atomic replacement alone allows the second writer to lose another writer’s update. **Acceptance.** Run simultaneous penalties for distinct models. Preserve both updates and verify expiry. This is a static race finding.
- **[A16]** Global instructions still require the retired workflow and duplicate stage policy. Evidence from `claude-home/CLAUDE.md:63` — `GRACE Ask → GRACE Plan`. Two workflows can demand different documents for the same change. **Acceptance.** Follow one task route from each orchestration entry point and verify that no removed stage or launcher is selected.
- **[A17]** A user-level startup registration duplicates the project’s Beads context on this machine. Evidence from `.codex/hooks.json:31` — `"command": "bd codex-hook SessionStart"`. The matching global registration is machine-specific. The project registration is the one to preserve. **Acceptance.** The previous audit compared 5,769 identical characters. Preserve the project handlers and test unconfigured repositories independently.
- **[A18]** A literal inventory count couples discovery tests to the current release. Evidence from `scripts/test_install_claude_symlinks.py:95` — `assert len(files) == len(expected) == 71`. The count fails on intentional removals and by itself cannot detect a name swap. **Acceptance.** Keep an explicit release delta and compare exact discovered name sets, destinations and absent retired names.
- **[A19]** Progress reporting currently relies on Claude session data and an external publishing path. Evidence from `Skills/audit-and-progress/plan-progress-page/SKILL.md:6` — `Use Claude Code session logs for actual hours and plan start.`. A Codex-only run cannot substantiate hours from that source. **Acceptance.** Use explicit evidence of active intervals. Show unknown for missing evidence and require publication authority.
- **[A21]** The single-change procedure reaches back into its sequential caller for decision policy. Evidence from `Skills/development-workflows/do-feature/SKILL.md:32` — `3x-rule halt-and-ask`. The single-change procedure now depends on its own caller for resolution. **Acceptance.** Move the shared decision rule below both callers and test the directed call graph for cycles.
- **[A22]** The audit validator accepts a JSON fence without checking finding schema or evidence. Evidence from `Skills/audit-and-progress/full-audit/lib/check_ai_section.py:51` — `has_json_block = bool(re.search(`. Presence of a fence says nothing about whether the evidence is valid. **Acceptance.** Reject empty unsubstantiated JSON, invalid severity and out-of-range file references. Verify a valid empty audit separately.
- **[A23]** The principles test names retiring GRACE and agent consumers explicitly. Evidence from `claude-home/hooks/test_principles_ssot.py:50` — `"Skills/grace/grace-plan/SKILL.md": "principles.md"`. The test suite can fail merely because a retired consumer no longer exists. **Acceptance.** Migrate consumers and their checks together. Verify the guard still rejects an injected duplicate.
- **[A24]** The final code review relies on previous phase reviews. Evidence from `Skills/development-workflows/do-feature/reference.md:311` — `do not re-review what phase reviews already covered`. Changes made after the last phase review can escape review if the comparison range is missing. **Acceptance.** Bind coverage to the actual commit range. If phase evidence is missing or stale, review the whole authorized change.

### Minor

- **[A20]** The decision template language conflicts with this repository’s English documentation rule. Evidence from `Skills/development-workflows/adr/SKILL.md:74` — `| Language | Russian |`. English project artifacts would violate one of the two instructions. **Acceptance.** Resolve repository language once while preserving explicit customer-facing language requests.

## Installation, skill discovery, upgrade and rollback

**Assessment — P0.** The current installer cannot safely implement both retirements through source deletion and reinstallation alone. Codex and Pi receive direct skill links, but their installation still depends on Claude configuration, and several retained skills depend on resources distributed through Claude or GRACE.

[ADR-005](../adr/ADR-005-retire-grace-3.md) requires reconciliation of installed links while preserving executable checks. [ADR-006](../adr/ADR-006-modular-codex-workflows.md) requires shared sources, independent Codex operation and validated dependencies.

Static inspection found **71 distinct skill names**, including **14 GRACE skills**. Removing that family alone leaves **57 skills** before any further restructuring. The findings below derive from read-only inspection. The existing installer suite ran in disposable homes. Proposed migration failure scenarios remain future work.

### P0 — Separate installation from Claude configuration

Both installation targets invoke the same Claude-specific script (`Makefile:3-12`). Claude is always included in the destination list, while Codex and Pi are included only when their home directories already exist (`scripts/install-claude-symlinks.sh:53-82`).

The same installation operation has additional effects.

- Installs Claude agents, commands and instructions (`scripts/install-claude-symlinks.sh:127-148`).
- Links shared scripts, hooks, the model registry and global RTK configuration (`scripts/install-claude-symlinks.sh:162-170`).
- Renders Claude settings before installing any skill links (`scripts/install-claude-symlinks.sh:190-292`).

**Failure example.** On a fresh machine without a Codex home, installation can complete without installing Codex skills. On an existing machine, manually edited Claude settings can prevent both Codex and Pi skill upgrades. Deleting the Claude template alone leaves the unconditional Claude resource links and other side effects intact.

**Remedy.** Introduce a client-neutral installation entry point with explicit destination selection. Separate shared resources, Codex installation, Pi installation and Git bootstrap into independently selectable operations. Remove Claude installation from the active workflow. Document prerequisites separately for each supported client and replace the Claude-specific onboarding instructions in `README.md:62-155`.

**Acceptance.** Install Codex alone, Pi alone and both together in disposable homes without Claude or GRACE installed. Verify that every requested client receives its complete inventory, missing destinations produce explicit outcomes, and no Claude settings, RTK configuration or Git hooks change unless separately requested.

### P0 — Establish consistent ownership and collision rules

The skill preflight rejects foreign links and files. However, the generic `link()` helper removes existing files and incorrect symlinks unconditionally. With `--force`, it recursively deletes real directories (`scripts/install-claude-symlinks.sh:25-45,106-124`).

Codex instructions use this helper directly (`scripts/install-claude-symlinks.sh:157-160`). Pi instead checks five possible instruction filenames and skips the entire profile when it encounters unmanaged instructions (`scripts/install-claude-symlinks.sh:61-78`).

**Failure examples.**

- An existing user-authored Codex `AGENTS.md` can be deleted during ordinary installation.
- Following the settings recovery procedure in `README.md:129-131` enables directory deletion across all selected clients.
- Moving the shared instruction source away from `claude-home/CLAUDE.md` makes an otherwise legitimate previous Pi instruction link appear unmanaged. The installer then silently omits Pi from skill reconciliation after issuing a warning.
- Separate client homes can still share a redirected `skills/` directory. The current alias check compares Pi’s home against peer homes only.

**Remedy.** Apply one ownership policy to instructions, skills and shared resources. Recognize exact previous targets during migration. Reject unmanaged destinations and overlapping resolved destination directories before any mutation. Preserve unrelated files, third-party skills and proprietary resources explicitly excluded by `AGENTS.md:124`. Replace global destructive force behavior with narrowly scoped migration operations.

**Acceptance.** Exercise real files, directories, foreign links, dangling links, redirected skill directories, previous instruction targets and concurrent destination creation. Assert unchanged unmanaged content and explicit per-client installation results.

### P0 — Implement bidirectional reconciliation and recoverable upgrades

The installer enumerates current skill sources and creates their links. Its only retirement procedure handles a fixed list of former underscore-prefixed names (`scripts/install-claude-symlinks.sh:288-302`). It has no corresponding retirement procedure for GRACE skills, removed commands or removed agents.

The existing rollback instructions cover the previous directory-layout migration specifically (`docs/adr/ADR-004-thematic-skill-layout.md:31-37`).

**Failure example.** After removing `Skills/grace/`, reinstalling leaves the former GRACE links dangling. Moving those sources into an archive while retaining discoverable links can leave retired skills accessible. Rolling back a release that introduced replacement skills can likewise leave newer links behind.

There is also no installation-wide transaction. Codex instructions and shared configuration change before settings validation. Git bootstrap occurs after skill installation (`scripts/install-claude-symlinks.sh:157-170,251-274,304-333`). The existing drift regression checks one missing Claude skill link (`scripts/test_install_claude_symlinks.py:265-278`).

**Remedy.** Derive the desired inventory from source folders. Maintain a machine-local record of previously installed targets and introduce a bounded migration list for installations predating that record. Compute additions, replacements, retirements and conflicts before applying changes. Remove only verified checkout-owned links, including dangling links. Preserve a reversible record of applied changes and the previous source revision.

Document rollback using the same checkout, restoration of the previous revision, reverse reconciliation and client restart or reload. Include migration instructions for every machine and explicitly selected Pi profile.

**Acceptance.** Exercise the sequence of 71 skills → 57 skills → 71 skills, accounting separately for newly introduced skills. Repeat every installation twice. Inject failures during instruction replacement, skill installation and finalization. Verify exact restored targets, absence of stale managed links and preservation of foreign content.

### P0 — Relocate shared resources before removing their providers

Among the 57 non-GRACE skill entry files, **43 files** contain either `~/.claude/` or a relative reference into `../../../claude-home/`. These references require individual classification because some identify shared repository resources and others require Claude runtime state.

The following references illustrate distinct runtime dependencies.

- `Skills/git-and-sync/git-finish/SKILL.md:15,83-87` uses shared routing and worktree documents alongside a Claude-home executable.
- `Skills/business/v-intake/SKILL.md:9` resolves execution instructions through `claude-home/`.
- `Skills/git-and-sync/project-sync/SKILL.md:24-28` invokes its own packaged helper through the Claude installation.
- `claude-home/scripts/model-run.sh:44-49` defaults registry and runtime state paths to Claude locations.
- `Skills/development-workflows/do-feature/reference.md:301-306` requires the Claude-installed reviewer prompt and model runner.

**Failure example.** A correctly discovered Pi skill can fail immediately when its documented command accesses an unavailable Claude directory. This contradicts the profile isolation requirement in `claude-home/CLAUDE.md:9-10`.

**Remedy.** Establish a neutral location for shared instructions, registry, lifecycle documents and executable helpers. Resolve packaged resources relative to their canonical skill source. Separate writable machine-local state from repository resources. Update relative references together with their targets. Validate dependency closure and reject circular procedure dependencies, including the reverse reference from `do-feature` to its caller’s decision protocol (`Skills/development-workflows/do-feature/SKILL.md:32`, `Skills/development-workflows/do-autopilot/SKILL.md:76-80`).

**Acceptance.** Resolve every retained skill’s required resources from both installed layouts with Claude directories unavailable. Verify that moving the checkout through the documented migration procedure restores all references.

### P0 — Preserve shared assets and executable checks during retirement

`python-init` imports its glossary template directly from `grace-init` and creates Claude-specific configuration (`Skills/python-development/python-init/SKILL.md:44,70-78`). The glossary tests explicitly require the retiring source and path (`claude-home/hooks/test_glossary.py:773-798`).

Enforcement also depends on callers outside the skill entries.

- The Git bootstrap silently skips glossary enforcement when the Claude-home checker disappears (`claude-home/git-template/pre-commit:25-31`).
- The documented project hook invokes that same checker directly (`Skills/python-development/linters/reference/linters.md:235-251`).
- The staged checker itself creates a Claude journal directory when reporting findings (`claude-home/hooks/glossary.py:32,273-282,386-388`).
- `audit-loop` aborts when GRACE resources are missing (`Skills/audit-and-progress/audit-loop/SKILL.md:195-214`). The full-audit runner still selects GRACE checks based on executable availability (`Skills/audit-and-progress/full-audit/lib/run.sh:145-152`).

**Remedy.** Transfer the glossary template and checker to maintained neutral locations before retirement. Update bootstrap distribution, generated project instructions and retained workflow prerequisites. Provide a separate migration procedure for existing application repositories without modifying their checks automatically.

**Acceptance.** Generate a project without Claude or GRACE. Verify glossary enforcement using both valid and deliberately invalid staged content. Confirm retained workflows can initialize without retired dependencies and preserve their applicable acceptance checks.

### P1 — Verify actual discovery and maintain independent regression gates

The installer validates directory names, frontmatter names and uniqueness (`scripts/install-claude-symlinks.sh:84-105`). The inventory test hard-codes 71 skills and verifies filesystem links (`scripts/test_install_claude_symlinks.py:91-103`). The historical Pi discovery measurement in the instructions covers only 50 commands (`AGENTS.md:122`). The isolated Pi launcher explicitly disables skill discovery (`scripts/pi_isolated_launch.py:115-130`).

Retirement also invalidates hard-coded consumers in `claude-home/hooks/test_principles_ssot.py:37-55,122-134` and Claude template assertions in `claude-home/scripts/test_skill_stats.py:401-411`. Installer regression coverage currently belongs to the settings-render gate (`.pre-commit-config.yaml:28-40`).

**Remedy.** Preserve fixed-depth source discovery and flat public names. Split installation, metadata, dependency and client-discovery tests from Claude rendering tests. Update the Makefile and pre-commit filters together. Keep the intentionally isolated Pi launcher as a separate test environment.

**Acceptance.** Compare actual Codex discovery and Pi `get_commands` results against the complete expected managed inventory. Verify descriptions, invocation names, resolved resources, absence of retired commands and exclusion of nested fixtures. Confirm that repository checks still reject malformed metadata, missing resources, duplicate names and circular dependencies after Claude-specific tests are retired.

## Model selection, execution paths and approval boundaries

ADR-006 requires per-operation model selection, independent review and preserved approval boundaries. ADR-005 separately requires retaining acceptance criteria and executable checks during GRACE retirement (`docs/adr/ADR-006-modular-codex-workflows.md:19-34`, `docs/adr/ADR-005-retire-grace-3.md:16-22`).

The repository currently implements several incompatible execution procedures. Changing the registry bindings alone cannot satisfy either decision.

### P0 — Independent review cannot be guaranteed

All three reviewer candidates also appear in the planner list. Both lists start with `gpt-sol-xhigh`. The other shared candidates are `glm-5.3-high` and `opus-xhigh` (`claude-home/model-registry.json:48-69`).

The runner accepts a role and task, then iterates through the configured candidates. It receives no planning identity or exclusion list (`claude-home/scripts/model-run.sh:60-91,199-224`). Its journal records the registry identifier. Default workflow assignments are deliberately omitted from Beads notes (`Skills/development-workflows/do-feature/SKILL.md:140-142`).

**Failure example.** A plan produced through the planner role by `gpt-sol-xhigh` can receive its independent review from exactly the same model. Removing that candidate from the first position leaves the same problem on fallback. Inline planning in lite mode also requires identity capture (`Skills/development-workflows/do-feature/SKILL.md:69-72`).

**Remedy.** Record the effective planning model against the change and approved plan revision. Resolve aliases to canonical model identities before filtering every reviewer candidate. Treat unverifiable identity and exhausted independent candidates as pending review.

**Acceptance check.** Exercise identical models under different profiles, aliases and efforts. Force the independent candidate to fail. Verify that no subsequent attempt reaches the planner and that completion remains blocked pending review.

### P0 — Orchestrators disagree on who can approve execution

The global policy requires explicit opt-in and a passing risk/evidence matrix. High-risk decisions remain interactive (`claude-home/CLAUDE.md:71`). `do-feature` also requires interaction for medium-risk decisions with weak evidence (`Skills/development-workflows/do-feature/SKILL.md:34-63`).

`do-autopilot` instructs the orchestrator to answer approval prompts programmatically when its flag is unsupported and categorically prohibits prompting (`Skills/development-workflows/do-autopilot/SKILL.md:202-210,296-297`). Conversely, `do-multiagent` explicitly returns blocked high-risk work to the user (`Skills/development-workflows/do-multiagent/SKILL.md:114-128,169-174`).

A second inconsistency exists inside `do-feature`. Its execution reference auto-approves low-risk deviations without restating the opt-in prerequisite and requires interaction for every medium-risk deviation (`Skills/development-workflows/do-feature/reference.md:274-278`).

**Failure example.** An unexpected dependency discovered during an automatically approved implementation can produce different authorization decisions depending on the enclosing orchestrator.

**Remedy.** Give `do-feature` sole ownership of the approval decision. Outer workflows may supply authorized opt-in and relay pending decisions. Remove synthetic approval responses. Explicitly reconcile the GRACE execution-queue approval, which currently permits excluding or reordering steps (`Skills/grace/grace-execute/SKILL.md:46-57`).

**Acceptance check.** Run identical approval scenarios through standalone, sequential and parallel workflows. Cover missing opt-in, forced interaction, weak evidence, high risk and plan deviations. Verify identical decisions and zero unauthorized writes.

### P0 — Execution fallback must preserve approval and side-effect boundaries

The shared Codex procedure already distinguishes validation errors, execution failures and recoverable interruptions. It requires the caller to handle approvals, establish worker termination and reconcile completed operations before takeover (`claude-home/codex-qwen.md:19-34`).

The role runner instead retries the task on the next candidate after timeout, failed validation or another execution error (`claude-home/scripts/model-run.sh:272-319`). It has no representation of completed actions or pending user decisions.

**Failure example.** Reusing this retry loop for a writable Git executor could repeat a completed operation after the worker loses its final response. `git-finish` specifically requires remote reconciliation after a possible push and separate authorization for remote branch deletion (`Skills/git-and-sync/git-finish/SKILL.md:39-59,239-246`).

**Remedy.** Restrict automatic task replay to operations explicitly classified as safe to repeat. Preserve resumable checkpoints for state-changing work. Carry the authorized scope, completed actions, pending decision and verification evidence across executor changes.

**Acceptance check.** Interrupt execution after a write and after simulated remote acceptance. Verify exactly-once completion, preserved `--no-push`, no repeated deletion and a blocked continuation whenever the previous side effect remains uncertain.

### P1 — Direct Codex selection and role dispatch resolve different models

The registry maintains separate `skill_execution_modes`, `roles`, `tiers` and `models` structures (`claude-home/model-registry.json:17-106`). Their bindings are not interchangeable.

- `fast` selects `gpt-6-luna` with low effort. The corresponding catalog entry declares medium effort (`claude-home/model-registry.json:21-26,267-277`).
- `balanced` selects `gpt-6.2-sol`, which has no corresponding entry in `models` (`claude-home/model-registry.json:27-32,108-291`).
- `glm` selects Flash through Codex. The reviewer role reaches full GLM through `claude-glm` (`claude-home/model-registry.json:39-45,157-169`).

The runner builds Codex commands with model and effort, without explicitly selecting the provider or profile. Both alternative launcher families depend on Claude (`claude-home/scripts/model-run.sh:227-245`).

**Failure example.** Removing Claude leaves only one Codex candidate in the current reviewer list. If that model produced the plan, no independent reviewer remains.

**Remedy.** Resolve every operation through shared registry bindings describing canonical identity, provider, supported efforts, launcher and capabilities. Preserve explicit invocation overrides after validation. Separate the operation requirements from the selected execution environment.

**Acceptance check.** Resolve every active workflow on a Codex-only fixture. Reject unknown bindings and unsupported efforts before execution. Verify the effective provider, model and effort for direct execution, delegation and fallback.

### P1 — Invocation-wide inheritance prevents operation-specific selection

The shared procedure requires nested skills to inherit their executor's settings (`claude-home/codex-qwen.md:25-27`). `v-update-all` explicitly repeats this requirement (`Skills/business/v-update-all/SKILL.md:26-36`). Meanwhile, `v-intake` still permits company research through the researcher role (`Skills/business/v-intake/reference.md:29-31`).

Public lookup separately prescribes Qwen and checks for a successful search event (`claude-home/codex-qwen.md:7-10,46-50`). The prior audit recorded an unavailable public search tool on that route (`docs/reports/2026-12-15-codex-hooks-and-tools.md:59-61`).

**Failure example.** A fast invocation can retain low effort through substantive analysis, while an embedded research instruction can independently select a different launcher.

**Remedy.** Declare retrieval, analysis, bounded implementation and diagnosis as separate operations. Verify the actual search tool before delegation. Preserve the caller's authority over decisions and pass bounded source evidence into analysis.

**Acceptance check.** Simulate an executor without search access and a conflicting evidence set. Verify alternate retrieval, explicit coverage gaps and escalation to stronger reasoning without losing the original authorization.

### P1 — A successful runner exit does not establish a valid review

The review template requires a final verdict line (`Skills/development-workflows/do-feature/reviewer-prompt.md:36-50`). The runner applies `grep` to the entire answer and falls back to combined process output when the answer file is empty (`claude-home/scripts/model-run.sh:167-182,262-274`).

**Verified failure example.** The configured expression matches a standalone `READY` line inside findings even when the final verdict is `INCOMPLETE`. The existing test explicitly accepts stdout fallback (`claude-home/scripts/test_model_run.py:927-934`).

There is also a separate output mismatch in `audit-loop`. The documented launch redirects output into `.codex.log`, while the parser receives `.json` without a documented extraction step (`Skills/audit-and-progress/audit-loop/SKILL.md:138-145,248-254`).

**Remedy.** Validate the final response independently of diagnostic output. Require the complete review structure and exactly one terminal verdict. Distinguish delivered review, accepted review and outstanding findings. Preserve full change coverage when GRACE phase reviews disappear, since Step 12 currently excludes previously reviewed code (`Skills/development-workflows/do-feature/reference.md:311-321`).

**Acceptance check.** Reject missing final answers, embedded verdicts, conflicting verdicts and malformed reports. Ensure `NOT READY` blocks completion and missing phase evidence restores full review coverage.

### P1 — Retry budgets and accounting obscure actual execution cost

The review procedure advertises a 30-minute wait (`Skills/development-workflows/do-feature/reference.md:306`). The configured 1,800-second timeout applies independently to each of three candidates, allowing 90 minutes of aggregate execution before overhead (`claude-home/model-registry.json:65-69`, `claude-home/scripts/model-run.sh:199-211,262-268`).

The runner also journals success before delivering the output. A failed destination move subsequently returns exit code 2 (`claude-home/scripts/model-run.sh:283-299`). Statistics still count the recorded `ok` outcome as successful (`claude-home/scripts/model-stats.py:93-98`).

**Remedy.** Apply an operation-wide deadline across attempts. Record delivery and acceptance separately from model completion. Correlate retries, actual usage and verification outcomes with the same change.

**Acceptance check.** Exhaust successive candidates under a shared deadline and simulate failed delivery. Verify bounded elapsed time and zero accepted changes for undelivered results.

### P2 — Regression checks do not cover the migration boundary

The shipped-registry tests verify role references, capability booleans and historical model ordering (`claude-home/scripts/test_model_run.py:370-390,750-756,952-956`). The direct-mode rollout records manual invocation and recovery checks (`docs/superpowers/plans/2026-12-08-skill-execution-modes-plan.md:204-211`). The script regression hook only matches changes under `claude-home/scripts/` (`.pre-commit-config.yaml:61-69`).

**Remedy and acceptance check.** Add deterministic fixtures covering both selection paths and their approval transitions. Trigger them on registry, shared routing instructions and affected workflow changes. A registry-only change introducing planner reuse, an invalid mode binding or a Claude-dependent mandatory fallback must fail validation before integration.

## Disposition of all 71 skills

This is a release comparison, never a second registration list. Read the name and description from the linked source. Counts include each entry file in its own directory. Line counts cover the entry alone. Indicators show literal text in that entry only. C denotes a Claude home reference or variable, G a GRACE marker or related XML name, S a Superpowers reference, Q the shared Qwen document, and W the worktree procedure. An empty marker set says nothing about runtime dependencies in helpers.

- **Retain** · 12 entries. Preserve the user-facing purpose and fix shared references as needed.
- **Adapt** · 40 entries. Keep the name and migrate its contract or integration.
- **Rebuild** · 4 entries. Replace the implementation behind the accepted responsibility.
- **Quarantine** · 1 entries. Keep outside automatic selection until the named dependencies are justified.
- **Retire** · 14 entries. Remove from active distribution after dependent behavior has migrated.

### audit-and-progress · 4 entries

| Source | Files | Lines | Markers | Decision | Reason and acceptance focus |
|---|---:|---:|---|---|---|
| [audit-loop](../../Skills/audit-and-progress/audit-loop/SKILL.md) | 25 | 417 | C G S | Rebuild | Replace the Claude-only controller and GRACE preflight. Reuse scoped review, fingerprinting and interruption recovery. Continue only on new verifiable information. |
| [full-audit](../../Skills/audit-and-progress/full-audit/SKILL.md) | 38 | 295 | C G | Adapt | Detect the actual repository type and test targets. Keep structured findings and trends. Distinguish tool failure, missing capability and proven success. |
| [plan-progress-page](../../Skills/audit-and-progress/plan-progress-page/SKILL.md) | 6 | 179 | C Q | Adapt | Preserve the renderer and input validation. Replace mandatory Claude session discovery with recorded work intervals. Keep publication separately authorized. |
| [progress-watch](../../Skills/audit-and-progress/progress-watch/SKILL.md) | 1 | 164 | — | Adapt | Use an available local timer or supported scheduler. Retain the stop condition, bounded output and read-only probes. Remove prescribed Claude launches. |

### business · 23 entries

| Source | Files | Lines | Markers | Decision | Reason and acceptance focus |
|---|---:|---:|---|---|---|
| [customer-tz](../../Skills/business/customer-tz/SKILL.md) | 2 | 482 | G | Adapt | Preserve Russian customer-facing requirements and approval scope. Replace automatic GRACE document assumptions with discovered project sources. |
| [v-audit](../../Skills/business/v-audit/SKILL.md) | 1 | 29 | Q | Adapt | Reconcile evidence in both directions. Keep correction authorization separate from detection. Report missing originals. |
| [v-check-sources](../../Skills/business/v-check-sources/SKILL.md) | 1 | 40 | Q | Adapt | Collect candidate evidence within an explicit time window. Keep source coverage and overlap alerts. No intake writes. |
| [v-draft-reply](../../Skills/business/v-draft-reply/SKILL.md) | 1 | 26 | Q | Adapt | Draft from one resolved vacancy. Preserve separate approval for sending. Keep raw correspondence out of reusable examples. |
| [v-fetch-description](../../Skills/business/v-fetch-description/SKILL.md) | 1 | 35 | Q | Adapt | Capture an exact description from one URL. Keep original bytes or text and a visible incomplete-source alarm. Summaries cannot close it. |
| [v-find-targets](../../Skills/business/v-find-targets/SKILL.md) | 1 | 37 | Q | Adapt | Isolate outbound prospects from incoming roles. Reuse public source collection with privacy-safe queries and dates. |
| [v-handle-assessment](../../Skills/business/v-handle-assessment/SKILL.md) | 1 | 43 | Q | Adapt | Distinguish assessment contents from receipt. Preserve original requirements and verify any proposed solution separately. |
| [v-intake](../../Skills/business/v-intake/SKILL.md) | 3 | 177 | Q | Adapt | Own new-role entry and identity checks. Share cross-profile overlap handling and stop-list policy through references. Protect raw and outbox boundaries. |
| [v-prepare-final](../../Skills/business/v-prepare-final/SKILL.md) | 1 | 46 | Q | Adapt | Prepare for a confirmed final or manager meeting. Preserve role-specific source selection and exclude completed-round conclusions. |
| [v-prepare-materials](../../Skills/business/v-prepare-materials/SKILL.md) | 1 | 58 | Q | Adapt | Generate drafts with the correct owner's evidence. Keep originals and actual sent versions separate. |
| [v-prepare-screening](../../Skills/business/v-prepare-screening/SKILL.md) | 1 | 35 | Q | Adapt | Keep recruiter preparation and dated facts. Exclude technical or retrospective material unless explicitly requested. |
| [v-prepare-technical](../../Skills/business/v-prepare-technical/SKILL.md) | 1 | 26 | Q | Adapt | Use verified owner-specific experience and the relevant role. Keep proposed answers distinct from interview records. |
| [v-prioritize](../../Skills/business/v-prioritize/SKILL.md) | 1 | 54 | Q | Adapt | Select confirmed actions only. Convert source times and flag contradictions before ranking. Check the owner and evidence line. |
| [v-rebuild-html](../../Skills/business/v-rebuild-html/SKILL.md) | 1 | 30 | Q | Adapt | Use project-owned rendering and hash verification. Coalesce repeated dependency updates to one final render. |
| [v-record-sent](../../Skills/business/v-record-sent/SKILL.md) | 1 | 37 | Q | Adapt | Require proof of sending, preserve exact body and bytes and detect duplicates before file collisions. Never originate a send. |
| [v-refresh-analytics](../../Skills/business/v-refresh-analytics/SKILL.md) | 1 | 27 | Q | Adapt | Recompute derived data only after confirmed changes. Return affected artifacts to the bulk coordinator. |
| [v-research](../../Skills/business/v-research/SKILL.md) | 1 | 119 | Q | Adapt | Share search collection and keep dated source evaluation separate. Respect read-only preparation and source privacy. |
| [v-review-questions](../../Skills/business/v-review-questions/SKILL.md) | 1 | 40 | Q | Adapt | Keep multi-round timestamps, attribution and duplicate groups. Separate actual answers from suggestions. |
| [v-review-round](../../Skills/business/v-review-round/SKILL.md) | 1 | 41 | Q | Adapt | Analyze one completed interview. Reuse recordings and verified transcripts. Avoid duplicate downstream synchronization. |
| [v-set-status](../../Skills/business/v-set-status/SKILL.md) | 1 | 21 | Q | Adapt | Change one resolved vacancy only with dated evidence. Preserve contradictions and distinguish rescheduled from completed events. |
| [v-transcribe](../../Skills/business/v-transcribe/SKILL.md) | 1 | 30 | Q | Adapt | Reuse matching media hashes and validate each derived artifact. Resume partial work without duplicating valid output. |
| [v-update](../../Skills/business/v-update/SKILL.md) | 1 | 47 | Q | Adapt | Resolve a single existing role and profile. Preserve prior evidence and reschedule semantics. Raise overlap alerts before writes. |
| [v-update-all](../../Skills/business/v-update-all/SKILL.md) | 1 | 44 | Q | Adapt | Keep the only aggregate write coordinator, inherited scope, per-item holds and exactly one analytics, HTML and audit sequence. |

### decision-support · 6 entries

| Source | Files | Lines | Markers | Decision | Reason and acceptance focus |
|---|---:|---:|---|---|---|
| [best-research](../../Skills/decision-support/best-research/SKILL.md) | 1 | 112 | C | Adapt | Own one decision analysis. Resolve libraries and public claims on demand. Avoid forced numbers of questions and remove implementation-stage TDD instructions. |
| [best-recommend](../../Skills/decision-support/best-recommend/SKILL.md) | 1 | 62 | — | Retain | Own presentation of a decision and its evidence. Refer to the authoritative preferences for scores and thresholds. Mark uncertain estimates. |
| [best-questions](../../Skills/decision-support/best-questions/SKILL.md) | 1 | 84 | C | Adapt | Own a queue of unresolved decisions and stops. Defer evidence gathering and formatting to shared procedures. Respect explicit user approvals. |
| [best-rank](../../Skills/decision-support/best-rank/SKILL.md) | 1 | 74 | C | Adapt | Accept existing candidates and find missing options. Delegate analysis and ordering rules to their common owners. |
| [best-approach](../../Skills/decision-support/best-approach/SKILL.md) | 1 | 51 | C | Adapt | Generate alternatives for a new problem. Keep the public name and remove repeated analysis instructions. |
| [explain](../../Skills/decision-support/explain/SKILL.md) | 2 | 57 | — | Adapt | Apply the audience and source conventions. Replace GRACE examples as needed. Resolve shared glossary and evidence without reintroducing a second policy. |

### development-workflows · 6 entries

| Source | Files | Lines | Markers | Decision | Reason and acceptance focus |
|---|---:|---:|---|---|---|
| [adr](../../Skills/development-workflows/adr/SKILL.md) | 2 | 76 | Q | Retain | Record a durable decision once. Resolve the English repository convention versus the Russian template rule. Delegate formatting only after approval. |
| [report](../../Skills/development-workflows/report/SKILL.md) | 2 | 71 | Q | Retain | Summarize verified evidence from the change. Link the decision and task records. Eliminate a second routing recipe for formatting. |
| [do-feature](../../Skills/development-workflows/do-feature/SKILL.md) | 3 | 232 | C G S W | Rebuild | Own a single change and its approval boundaries. Replace tier and XML instructions with calls to the shared stage procedures. |
| [do-autopilot](../../Skills/development-workflows/do-autopilot/SKILL.md) | 1 | 341 | C G | Rebuild | Schedule dependent changes, checkpoint after verification and recompute affected future work. Remove forced context clearing and unconditional approvals. |
| [do-multiagent](../../Skills/development-workflows/do-multiagent/SKILL.md) | 1 | 212 | C G W | Rebuild | Own ready-work dispatch and serial integration. Preserve assignment, disjoint writes, release evidence and re-verification of combined changes. |
| [docworkflow](../../Skills/development-workflows/docworkflow/SKILL.md) | 6 | 70 | G Q | Quarantine | Support legacy TASK-numbered consumers until inventory is clear. Remove automatic activation in the new path. Keep historical numbering and links readable. |

### git-and-sync · 6 entries

| Source | Files | Lines | Markers | Decision | Reason and acceptance focus |
|---|---:|---:|---|---|---|
| [git-branch](../../Skills/git-and-sync/git-branch/SKILL.md) | 1 | 48 | Q W | Adapt | Retain report-only inspection and ownership checks. Require the canonical inspector receipt before cleanup. Use local inference for drafting only. |
| [git-commit](../../Skills/git-and-sync/git-commit/SKILL.md) | 1 | 179 | Q | Adapt | Keep staging boundaries and confirmation semantics. Separate suggested grouping and message drafts from authorized Git operations. |
| [git-finish](../../Skills/git-and-sync/git-finish/SKILL.md) | 1 | 334 | C G S Q W | Adapt | Keep documentation reconciliation, integration, cleanup and push order. Remove GRACE follow-up dependencies. Revalidate each ref before mutation. |
| [beads-sync](../../Skills/git-and-sync/beads-sync/SKILL.md) | 1 | 164 | — | Retain | Diagnose issue-store drift and verify supported storage mode before confirmed sync. Preserve its own authority boundary. |
| [project-sync](../../Skills/git-and-sync/project-sync/SKILL.md) | 5 | 58 | C | Adapt | Keep the shared sync engine. Replace the Claude home lookup. Verify ref history, ignored-artifact policy and remote state before transfers. |
| [projects-sync](../../Skills/git-and-sync/projects-sync/SKILL.md) | 1 | 53 | C | Adapt | Reuse the single-project engine for every selected repository. Isolate failures and retain per-repository reports. |

### grace · 14 entries

| Source | Files | Lines | Markers | Decision | Reason and acceptance focus |
|---|---:|---:|---|---|---|
| [grace-ask](../../Skills/grace/grace-ask/SKILL.md) | 2 | 46 | G | Retire | Replace XML-driven navigation with bounded repository search and explicit evidence locations. |
| [grace-cli](../../Skills/grace/grace-cli/SKILL.md) | 1 | 55 | G | Retire | Remove mandatory CLI assumptions. Preserve access to old project artifacts until their owners decide. |
| [grace-execute](../../Skills/grace/grace-execute/SKILL.md) | 2 | 170 | C G W | Retire | Transfer execution handoff, test evidence and resume rules to the single-change coordinator. |
| [grace-explainer](../../Skills/grace/grace-explainer/SKILL.md) | 7 | 134 | G | Retire | Keep historical methodology available through Git and decisions. Remove from active discovery. |
| [grace-fix](../../Skills/grace/grace-fix/SKILL.md) | 2 | 59 | G | Retire | Preserve reproducible bug diagnosis and independent regression checks in verification. |
| [grace-init](../../Skills/grace/grace-init/SKILL.md) | 10 | 52 | G | Retire | Move the glossary skeleton first. Stop bootstrapping the six-document GRACE structure. |
| [grace-multiagent-execute](../../Skills/grace/grace-multiagent-execute/SKILL.md) | 2 | 222 | C G W | Retire | Transfer disjoint scopes and controller ownership to the parallel scheduler and worktree policy. |
| [grace-plan](../../Skills/grace/grace-plan/SKILL.md) | 2 | 110 | C G | Retire | Preserve boundaries, acceptance tests and migration impacts in the approved plan. |
| [grace-refactor](../../Skills/grace/grace-refactor/SKILL.md) | 2 | 144 | G | Retire | Move reference discovery and compatibility checks to change planning and verification. |
| [grace-refresh](../../Skills/grace/grace-refresh/SKILL.md) | 2 | 113 | G Q | Retire | Replace graph refresh with checking affected evidence, consumers, documentation and derived outputs. |
| [grace-reviewer](../../Skills/grace/grace-reviewer/SKILL.md) | 2 | 144 | C G | Retire | Move requirement coverage and integration checks to the independent review procedure. |
| [grace-setup-subagents](../../Skills/grace/grace-setup-subagents/SKILL.md) | 6 | 114 | G | Retire | Use the common execution policy for capabilities and isolation. Inventory any installed presets separately. |
| [grace-status](../../Skills/grace/grace-status/SKILL.md) | 2 | 61 | G Q | Retire | Use Beads for durable work state and verified checks for readiness. |
| [grace-verification](../../Skills/grace/grace-verification/SKILL.md) | 2 | 178 | G | Retire | Preserve evidence per criterion, traceability and negative tests in the common verification procedure. |

### python-development · 12 entries

| Source | Files | Lines | Markers | Decision | Reason and acceptance focus |
|---|---:|---:|---|---|---|
| [architecture](../../Skills/python-development/architecture/SKILL.md) | 5 | 52 | — | Retain | Offer domain boundaries and deployment trade-offs on demand. Keep DDD optional. Use concrete project constraints when choosing an architecture. |
| [caching](../../Skills/python-development/caching/SKILL.md) | 2 | 47 | — | Retain | Keep invalidation and expiry guidance. Require project-specific stale-data and fallback examples when applicable. |
| [code-quality](../../Skills/python-development/code-quality/SKILL.md) | 4 | 41 | C | Adapt | Preserve the sole principles file and its consumer guard. Replace old absolute paths and agent-specific launch instructions. |
| [database](../../Skills/python-development/database/SKILL.md) | 2 | 41 | — | Retain | Keep transactions, migration and repository boundaries. Require recovery and old-data checks for persistent changes. |
| [docker](../../Skills/python-development/docker/SKILL.md) | 3 | 45 | — | Retain | Keep image and runtime guidance. Resolve interpreter and base image against the supported project stack. |
| [error-handling](../../Skills/python-development/error-handling/SKILL.md) | 2 | 60 | — | Retain | Keep exception mapping and retry ownership clear. Avoid a second retry loop in HTTP adapters. |
| [http](../../Skills/python-development/http/SKILL.md) | 2 | 51 | — | Retain | Keep transport timeouts and retry rules. Make idempotency and callers' existing failure contracts visible. |
| [linters](../../Skills/python-development/linters/SKILL.md) | 3 | 51 | — | Adapt | Use project-selected checks and a single coverage policy. Report actual tools and target paths. Keep fast staged checks. |
| [logging](../../Skills/python-development/logging/SKILL.md) | 2 | 48 | — | Retain | Preserve structured diagnostics, redaction and correlation. Avoid a mandatory legacy block identifier for new code. |
| [python-init](../../Skills/python-development/python-init/SKILL.md) | 1 | 85 | C G | Adapt | Move the shared glossary template before retiring its parent. Add project classification and Codex instructions. Preserve existing user files. |
| [security](../../Skills/python-development/security/SKILL.md) | 3 | 47 | — | Retain | Keep trust boundaries, validation and exposure checks. Check routes and MCP payloads for authorization and redaction. |
| [testing](../../Skills/python-development/testing/SKILL.md) | 2 | 52 | C | Adapt | Own test selection and design. Preserve independent regression evidence. Let projects define coverage criteria and make test order conditional. |

## Release implications

Treat the current 71-name inventory as an upgrade input. The mechanical remainder of 57 names assumes only GRACE leaves. Further changes to distribution require an explicit delta with a replacement or a documented loss for every other name. Compare both the actual exposed names and their resolved targets. A count alone can hide a substitution.

The first release can safely add read-only inventory and routing previews in an isolated profile. Authorizing writes depends on ownership checks, a verified authority chain, independent evidence and recoverable effects. Removal of legacy files depends on a successful upgrade and rollback rehearsal. Live client retirement and optional tool adoption are separate decisions. The [migration plan](../superpowers/plans/20261215-codex-migration-plan.md) assigns these checks to delivery increments.
