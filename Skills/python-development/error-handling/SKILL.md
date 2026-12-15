---
name: error-handling
description: >
  Centralized Python error handling (AppException hierarchy, HTTP mapping,
  retry strategies, Fail Fast).
  TRIGGER when: designing an exception hierarchy, error-mapping middleware, HTTP error responses,
  retry/backoff strategy, fail-fast validation at boundaries.
  SKIP when: logging of errors (use logging), HTTP client transport retry config (use http),
  input-validation security rules (use security).
---

# Error Handling

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

> Centralized handling — a single exception handler (SSoT, DRY). Duplicated try/except is a blocker.

## Exception Hierarchy

All in `core/exceptions.py`:

```
AppException (base)
├── DomainError (EntityNotFound, BusinessRuleViolation, InvalidState)
├── InfrastructureError (Database, ExternalService, Cache)
├── ValidationError (InputValidation, SchemaValidation)
├── AuthenticationError
└── AuthorizationError
```

## HTTP Mapping

| Exception | HTTP |
|-----------|------|
| InputValidationError | 400 |
| AuthenticationError | 401 |
| AuthorizationError | 403 |
| EntityNotFoundError | 404 |
| BusinessRuleViolation | 409/422 |
| ExternalServiceError | 502 |
| Unknown | 500 |

## Retry Strategies

| Error | Retry? | Strategy |
|-------|--------|----------|
| 4xx | No | Return immediately |
| 5xx, Timeout, Connection | Yes | Exponential backoff (1→2→4→max 30s), 3-5 attempts, jitter |
| Rate limit (429) | Yes | After Retry-After |

## Rules

- One handler for the entire application (middleware)
- Inherit from `AppException`, not bare `Exception`
- Fail Fast: guard clauses, Pydantic at boundaries
- Stack trace only in dev (DEBUG=True)

## Prohibitions (blocker)

`except: pass` | `except Exception` without logging | try/except in every controller | returning None instead of raising an exception

Full version: see [reference.md](reference.md)
