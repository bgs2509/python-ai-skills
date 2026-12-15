---
name: best-recommend
description: >
  Present an already analyzed recommendation on one decision in plain language
  with evidence and uncertainty. Use on an explicit /best-recommend request
  with decision evidence, or when the caller reaches the presentation step.
  For analysis of a decision use best-research.
argument-hint: "[completed decision analysis and intended audience]"
---

# Present a recommendation

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

1. Use the analysis supplied by the caller. Ask for the missing analysis or return a hold when the evidence cannot support a recommendation.
2. Explain the outcome and trade-offs in terms the audience can understand. Explain unfamiliar terms and why each matters to this decision. Give a brief reason and supporting source for each estimate. Mark hypothetical estimates, assumptions and closely ranked alternatives explicitly. Use the scoring, alternative entry and threshold from the [governing preference policy](../../../claude-home/CLAUDE.md#questions-and-numbers).
3. Show any selected preference and the evidence supporting it. Return outstanding questions or gates to the caller. Presentation of a preference confers no authority for a change, waiver of a verification gate, or high-risk approval.
