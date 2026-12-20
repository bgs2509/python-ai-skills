# ADR-007: Supervised GLM execution in Codex

## Task

Beads `python-ai-skills-jwe` · Design D2 · [Implementation plan](../superpowers/plans/20261220-glm-executor-plan.md)

## Status

Accepted on 2026-12-20. The owner approved the scope and design. Implementation, live evaluation and installation have separate approval boundaries.

## Context

The draft worker requires GPT to prepare each input, interpret each answer and run the next check. In the local investigation recorded under `python-ai-skills-b1p`, GPT generated 14,199 non-reasoning tokens on 50 launch steps and GLM returned 16,840 non-reasoning tokens. The launch steps include other work, so these counts motivate a change in workflow without establishing the savings.

## Considered alternatives

- **More individual drafts.** This preserves the current interface but returns control to GPT between edits and checks.
- **A general executor in the checkout.** This supports more tools but exposes files and effects beyond a bounded assignment.
- **The existing offline provider adapter.** It already records attempts and checks, but its contract limits remote providers to simulations.

## Decision

For eligible work in GLM mode, GPT assigns one bounded unit to a local controller. GLM chooses what to inspect, proposes text changes and requests named checks. The controller enforces the approved scope, maintains the candidate, runs checks in isolation and returns a compact handoff. GPT retains approval, independent verification, application and Git authority under [ADR-006](ADR-006-modular-codex-workflows.md).

## Consequences

- One assignment can include several measured GLM turns without sending each intermediate result back to GPT.
- The pilot supports synthetic or authorized public inputs and isolated Python checks. A task that needs additional authority stops at that boundary.
- A candidate has to pass the normal project gates. Measure GPT usage per accepted result, including retries, subagents and review. Report GLM usage separately.
