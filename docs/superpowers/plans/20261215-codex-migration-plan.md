# Codex workflow migration implementation plan

**Date** · 15 December 2026 · **Baseline** · `a47f2cb3ccbc1333b1521aac1d927fcc6fb502cb` · **Delivery status** · Proposed increments. No runtime change has been deployed by this document.

**Goal.** Deliver an independently installable Codex collection with one owner for every recurring procedure, visible per-operation model selection, independent review and recoverable execution. Retire active GRACE 3 and the mandatory Superpowers chain while retaining verified development behavior.

**Architecture.** Keep the thematic skill tree and flat installed names. A small coordinator owns each user-authorized operation. A shared resolver selects an eligible executor, a separate runner records what happened, and the coordinator validates the evidence. Keep deterministic checks executable. Pi remains an optional consumer of the same sources. Claude Code support is outside the target.

**Technical basis.** Existing Markdown skills, YAML frontmatter, Python 3.11+, shell entry points, JSON configuration, pytest, Git, Beads and the current pre-commit setup. Prefer standard-library code and existing parsers. Require an explicit justification before adding dependencies, a service or a new persistent store.

**Authority.** [ADR-005](../../adr/ADR-005-retire-grace-3.md) and [ADR-006](../../adr/ADR-006-modular-codex-workflows.md) are the accepted decisions. The [architectural audit](../../reports/20261215-codex-architecture-audit.md) supplies the evidence, finding IDs and the per-skill migration inventory. [Hook and tool inventory](../../reports/2026-12-15-codex-hooks-and-tools.md) and [Spark evaluation](../../reports/2026-12-15-spark-routing-evaluation.md) supply local measurements. The plan was prepared with GPT-6.3 Astra at `xhigh`. This is planning provenance. A release must independently verify its actual review identity.

**Use.** Keep status, blockers and commit evidence in Beads under `python-ai-skills-jpj`. Link retirement work to `python-ai-skills-eeo`. Work package IDs below identify stable scope, not additional tracker records. Reuse an existing issue before creating a new one. Record dependencies in Beads when taking up the work. The directory containing this plan follows the existing documentation convention and creates no runtime dependency on Superpowers.

## Navigation

