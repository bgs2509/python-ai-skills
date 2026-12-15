---
name: v-find-targets
description: >-
  Use when working in ML_CAREER_2026 and the user wants outbound discovery of ML/AI target roles, companies, or contacts to approach — finding new prospects, not handling an incoming offer or following up known ones.
---

# v-find-targets

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Outbound discovery for the ML_CAREER_2026 job search: find candidate roles, companies, and contacts to approach. Handle one incoming offer with v-intake; follow up on existing vacancies with v-prioritize.

## Scope

Outbound discovery only. Produce a ranked findings list of public roles, companies, and named contacts, each with exact sources and selection criteria. Default is read-only: do not draft outreach, do not add vacancy masters, do not modify data.

## Project rules

- On every invocation, inspect the current ML_CAREER_2026 working tree and read its root `AGENTS.md`. It is the shared authority for glossary, file layout, raw/outbox role separation, master-vacancy criteria, contact rules, and worktree conventions. Where this skill and `AGENTS.md` disagree, `AGENTS.md` wins.

## Procedure

1. State the search criteria explicitly: role family, seniority, location/remote, tech stack, industry — and where each candidate came from.
2. Search public sources (job boards, company career pages, professional networks) using the documented query set; record the exact URL and access date for every finding.
3. Compile known prospects: candidates already tracked in the project, plus a contact log entry per prospect (who, when, channel, status).
4. Rank findings against the criteria; each entry carries: role/company, contact if any, source URL, date, match rationale.
5. Deliver the ranked list with dated sources.

## Recording a prospect

Only on explicit user request, and only where project rules specify the storage location; write it in a verified separate worktree.

## Handoff boundaries

- An independently confirmed exact vacancy may be handed to v-intake on request.
- Follow-ups on already-known vacancies go to v-prioritize.
- No external sends. Read-only work needs no extra confirmation.
