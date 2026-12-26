---
name: testing
description: >
  Select, write, or assess tests and trace evidence to acceptance criteria for a change. Use
  for regressions, fixtures, mocks, integration checks or interpreting coverage and
  unsupported checks. Use linters for wiring tooling into CI and code-quality for reviewing
  the change as a whole.
---

# Testing

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Use the [Inline procedure: acceptance evidence and verified execution](verification.md) to select checks and report observed results.

Use [local code navigation](../../../shared/code-navigation.md) to locate candidate tests and
callers. Check fixtures, subprocess entry points and dynamic registrations directly.
A graph cannot narrow the required Python test suite.

> Code principles, Testability and DIP included: `../code-quality/principles.md` (KISS and YAGNI first — test code included).

## Three Levels

| Level | What | Where | Dependencies |
|-------|------|-------|--------------|
| Unit | Isolated logic | `tests/unit/` | Mocks |
| Integration | Interactions | `tests/integration/` | Testcontainers |
| E2E | Full scenarios | `tests/e2e/` | Real infrastructure |

## Coverage

Report passed, failed and skipped test counts. Use the project-defined coverage scope and threshold. Identify the measured statements or branches and any unmeasured scope. Record which behavior each selected check verifies, including cases a coverage percentage alone cannot establish.

## Pattern: Arrange-Act-Assert

Each test has three blocks: setup → action → verification.

## Naming

`test_{what}_{scenario}_{result}` — e.g. `test_create_user_duplicate_email_raises_error`

## Key Rules

- Fixtures in `conftest.py` at each level (DRY)
- Factories in `tests/factories.py` (SSoT for test data)
- Mocks — only for external dependencies
- `@pytest.mark.parametrize` for multiple variants
- Testcontainers: PostgreSQL, Redis on session scope

## Must Be Covered

Application Services, Domain Entities, Repositories, API endpoints, validation, exception handler

## Anti-patterns (blocker)

Test without assert | order dependency | external services | too many mocks

Full version: see [reference.md](reference.md)
