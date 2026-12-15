---
name: best-questions
description: >
  Work through unresolved decisions one at a time after a direct /best-questions
  request or when the authorized coordinator supplies a queue of questions.
  Use best-approach for generating alternatives to one problem and best-rank
  for reassessing a supplied list of alternatives.
argument-hint: "[unresolved questions or a task with decisions to resolve]"
---

# Resolve a queue of questions

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Take a supplied queue or identify the unresolved decisions in the task. For the current question, apply the [Inline procedure: decision analysis](../best-research/SKILL.md) using the known context and options. Apply the [Inline procedure: recommendation presentation](../best-recommend/SKILL.md) to the result and retain its evidence. When an orchestrator has already gathered sufficient evidence, use it and investigate only gaps that could change the choice.

Follow the [governing preference policy](../../../claude-home/CLAUDE.md#questions-and-numbers) and display one question at a time. In a user-facing run, pause for each answer unless the policy permits recording a preference automatically. In a delegated run, return the question and hold to the coordinator for user interaction. Approval gates always follow their own policy regardless of scores.

Record the user choice, automatically selected preference, skipped item, or unresolved question for each item. Expand the current question if asked, update the queue if an answer changes it, and return the evidence and decision list without starting another operation.
