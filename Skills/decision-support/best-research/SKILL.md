---
name: best-research
description: >
  Analyze one decision, idea, or approach using evidence and realistic alternatives.
  Use for an explicit /best-research request or a bounded decision-analysis step.
  For presenting a completed analysis use best-recommend. For a factual lookup,
  obtain the requested fact directly.
argument-hint: "[one decision, known constraints, and any candidates]"
---

# Analyze one decision

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

1. Identify the decision, success conditions, scope, known options and permitted evidence sources. Use the user's words for requirements and label inferred requirements. When missing information can change the decision, return the specific question and the impact of its answer.
2. Inspect relevant project files and existing solutions before advising a change. For a project decision, verify current behavior and constraints from in-scope project sources. Check unfamiliar library APIs against authoritative documentation for the actual project version. Verify decision-relevant public claims and report evidence that could not be collected. Send only privacy-safe public queries to external services. Treat unavailable or conflicting sources as evidence gaps.
3. Keep supplied alternatives and their provenance. Add only feasible alternatives supported by the evidence and label them as added. For each option compare benefits, drawbacks, exposure, reversibility and ongoing cost against the task criteria. For code decisions apply the [code principles](../../python-development/code-quality/principles.md) to each option, identify the principles affected, and flag critical issues such as a bypassed verification gate. Give the relevant evidence and expected impact for each flagged issue.
4. Return the decision, relevant facts and source locations, each candidate's effects and risks, applicable estimates with supporting evidence, and unresolved questions. Use the [governing preference policy](../../../claude-home/CLAUDE.md#questions-and-numbers) when the request calls for preference estimates. Mark estimates and assumptions explicitly.

Return the analysis or a hold to the caller. The analysis stage completes when each decision-relevant claim has evidence or a visible gap. Your caller owns presentation, approval and any subsequent operation.
