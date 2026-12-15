---
name: v-research
description: >-
  Use when researching one target vacancy in ML_CAREER_2026: company identity, role details, working conditions, compensation, or employer reputation from trustworthy sources with dates. Do not use for ingesting a new offer into the master (use v-intake), for general market research, or for running the full synchronized project update (use v-update-all). Supports read-only preparation mode where no files are written and no messages are sent.
---

# V-Research

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Narrow company, role, and conditions research for one target vacancy in ML_CAREER_2026. Collect evidence from trustworthy sources, preserve exact citations and ownership, and keep raw evidence separate from outbox content.

## Scope

Use for:

- Company identity, ownership, products, location, reputation, or recent public facts.
- Role duties, team, seniority, technology, reporting line, interview process, or contracts.
- Working conditions: schedule, remote/hybrid policy, compensation structure, benefits, probation, and legal employment form.
- Read-only preparation for later synchronized vacancy-master updates.

Do not use for:

- Ingesting a new offer or recruiter message into the master. That belongs to `v-intake`.
- General labor-market analysis unrelated to the target vacancy.
- Full project synchronization. That belongs to `v-update-all`.

## Inputs

Required:

1. Target vacancy: stable ID, master path, or exact vacancy title plus employer.
2. Research question or fields to verify.

Read-only by default. Write a dated research artifact only when that action is requested.

Useful when available:

- Vacancy URL, employer domain, job description, recruiter message, offer terms.
- Existing notes, candidate questions, or claims that need verification.
- Required citation format from the project.

If the target vacancy is ambiguous, stop and ask. Do not research a guessed vacancy.

## Context

On invocation:

1. Inspect the current ML_CAREER_2026 working tree.
2. Read its `AGENTS.md` as shared authority for project rules, paths, terminology, and existing software.
3. Follow existing project tooling and conventions instead of restating or duplicating them.
4. For any file write, use the verified isolated Git worktree for ML_CAREER_2026. Confirm the worktree path and branch before writing.
5. In `read-only` mode, inspect only; do not write files or claim that a dry run wrote files.

## Research rules

1. Prefer primary and official sources: employer website, official career page, regulator/company registry, filed reports, official job posting, and direct employer statements.
2. Use secondary sources only for context or cross-checks, and label them as secondary.
3. Record publication date, update date, and access date when available.
4. Keep exact source lines, URLs, timecodes, document names, and ownership attribution for every cited fact.
5. Never mix an employer-provided figure with a market estimate. Label each value by source type:
   - `employer figure`
   - `market estimate`
   - `regulatory figure`
   - `candidate report`
6. Do not fabricate missing compensation, benefits, legal status, or company facts. If evidence is unavailable, state the gap.
7. Treat conflicting sources as unresolved. Report both values, their dates, and their source types.
8. Preserve raw/outbox role separation. Research notes and evidence belong in raw or research artifacts; do not place unsent text into outbox unless the project explicitly defines that artifact as an outbox draft.

## Procedure

1. Identify the target vacancy and load only the relevant project context.
2. Classify the request into company, role, conditions, compensation, reputation, or a combination.
3. List claims to verify and mark each as confirmed, conflicting, or unresolved.
4. Search trustworthy sources first, then cross-check with secondary sources when needed.
5. Extract exact evidence: source URL, title, owner, date, relevant line or section, and timecode when the source is audio/video.
6. Keep quoted employer figures and independently sourced market estimates separate. For any requested currency or period conversion, preserve the original figure, units, and basis per AGENTS.md.
7. Write only after verifying the isolated worktree. Follow project rules for file location and naming.
8. In `read-only` mode, return the research plan and findings without writing files or sending messages.

## Outputs

Normal mode writes or updates only the project artifacts allowed by `AGENTS.md`, such as research notes or evidence files. The result must include:

1. Target vacancy identifier.
2. Research scope.
3. Sources used, with dates and source type.
4. Confirmed facts with exact citations.
5. Conflicts or gaps, explicitly labeled.
6. Employer figures and market estimates, kept separate.
7. Raw evidence location.
8. Any master dependencies affected.
9. Open issues that remain.

Read-only mode returns the same information in the response only. It must not write files, send messages, request external consent, or mutate accounts.

## Caller behavior

When used inside `v-update-all` and this function changes data, return:

- Changed sources.
- Master dependencies.
- Open issues.

Then let `v-update-all` perform one final synchronization.

When executed directly, complete the affected project update in the current session, still using the verified isolated worktree and project rules.

## Recovery

- Ambiguous vacancy: ask for the exact target.
- Missing worktree: stop before writing; report the missing verification.
- Untrustworthy source: exclude it from confirmed facts.
- Conflicting salary or conditions: keep both values with dates and source types.
- Paywalled or inaccessible source: mark it unresolved; do not infer the missing fact.

## Boundaries

Do not send external messages, request consent, contact employers, change accounts, or imply that a dry run performed writes or sends. This skill prepares and records research evidence; it does not execute external communication.
