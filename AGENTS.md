# python-ai-skills

<!-- python-ai-skills: project-v1 -->

project_type: dev

This repository publishes skills for Python development and related workflows. The
[shared instructions](shared/AGENTS.md) govern task selection, approval, and verification.
Public skill entries live at `Skills/<topic>/<name>/SKILL.md`. Each skill's name matches its
directory. Its description defines when to use it, and the
[procedure contracts](docs/skill-contracts.md) define its inputs, effects, and dependencies.

## Repository Checks and Distribution

- Use non-interactive file operations and command options.
- Use `make check-skills` for discovery, procedure contracts, and dependency checks.
  Use the relevant project validator or real consumer for other changes.
- Use `make test` for repository-wide checks. The staged checks are declared in
  [.pre-commit-config.yaml](.pre-commit-config.yaml).
- Record each change under `Unreleased` in [CHANGELOG.md](CHANGELOG.md), following
  the existing Keep a Changelog structure.
- The [installation instructions](README.md#installation) cover preview, previous-release
  evidence, and journal-backed reversal. The installer reconciles symbolic links for a selected
  Codex profile or an explicitly selected Pi profile. Treat changes to an installed profile
  as a separate effect requiring scope and authority.

## Language Standards

Write internal engineering documents in English, including requirements, plans, ADRs,
completion reports, and the changelog. For customer-facing material, use the explicitly requested
audience and language.
For example, write an internal architecture decision in English and a customer requirements
document in Russian when requested. Follow the shared language rules in conversation and code.

## Glossary

- «лог» → **журнал** — файл записей о событиях, например `~/.claude/hook-stats/blocks.jsonl` (источник: подсчёт употреблений, bd python-ai-skills-du5)
- «симлинк» → **символическая ссылка** — файл, указывающий на другой путь; `make install-symlinks` создаёт такие ссылки в профиле Codex (источник: подсчёт употреблений, bd python-ai-skills-du5)
- «подагент», «сабагент» → **субагент** — агент, которого основной агент запускает инструментом `Agent` (источник: подсчёт употреблений, bd python-ai-skills-du5)

<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:970c3bf2 -->
## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/SYNC_CONCEPTS.md for details and anti-patterns.

## Agent Context Profiles

The managed Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **Conservative (default)**: Use `bd` for task tracking. Do not run git commits, git pushes, or Dolt remote sync unless explicitly asked. At handoff, report changed files, validation, and suggested next commands.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same conservative git policy unless active instructions say otherwise.
- **Team-maintainer**: Only when the repository explicitly opts in, agents may close beads, run quality gates, commit, and push as part of session close. A current "do not commit" or "do not push" instruction still wins.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Handle git/sync by active profile**:
   ```bash
   # Conservative/minimal/default: report status and proposed commands; wait for approval.
   git status

   # Team-maintainer opt-in only, unless current instructions forbid it:
   git pull --rebase
   bd dolt push
   git push
   git status
   ```
5. **Hand off** - Summarize changes, validation, issue status, and any blocked sync/commit/push step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block.
- Do not commit or push without clear authority from the active profile or the current user request.
- If a required sync or push is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->

<!-- BEGIN BEADS CODEX SETUP: generated by bd setup codex -->
## Beads Issue Tracker

Use Beads (`bd`) for durable task tracking in repositories that include it. Use the `beads` skill at `.agents/skills/beads/SKILL.md` (project install) or `~/.agents/skills/beads/SKILL.md` (global install) for Beads workflow guidance, then use the `bd` CLI for issue operations.

### Quick Reference

```bash
bd ready                # Find available work
bd show <id>            # View issue details
bd update <id> --claim  # Claim work
bd close <id>           # Complete work
bd prime                # Refresh Beads context
```

### Rules

- Use `bd` for all task tracking; do not create markdown TODO lists.
- Run `bd prime` when Beads context is missing or stale. Codex 0.129.0+ can load Beads context automatically through native hooks; use `/hooks` to inspect or toggle them.
- Keep persistent project memory in Beads via `bd remember`; do not create ad hoc memory files.

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/SYNC_CONCEPTS.md for details and anti-patterns.
<!-- END BEADS CODEX SETUP -->

The managed Beads blocks above are generated. Keep handwritten policy outside their markers
so regeneration preserves it.

## Commit Authority

In this repository, commit authorized work once it is atomic and verified by an observed check.
This rule overrides the generated Conservative default's commit clause only, per the owner's
decision on 2026-08-31. Run the required hooks and correct any failures before committing.
Explicit current restrictions, including read-only and report-only assignments, take precedence.
Follow the [shared push policy](shared/AGENTS.md#git-push-policy) for code. Beads Dolt sync is
permitted at session close within the existing task authority.

## Tracking and Memory

Beads is the authority for durable project state, issue dependencies, and links to commits and
branches. Keep within-session progress in the client if useful, and avoid Markdown task lists
as trackers. Follow the Beads guidance for durable project knowledge. User preferences belong
in the user's authorized memory mechanism.

## Final Project Rule

Confirm the actual files, verification results, tracker state, and Git effects within the task's
authorized scope before reporting completion. Honor any explicit restriction on writes, sync,
integration, or publication when checking the final state.
<!-- python-ai-skills: final-rule-v1 -->
