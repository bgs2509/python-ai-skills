# Skill procedure contracts

The installed `SKILL.md` is the native entry point. Its frontmatter owns the skill name and activation description. It links to one `contract.json` in the same directory. Codex and Pi can continue discovering the native Markdown. The installer distributes the sidecar with the directory link without adding a registration name or a dependency on the validator.

## Procedure metadata

- `role` defines who may select a next operation. An `orchestrator` may invoke listed skills. A `worker` or `utility` returns evidence or a hold. Any role may use a specified procedure as inline guidance within the current operation.
- `operation` classifies the operation for callers. `inputs` and `evidence` map named fields to `[type, meaning]`. A `path` is local and `paths` is a list of local paths. `url`, `text`, `boolean`, and `integer` are scalar values. `record` is an object and `records` is a list of objects.
- `effects` maps possible actions to their scope. Reading the contract grants no authority. The coordinator establishes permission from the user and applicable instructions before a call. A child scope may narrow that permission.
- `callers` names the eligible skills and uses `user` for direct invocation. Explicit `aliases` must be unique across the collection. Shared words in descriptions have no effect on name or alias resolution.
- `on_failure` gives the return behavior when scope, tool capability, or evidence is insufficient. A hold retains actual evidence and states the outstanding approval, capability or check.

- An orchestrator may declare a `completion_order` for ordered finalization. It contains a nonempty suffix of its `invoke` dependencies in declaration order. The vacancy batch uses the order when validating the receipts for its derived outputs.

### Links used by a procedure

Add a typed dependency to the contract and place the corresponding link where the operation uses it in `SKILL.md`. When the step itself is detailed in a linked reference, the entry points to that reference. Use the `Invoke procedure:` label for a coordinator-controlled `invoke`. Its target in the contract is the canonical skill name. Use `Inline procedure:` for a required `inline` read. Its target is a path relative to the source entry. Inline skill entries and Markdown resources can link to required inline procedures. The original calling skill must be permitted by every reachable skill in this chain. Invocation steps are available only when the orchestrator itself is invoked. Every inline chain containing an invocation fails validation.

Use `policy` for rules that govern the operation, `data` for input resources or code run through an interpreter, `executable` for a file directly launched as a program, and `example` for an illustrative fixture or sample. These links must resolve and do not authorize a skill transition. Ordinary Markdown references remain readable and are checked for missing local paths. The validator uses the physical source location of installed links. Link required release files at the step that consumes them. Paths in a target project, such as a project-specific preparation guide, remain runtime inputs owned by that project.

Entries carrying compatibility behavior describe it in `legacy`, with the migration work package, reference and reason. Those references identify compatibility behavior such as whole-invocation selection, historical reports or optional application checks. See the [retirement record](reports/20261216-codex-retirement-report.md). The `legacy` field cannot authorize a candidate invocation. [The migration plan](superpowers/plans/20261215-codex-migration-plan.md#work-packages-and-dependencies) owns their replacement or removal, including GRACE and Superpowers transitions, old Git and vacancy execution bindings, and audit launchers.

### Operation request and result

Use JSON objects for operation handoffs. The request names `skill`, `operation`, and the resolved `skill_revision`, and supplies the declared `inputs`. It also carries:

- Permitted roots, effects, authority, required evidence and output limits.
- User model constraints and their scope, available tools and providers, network policy and privacy limits.
- The current run's deadline, attempt budget and material planner identities. For
  [native Codex reviews](../shared/codex-qwen.md#review-locality-and-approvals), record
  unavailable identities and effort as unknown.
- Base and approved plan revisions, relevant verification commands and expected output.

The result returns typed `evidence` or `hold` with reasons, along with requested and observed model identity and effort, provenance of the observation, affected paths, checks and their actual results, outstanding approvals, usage and reasons for any switch. Keep inferred effects separate from effects independently observed by the coordinator. Inline execution inherits the same boundaries and evidence requirements. The graph checker reads definitions and files. Request materialization, route selection and runtime effect validation belong to the subsequent implementation packages.

## Checks

```bash
make check-skills
python3 scripts/skill_inventory.py --report
python3 scripts/skill_inventory.py --root /absolute/path/to/disposable/profile --report
```

The report is deterministic for the same source and contains the validated entries, descriptions, procedure contracts and dependency edges. Invalid metadata, unresolved mandatory references, undeclared labeled steps, disallowed callers and cycles fail validation. Run the synthetic graph tests through `make test` or `python3 -m pytest scripts/test_skill_contracts.py -q`.
