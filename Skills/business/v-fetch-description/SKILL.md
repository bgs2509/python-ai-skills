---
name: v-fetch-description
description: >-
  Use in ML_CAREER_2026 when the requested deliverable is the complete, verbatim job description for one exact URL. For a request to process or analyze a new job offer, including an offer with only a URL, start with v-intake; it uses v-fetch-description to obtain the full text.
---

# v-fetch-description

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Fetch the complete original description of one vacancy from the exact URL the caller supplies. The canonical role placement is provided by the caller only after the duplicate check; until it is verified, work read-only.

## Context

On invocation, inspect the current `ML_CAREER_2026` working tree and read its `AGENTS.md` — it is the shared authority for project rules, existing fetch/archive software, and file layout. Do not duplicate what it and the project's existing tools already define; use them. Before any write, verify the isolated project worktree.

## Steps

1. Open the exact recruiter URL. Follow normal redirects, then validate the final page against the expected role and requisition; a mismatch is a failure.
2. Handle the full text whether it arrives as HTML, PDF, or DOCX. Save the entire original, unchanged, under `raw/` in the verified worktree, together with the source URL and retrieval date. If the exact copy already exists, reuse it and preserve version history.

## Branches (exhaustive)

- **Full original saved** — including a manually supplied original verified the same way. This is the only success path: proceed to resolve the outstanding questions about the vacancy.
- **Failure** — no access, clipped text, mismatched role, or missing full text: emit exactly «ТРЕВОГА — не получено полное описание вакансии», naming the role, the URL, and the reason, and ask the owner to open the vacancy manually and send the full text or the original file.

## Persistence

Persist §11.2 into the matched master entry; when placement is unresolved, report that instead. Run this skill again on each full update and each subsequent affected update until the full original is on hand. Already-verified facts continue to be processed.

## Limits

- Never invent status files.
- No external sends, no consent requests.
- A direct caller runs the fetch inline now; a find-only or deferred caller records the missing description and defers the fetch.