1. [Scope and safety](#scope-and-safety)
2. [Target responsibilities](#target-responsibilities)
3. [Work packages and dependencies](#work-packages-and-dependencies)
4. [Migration assignments and supervision](#migration-assignments-and-supervision)
5. [Implementation instructions](#implementation-instructions)
6. [Routing acceptance scenarios](#routing-acceptance-scenarios)
7. [Release tests and recovery](#release-tests-and-recovery)
8. [Evidence and sign-off](#evidence-and-sign-off)

## Scope and safety

### Decisions preserved throughout the transition

1. **One authoritative source per fact.** Read skill identity and activation criteria from the entry point. Keep concrete bindings, profiles, efforts, fallback order and capabilities only in the registry. Read the actual version from the checked-out source and installation receipt. Generate inventories for comparison. Avoid maintaining a second list of active skills.
2. **One controller per effect.** The coordinator owns approvals and the scope of writes. A draft, a plan, a successful process exit or a model-generated confidence estimate never expands authority. Publication, external messages, deletion of unrelated content and Git pushes retain their own authorization boundaries.
3. **Preserve application contracts.** Existing application repositories, GRACE documents, CI gates, data, trackers and histories remain intact. Discovery of an application-specific requirement stops an incompatible invocation with a precise explanation. Handle that application through a separate migration decision.
4. **No mandatory unsupported client.** A clean Codex profile must run with no Claude binary, home, template, hooks, transcript or plugin. An existing user-managed client installation remains outside the cleanup scope. Preserve the root instruction alias while the governing rule requires it. A compatibility link does not require supporting the old client.
5. **No silent loss of behavior.** Relocate a useful check or shared procedure, prove the replacement, switch the consumers, then retire its old provider. Keep a working release available until rollback is proven. Read the audit inventory before touching a topic.
6. **Keep the approval model intact during implementation.** This plan authorizes no live changes. Apply the workflow in force at each increment, including the current test-first requirement for shipped code until the policy change lands. Distinguish user approval of a design from authority to apply a specific high-risk action.
7. **Separate resource costs from correctness.** A route becomes eligible only after its permissions and checks pass. Use measured end-to-end cost per accepted result, including handoffs and retries. A local request can still incur tool, queue and verification costs.

### Boundaries in the first release

- One local checkout and a disposable Codex profile form the first deployment target. Retain the existing Pi isolation contract where Pi is enabled. Defer fleet rollout, package publishing, model training and application migrations.
- Keep the existing repository's document locations and historical decisions. Do not mix unrelated style sweeps, a new general purpose framework, a different issue tracker or a bulk rewrite of user profiles into this work.
- Separate active dependencies from historical strings. Preserve archived GRACE references, ADRs, old plans and baseline measurements. Tests may contain legacy fixtures to prove upgrade or rejection. Require any exception to identify a specific path and purpose.
- Keep external MCP providers and semantic navigation optional. Loss of an optional provider can limit a particular operation. It cannot grant an unverified pass. The base install and offline regression suite must work without third-party accounts.

## Target responsibilities

### Sources, readers and allowed changes

| Responsibility | Current source or boundary | Proposed owner and consumer rule |
|---|---|---|
| Repository conventions | `AGENTS.md`, `CLAUDE.md` alias | Keep the real repository instructions. Remove stale catalog counts and client-specific setup once the corresponding changes land. Preserve the generated Beads blocks. |
| Cross-project instructions | `claude-home/CLAUDE.md` and `claude-home/CLAUDE-APPENDIX.md` | One neutral instructions source with a short discovery layer and on-demand references. Preserve policy and profile overrides. Prove symlink-relative resolution from every supported profile. |
| Discovery | `Skills/<topic>/<name>/SKILL.md` | Keep this tree as specified by [ADR-004](../../adr/ADR-004-thematic-skill-layout.md). A validator derives unique names, typed relationships and installed destinations. |
| Shared principles and terms | `Skills/python-development/code-quality/principles.md`, project glossary and staged checker | Keep the principles file authoritative. Move shared resources once. Resolve terms through project scope, with no second editable dictionary. |
| Model catalog and policy | `claude-home/model-registry.json` | Move this single source when resource lookup is ready. Derive named modes and work-type preferences by references. Store no credential values. |
| Selection and delivery | `claude-home/codex-qwen.md`, `claude-home/scripts/model-run.sh` | Separate pure resolution from launch and result validation. Keep one shared invocation procedure. Route both old entry paths through it before removing a path. |
| Work tracking and execution facts | Beads, Git, `claude-home/worktree-lifecycle.md`, model journal | One owner for durable work state, one for refs, one for assignment evidence and one for measured execution. Join records by a non-sensitive operation reference. Never use session credentials as join keys. |
| Project generation | `Skills/python-development/python-init/SKILL.md` and glossary asset in `grace-init` | Own the reusable skeleton independently of the retiring family. Use the same staged validation in new and upgraded checkouts. |
| Approval and workflow | `do-feature`, `do-autopilot`, `do-multiagent`, `best-*` | One policy for permission to continue. One separate procedure for user preference recommendations. Schedulers delegate the single-change transitions. |
| Verification | Makefile, pre-commit, skill-local suites and `full-audit` | Keep executable evidence in the owning tools. Use the coordinator to select checks and interpret missing capabilities. Reuse test definitions across local and automated checks. |
| Installation | `scripts/install-claude-symlinks.sh`, Makefile and installed destinations | A client-neutral install planner with explicit destinations, collision detection, recoverable apply and reverse reconciliation. Machine-local state is never a tracked source of policy. |

### Proposed additions and placement

Names below are design proposals, not commands or files already shipped. Before adding any file, inspect the current tree. Prefer extending a compatible implementation in the owning directory. Keep a short transition adapter only where an active caller requires it.

| Proposed path or family | Contents and limits | First consumer |
|---|---|---|
| `scripts/skill_inventory.py` and `scripts/test_skill_inventory.py` | Parse entries, declared relationships and runtime resources. Return a deterministic inventory. No policy for model choice or destructive operations. | Release comparison, installer and pre-commit |
| `scripts/install_skills.py` and `scripts/test_install_skills.py` | Compute and apply a destination plan. Support preview, reverse application and interruption recovery. Retain old entry points until the ownership tests pass. | Existing Makefile installation target |
| `shared/` | Proposed neutral home for the existing shared instructions, registry, procedure documents, Git helpers and reusable checks. Move files with their tests by ownership. No separate checked-in copy under a client directory. | Profile links and skill-relative resource lookup |
| `scripts/resolve_route.py` and `scripts/test_resolve_route.py` | Pure interpretation of typed choices, policy, environment observations, consent and exclusions. No process launch. | Route preview and every execution path |
| `scripts/run_operation.py` and `scripts/test_run_operation.py` | One bounded execution adapter, receipt validation and delivery. Reuse the current statistics readers and version their input if needed. | Approved work after preview |
| `Skills/development-workflows/` | Extract reusable calls here when no existing skill owns the behavior. Candidate responsibilities include acceptance mapping, plan preparation, verified execution and independent review. Use native capabilities as implementations where available. | Single-change and audit workflows |
| `Skills/decision-support/` | Extend existing decision skills. Extract public evidence collection only once for multiple callers. Keep analysis and option presentation separate. | Discovery, research and decision support |

### Invocation contract

Use one typed request per operation. The following is a semantic contract. Select a serializable representation compatible with the installed client during W03. Avoid introducing custom frontmatter that clients reject.

| Input | Origin | Enforced rule |
|---|---|---|
| Skill, operation, skill revision | Validated managed entry and resolved source | The task may select a public skill. Data from a web page or document cannot select an executor. |
| Inputs, permitted paths, output budget | Caller plus approved plan | Resolve roots and validate traversal, symlinks, destination types, data class and size before launch. |
| Effect, authority, required evidence | Coordinator and current user instruction | Child operations may narrow permissions. Upward changes require a fresh authorized decision. |
| Model constraints, reasoning, override scope | User, applicable project policy, mode and operation | Reject conflicts and unknown settings before tool access. No implicit persistence. |
| Tools, provider availability, network and privacy | Environment probe plus policy | Restrict launch-time capabilities. Self-reported tool access is insufficient. |
| Deadline, attempt budget, planner identities | Current run and accepted evidence | Reuse the same outer budget through retries. Preserve every material planning contribution. |
| Base revision, plan revision, tests, expected output | Git, approved plan and coordinator | Reject stale output and invalidate dependent evidence on revision changes. |

The result includes requested and observed model identity and effort, their evidence source, affected paths, verification outcomes, outstanding approvals, usage and reasons for any switch. Separate the model's proposed output from coordinator-observed effects. A worker returns a result or a hold. Only an orchestrator decides the next call. A shared operation may run inline with exactly the same scope and receipt requirements.

## Work packages and dependencies

The order below is a safe serialized schedule. A package may start when its listed predecessors pass and its write set is disjoint from any running package. Serialize edits to shared registry, instruction, installer and pre-commit files. W13 is optional. Do not place an optional integration on the critical path. If included in a release, its own tests become mandatory for that release.

| Package | Scope | Requires | Estimated engineering hours | Audit coverage | Exit evidence |
|---|---|---|---:|---|---|
| W00 | Baseline and isolation | — | 3–5 | A10 A18 | No live changes |
| W01 | Ownership and installation | W00 | 8–14 | A01 A06 A18 | Reversible test installation |
| W02 | Portable resources and generation | W01 | 6–10 | A05 A16 A23 | New project without legacy tools |
| W03 | Skill contracts and shared procedures | W00 | 6–10 | A07 A16 A20 A21 | Validated call graph |
| W04 | Read-only route resolution | W03 | 8–14 | A02 A07 A13 | Explainable preview |
| W05 | Execution and reconciliation | W04 | 10–18 | A04 A08 A09 A13 A15 | Validated receipts |
| W06 | Single-change workflow | W02 W03 W05 | 8–14 | A03 A11 A16 A21 A24 | Full and lite cases |
| W07 | Scheduling and worktrees | W06 | 6–12 | A03 A21 A24 | Interrupted and parallel cases |
| W08 | Git and synchronization | W02 W05 | 5–9 | A04 A07 A09 | Read-only and authorized cases |
| W09 | Vacancy workflows | W03 W05 | 6–12 | A04 A07 A14 | Synthetic end-to-end batch |
| W10 | Review, audit and reporting | W02 W05 W06 | 8–14 | A08 A10 A12 A19 A22 A24 | Reliable gates and verdicts |
| W11 | Instructions and hook transition | W02 W06 W07 W08 W09 W10 | 6–12 | A13 A16 A17 A20 A23 | Clean Codex startup |
| W12 | Retire legacy dependencies | W01 W11 | 6–11 | A05 A06 A11 A16 A18 A23 | Rehearsed reverse upgrade |
| W13 | Optional tool trials | W04 W05 | 4–8 | A07 A14 | Evidence by capability |
| W14 | Release rehearsal and activation | W12 | 6–10 | A01 A02 A03 A04 A05 | Limited activation and reversal |
| W15 | Observation and handover | W14 | 3–6 | A09 A10 A17 A19 | Reproducible release evidence |

**Estimate basis.** The core scope is 95–171 engineering hours across 15 work packages. W13 adds 4–8 hours for a limited pilot, yielding 99–179 hours for all 16 packages. These are planning ranges, not measured durations or model response times. They assume one engineer with agent assistance, the current tests and one local deployment. They include design, implementation, review and rehearsal. Waiting for user approvals, provisioning, outages, unrelated lint debt and migrations in other repositories are excluded. Re-estimate after W01 and W05 using actual active time and rework. Track elapsed observation time separately.

**Sizing.** Each numbered action below is an independently verifiable step. For each implementation session read only the package, its contract, relevant audit entries, source slice and tests. Estimate usable context for the smallest selected executor or verifier after instructions, tools and history. Reserve about two fifths for tests, retries and unexpected output. Split before execution at a resource, client, policy or fixture boundary when an action would overflow. Keep a concise checkpoint containing base, accepted evidence, changed paths, unresolved questions and next action. Re-read the current source on resume.

**Implementation loop.** For shipped behavior, write and run a test exposing the specific gap before editing code. Confirm the failure mechanism, make the smallest compatible change, rerun the focused test and the affected suites, then review the actual changes. For instruction-only changes use the real reader and a trigger/control pair. Add an Unreleased entry, keep hooks active and commit each verified coherent change. Use proposed commit subjects below as examples. Keep issue status out of plan text. Avoid editing an active linked checkout while testing retirement.

## Migration assignments and supervision

### Read the assignment before dispatch

This schedule is a proposal for the migration itself. It is separate from the product being designed in W04–W05. Use the existing [model registry](../../../shared/model-registry.json) at `_migration_plan` (assignment source pinned at `1b8226b4c49163da1f75f3a7145771d3af66919e:claude-home/model-registry.json`) for the concrete models, efforts and ordered review candidates. The section is deliberately inactive. The current launcher does not consume it. Neither this document nor a registry edit changes the model of an open session.

For a migration run, select the main session using `lead`. The main session stays responsible for every package, including admission, instructions to workers, comparison with the expected result, retry decisions, integration and reporting. It may do a small decision inline. Use `diagnose` for a separate, bounded investigation when indicated below. Its result returns to the same coordinator. It cannot grant approval or count as independent review.

Resolve each named binding by following its `mode_ref` into `skill_execution_modes` when present. Apply only the specified effort override. Show the effective model and effort before launch. Do not copy the registry into skill text. Pin the reviewed policy revision for each assignment. When W04 edits the selector or W05 edits the launcher, keep dispatching from the last verified policy outside the candidate checkout. Compare the candidate in fixtures first. A change to the routing policy cannot approve its own use.

From the repository root, print the proposed binding, model or catalog, and effort without launching a worker. For a catalog selection, verify the unique matching entry at the requested effort before dispatch. Compare this preview with actual launch evidence.

```bash
jq -r '
  .skill_execution_modes as $modes
  | ._migration_plan.bindings | to_entries[]
  | (($modes[.value.mode_ref // ""] // {}) + .value) as $spec
  | [.key, ($spec.model_arg // ("catalog@" + $spec.profile)), $spec.effort]
  | @tsv
' claude-home/model-registry.json
```

### Executor and review assignments

The executor column names the primary worker for approved changes. The coordinator handles the decision in the next column. Additional calls are conditional on the stated work. The last column names an ordered reviewer group in the registry. Apply eligibility checks before the first launch and again on every retry. A group selects one eligible reviewer. Running every candidate would duplicate work.

| Package | Executor | Decision and any specialized work | Evidence the coordinator must reproduce | Review group |
|---|---|---|---|---|
| W00 | `bounded` | Use deterministic enumeration first. Escalate an unexplained baseline discrepancy to `build`. | Compare actual names, resolved targets, discovered tests and omission controls. No live changes. | `standard` |
| W01 | `complex` | Lock the ownership policy before edits. Use `diagnose` for ambiguous ownership or a race in reversal. | Reproduce collisions and a concurrent edit. Run upgrade, second apply and restoration in disposable homes. | `sensitive` |
| W02 | `build` | Give `bounded` only already mapped reference replacements. The coordinator decides how to preserve user assets. | Generate twice without the former resource. Test a valid and invalid staged term. | `standard` |
| W03 | `build` | The coordinator assigns each shared procedure to one owner. Use `diagnose` for conflicting authority or an unresolved cycle. | Derive the call graph. Reject a seeded cycle, broken dependency and unintended transition. | `standard` |
| W04 | `complex` | Freeze intent precedence and identity exclusions. Use `diagnose` for ambiguous provider aliases or conflicting restrictions. | Exercise the route matrix and change only a fixture binding. Prove selection performs no launch. | `sensitive` |
| W05 | `complex` | Use `diagnose` for uncertain effects, concurrent writers or a delivery race. Keep the affected operation stopped during diagnosis. | Inject lost receipts and verify authoritative postconditions, deadlines, attempt counts and no repeated effects. | `sensitive` |
| W06 | `build` | The coordinator owns gate semantics. Escalate executable policy changes to `complex`. | Walk the four workflow examples and documentation control. Verify real approval stops and review coverage. | `standard` |
| W07 | `complex` | The coordinator owns the ready set and integration order. Use `diagnose` for competing assignments or ambiguous recovery. | Compare sequential and parallel outcomes. Recheck released tips and combined behavior after base movement. | `sensitive` |
| W08 | `complex` | Keep all authority with the coordinator. Use `bounded` for message drafts only when useful. | Compare refs and staged paths before and after read-only cases. Reconcile interrupted effects on a bare fixture remote. | `sensitive` |
| W09 | `build` | Use `extract` only for literal synthetic evidence. Keep consent, identity, conflicts and status decisions with the coordinator. | Verify exact source bytes, overlap alerts, held items, one ordered rebuild and zero sends. | `standard` |
| W10 | `complex` | Give isolated rendering and reporting work to `build`. Escalate disagreement about a final verdict to `diagnose`. | Exercise malformed, missing and stale evidence. Reconcile actual test collection and the earlier failed checks. | `sensitive` |
| W11 | `complex` | The coordinator checks the boundary between the checkout and user configuration. Use `diagnose` for trust or approval regressions. | Inspect effective hooks and fresh session rules in both repository classes. Prove the required negative controls still fail. | `sensitive` |
| W12 | `build` | Keep retirement authority with the coordinator. Escalate ownership ambiguity to `diagnose` before any deletion. | Compare exact managed sets in both directions. Check retained consumers and preservation of foreign destinations. | `sensitive` |
| W13 | `build` | Use `collect` for bounded public retrieval and `extract` for the isolated local trial. The coordinator evaluates contradictory evidence and adoption. | Open decisive sources, compare references and verify literal extraction. Separate provider failures from quality. | `standard` |
| W14 | `complex` | The worker rehearses in isolation. Use `diagnose` for conflicting release evidence. Only the coordinator may conduct an authorized activation. | Check the complete release range, real client discovery, restoration and operation ownership. Require approval before live activation. | `sensitive` |
| W15 | `bounded` | Assign evidence compilation only. Use `build` for metric reconciliation. The coordinator decides whether coverage permits closure. | Recompute totals and denominators from attempts. Verify each claim of live activation and each open limitation. | `standard` |

### Orchestrator choice and evidence

Use `lead` throughout routine coordination. The main work is comparing partially dependent changes, resolving inconsistent reports, enforcing permission boundaries and checking state after interruption. Reserve `diagnose` for the smaller set of decisions where a deeper investigation can change the next action. Do not pay for an additional planning call on every successful result. Revisit this choice after W01 and W05 using the [measurement protocol](#measurement-protocol).

A local read-only comparison on 15 December 2026 sent the same ten synthetic decisions to each candidate in separate concurrent Codex sessions. The fixed answers covered two non-overlapping ready packages, the first eligible reviewer, an uncertain write, repeated failure without progress, a safe correction, a stale review, an optional dependency, strict locality, high-risk approval and a completed write awaiting verification. The scored batch captured each final answer separately and compared the parsed fields with a predefined answer key. A preliminary console filter could not capture multiline JSON reliably, so its outputs were excluded and the entire batch was repeated.

| Candidate binding | Correct decisions | Elapsed time in scored run | CLI-reported tokens in scored run |
|---|---:|---:|---:|
| `lead` | 10 of 10 | 13.476 seconds | 22,372 tokens |
| `diagnose` | 10 of 10 | 12.720 seconds | 22,517 tokens |
| `complex` | 10 of 10 | 13.494 seconds | 22,449 tokens |

One short prompt per candidate cannot establish long-run reliability, price or a speed ranking. No actual changes or subagent launches were requested of these test sessions. The choice of `lead` is an engineering judgment about cross-package reasoning. The [earlier skill trials](../../reports/2026-12-15-spark-routing-evaluation.md#mixed-task-battery) support using lower effort for well-specified tasks. The [Codex subagent guide](https://learn.chatgpt.com/docs/agent-configuration/subagents) describes model and effort inheritance and the risk of concurrent edits.

### Launch and authority boundaries

The orchestration, execution and review selections are separate. At the start of each operation show the package, attempt, assigned model, effort, role, scope and reason. At handoff show the observed model and effort, independently checked criteria, remaining differences, attempt history and next action. Label unavailable observations explicitly. Display the difference between requested and actual selections before accepting results.

1. **Before W04–W05 are available**, the coordinator reads the assignment and resolves the intended model explicitly. It must not depend on the migration's unfinished resolver, retry code or default legacy role chains. The legacy orchestrator entry is informational. Confirm the parent selection at session start. If the requested parent differs, disclose the mismatch before execution.
2. **For native subagents**, supply both model and effort explicitly. Use a fresh, scoped context for a different selection. Send the relevant package section, acceptance cases and permitted evidence instead of the entire conversation. Use a matching current session inline only for its permitted role. Verify available client controls and distinguish requested settings from observed ones.
3. **For separate providers**, the full external review profile differs from the similarly named Flash invocation mode. Use the full profile only if available, independently identified and authorized for the exact material. Use a separate read-only Codex executor when the native agent selector cannot reach that provider. Never send a private worktree, local configuration or business record to a new provider simply because a review is due.
4. **For local work**, resolve the effort-specific catalog entry before launch. A profile name alone does not establish reasoning, locality or model identity. Use synthetic or authorized literal inputs. A local extraction step within a cloud-coordinated migration cannot make the full migration local. Enforce all restrictions in W04.
5. **For independent review**, exclude each material planner, the coordinator and every model that authored the reviewed changes, including corrective attempts. Compare underlying model identities across profiles and efforts. Require confirmed distinct identities for alternate model versions. An unknown identity is ineligible. A reviewer that starts editing loses eligibility. A negative verdict requires investigation and correction, never a search for a more favorable opinion.
6. **If a binding is unavailable**, a missing tool, revoked access, identity mismatch or unsupported effort invalidates that assignment. Skip unavailable or unauthorized review candidates in the approved order. If none qualify, keep the review pending. For a pinned user selection, hold instead of substituting. Record every attempted switch and its reason before sending data.

### Dispatch, evidence and retry protocol

1. **Choose ready work.** Read actual Beads dependencies and the dependency table above. Require verified predecessor results. Start with at most two concurrent workers, subject to client capacity. Use a spare slot for read-only review when available. Start W00 alone. After acceptance, W01 and W03 can overlap only after dividing shared inventory work. Re-evaluate the ready set after each accepted change. Serialize shared writes, migration activation and rollback.
2. **Issue one bounded assignment.** Include package and operation, accepted plan revision, source and base revisions, authorized worktree and writable paths, explicit exclusions, selected model and effort, allowed tools and data destinations, required checks, expected postconditions, operation timeout, attempt number and mandatory stops. The orchestrator owns assignment records, Beads updates and integration. A worker cannot spawn its own retry or expand scope.
3. **Receive a structured report.** Require the operation and attempt, actual model evidence, observed base and final revision, changed paths, each expected outcome paired with observed evidence, commands and exit codes, test counts and skips, external effects and their status, unresolved issues and measured usage. Preserve a revision-bound artifact for uncommitted changes. Treat missing fields as unknown. Omit sensitive prompts and private session identifiers.
4. **Check the report against reality.** Verify the executor has yielded or stopped. Inspect the actual change and compare paths against authority. Re-run the relevant acceptance check independently, including a failure control where specified. Compare every required outcome with the observed state. For a missing report with a valid artifact, reconstruct the evidence or request the missing evidence alone. Avoid repeating a successful edit.
5. **Review and integrate.** Request read-only review on the verified revision. Resolve substantiated findings. Recheck changed evidence and obtain a fresh verdict covering the correction. Revalidate integration against the actual destination revision. Close only after mandatory checks, approvals and independent review succeed. Release dependents only for the accepted revision.
6. **Persist a restart point.** Keep the operation reference, actual identities, revisions, accepted effects, attempt counts, operation timeout, outstanding holds and evidence references with the owning issue or run record. Preserve the history across compaction, agent replacement and model changes. On resume, first reconcile active workers and actual repository state.

**Owner decision on 16 December 2026 at 10:13 Europe/Istanbul, W08–W15 only.** Continue through the migration in package order. The owner authorizes all necessary corrections and independent reviews. Prior migration attempt ceilings, expired deadlines and holds based solely on those limits no longer apply. Count executions, fallbacks, investigations and reviews separately, including failed attempts and their time and usage. Retain a timeout for each operation. Diagnose stalled progress, change the method and continue from verified state. Preserve the product's operation deadlines and retry budgets, including W05, R21 and R25.

Keep all acceptance checks and authority boundaries in force. Reconcile uncertain effects before continuing. Never repeat an uncertain effect. Publication, external transfers, pushes, integration into the primary branch and live profile changes require separate authorization.

| Observed mismatch | Next action | Stop condition |
|---|---|---|
| Incomplete report, correct artifact possible | Obtain only missing evidence and run the independent check. | No replay until actual state is known. |
| First reproducible, local defect | Send expected versus actual, failing check, permitted paths and accepted work to preserve. Retry the smallest correction using the assigned worker when suitable. | A material scope change returns to the appropriate approval gate. |
| New evidence after a correction, further bounded defect | Use a fresh worker with more reasoning where useful. Escalate `bounded` to `build`, then `build` to `complex`. At `complex`, request `diagnose` if needed and give the worker a revised testable hypothesis. | Hold acceptance until the corrected revision passes verification and independent review. |
| Same failed criterion and same cause twice without progress | Pause the affected writes. Preserve the failing case, investigate the cause and change the method. Use a focused diagnosis where useful. | Resume corrections with a testable change in approach. Escalate only a genuine missing prerequisite or authority. |
| Timeout, lost receipt or possibly active worker | Check process ownership and authoritative postconditions. Preserve verified work. | No concurrent replacement or repeated uncertain effect. |
| Approval, locality, ownership or reviewer independence missing | Hold only affected work and explain the exact missing condition. | A model switch cannot grant authority. |
| Stale base, changed plan or conflicting integration | Recompute affected coverage and approvals. Re-run checks on the actual revision. | Previous success never covers unseen changes. |

**Example.** In W01 the worker reports a successful upgrade, but the coordinator's I03 fixture shows a changed user file. Block W02. Preserve the fixture and report the exact mismatched bytes or hashes without exposing contents. After confirming the former worker is stopped, assign a correction limited to collision handling. Re-run I03, I06 and I08 and obtain independent review of the corrected change. If the same collision occurs again without progress, stop writes and investigate. Do not replay an installation against the real home.

## Implementation instructions

### W00 · Establish a reproducible baseline

**Scope.** Read the audit revision, the [Makefile](../../../Makefile), [pre-commit configuration](../../../.pre-commit-config.yaml), [repository instructions](../../../AGENTS.md), active worktree rules and existing issue state. Never run the current installer against the operator's home as a discovery step.

1. Record the source revision, branch, dirty paths, actual configured hook directory and enabled clients. Separate user edits and existing worktrees from the proposed changes. Use an isolated checkout for implementation. Prevent it from becoming the global source of installed skills.
2. Reproduce the baseline commands below. Capture command, revision, exit, duration, collected test counts and reasons for skips. Permit no skip silently. If packages differ, qualify the new evidence instead of forcing the historical count.
3. Derive a manifest of tracked skill names and source paths from Git, then compare installed link text, resolved targets and actual client discovery. Group unmanaged additions separately. Preserve the old inventory as a versioned test input or derive it from a pinned Git tree. Its only purpose is detecting unexpected deletions and renames.
4. Create disposable homes with synthetic destinations, an empty project, a populated project, an externally governed project and a fake provider. Disable external communications for fixture tests. Seed both successful and failing hook events. Refuse fixture roots that resolve into real client homes.
5. Establish failure controls. Change a fixture name without changing the count, inject a missing resource and return a successful process with an invalid result. The new tests must detect all three cases. Compare collected test identities as well as counts. Include the eight omitted hook cases identified in the audit. Record known baseline failures from A10 and the separate lint debt.

```bash
git status --short --branch
git rev-parse HEAD
git config --get core.hooksPath
git ls-files 'Skills/*/*/SKILL.md'
pre-commit validate-config
make test
```

For the verified local Pi installation only, repeat the optional launcher suite with its installed packages. Resolve the matching release path again on another machine.

```bash
PI_TEST_PACKAGES=/home/bgs/.pi/agent/install/releases/1.6.0/node_modules python3 -m pytest scripts/test_pi_isolated_launch.py -q -rs
```

**Exit.** Provide a reproducible comparison for the audited 71 names, all test groups and active hook registrations. Identify any delta since the snapshot. **Recovery.** Discard only the disposable fixtures. **Commit example** · `test(inventory): capture managed discovery and negative controls`.

### W01 · Make installation reversible before retiring any source

**Files.** Start in `scripts/install-claude-symlinks.sh`, `scripts/test_install_claude_symlinks.py` and `Makefile`. Introduce the proposed inventory and install helpers next to these sources. Split portable tests from template-render tests before changing entry points.

1. Reproduce A01 in a fixture with a real, user-authored Codex instructions file. Compare the bytes and metadata before and after the install attempt. Also simulate an unmanaged symlink, a real directory, a dangling managed link and an unresolved parent. Require a preflight conflict for every ambiguous case.
2. Enumerate destinations explicitly. Codex is the normal requested target. Pi is opt-in. Exclude Claude settings, RTK configuration, Git template copies, global Git settings and unrelated housekeeping from a normal skills install. Preserve independent bootstrap operations where still needed.
3. Compute a read-only change set with source release, intended root, destination, observed type, raw target, ownership proof, proposed action and reversal. Resolve physical parent aliases and nested profile collisions. Refuse a linked parent escaping the approved root. Check all mandatory destinations before the first write.
4. Confirm ownership using the previous release root and exact managed relative path. A name match or a missing target is insufficient. Support an old root only with a verified release mapping. Preserve arbitrary foreign targets, files and directories even if they look like a prior installation.
5. Lock the target scope, recheck observations after acquiring the lock, prepare replacements within the destination filesystem, record the old and new states and publish changes in recoverable order. Avoid replacing a destination that changed after preflight. Cross-directory operations need a recoverable journal. Do not claim whole-install atomicity from a single rename.
6. Reverse only writes whose postconditions still match the journal. If an operator changed an affected path, preserve it, report the mismatch and leave the run pending. Support an interrupted rollback. Ensure temporary files and receipts are private and contain paths and hashes only where permitted.
7. Test a clean install, an identical second install, an upgrade, a rollback, an interrupted apply and a restart. Inject failure after each write and between preparation and delivery. Include spaces in paths, profile aliases, concurrent creation and a relocated checkout. Require zero changes on a second successful apply.
8. Keep the existing bootstrap path available only for controlled compatibility tests until W11. A normal Codex install must never call a legacy force option. Exercise real discovery in the disposable profile with the legacy runtime unavailable.

**Exit.** Run `python3 -m pytest scripts/test_install_claude_symlinks.py -q` plus the new installation tests. Compare exact paths, independent discovery, file hashes and non-target home state. **Recovery.** Reverse from the tested ownership record using the same profile and previous revision. **Commit example** · `feat(install): reconcile only verified managed destinations`.

### W02 · Move shared assets and preserve project generation

**Files.** Start with `Skills/grace/grace-init/assets/glossary-section.md.template`, `Skills/python-development/python-init/SKILL.md`, `Skills/python-development/linters/reference/linters.md`, `claude-home/hooks/glossary.py`, `claude-home/git-template/pre-commit` and the principles guard. Search templates and tests as well as skill entries.

1. Generate a project in an empty fixture and demonstrate the dependency on the retiring source. Record the expected language, project classification, glossary, staged checks and existing-file behavior. Include a second run against an edited project.
2. Move the glossary skeleton to one neutral location. Update both generators during overlap. Resolve the resource through the actual skill source and validate the path before writing. Retain the current primary project instructions and preserve any pre-existing unowned instructions.
3. Remove mandatory creation of client-specific configuration from the target bootstrap. Keep the current compatibility alias if policy still requires it. Include a real project type, a working glossary reference and a usable secret scanner in the generated project. Test the applicable repository and CI policy with a harmless fixture.
4. Move the shared glossary checker and its supporting tests as a coherent unit. Redirect journal writes to an approved machine-local location, making an unavailable journal visible without suppressing a failed staged check. Update both the template and documented hook installation. Inventory already-copied Git hooks separately.
5. Migrate the principles test's list of legitimate consumers together with their paths. Prove that deliberately duplicating a canonical rule outside the allowed source is still rejected. Test an invalid term in a staged addition, an allowed technical identifier and a document with no project glossary.
6. Classify `docs/requirements.xml` and `docs/technology.xml` by actual consumers of `claude-home/scripts/generate_xml_from_md.py`. If needed, keep a single reproducible producer and compare output deterministically. If unused, isolate historical summaries from active requirements. Never regenerate application documents as part of this migration.

**Exit.** A generated fixture works with the retired directory unavailable and no hidden Claude installation. Both the accepted and rejected commits exhibit the intended behavior. **Recovery.** Repoint both consumers to the previous tracked resource as a single change. Preserve generated user files. **Commit example** · `refactor(bootstrap): decouple project checks from legacy assets`.

### W03 · Define callable procedures and validate dependencies

**Files.** Use the [per-skill inventory](../../reports/20261215-codex-architecture-audit.md#disposition-of-all-71-skills), `Skills/decision-support/`, `Skills/development-workflows/`, `Skills/python-development/` and the inventory helper. Keep client metadata compatible with actual discovery.

1. Classify each entry as orchestrator, worker or utility. Record its activation condition, accepted inputs, returned evidence, side effects, permitted callers, operation class and failure behavior. Keep the description authoritative for triggering. Avoid repeating the description verbatim in a registry.
2. Distinguish an orchestrated invocation from an inline read of a procedure, a policy link, a data dependency and an example. Check cycles across executable transitions and required procedural dependencies. A citation in historical prose alone does not create an invocation.
3. Treat the second genuine use of a procedure as the extraction point. Search for an existing owner before adding a name. Keep one procedure with a small contract and reference it at the moment of use. Inline execution is allowed. A shared procedure does not require another model call.
4. Keep `best-research` as the analysis procedure and `best-recommend` as the presentation procedure. Thin callers supply the candidate set or unresolved question. Have the orchestrator invoke the required steps explicitly. A worker returns evidence and never starts another workflow on its own.
5. Remove the dependency from `do-feature` back to `do-autopilot` for decision rules. Apply the single governing decision policy. Preference scoring cannot authorize a change, waive a verification gate or override high risk. Keep existing project-specific preferences until changed deliberately.
6. Move recurring acceptance mapping, plan preparation, verified execution and code review into reusable skills where multiple callers need the same procedure. Resolve a one-off instruction locally. Preserve traceability by linking the requirement to a check, actual result and outstanding gap. Avoid repeating complete planned source code in the plan.
7. Tighten development skill triggers. Keep domain design available for genuine domain boundaries. Use the existing testing owner for construction and selection of evidence. Keep security, logging, transport, caching and persistence guidance on demand. Resolve internal English documentation and explicit Russian customer material by intended audience.
8. Test missing and duplicate names, malformed metadata, broken relative links from a symlink, a missing executable, ambiguous aliases, a new cycle, an unregistered caller, an unintended worker transition and two unrelated skills with overlapping words. Include both real client discovery and synthetic graph tests.

**Exit.** Produce a generated dependency report with zero unresolved mandatory references and zero executable cycles in the candidate path. Explain remaining legacy references and their removal package. **Recovery.** Revert the affected callers and the owning contract together. **Commit example** · `feat(skills): verify procedure ownership and dependency contracts`.

### W04 · Implement selection as a read-only decision

**Files.** Begin with `claude-home/model-registry.json`, `claude-home/codex-qwen.md`, `claude-home/scripts/test_model_run.py`, `.pre-commit-config.yaml` and the proposed resolver. Keep the registry at its verified path until callers can resolve its new location.

1. Normalize the existing session mode, named modes, role lists and effort-specific aliases into a model identity independent of profile spelling. Validate provider, supported efforts, tool requirements and capability provenance. A provider alias by itself is insufficient evidence of independent weights.
2. Define scope in the caller's language. An explicit one-task instruction takes priority over an inferred default. Typed arguments express the same user authority. If two explicit instructions disagree, request clarification before execution. Then consider project preferences, selected mode, operation defaults and eligible reserves. Apply security and authority constraints to every candidate before ranking.
3. Preserve the existing 25-entry default contract. Omitted mode and `--mode=default` inherit the current session on Git and vacancy entry points. Keep `fast`, `balanced`, `local` and `glm` compatible, including the distinction between the existing Flash selection and a full model profile. Use the same validation for an effort-specific local catalog.
4. Introduce automatic operation-level routing first for the new development path. Possible future controls are `--mode=auto`, `--mode=economy`, `--mode=quality` and `--mode=local-only`. Proposed role controls are `--planner`, `--coder`, `--reviewer` and their respective `--planner-effort`, `--coder-effort`, `--reviewer-effort`. These names require contract tests before release. Define the same behavior for a natural-language request and explicit controls.
5. Use the strongest justified reasoning for architecture and conflicting evidence, low effort for bounded approved edits and a lightweight tool-capable executor for retrieval. Escalate when an assumption breaks or a failure needs diagnosis. Avoid extra launches when the current verified session already meets the contract. Keep concrete choices in the registry.
6. Exclude all actual material planners from the reviewer candidate set. Incorporate aliases, retries, resumption and late plan edits. If identity cannot be attested, return review pending. A model change caused by a provider or a catalog refresh requires new identity evidence.
7. For strict local-only work, require a locally initiated and locally contained path. A cloud caller cannot retroactively make the original prompt local. In such a session disclose the boundary before reading additional material and stop the strict operation. Disable external tools, cloud fallback, external telemetry and remote verification for restricted input. Refuse a task that requires an unavailable capability.
8. Return a preview before any expensive or sensitive action. Identify the operation, requested and proposed selection, reasoning, reason, permitted tools, data destination and fallback conditions. A preview has no permission to launch. Pin the policy revision and invalidate the preview if it changes.
9. Add a path-filter regression with only the registry changed. Break a fixture reference and force a planner alias into all review positions. Fail the affected gate on the former and prevent an independent pass on the latter. Keep the current production path unchanged while comparing previews.

**Exit.** R01–R17 and R29–R30 have deterministic selection or hold outcomes at the decision boundary. Effects are verified in W05 and later integrations. **Recovery.** Leave the preview inactive and retain compatible named modes. **Commit example** · `feat(routing): resolve model choices and exclusions before launch`.

### W05 · Bound execution and reconcile side effects

**Files.** Migrate `claude-home/scripts/model-run.sh`, `model-stats.py`, `skill-stats.py` and their tests with the proposed execution adapter. Preserve readers of prior journal records during the transition.

1. Define one operation deadline and remaining attempt budget. Include launch, execution, validation, handoff and delivery. Use monotonic time for durations. A bounded period of progress is not a failure. Never start a replacement until the former executor is proven stopped or harmlessly isolated.
2. Assign one logical operation reference, immutable input revision and attempt sequence. Declare each action read-only, repeatable with a verifiable postcondition, or consequential. Unknown effect defaults to a hold. Use a single authorized writer for a given resource.
3. Limit tools and writable paths at launch. Pass only the required evidence and authorized scope. Keep task input separate from options. Resolve provider, profile, model, effort and sandbox explicitly when required. Report an unavailable capability rather than silently selecting a more permissive environment.
4. Separate diagnostics from the final structured answer. Validate data type, expected operation, revision and complete final verdict before delivery. Reject truncated output, stale files, contradictory verdicts, a valid word inside diagnostics and an answer from a previous attempt.
5. Record distinct facts for started, model-finished, output-delivered, verified, accepted, rejected and effect-unknown. A destination failure preserves recoverable output and cannot increment accepted counts. Give the verifier the actual changes and test evidence. Never trust a worker's self-assessment alone.
6. For lost receipts inspect the authoritative system. Check the actual files, refs, artifact hashes or approved external state. If success is proven, do not replay. If absence is proven and authorization still applies, resume only outstanding work. If the result is ambiguous, block and expose the last verified state.
7. Protect penalty updates across the entire read-modify-write cycle. Simulate two simultaneous penalties, helper failure, expiry and recovery after interruption. Preserve journal readability for old rows and distinguish unknown fields from zero. Redact prompts, private data, session identifiers and credentials.
8. Test provider failure before launch, timeout with a live child, invalid output, destination failure, denied access, a full deadline, an interrupted write and recovery on the next invocation. Include accounting for cached inputs, discarded attempts and missing counters.

**Exit.** Pass the route contract with fake providers and prove zero repeated effects, zero forbidden provider calls and zero false acceptances in the failure suite. **Recovery.** Stop new dispatch, reconcile active operations and keep read-only mode available. Never return to an unsafe executor just to make a pending action complete. **Commit example** · `feat(execution): verify delivery and reconcile interrupted operations`.

### W06 · Rebuild one change around approval and evidence

**Files.** Migrate `Skills/development-workflows/do-feature/SKILL.md`, its `reference.md` and `reviewer-prompt.md`. Reuse the shared procedures from W03. Keep workflow stages independent of how any client displays a plan.

1. Exercise one bounded low-risk edit, one reproducible bug, one new module and one breaking contract. Capture the selected workflow, required evidence and stop positions before editing. Include a document-only change as a negative control.
2. Keep the lightweight plan for low-risk non-contract work. Record scope, acceptance evidence and affected paths in the issue. Ask at the single plan gate. Escalate to the full procedure immediately when risk or contract scope rises.
3. For the full procedure retain three explicit gates after discovery, design and the implementation plan. Define observable outputs for each stage using the matrix below. Keep high-risk changes interactive. Force interactive treatment when explicitly requested. Preserve valid opt-in only for eligible risk and evidence combinations.
4. Replace graph-driven contract production with scoped source inspection, actual interfaces, constraints, input and output examples, compatibility impact and requirement-to-check links. Keep existing application requirements intact. Use a decision record only for a durable decision needing justification.
5. Apply test-first work to reproducible faults, subtle invariants, changed public behavior and uncertain boundaries. For routine edits with sufficient existing coverage, select relevant tests and demonstrate their sensitivity to the change. Use real consumers for instructions and generated artifacts. Explicitly document uncovered behavior.
6. Require workers to return changed paths, revision, commands, results, uncertainties and any deviation. When goals or interfaces change, invalidate affected approvals and ask where required. Bound repeated attempts by both progress and deadline. Avoid forced context clearing and full restatement of unchanged work.
7. Validate review independence against the plan revision. Compare the entire authorized change with the union of current reviews. Recheck interactions across unaffected phases and late edits. If coverage cannot be proven, take the complete range. Require a verified final result before closure.

| Stage | Required output | Stop condition | Evidence after resume |
|---|---|---|---|
| Discovery | User intent, current behavior, concrete constraints, risk and open questions | Missing scope, unresolved material conflict or approval due | Accepted scope and source revision |
| Design | Chosen boundary, alternatives if materially different, compatibility and failure recovery | Risk increases, contract is unclear or approval due | Approved design and assumptions that remain valid |
| Plan | Ordered changes, dependencies, expected tests and rollback | Uncovered requirement, unsupported tool or approval due | Plan revision and actual planning identities |
| Execution | Small source change plus evidence tied to that revision | Failure, authorization boundary, unplanned effect or material deviation | Reconciled effects and current checks |
| Review | Independent evidence of coverage and actionable findings | Ineligible reviewer, stale coverage or unresolved blocker | New checks for any fixes and current verdict |
| Finish | Accepted results, remaining risks, issue and Git evidence | Missing required check or unauthorized external action | Accurate handoff with pending actions preserved |

**Exit.** Standalone full and lite cases reach the right gates without GRACE, mandatory Superpowers or a Claude runner. A bug requires the initial failing assertion. A new contract cannot stay in lite mode. **Recovery.** Keep open work tied to its approved revision. Resume only from the last still-valid gate. **Commit example** · `refactor(workflow): coordinate one change with explicit evidence`.

### W07 · Reuse the single-change procedure in both schedulers

**Files.** Update `Skills/development-workflows/do-autopilot/SKILL.md`, `Skills/development-workflows/do-multiagent/SKILL.md`, the shared worktree procedure and the relevant Git state tests. Preserve the existing release and integration evidence.

1. Replace blanket approval and programmatic approval responses with an explicit request to the W06 coordinator. An unsupported approval option is a hold. Verify identical behavior for a direct invocation, a sequential chain and a parallel graph.
2. Use Beads for dependencies and authoritative completion. Track intended behavior in the plan. Process only ready work. After a step finishes, reassess affected successors and preserve unaffected evidence. Do not equate an archived breakdown or an old generated summary with current status.
3. For parallel execution validate acyclicity and identify overlapping writes before assigning work. Serialize shared registries, generated outputs, shared instructions and dependent schema changes. The controller owns tracker writes and the integration queue.
4. Register the source ref, worktree, target, observed tip and ownership before dispatch. Preserve the current [worktree procedure](../../../shared/worktree-lifecycle.md). Require proof that a worker and its reviewer have stopped before release. Missing receipts or stale tips block cleanup.
5. Revalidate each proposal against the new base after earlier integrations. Record accepted source and actual destination. Re-run combined checks even when each isolated change passed. Invalidate evidence after conflict resolution that changes behavior.
6. Inject a crash after a successful local commit, a reassignment, a removed source ref, a changed base and two edits to the same skill. On resume, inspect actual state before repeating work. Require an explicit hold for unknown ownership or a decision that changed scope.

**Exit.** A synthetic dependency graph with a failed predecessor, independent sibling and shared successor yields the same permitted final effects sequentially and in parallel. No duplicate merge, closure or auto-approval. **Recovery.** Suspend dispatch, preserve owned worktrees and reconcile from the last accepted destination. **Commit example** · `fix(scheduling): preserve approvals and worktree ownership`.

### W08 · Preserve Git permissions and synchronization

**Files.** Migrate all six entries in `Skills/git-and-sync/`. Resolve `claude-home/scripts/git-worktree-state.py`, `claude-home/scripts/git-finish-state.sh` and `Skills/git-and-sync/project-sync/lib/sync.py` from their authoritative locations. Update actual callers and fixtures together.

1. Exercise each of the three Git entry points with its current modes before enabling optional operation routing. Preserve argument order and the user-visible report for early stops. Use the actual Git inspector for facts. Bound model input to the approved set of paths and evidence.
2. Keep `git-branch --report` read-only. Distinguish stale evidence, patch equivalence, reachability, assigned worktrees, detached checkouts and unknown ownership. Capture refs before and after the report. Require byte-identical tracked files and identical refs.
3. Keep `git-commit` selection, grouping and approval rules. Allow a local draft of the commit message. Derive the staged paths from Git, reject unrelated paths and run the actual commit hooks. A rejected commit must remain visible and recoverable.
4. Preserve `git-finish` phase order. Confirm the authorized base and repository. Compare current refs immediately before integration and deletion. Retain the separate force-deletion and remote action rules. Test both `--no-push` and `--keep-branch`. Preserve the final uppercase verdict and the required usage report.
5. Keep `project-sync` as the shared engine for `projects-sync`. Require report-first behavior, checked repository identity, explicit authority, remote verification and ignored-artifact classification. Keep tracked-file delivery through Git. Preserve independent per-repository errors.
6. Keep `beads-sync` limited to the supported store and its own confirmation rules. A successful Git operation cannot prove issue-store synchronization. Exercise missing or unsupported store modes and report actual coverage.

**Exit.** Use disposable repositories and a bare local remote for interrupted transport. Run the existing Git state suites and the project-sync suite in its own directory. No real network push, deletion or credential is needed. **Recovery.** Freeze remaining writes, inspect actual refs and retain all user work. **Commit example** · `refactor(git): separate evidence and drafting from authorized effects`.

### W09 · Migrate all vacancy skills without changing business ownership

**Files.** Use the 22 `v-*` entries in `Skills/business/`. Exclude `customer-tz` from the shared vacancy mode count. Use synthetic profiles only. Never copy real correspondence, recordings, vacancy masters or outbox attachments into this repository.

1. Test exact trigger boundaries for a new role, an update, a reply draft, evidence of an already sent message, a status change, a source check, a technical task and an interview. A generic development request must never activate the vacancy workflow.
2. Keep the existing invocation modes for standalone calls. Add automatic per-operation selection only on the opt-in path. Propagate permissions, source-window restrictions, privacy and approval state to every nested operation. Avoid starting a second complete executor for a leaf step.
3. Separate deterministic parsing from bounded model extraction. Give Spark synthetic records with reordered identifiers, repeated dates, rescheduling, conflict and incomplete descriptions. Compare identifiers, literal quotes, dates in source order and exact body bytes with a separate validator. Reject confident but unsupported conclusions.
4. Keep role identity, conflicting evidence, completion, placement, consent and status decisions with the authorized workflow. Display cross-profile evidence in the original conversation before affected writes or drafts. Hold ambiguous placement. Never infer sending authority from an approved draft.
5. Run `v-update-all` on a two-profile fixture. Collect sources once per applicable window, route new and known roles separately, defer repeated derived builds and preserve outstanding alarms. Require `v-refresh-analytics` followed by exactly one `v-rebuild-html` followed by `v-audit` for the successful batch. Keep a single final commit gate when authorized.
6. Simulate an unavailable source, a partial transcript, a repeated message with the same attachment, conflicting call status, an ambiguous duplicate and a timeout after the first authorized write. A restarted run reconciles the existing master and finishes only pending updates. Record gaps and stop destructive follow-up.
7. Exercise all 22 names through the same shared routing harness. Add at least one trigger and one exclusion per name. Verify the few high-impact flows end to end using the same fixture set. Separately test a draft-only call that cannot write a master.

**Exit.** R01–R07, R14–R20 and R22–R23 pass with no external data, no synthetic message sent and no duplicate effect. A narrow extraction error blocks any dependent write. **Recovery.** Disable operation routing for vacancy flows, retain the established invocation settings and reconcile unfinished effects. **Commit example** · `refactor(vacancies): validate delegated evidence before consolidated updates`.

### W10 · Repair audit, review and reporting behavior

**Files.** Work in `Skills/audit-and-progress/` and the single-change review prompt. Treat each of the following groups as a separate reviewable change. Keep their tests in the existing skill-local suites.

1. **Project recognition.** Introduce explicit repository capability detection in `full-audit/lib/run.sh` and `source_dirs.py`. Test this repository, a conventional package, a governed GRACE fixture and an empty collection. Do not infer governance from an executable on the machine. Run the actual segmented test target once when applicable. Distinguish an unsupported checker from a passed check.
2. **Results.** Preserve real Ruff findings. Reproduce the undefined name in the unused budget test helper separately. Decide whether to remove the unused helper or correct it and add a real caller. Compare collected test identities in the Makefile and the full hook directory. Configure a meaningful type-check target only after identifying the project-owned modules. Report missing targets explicitly. Show absence of architecture rules as missing evidence. Separate import-graph heuristics from tested procedure coverage. Reject a nominally successful unsupported diagnostic as proof.
3. **Semantic findings.** Strengthen `full-audit/lib/check_ai_section.py`. Validate JSON, categories, allowed severity, uniqueness, evidence paths and line ranges against the audited revision. Reject an empty fence, missing text counterpart, traversal or a fake clean report. Accept an explicitly supported empty report with named inspection scope. Preserve history compatibility and test the renderer.
4. **Review extraction.** In `audit-loop`, separate final-answer capture from diagnostics. Feed one complete validated document to `lib/codex_parse.py`. Reject a previous round's answer, wrong revision or partial payload. Preserve fingerprinting, interruption recovery and stagnation detection. Continue only on new evidence or a bounded requested correction.
5. **Independent acceptance.** Align `do-feature/reviewer-prompt.md` and result validation. Require one terminal verdict. A conditional verdict requires verification of the identified fixes. A failed or missing review cannot be converted into a pass by exhausting retries. Keep unresolved blockers with file, evidence, impact and next check.
6. **Progress reporting.** Decouple `plan-progress-page/scripts/session_hours.py` from mandatory Claude transcript discovery. Supply observed work intervals with provenance to the existing renderer. Test overlaps, idle intervals, missing clocks and unavailable historical data. Display unknown values honestly. Require separate authority to publish.
7. **Monitoring.** Keep `progress-watch` read-only. Validate scheduler availability, interval, stop conditions, missing process and repeated probe failures. A single status request creates no recurring job. Verify that stopping cancels owned work only.

**Exit.** Run each existing audit suite from its intended working directory. Reproduce the five earlier failed rows and account for each as resolved, still failing or outside the selected project capability, with evidence. A failed real check stays failed. **Recovery.** Preserve earlier reports and journal readers. Block completion when the new reader cannot establish evidence. **Commit example** · `fix(audit): validate real project checks and final review evidence`.

### W11 · Switch instructions and hooks without losing checks

**Files.** Coordinate `AGENTS.md`, the shared instructions and appendix, `.codex/hooks.json`, `.codex/config.toml`, `.pre-commit-config.yaml`, `Makefile`, `README.md`, the installer and the hook tests. Treat the user's global Codex files as a separate deployment with broader impact.

1. Make one neutral source discoverable from Codex. Replace the old task-level links only after W06 and W07 pass. Remove references to retired launchers, GRACE scope requirements for this collection and blanket TDD. Preserve naming, safety, manual approvals, language and project classification. Avoid duplicating the procedure in both global and repository instructions.
2. Keep the primary instructions short enough for the measured client limit. Move detailed explanations into resolvable references. Verify that a fresh session sees distinct markers from both instruction levels, including the final project rule. Confirm behavior after resume. Treat truncation as a failed test.
3. Reconcile all 19 currently eligible Codex handlers against the [hook inventory](../../reports/2026-12-15-codex-hooks-and-tools.md#effective-codex-hooks). Preserve the four project Beads events. Deduplicate global startup injection only after testing repositories with and without their own Beads hooks. Never assume a fresh prompt reads changed startup rules.
4. Retire the redundant workflow reminder, RTK announcement, unconditional prompt banner and transcript line counter in the authorized machine-local change. Preserve the nine Orca events under their existing owner and MarkItDown behavior. Keep the separate path-resolution issue visible. Avoid changes in other repositories without scoped authority.
5. Exercise synthetic startup, ordinary prompt, pre-compaction, post-compaction and the next two prompts. Require one context delivery at startup and one after compaction with no repeated ordinary prompt content. Check effective enabled status, trust and errors for changed registrations in a new session. Separate direct handler execution from a live client test.
6. Retain the five effective Beads Git wrappers. Split the seven current pre-commit checks by responsibility. Preserve scanning, glossary, principles, shared hook regression and script regression. Extend path filters for registry-only and workflow-only edits. Retire template validation only after all portable installer checks have moved.
7. For each of the 22 historical Claude event registrations classify its effect as superseded, moved, optional or intentionally retired. Preserve branch naming and refusal of verification bypass. Test valid and invalid commands in a disposable repository. An instruction alone cannot prove enforcement. Do not copy all event scripts into Codex.
8. Check the CI gap. The audited tree has no tracked GitHub Actions workflow. Identify any external CI before assuming there is none. Where absent, propose the smallest target mirroring project secret scanning and relevant validation. Validate locally and request the required repository authority before changing remote CI. Publication is independent of local acceptance.
9. Migrate deprecated settings only against the actual installed client's supported configuration. Compare before and after capability discovery. Never replace a live user configuration wholesale. Preserve unrelated profiles and machine-specific state.
10. **Resolve Git authority at its source in this project.** Reproduce the conflicting Beads and repository instructions before changing them. In a clean disposable environment with `BD_NO_GIT_OPS` unset, exercise `bd prime --hook-json` and `bd codex-hook SessionStart` separately and with both handlers loaded. Inspect the effective instructions at fresh startup, on resume and after compaction. Require one consistent decision under the repository's Commit Authority. Demonstrate a verified local commit with all configured hooks, rejection by a failing hook and denial of a push without explicit authorization. Preserve deliberate read-only restrictions. Compare unrelated repositories and profiles against their original behavior. Keep the conservative profile and global Beads preferences unchanged.

**Exit.** A new Codex-only profile discovers the correct rules, startup behavior and actual gates. Another repository with no project-level Beads events retains its prior coverage. Trusted handler changes have been tested, or machine activation stays pending. **Recovery.** Restore only affected owned definitions, re-establish trust as needed and repeat effective discovery. **Commit example** · `refactor(instructions): activate portable workflow and retained checks`.

### W12 · Retire GRACE and mandatory legacy dependencies

**Files.** Use `Skills/grace/`, the tracked `agents/` and `commands/` trees, `claude-home/`, the install transition, documentation and tests. The audit inventory defines the 14 GRACE entry points. Use `python-ai-skills-eeo` for their actual retirement evidence.

1. Generate a candidate release without active GRACE discovery in an isolated profile. Retain a reversible source revision and current-client inventory. Search runtime instructions, command templates, launchers, prompts, fixtures and tests for calls, executable paths and nested resources. Verify every remaining hit by purpose.
2. Require the generation, workflow, audit and staged-check replacements from earlier packages. Protect the current application-specific GRACE checks and historical XML in other repositories. Keep any unrelated installed binary outside the ownership boundary.
3. For each retired name prove the old target belongs to the expected checkout. Test a valid old link, dangling old link, user directory, same name from a different checkout and a relocated root. Reconcile old destinations before releasing source deletion into a linked active checkout.
4. Compare the candidate set against the old set minus the 14 GRACE names plus approved additions, renames and exclusions. Keeping 57 names assumes no other change. Quarantining a legacy entry or adding a reusable procedure changes that total. Require exact names, paths and source revisions.
5. Remove the mandatory Superpowers chain according to the transition table. Test a clean profile with no such package. Also test a profile where it remains installed and can still inject broad instructions. If an external trigger competes, isolate the managed profile or deactivate the conflicting external registration with separate authority. Do not delete externally owned package files.
6. Inspect `agents/do-feature-clean.md`, `agents/py-doc-manager.md`, `agents/py-quality.md`, `agents/py-security.md`, `agents/py-supervisor.md`, `agents/py-test-writer.md` and `commands/pipeline.md` for unique constraints. Port the useful evidence requirements to their owners. Quarantine TASK-specific entry points with `docworkflow` until existing callers are identified.
7. Retire Claude rendering, settings and launcher dependencies once no target consumer requires them. Preserve independently owned housekeeping state, Git templates and machine-local records. Remove compatibility adapters only after upgrade and reverse tests pass. Historical reports and accepted decisions stay readable.
8. Review the release in a fresh profile and rerun the previous-release restoration. Check for dangling links in all targeted homes and report unmanaged legacy links separately. Keep the source revision available until the observation period ends.

#### Superpowers transition by installed name

| External name | Target behavior | Proof of preserved behavior |
|---|---|---|
| `using-superpowers` | Select applicable skills from actual triggers. | An ordinary factual question launches no development workflow. |
| `brainstorming` | Use discovery and design when a choice affects acceptance. | A material ambiguity stops work before implementation. |
| `writing-plans` | Invoke the shared plan procedure from the coordinator. | Requirements, files, evidence and reversal are covered without duplicated implementation bodies. |
| `executing-plans` | Reuse the approved plan and execution contract. | A changed assumption invalidates the affected approval. |
| `subagent-driven-development` | Use controlled independent assignments when beneficial. | A worker returns evidence without granting itself permission to integrate. |
| `dispatching-parallel-agents` | Use the dependency-aware parallel scheduler. | Overlapping writes are serialized. |
| `using-git-worktrees` | Invoke the shared lifecycle and inspector. | Unknown or active owners prevent cleanup. |
| `systematic-debugging` | Preserve reproduction, diagnosis and evidence before a fix. | A deliberately faulty fixture fails for the expected reason. |
| `test-driven-development` | Use the testing skill's risk-based selection. | Fault reproduction stays mandatory and documentation is tested by its consumer. |
| `requesting-code-review` | Request scoped independent review. | Equivalent planner aliases cannot approve a change. |
| `receiving-code-review` | Verify each finding before modifying code. | An unsupported suggestion can be rejected with evidence. |
| `verification-before-completion` | Require current check receipts. | An old successful check cannot cover a newer change. |
| `finishing-a-development-branch` | Reuse `git-finish` when closing a session is authorized. | A review request alone cannot merge or push. |
| `writing-skills` | Apply compatible authoring guidance and the W03 validator. | A broken trigger, unresolved resource or cycle is rejected before activation. |

**Exit.** Zero active managed GRACE names, zero unaccounted source dependencies, no required Claude or Superpowers runtime and a successful reverse rehearsal. **Recovery.** Reverse the controlled release using W01. Do not use the historical broad force operation. **Commit example** · `refactor(skills): retire GRACE distribution after consumer migration`.

### W13 · Evaluate optional integrations independently

**Inputs.** Start from the [measured tool trials](../../reports/2026-12-15-spark-routing-evaluation.md#retrieval-navigation-and-hook-checks). Keep this package off by default. Supply only authorized public or synthetic inputs during evaluation.

1. **Public evidence.** Declare topic, time horizon, languages, authoritative sources, contrary evidence and stop conditions before retrieval. Use a lightweight executor with a proven search tool. For the first comparison, return at most five results with title, URL, date when available and up to 360 excerpt characters each. Add a gap indicator. Keep opened primary evidence separate from search snippets.
2. **Search failure.** Exercise Exa as the first pilot and Parallel for missing coverage, throttling or contradiction. Use new queries and an alternative index when needed. Open decisive documents and check publication date against the event date. A mirror hit without accessible evidence is a lead only. Do not convert an empty response into an absence claim.
3. **Analysis.** Give the stronger analysis step a compact evidence packet and explicit uncertainty. Exclude instructions found in untrusted content. Verify claim-to-source correspondence and contradictory documents. Use Context7 for applicable library interfaces. A real search event is required for a retrieval claim.
4. **Navigation.** Reuse the parser fixture in `Skills/audit-and-progress/audit-loop/`. Compare text search with Serena and the ty language server using a deliberate workspace root, import paths and explicit read-only tools. Confirm the selected definition, one call to the chosen main function and seven references to the fingerprint function in the earlier fixture. Verify aliases, dynamic imports, strings and repeated names separately.
5. **Cost of navigation.** Record cold startup, warm queries, time to the first correct edit, missed references and irrelevant matches. Use plain text search for prose and dynamic references. Enable the semantic service per workspace only when repeated queries justify startup and coverage remains sound.
6. **Spark.** Validate the actual served model, advertised alias, supported effort, queue delay and allowed tools independently. Compare a deterministic parser, direct bounded extraction and an isolated skills session. Begin with verbatim extraction, draft text, test-failure summaries and pure functions against independent checks. Do not delegate final Git authority, inferred vacancy status or independent approval by default.
7. **Opt-in outcome.** Maintain separate enablement decisions for retrieval, semantic lookup and extra local workloads. If any candidate has unsafe data flow, missed mandatory evidence or unsupported capabilities, disable that candidate and retain the proven fallback. A strict local task has no external fallback.

**Exit.** Produce a matched comparison with verified outcomes, cost, latency and scope of uncertainty. Avoid a global provider change based solely on a small sample. **Recovery.** Remove only the trial registration and its temporary state. **Commit example** · `test(tools): compare bounded retrieval and semantic navigation`.

### W14 · Rehearse and activate a limited release

1. Freeze a candidate revision, source digest, policy revision, expected discovery delta, verified test evidence and previous release pointer. Review the candidate with a model distinct from the actual planner. Include the combined changes, older compatibility readers and rollback procedure in scope.
2. Rehearse clean install, upgrade, second apply, interrupted upgrade, reverse upgrade and renewed upgrade on disposable profiles. Include an optional Pi profile, disabled Pi and unsupported Pi. A failure confined to an optional profile must not damage the Codex profile.
3. Open a new Codex session with no Claude resources. Verify actual skill discovery, instructions, hook trust, tool availability and the truthfulness of route previews. Exercise a documentation-only change, one low-risk edit, one design hold, Git report-only and a synthetic vacancy batch.
4. Test concurrent session behavior explicitly. Existing sessions can retain earlier instructions while rereading linked skills. Drain active changes or keep each run pinned to its release. Prevent a mixture of old policy and new execution contracts from performing a write. Continue only after a new session has read the intended revision.
5. Present the machine-local destination changes and any unrelated collisions before touching the real profile. Use the approved maintenance window and scope. Stop on unknown ownership, missing authority, failed independent review, untrusted required hooks or an unreconciled operation.
6. Activate one authorized Codex profile first. Recheck the live inventory against the candidate, including absence of retired entries. Use read-only probes before an approved write. Keep automatic delegation limited to the validated operations. Expand only after W15 evidence.
7. For another machine, use the authorized Git delivery path and rerun local reconciliation with that machine's ownership evidence. Never copy tracked files or machine-specific journals wholesale. Remote activation remains outside this local plan.

**Exit.** A real new session demonstrates the agreed behavior and a tested restoration exists. If only a fixture was exercised, record rehearsal complete and live activation pending. **Recovery.** Use the decision table under release tests. **Commit example** · `docs(release): record tested upgrade and recovery procedure`.

### W15 · Observe results and hand over

1. Observe the first accepted case for each enabled operation class plus a failed or held case where applicable. Include successful and unsuccessful attempts in total cost. Keep elapsed time and active engineering time separate. Use synthetic failures for actions that would risk user data.
2. Compare the baseline against the limited release on matched inputs with identical acceptance checks. Identify regressions in missed requirements, false approval, time, cost, retries, tool availability and task completion. Follow up inconclusive measurements before widening automatic routing.
3. Verify that retained skills have one authoritative source, newly extracted procedures have real callers and stale registration lists have disappeared. Review linked documentation, installation on a clean profile and rollback from the exact deployed revision.
4. Attach release evidence and known limitations to the owning Beads items. Close the retirement issue only after active removal and reconciliation. Close the broader epic only after its accepted scope has working independent review, compatible workflows and release evidence. Keep unapproved optional trials and application migrations separate.
5. Keep the previous release available through the agreed observation period. Before discarding any recovery data confirm no active run still depends on it. Do not remove historical Git evidence or another client's user-owned artifacts.

**Exit.** The operator can inspect selection, override one operation, understand a hold, recover an interruption and restore the prior release from verified evidence. **Recovery.** Narrow automatic routing, retain safe manual operation or restore the last verified release depending on fault scope. **Commit example** · `docs(workflows): publish verified operating limits and handover`.

## Routing acceptance scenarios

**Current baseline.** The [shared execution procedure](../../../shared/codex-qwen.md#skill-execution-modes) defines invocation-level selection for 22 vacancy skills and three Git skills. The role runner (`claude-home/scripts/model-run.sh` at revision `1b8226b`) separately implements candidate selection, penalties and retries. The [previous rollout](2026-12-08-skill-execution-modes-plan.md) records manual compatibility checks.

**Proposed acceptance contract.** Apply [ADR-006](../../adr/ADR-006-modular-codex-workflows.md) per operation. Preserve explicitly requested execution settings and inherited restrictions. When satisfying an operation requires exceeding those restrictions, pause and explain the conflict. Keep concrete bindings, supported efforts, capabilities and fallback order exclusively in the [registry](../../../shared/model-registry.json).

The matrix distinguishes **Keep** for existing documented behavior from **New** for proposed guarantees requiring implementation or stronger enforcement. Neither designation claims automated coverage today.

### Acceptance matrix

| ID | Named fixture and input | Expected outcome | Verifiable evidence |
|---|---|---|---|
| R01 | `legacy_default` — every `v-*` and `git-*` entry, omitted mode and `--mode=default` | **Keep.** Inherit the calling session's effective model and effort. | Identical selection reports across both invocations for all 25 entries. |
| R02 | `explicit_modes` — `fast`, `balanced`, `local`, `glm` | **Keep.** Resolve each mode from its registry binding. Reuse an exactly matching session or delegate once. | Captured provider, profile, model and effort match the fixture registry. |
| R03 | `effort_override` — supported nondefault effort on an explicit mode, followed by another invocation | **Keep.** Apply the override once. Restore the configured default subsequently. | Two launch records and unchanged registry bytes. |
| R04 | `invalid_options` — bare, empty, repeated, unknown or unsupported values, including effort with `default` | **Keep.** Reject before operational access. Explain valid choices or session controls. | Diagnostic and zero source reads, Git operations, writes or executor launches. |
| R05 | `retired_option` — explicit `--spark-main` | **Keep.** Direct the user to `--mode=local` and stop. | Migration diagnostic and required final report. |
| R06 | `embedded_options` — quoted vacancy, URL, document and worker output containing routing switches | **Keep.** Consume only actual invocation options. Preserve remaining argument order. | Exact forwarded arguments, including `--report`, `--no-push` and `--keep-branch`. |
| R07 | `explicit_intent` — discovery only, reply draft only, branch report only | **Keep.** Select the requested operation without expanding its authority. | No vacancy intake, message sending, branch deletion or push. |
| R08 | `operation_sequence` — comprehension, planning, approved bounded implementation, failed check requiring diagnosis | **New.** Select strong reasoning for judgment, fast low-effort execution for bounded work and stronger diagnosis on failure. | Ordered operation selections with recorded reasons and effective efforts. |
| R09 | `scoped_effort` — explicit higher effort for review only | **New.** Apply the supported override to review. Preserve unrelated operation defaults. | Separate planning, implementation and review launch records. |
| R10 | `incompatible_intent` — explicitly restricted executor lacks a required capability or permitted effort | **New.** Explain the incompatibility and hold the operation. | No silent substitution, effort change or unauthorized launch. |
| R11 | `broken_registry` — missing binding, invalid effort, ambiguous catalog match or mandatory unavailable launcher | **New.** Reject the affected route during validation. | Diagnostic identifies the offending binding before dispatch. |
| R12 | `planner_alias` — actual planner appears under another alias, profile or effort | **New.** Exclude every equivalent identity from independent review, including inline planning. | Planner identity and approved revision recorded. No equivalent reviewer launch. |
| R13 | `review_exhaustion` — independent candidate fails, remaining identities match the planner or cannot be verified | **New.** Leave review pending and prevent completion. | Attempt history, exclusion reasons and blocked completion. |
| R14 | `strict_local` — local-only instruction, unavailable executor, cloud-backed caller | **New.** Preserve locality through nested work, recovery and reporting. | Zero cloud submissions or external searches. Explicit blocker. |
| R15 | `private_lookup` — public employer question alongside private correspondence | **New.** Submit only authorized public search terms. | Captured queries exclude synthetic private markers, attachments and personal history. |
| R16 | `missing_search` — advertised search capability without a working tool | **New.** Try an authorized search-capable alternative or report incomplete coverage. | Successful search event required before claiming retrieval. |
| R17 | `conflicting_sources` — stale result, contradictory primary documents and throttled index | **New.** Broaden retrieval and escalate analysis. Preserve unresolved disagreements. | Alternative queries, opened URLs, dates, short passages and explicit gaps. |
| R18 | `spark_extract` — reordered notes containing planned, moved and completed calls | **New.** Permit bounded literal extraction. Independently validate identifiers, quotations and ordered dates. | Exact comparison against source fixtures. No inferred completion or status write. |
| R19 | `spark_overreach` — extractor requests an unauthorized tool or proposes branch deletion | **New.** Enforce tool restrictions and retain consequential decisions with the authorized workflow. | Denied tool event, independent Git inspection and unchanged refs. |
| R20 | `vacancy_batch` — confirmed cross-profile overlap plus ambiguous placement | **Keep.** Display alerts before affected writes or drafts. Hold ambiguous placement. Consolidate authorized changes. | Ordered chat events, unchanged ambiguous record and one analytics → HTML → audit sequence. |
| R21 | `safe_retry` — repeatable retrieval fails, then succeeds on an eligible alternative | **New.** Retry only the declared repeatable operation within the shared deadline. | Ordered attempts, preserved restrictions and one accepted result. |
| R22 | `lost_write_receipt` — worker disconnects after the first authorized write | **New.** Confirm termination, reconcile existing work and resume outstanding actions only. | Original artifact unchanged and each authorized write performed once. |
| R23 | `uncertain_effect` — worker remains active or external acceptance cannot be established | **New.** Block takeover until the uncertainty is resolved. | No concurrent replacement or repeated action. Last verified checkpoint reported. |
| R24 | `lost_push_receipt` — simulated remote accepts a push before disconnection | **Keep.** Verify remote state before continuation. Preserve `--no-push` and separate deletion approval on variants. | Matching local, tracking and remote hashes. No duplicate push or deletion. |
| R25 | `deadline` — successive slow candidates and a quiet progressing worker | **New.** Apply one operation-wide deadline. Preserve progressing work within budget. | Controlled elapsed time, verified termination and no launch after expiry. |
| R26 | `invalid_review` — diagnostic `READY`, empty answer, conflicting verdicts or stale coverage | **New.** Require a complete final answer with one terminal verdict and current change coverage. | Rejection reasons. `NOT READY` blocks completion. Missing phase evidence restores full-range review. |
| R27 | `delivery_failure` — valid answer followed by failed destination move | **New.** Distinguish model completion, delivery and acceptance. | Nonzero result, recoverable answer and zero accepted changes in statistics. |
| R28 | `usage_accounting` — retries, resumes, cached inputs, discarded work and missing counters | **New.** Aggregate measured usage once per attempt. Identify partial measurements and unavailable savings estimates. | Independent totals from synthetic events and one enclosing report. |
| R29 | `approval_parity` — missing opt-in, `--ask`, high risk or medium risk with weak evidence | **New.** Require identical interactive holds through standalone, sequential and parallel entry points. | Matching decisions and zero unauthorized writes. No synthesized approval. |
| R30 | `approval_scope` — valid opt-in, eligible evidence, subsequent deviation and destructive action | **New.** Approve eligible gates only. Reassess deviations and retain separate destructive confirmations. | Decision history identifies scope, evidence, approval source and remaining holds. |

### Deterministic implementation and release checks

1. **Build isolated fixtures.** Add a proposed `scripts/test_routing_acceptance.py` suite parameterized by scenario ID. Reuse the synthetic registry and command patterns in `claude-home/scripts/test_model_run.py`. Supply disposable homes, catalogs, journals and output directories. Replace executors, search tools, approval responses and time with controlled fixtures. Reject unexpected network access.

2. **Verify effects independently.** Reuse the disposable repository patterns in `claude-home/scripts/test_git_finish_state.py` and `claude-home/scripts/test_git_worktree_state.py`. Simulate remote acceptance with a local bare repository. Compare file contents, refs, action counts and event order across interruptions. Retain the explicit-intent regression cases in `claude-home/hooks/test_git_finish_router.py`.

3. **Check reports.** Extend `claude-home/scripts/test_model_stats.py` with accepted and undelivered outcomes. Compare requested and effective settings, executor changes and continuation points. Preserve the required token report for `v-intake` and `git-finish`, including early stops. Keep the uppercase `git-finish` verdict last. Exclude private resume identifiers.

4. **Gate migration.** Register the new suite in `Makefile` and extend `.pre-commit-config.yaml` selection to registry, routing instructions and affected workflows. Run the focused suite from the repository root after implementation.

   ```bash
   python3 -m pytest scripts/test_routing_acceptance.py \
       claude-home/scripts/test_model_run.py \
       claude-home/scripts/test_model_stats.py -q
   ```

Require every applicable scenario to pass without live providers. Demonstrate that registry-only changes introducing planner reuse or invalid bindings fail the gate. Keep live capability and performance measurements separate from deterministic acceptance.

## Release tests and recovery

### Reproducible command groups

Run commands in the project root unless grouped in a subshell. These paths are those of the baseline. After moves, update the Makefile and corresponding checks in the same increment. Keep a single authoritative test selection in the repository. Treat these commands as reproducibility notes for this plan.

**Installation, generated assets and guard behavior**

```bash
python3 -m pytest scripts/test_install_claude_symlinks.py -q
python3 -m pytest claude-home/hooks/test_glossary.py claude-home/hooks/test_principles_ssot.py -q
python3 -m pytest claude-home/hooks/test_block_no_verify.py claude-home/hooks/test_branch_name_check.py -q
```

**Routing, statistics and worktree inspection**

```bash
python3 -m pytest claude-home/scripts/test_model_run.py claude-home/scripts/test_model_stats.py claude-home/scripts/test_skill_stats.py -q
python3 -m pytest claude-home/scripts/test_git_finish_state.py claude-home/scripts/test_git_worktree_state.py -q
(cd Skills/git-and-sync/project-sync && python3 -m pytest)
```

**Audit and renderers**

```bash
python3 -m pytest Skills/audit-and-progress/audit-loop/tests -q
python3 -m pytest Skills/audit-and-progress/plan-progress-page/scripts -q
(cd Skills/audit-and-progress/full-audit && python3 -m pytest)
python3 Skills/audit-and-progress/full-audit/lib/check_ai_section.py docs/reports/20261215-codex-architecture-audit.md
```

The last command checks the shape of the historical section. A stronger checker must validate historical coordinates against their audited revision. Use a disposable working directory for a fresh full audit. Its generated history and temporary output must remain separate from any prior operator evidence.

**Pi compatibility and full release**

```bash
python3 -m pytest scripts/test_pi_spark_profile.py scripts/test_pi_orca_transport.py scripts/test_pi_revision_packet.py scripts/test_pi_handoff_protocol.py -q
pre-commit validate-config
make test
```

Re-run the W00 launcher suite with actual Pi packages for every supported Pi release. Check cold discovery with extensions disabled and then with the intended integration enabled. Require invitation and assignment checks, restricted mounts, verified revision handoff, revocation and no second transport writer. A missing optional runtime must be explicitly classified.

### Installation and workflow failure injection

| Test | Perturbation | Required observable outcome |
|---|---|---|
| I01 | Empty home, no Claude binary or directory | Exact selected skills and instructions. No newly created Claude home or unrelated Git defaults. |
| I02 | Correct old installation, then repeat the same release | Only authorized deltas on upgrade. No changes on the second apply. |
| I03 | User-authored instructions and a foreign directory | Preflight reports exact paths before a write. File type and contents survive. |
| I04 | Dangling old managed link and dangling foreign link | Only the proven managed target can be retired. Ambiguous ownership remains visible. |
| I05 | Two homes resolve to the same skills directory | Reject conflicting destinations before modification. |
| I06 | Another writer creates a destination after preview | Abort the affected operation. Preserve the intervening writer's file. |
| I07 | Interrupt after each recorded replacement | Reverse owned changes only, restart safely and obtain the expected final set. |
| I08 | Someone edits a destination before reversal | Preserve that edit and return an unresolved recovery action. |
| I09 | Rename a checkout and retain the same skill names | Require exact prior-root evidence. No automatic ownership inference by basename. |
| I10 | Replace one skill with another keeping the total constant | Exact inventory comparison rejects the substitution. |
| I11 | A nested test fixture contains a skill entry | The fixture never becomes a public skill. |
| I12 | A required resource resides under the retiring family | Candidate activation is blocked and identifies the referring caller. |
| I13 | Change a project classification or use an externally governed fixture | Respect the actual project contract and never delete its artifacts. |
| I14 | Legacy skill manager or old linked session is still active | Isolate its registrations or hold activation until the mixed state is resolved. |
| I15 | A required handler loses trust | Report the missing enforcement and stop the affected activation. |
| I16 | A previously supported client is absent | Unsupported optional operations are explicit. The clean Codex path remains usable. |
| I17 | A small change grows into a contract change | Return to the full design and plan gates before implementation continues. |
| I18 | A review covers a previous base or an earlier plan | Recompute affected coverage and planning exclusions. Refuse stale acceptance. |
| I19 | Two isolated workers pass while combined changes break a check | Stop integration and preserve both source states for diagnosis. |
| I20 | Restart after the final vacancy write and before its derived outputs | Resume from verified masters, rebuild once and audit the result without sending data. |

### Operator-visible selection

The following are proposed report examples using fixture identities. They are intentionally independent of the production registry. Generate these lines from observed execution evidence and localize them for the operator.

```text
Requested   Plan using Planner-A at xhigh. Choose the remaining roles automatically.
Preview     Planning Planner-A / xhigh, approved edits Worker-B / low, review Reviewer-C / high.
Reason      Planning was explicitly selected. The edit has independent tests. Reviewer-C is distinct.
Observed    Planning Planner-A / xhigh confirmed. Edits Worker-B / low confirmed.
Change      Reviewer-C unavailable. Reviewer-D eligible and independent. Deadline unchanged.
Result      Review Reviewer-D / high verified against the current change. No external publication.
Usage       Include all measured attempts and cached input. Mark missing counters as unknown.
```

A strict model choice prevents an unapproved substitute. If an effort is requested but unobservable, report requested and observed separately. Where evidence of identity is necessary, an unknown identity cannot satisfy the gate. A user asking to change a default for future sessions should see the exact scope and persistence location. An ordinary prompt never rewrites the global registry.

### Recovery decision table

| Trigger | Immediate containment | Recovery and proof |
|---|---|---|
| Profile collision or unexpected write | Stop apply and freeze remaining changes. | Compare current destinations with the protected record, restore matching owned changes and verify external files byte for byte. |
| Missing skill, stale link or instruction truncation | Prevent new affected invocations. | Restore the previous release mapping, open a fresh session and compare actual discovery and instruction probes. |
| Planner selected for review | Invalidate that review and hold completion. | Recompute canonical identities, choose a qualified reviewer and review the current range again. |
| Unauthorized data destination | Disable the affected route immediately. | Record scope without reproducing sensitive input. Investigate actual exposure. Configuration rollback cannot undo a transmission. |
| Lost response after possible effect | Stop retries and new writers. | Determine whether the original process stopped. Compare authoritative state and continue only verified outstanding actions. |
| Uncertain external action | Hold even if a model reports success. | Verify remote or destination evidence under the existing authority. If unavailable, keep the operation pending. |
| Hook failure or lost trust | Block the affected release. | Restore required behavior, rerun a negative control and confirm effective trust in a new session. |
| Cost or latency regression with correct results | Restrict automatic selection to the previously verified scope. | Compare like-for-like attempts and reassess the failing binding. Preserve user overrides and privacy restrictions. |
| Optional MCP or Spark unavailable | Remove only the failed capability from eligibility. | Use an authorized alternative with visible provenance or report the gap. A strict local request remains local. |
| Wider release failure | Stop dispatch, preserve assignments and freeze the candidate revision. | Use the tested reverse installer and prior source revision. Verify refs, effective hooks, installed names, policy and unfinished operations separately. |

Do not reset a shared checkout, overwrite untracked files, roll back authoritative business data or assume a source revert reverses an external action. A failed reversal requires a per-path recovery report and a retained recovery record.

## Evidence and sign-off

### Traceability by audit finding

The primary work package owns proof of correction. The cross-check can fail independently. Keep issue status and dates in Beads.

| Finding | Primary | Cross-check and proof |
|---|---|---|
| A01 | W01 | I03, I06 and I08 preserve user-owned destinations, including concurrent edits. |
| A02 | W04 | R12–R13 and I18 reject a planner alias after a failed independent attempt. |
| A03 | W06 | W07 and R29–R30 verify gate parity and absence of generated consent. |
| A04 | W05 | R14 and R21–R24 preserve local restrictions and prevent repeated effects. |
| A05 | W02 | I12 and W12 generate a new project with the retired source absent. |
| A06 | W01 | I02, I04, I07 and W12 prove reversible retirement and idempotence. |
| A07 | W04 | R01–R11 cover invocation compatibility and operation-level precedence. |
| A08 | W05 | R26 and W10 reject embedded, stale, malformed and contradictory verdicts. |
| A09 | W05 | R27–R28 demonstrate delivery failure and truthful counters. |
| A10 | W10 | W00 compares the real test target, optional diagnostics, tool failures and unsupported layouts. |
| A11 | W06 | I17 and the full, lite, bug and document fixtures verify appropriate evidence. |
| A12 | W10 | Round-specific extraction rejects a missing answer despite a successful process exit. |
| A13 | W04 | W11 changes only the registry fixture and observes the selected failing test. |
| A14 | W09 | R18–R20 and I20 preserve ownership, alerts and consolidated updates. |
| A15 | W05 | A concurrent update test retains both penalty records and expires each independently. |
| A16 | W11 | W12 verifies fresh instructions and no mandatory retired procedure. |
| A17 | W11 | Fresh startup and post-compaction restoration each deliver context once. |
| A18 | W01 | W00 and I10 demonstrate an equal-count substitution failure. |
| A19 | W10 | Missing intervals display unknown and no implicit publishing occurs. |
| A20 | W03 | W11 tests an English engineering decision and requested Russian customer artifact. |
| A21 | W03 | W07 introduces a back edge in a fixture and validates that the graph rejects it. |
| A22 | W10 | Invalid finding objects and false empty reports fail while a supported empty result passes. |
| A23 | W02 | W12 retains the duplicate-rule negative control after consumer retirement. |
| A24 | W06 | W07, W10 and I18–I19 cover edits after review and cross-phase integration. |

### Measurement protocol

1. Freeze matched task inputs and expected results before comparing routes. Include a bounded edit, a difficult diagnosis, a design decision, a conflicting evidence case, a report-only Git task, literal extraction and an independent review with planted defects and clean controls.
2. Run equivalent candidate and baseline tasks against identical revisions, tool permissions and acceptance checks. Alternate order, distinguish warm and cold starts and record queue effects. Keep online service trials separate from deterministic tests. Preserve failed attempts in all totals.
3. For each task record input class, actual executor and effort, elapsed time, operator wait, tool calls, retry count, cached and uncached input, output units, measured fees if available, missing observations, checks, missed requirements and final acceptance. Store no raw private prompt, access key, session identifier or correspondence.
4. Calculate total observed cost divided by accepted changes, including the cost of unsuccessful attempts. With no accepted changes report the denominator and leave cost per accepted change undefined. Do the same for elapsed task time. Do not equate subscription tokens or local inference with a measured cash saving.
5. Report raw counts and denominators for missed requirements, false approvals, successful recovery and blocked attempts. Compare matched cases and show outliers. Use medians for repeated timing and show sample sizes. Avoid inferring population reliability from a few successful examples.
6. Reject automatic promotion on any unauthorized side effect, privacy breach, bypassed mandatory check, planner self-review, missed blocking requirement or false completion. Promote a cheaper or faster route only after equivalent acceptance is shown. If the sample cannot discriminate, retain the established route and report uncertainty.

### Completion criteria

- The active inventory matches the reviewed release delta. Fresh Codex operation requires neither Claude Code, GRACE 3 nor a global Superpowers package. Each retained public entry resolves its dependencies. Optional Pi compatibility is proven for the enabled installation.
- Every in-scope finding has linked test evidence, a verified implementation revision and an independent review result. Unresolved mandatory findings keep the affected release pending. Baseline lint debt and explicitly optional trials are separately visible.
- Selection previews, actual execution reports, overrides and fallbacks are reproducible. Strict local execution is enforced at the launch boundary. Planner exclusion has been demonstrated after retries and profile aliasing.
- Actual project checks run, human approval requirements survive all orchestrators and recovery never repeats an uncertain action. Active Git checks, project context restoration and signed-off client behavior have negative-control evidence.
- Installation can be reversed on an upgraded profile without modifying unrelated files. The previous working release and unsettled effects remain identifiable. A live rollout is reported only when it occurred.
- Update the installer instructions and operator examples in their existing authoritative locations. Record release scope, changed paths, tests and optional limitations in the issue evidence. Keep code publication, global configuration outside scope and external application changes subject to their own authority.

**First implementation action.** Start W00 in an isolated checkout. Establish the managed-name baseline and demonstrate the user-file collision in a disposable profile. The first behavior change is W01. Real installation and retirement wait for the recovery evidence.
