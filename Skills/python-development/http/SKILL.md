---
name: http
description: >
  Design or repair outbound HTTP transport where timeout, retry, idempotency, or connection
  behavior affects callers. Use error-handling for application exception mapping and
  security for authentication or exposure boundaries.
---

# HTTP Clients

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

> Single base HTTP client (DRY, SSoT). All outgoing calls go through it.

## httpx AsyncClient

- One instance per application lifetime
- Connection pooling
- Specific clients inherit from the base client

## Timeout (required)

| Parameter | Recommendation |
|-----------|---------------|
| connect | 5s |
| read | 30s |
| write | 10s |
| pool | 10s |

No timeout — blocker.

## Retry

Retryable: 5xx, Timeout, Connection error, 429 (after Retry-After).
Non-retryable: 4xx.
Strategy: Exponential backoff + jitter, 3-5 attempts.

## Circuit Breaker

| State | Description |
|-------|-------------|
| Closed | Normal operation |
| Open | Error threshold exceeded → fallback |
| Half-Open | Probe request |

## Centralized Logging (automatic)

service, operation, method, endpoint, duration_ms, status_code, error_type, is_retryable.

Full version: see [reference.md](reference.md)
