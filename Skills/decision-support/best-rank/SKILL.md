---
name: best-rank
description: >
  Reassess and rank an existing list of alternatives, or handle an explicit
  /best-rank request about existing candidates. For an empty list use
  best-approach. For unresolved questions in sequence use best-questions.
argument-hint: "[existing options and any new ranking emphasis]"
---

# Rank existing alternatives

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Collect each supplied candidate with its provenance. Return a hold if the list is missing. Apply the [Inline procedure: decision analysis](../best-research/SKILL.md) to the entire set, including any supplied emphasis. Preserve original options and label additions.

Use the [governing preference policy](../../../claude-home/CLAUDE.md#questions-and-numbers) to sort by estimated user preference. Record close estimates as close. Present the ordered analysis with the [Inline procedure: recommendation presentation](../best-recommend/SKILL.md), then return it to the caller. A selected preference does not authorize implementation.
