---
name: v-handle-assessment
description: >-
  Use when the session is in ML_CAREER_2026 and the user brings the actual content of a job assessment — questionnaire, take-home task, test assignment — and asks to analyse it, prepare answers or a solution, or verify work already done on it, e.g. «разбери тестовое», «проверь тестовое», «помоги с вопросами из опросника». Do NOT use when the user only logs that an assessment was received without using or solving its contents — that is a v-update task changing only the receipt in the already-known vacancy.
---

# v-handle-assessment

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Process one incoming questionnaire or take-home assignment: extract its requirements verbatim with provenance, keep raw intake separate from any draft output, verify a draft against every stated requirement, and never send, submit, or mutate anything outside the project tree. A separate new job belongs to `v-intake`; nothing is ever sent from here.

Scope: analyse, prepare, or verify the assessment content itself; a bare note that an assessment arrived, with no use of or solving of its contents, belongs to v-update (receipt-only edit in the known vacancy), and v-handle-assessment drafts only on explicit request and never sends anything.

## Runtime prerequisites

1. Read the current `AGENTS.md` at the project root.
2. Verify this session is the isolated project worktree before any write; on failure, stop and report.
3. Resolve the canonical role and profile before writing to `raw/` or `outbox/`. Unknown affiliation: report it, never invent a destination.

## Boundaries

- No external sending, email, or reply without explicit user permission.
- Before authorized writes, reading the job's instruction file or downloading a user-supplied public document is a permitted evidence fetch — not a test submission.

## Steps

1. Preserve the source (message, file, or URL) under the resolved `raw/` path; never rewrite it.
2. Extract the deadline with its time zone exactly as written; if the time zone is absent, mark it unspecified instead of guessing. Quote each requirement verbatim.
3. For each requirement, record the evidence found, the preparation steps, and the verification check that proves it is met.
4. Link source to assessed output per §9.3: every assessed value carries a reference to its source passage.
5. If the owner requests a draft or solution, preserve it as a draft in the resolved `outbox/` path. Draft only.

## Validation

- Every written file exists at the resolved path; every §9.3 link resolves to an existing passage.
- Re-check deadline and quotes against the preserved source; fix mismatches before finishing.
- Report the resolved role/profile, files written, draft location, and anything left unknown.

## Caller behavior

- A separate new job belongs to `v-intake`, not here.
- Return any confirmed-send evidence to the user or orchestrator. Recording it requires a separate authorized operation.
