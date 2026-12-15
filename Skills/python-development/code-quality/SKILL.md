---
name: code-quality
description: >
  Review code or a diff against stated requirements, behavior, naming, and maintainability.
  Apply during refactoring when code boundaries or compatibility need review. Use testing
  for test design, security for dedicated trust-boundary assessment, and architecture for
  system boundaries.
context: fork
agent: Explore
---

# Code Quality — 17 Principles

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

For reviews, apply the [Inline procedure: review a change](reference/review.md) to the supplied revision and acceptance criteria.

> **SSoT:** the principles are defined only in [principles.md](principles.md) — read it before
> planning, writing or reviewing code. KISS and YAGNI come first; its excess-code check applies
> to every diff and every plan. Do not restate principles in other files.

## Centralization (SSoT + DRY)

| Aspect | Location |
|--------|----------|
| Configuration | `core/config.py` (Pydantic Settings) |
| Logging | `core/logging.py` (structlog) |
| Error handling | `core/exceptions.py` + single handler |
| DI | `api/dependencies.py` |
| Validation | Pydantic schemas at boundaries |

## Where topics are detailed

| Topic | File |
|-------|------|
| Layer architecture (DIP, SoC, SRP) | skill `architecture` (~/.claude/skills/architecture/reference/ddd.md, ~/.claude/skills/architecture/reference/hexagonal.md) |
| Logging | skill `logging` (~/.claude/skills/logging/reference.md) |
| Error handling | skill `error-handling` (~/.claude/skills/error-handling/reference.md) |
| Database | skill `database` (~/.claude/skills/database/reference.md) |
| Naming | [reference/naming.md](reference/naming.md) |
| Code standards (typing, docstrings) | [reference/code-standards.md](reference/code-standards.md) |
| Security | skill `security` (~/.claude/skills/security/reference/security.md) |
| Testability | skill `testing` (~/.claude/skills/testing/reference.md) |
