---
name: docworkflow
description: >
  Maintain the legacy TASK-NNN documents of an existing task-numbered project.
  Use only when the user explicitly requests docworkflow or the active legacy
  project instructions explicitly direct this pipeline. For new development
  workflows, use the project's current planning or reporting procedures.
---

# Documentation Pipeline

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

> Every implemented task goes through these stages.

Use [Codex Qwen background delegation](../../../claude-home/codex-qwen.md#background-delegation) to format draft documents from approved inputs or summarize completed changes. Resolve the installed skill's symlink before following the link. The calling agent owns requirements, planning, approvals, and commits.

## 7 Stages

```
1. BACKLOG              → docs/backlog/TASK-NNN-*.md (required)
1.5. REQUIREMENTS       → docs/requirements/REQ-NNN-*.md (required)
2. PLANNING (optional)  → docs/plans/PLAN-NNN-*.md
3. ADR (optional)       → docs/adr/ADR-NNN-*.md
4. CHANGELOG            → CHANGELOG.md Unreleased section (required)
5. COMPLETION REPORT    → docs/reports/{date}-{feature}.md (required)
6. COMMIT               → TASK-NNN: <type>: <description> (required)
```

## Traceability

Task ID (TASK-NNN) flows through all artifacts: plan, ADR, report, commit.

## Commit Format

```
TASK-NNN: <type>: <short title>

<Detailed description: what, why, how>

Changes:
- <file>: <what was done>
```

Types: feat, fix, refactor, docs, test, ci, chore.

## Checklist (before committing)

- [ ] Task in backlog (TASK-NNN)
- [ ] Requirements approved by user (REQ-NNN)
- [ ] Plan in docs/plans/ (if applicable)
- [ ] ADR in docs/adr/ (if needed) — if not created automatically, invoke `/adr`
- [ ] Entry in CHANGELOG.md
- [ ] Completion Report in docs/reports/ — if not created automatically, invoke `/report`
- [ ] Documentation language — Russian (commit messages — English)
- [ ] Commit with Task ID

> **Reminder:** create-adr and completion-report may trigger automatically based on context.
> If they did not — invoke them manually before committing.

More details:
- Pipeline: [reference/workflow.md](reference/workflow.md)
- Backlog: [reference/backlog.md](reference/backlog.md)
- Requirements: [reference/requirements.md](reference/requirements.md)
- Planning: [reference/planning.md](reference/planning.md)
- Git: [reference/git-conventions.md](reference/git-conventions.md)
