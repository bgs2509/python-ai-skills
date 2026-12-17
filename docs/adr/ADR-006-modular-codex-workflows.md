# ADR-006: Modular development workflows for Codex

## Status

Accepted on 2026-12-15. Implementation is pending in Beads epic `python-ai-skills-jpj`. This replaces the target model assignments in [ADR-002](ADR-002-model-routing-ab-validation.md) and [ADR-003](ADR-003-external-review-step-12.md). Their measurements remain historical evidence. [GRACE retirement](ADR-005-retire-grace-3.md) is tracked separately.

## Context

The current development workflow combines overlapping procedures and relies on Claude Code. The current model registry can select the same model for planning and review. A skill can contain both inexpensive retrieval and difficult judgment. A fixed model per session cannot optimize both operations.

## Considered alternatives

- Adopting another complete workflow would duplicate existing task tracking and verification procedures.
- Embedding model names and effort settings in each skill would require synchronized edits whenever model availability changes.
- Retaining one model for every stage reduces handoff costs but loses independent review and spends expensive context on routine work.

## Decision

Target Codex without a Claude Code dependency. Retain `do-feature` as the sole orchestrator for one change. Sequential and parallel orchestrators reuse it. Keep Beads for durable work state. Use native planning and review capabilities where suitable. Apply domain design and test-first development when the task benefits from them. Preserve explicit approvals, acceptance criteria and executable checks.

### Single source of truth

Each recurring procedure has one skill with defined inputs, outputs and invocation conditions. Extract shared operations when they recur. Orchestrators call them when needed. A shared procedure may run inline. Keep stable policies in one authoritative location, refer to them from consumers, and keep deterministic checks in executable tools. Installation exposes the same sources to clients. Validate references and reject circular dependencies.

### Model and reasoning selection

Each skill declares the work it requires. The [model registry](../../shared/model-registry.json) is the sole location for concrete model bindings, supported reasoning efforts, tool capabilities and fallback order. Resolve these per operation, including shared skills called from multiple workflows.

- Use strong reasoning for code comprehension, architecture, planning and conflicting evidence.
- Use a fast model with low effort for bounded implementation against an approved plan. Escalate ambiguous work, failed checks requiring diagnosis and deviations from the plan.
- Apply the [shared review policy](../../shared/codex-qwen.md#review-locality-and-approvals). As amended on 2026-12-17, native Codex review requires an attempt to request a different model from the planner. This keeps reviews available when the provider cannot confirm execution identity. The offline adapter retains its strict evidence requirements.
- Use a lightweight search-capable model for source collection. Pass the objective, scope and a bounded evidence set to a separate analysis step. Verify actual tool availability before delegation.

Minimize total cost and elapsed time per accepted change, including context transfer, retries and review. Compare candidate routes on matched tasks with the same acceptance checks. Track missed requirements and regressions alongside cost. Reassess bindings when models or tools change.

### Web evidence

Search results can omit relevant dates, languages, sources or contrary evidence. State the target period and use alternative queries when coverage matters. Prefer primary sources, inspect dates and open decisive documents. Return URLs with short supporting passages and gaps. Broaden the search or use another index if evidence is missing or contradictory. A failed search is inconclusive.

## Consequences

The active instructions, installer, routing, tool integrations and hooks need a coordinated migration. The [audit](../reports/2026-12-15-codex-hooks-and-tools.md) records the current state and candidates for evaluation. Service selection and model performance remain subject to measurement.
