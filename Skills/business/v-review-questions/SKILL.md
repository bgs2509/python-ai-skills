---
name: v-review-questions
description: >-
  Use when the user asks to compare technical questions across multiple interview rounds in ML_CAREER_2026. Finds duplicate questions across calls in the requested period and profile, retains every timestamp and citation, separates employer-asked from candidate-asked questions and actual answers from suggested answers, grounds examples in the correct owner's legends, and reports missing or ambiguous rounds without inventing content. Single completed-round review goes to v-review-round.
---

# v-review-questions

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

## Routing

- Request is about **one completed round** (analysis of a single interview) → do not use this skill; route to `v-review-round`.
- This skill applies only to **cross-round comparison** scoped to ML_CAREER_2026.

## Runtime reads

Before any analysis:

1. Read the current root `AGENTS.md` of the project — project rules, glossary, file layout.
2. Read the project's technical-interview review plan if present; it defines the period, the profiles, and where artifacts live.
3. If neither exists, say so and ask the user before building a comparison.

## Comparison rules

- Identify questions repeated across calls within the **requested period and profile**. A repeat is the same knowledge or skill being asked, not merely identical wording.
- Retain **every timestamp and citation** (transcript file, line or block reference) for each occurrence. Group repeats under one verified technical question and keep every occurrence and its references within that group.
- Distinguish **employer-asked** technical questions from **candidate-asked** ones: only employer-asked questions count as duplicates; include candidate-asked questions separately if the user requests them. A candidate question does not increase the count of questions asked by employers.
- Distinguish **actual answers** (recorded in the transcript) from **suggested answers** (model suggestions or later reconstructions). Never present a suggested answer as what was said.

## Grounding

- Examples are grounded in the **correct owner's legends**: verify the owner identity and the legend file path before using them.
- Use only existing verified transcripts and reviews. A missing or ambiguous round — no transcript, unclear date, unclear profile — is reported explicitly as missing/ambiguous; never invent its content.

## Output

- Default: a **direct report in chat**, in Russian per the global language rule.
- A requested review artifact is written only in a **verified separate worktree** (confirm the path; do not write into the current checkout).
- Sync affected outputs per the project's sync rules. No external actions: no push, no messages, no posts.
