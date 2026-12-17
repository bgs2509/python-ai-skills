# State schema — `docs/audit-loop/state.json`

Versioned in git. SSoT for the cycle.

```json
{
  "schema_version": 1,
  "prompt_version": 4,
  "started_at": "2026-04-30T12:00:00",
  "ended_at": null,
  "aborted": false,
  "max_rounds": 5,
  "current_round": 1,
  "context7_seen_libraries": ["aiogram@3.15.0", "..."],
  "rounds": [
    {
      "n": 1,
      "started_at": "ISO8601",
      "completed_at": "ISO8601 or null",
      "aborted_at": "ISO8601 or null",
      "interrupted_at": "ISO8601 or null",
      "git_tag_start": "audit-loop/R1/start",
      "codex_report": "docs/audit-loop/round-1.json",
      "codex_revision": "captured Git commit object ID",
      "codex_tree": "captured Git tree object ID",
      "codex_answer": "docs/audit-loop/.round-1-XXXXXX/final-answer.json",
      "codex_log": "docs/audit-loop/.round-1-XXXXXX/codex.log",
      "codex_exit_code": 0,
      "codex_failure": null,
      "reviewer_identity": {"family": "<family with source>", "source": "<evidence reference>", "catalog_revision": "<revision>"},
      "decisions_report": "docs/audit-loop/round-1.md",
      "codex_summary": {"critical": 8, "medium": 7, "minor": 5},
      "auto_applied": [
        {
          "issue_id": "fnd-1",
          "fingerprint": "8-char-sha1",
          "module_id": "M-PREPROC",
          "category": "bug",
          "kind": "missing-await",
          "confidence": 80,
          "breakdown": {"context7": 20, "principles": 20, "precedent": 20, "interfaces": 20, "reversibility": 0},
          "evidence_links": ["src/foo.py:42", "https://..."],
          "commit_sha": "abc1234",
          "applied_at": "ISO8601"
        }
      ],
      "asked": [
        {"issue_id": "fnd-12", "fingerprint": "...", "confidence": 55,
         "qa_question": "...", "qa_options": ["...", "..."],
         "qa_user_choice": "...", "qa_rationale": "...", "commit_sha": "..."}
      ],
      "deferred": [
        {"issue_id": "fnd-9", "fingerprint": "...", "adr": "docs/adr/ADR-NNN-*.md"}
      ],
      "still_open": [{"issue_id": "fnd-3", "fingerprint": "..."}],
      "stagnation_with_prev": false,
      "stagnation_reasoning": null,
      "category_penalties": {"bug": 0, "principle": -20},
      "hooks": {"pre_commit": "pass", "project_checks": "pass"},
      "duration_seconds": 442
    }
  ]
}
```

**Invariants:**
- `fingerprint = sha1(module_id|category|kind)[:8]` — canonical issue identity across rounds.
- A finished round has exactly one of `completed_at` and `aborted_at`. An interrupted round
  records `interrupted_at` and its last confirmed checkpoint until it is resumed or closed.
- Freeze `prompt_version` on the first round from the installed review template's version
  guard. An existing `[prompt].codex_prompt_version` config key is an assertion only.
  A mismatch holds the active cycle and preserves its history.
- For native Codex reviews, use the requested family in `reviewer_identity` and identify
  the launch request as its source when actual identity is unavailable. Use `unknown`
  for missing values. Follow the [shared review policy](../../../../shared/codex-qwen.md#review-locality-and-approvals)
  and keep any observed reroute distinct from the requested model.
- `codex_report` marks an accepted answer. Create that checkpoint only after the final-answer
  capture and snapshot validation succeed. Record the attempt's revision, tree, answer and log
  paths and exit code before advancing. Preserve a failed attempt and its failure reason for
  recovery. Keep private capture files out of round commits.
- Historical entries remain readable with their original fields. `claude_decisions` was the
  decisions-report path. `breakdown.graph`, `hooks.grace_refresh` and `hooks.grace_lint` were
  observations of project-specific GRACE checks. They describe finished historical rounds.
  Older entries can lack capture or reviewer identity fields. They cannot establish current
  independent review or validate a new answer.
