---
name: v-check-sources
description: >-
  Use when the session is in ML_CAREER_2026 and the user asks to check or scan NEW Gmail messages or archived mail for a window, to inspect calendars, Kooha, Telegram Desktop exports or local downloads, or to collect new vacancy offers ONLY for review. Produces a candidate list or coverage report WITHOUT processing entries or changing vacancy records; full project data write/update uses v-update-all. Russian sample trigger: «проверь только новые письма и выдай список».
---

# v-check-sources

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).

Read-only verification of source coverage and date boundaries. Run before trusting any scan or dedup result. Never writes to masters, never invents script flags, never touches secrets directly.

Read the current project `AGENTS.md`, especially «Сбор материалов для обновления вакансий».

## Procedure

1. **Last verified boundary.** If none was given, use a documented previous confirmed coverage boundary, then recheck its boundary dates. If there is no verified boundary, state the start of the actual checked range from available evidence; the date of a saved item does not certify coverage.

2. **Enumerate authorized sources separately.** List each source individually: Gmail, calendar, Kooha screen recordings, Telegram Desktop exports, `Desktop/Downloads`, existing `raw/`, and known findings. Check every one; do not assume any is covered by another scan.

3. **Gmail scope.** A scan with `--folders inbox,sent` covers only those two folders. If the run authorizes All Mail, search, or archived-only exports, check them separately. If no approved access to the archive exists, mark the archive **partial** — do not claim full coverage.

4. **Metadata preservation.** Keep labels, evidence links, dates, and attachments for every candidate. De-duplicate by Message-ID for email candidates and by export ID for non-email candidates.

5. **Cross-profile matches.** When reviewing vacancy candidates, apply only the read-only search and chat reporting rules from [Cross-profile overlap alert](../v-intake/SKILL.md#cross-profile-overlap-alert). Include any detailed alert in the caller handoff.

6. **Report.** Per source, state coverage (scanned / partial / inaccessible), the verified date window, and every ambiguous candidate for human decision.

## Collection for the caller

When the authorized task includes retrieval, verify the existing read-only Gmail tool and use its supported export operations. Save temporary source evidence only in the verified isolated worktree; return exact paths and unresolved coverage to `v-update-all`.

- `get --id <id> --out-dir <dir>` — saves one message as `.eml` (both flags required).
- `export --ids-file <file> --out-dir <dir>` — saves many messages as `.eml` (both required); the ids file is plain text, one message id per line.

## Prohibitions

- No writes to any vacancy master or other master file.
- No claim of complete access to any archive not actually scanned.
- No script flags beyond those documented for the tool; if a flag is uncertain, stop and report instead of guessing.
