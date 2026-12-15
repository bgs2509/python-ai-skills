---
name: v-prioritize
description: >-
  Use when the user asks what to do next in ML_CAREER_2026, who is next, or wants a read-only priority order of confirmed actions; do not use for intake of new job offers, drafting or sending communication, batch skill updates, or any request that writes project state.
---

# v-prioritize

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

## Scope
Produce a read-only, prioritized list of confirmed next actions for ML_CAREER_2026. Answer what to do next, who is next, and in what order, using only verified project records. Do not change project state, send messages, grant or change consent, or modify external accounts.

## Inputs
- The user's prioritization question, including any requested scope, person, date range, or deadline.
- The current ML_CAREER_2026 working tree.
- `AGENTS.md` in that working tree as shared authority for project rules, glossary, master-record locations, and any read-only project tools.

## Context
1. Inspect the current working tree named by the session or user. If more than one plausible tree exists, ask which one; do not guess.
2. Read `AGENTS.md` before interpreting records. It governs project rules and points to the sources of truth; do not duplicate its rules in the answer.
3. Read only the master, task, and event records needed for the question. Prefer a project tool or script named by `AGENTS.md` if it can list or verify records without writing; otherwise read the records directly.
4. For every item, capture the source file path and exact source line. For timed events, capture the exact timecode and source time zone. When converting, also show Europe/Istanbul date and time.
5. Preserve any raw/outbox or source-role separation defined by the project. Do not merge raw notes, drafts, outbox messages, confirmed actions, and tentative events into one status.

## Steps
1. Classify the request: next action, who is next, full priority list, or date or deadline check.
2. Identify candidate items only from records marked confirmed by the project's own status fields or `AGENTS.md` conventions. If status is ambiguous, place the item under needs verification rather than promoting it.
3. Treat tentative events as non-actions. An expired tentative event is not completed, not confirmed pending, and not automatically next; mark it tentative, date passed, completion not confirmed unless a confirmed record says otherwise.
4. Determine owner or actor only from recorded ownership. If the owner is absent or ambiguous, output owner not recorded or owner ambiguous; never infer from names, roles, or recent messages.
5. Order items by project-defined priority rules first. If none exist, order by earliest recorded due date, then recorded blocking or dependency information, then the most recently confirmed record; state the ordering basis.
6. Separate output into confirmed next actions, who is next, and needs verification. Do not include raw or outbox artifacts as actions unless a confirmed record explicitly makes them actionable.
7. Answer directly. Do not write files, create commits, send messages, change consents, or modify accounts. A read-only prioritization request alone changes nothing.

## Outputs
Return a concise list. For each item, include:
- rank;
- confirmed action or status statement;
- owner or actor exactly as recorded;
- date or timecode, with Europe/Istanbul conversion when relevant;
- source file and exact line;
- why it is included or why it needs verification.

Also include a short note when no confirmed next action is found. Do not claim that a dry run, preview, or read-only pass wrote a file, created a commit, sent a message, or changed an account.

## Recovery
- If `AGENTS.md` is missing or unreadable, stop and report the exact path; do not proceed from memory.
- If the working tree is unclear, ask for the intended tree before reading records.
- If sources conflict, list both exact source lines and mark the item needs verification; do not choose silently.
- If the user asks to execute, send, consent, or mutate an account, state that `v-prioritize` is read-only and route to the appropriate write-capable workflow. If a separate explicit file-write task is authorized, use the verified isolated Git worktree required by the project instructions.

## Caller behavior
- Direct execution: complete the request in the current session. Because this function changes no data, the affected project update is completed by returning the verified prioritization list; do not write files or claim a data update.
- When used inside `v-update-all`: this function does not change data. Return no changed sources, no master dependencies, and no open issues created or closed by this function. If the caller requires an open-issue list, report only open issues already verified by the current read. The caller still performs the single final synchronization.
