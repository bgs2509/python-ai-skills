---
name: best-approach
description: >
  Generate and compare approaches to a defined problem when no candidate list
  exists, or when the user explicitly calls /best-approach. For an existing
  list use best-rank. For a queue of unresolved decisions use best-questions.
argument-hint: "[problem and known constraints]"
---

# Generate approaches

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

For project-specific alternatives use [local code navigation](../../../shared/code-navigation.md)
within the permitted read scope to compare existing implementations and affected
callers. Flag incomplete coverage in the evidence.

Take the problem, constraints and acceptance criteria. Request an identifiable problem if the input is missing. Supply those inputs to the [Inline procedure: decision analysis](../best-research/SKILL.md) with an empty candidate set. Order the feasible alternatives from simplest to most complex to implement.

For user-facing delivery, apply the [Inline procedure: recommendation presentation](../best-recommend/SKILL.md). Follow the [governing preference policy](../../../shared/AGENTS.md#questions-and-numbers) if a preference can be selected. Return findings and any recorded preference. Implementation and approval remain with the user or orchestrator.
