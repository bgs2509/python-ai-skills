---
name: security
description: >
  Review or change a concrete trust boundary, input validation, authorization, privacy,
  credentials handling or data exposure. Use linters for scanner setup alone and code-
  quality for a general code review.
---

# Security

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

> Security at all levels — from input to logs. Secrets via environment variables (SSoT).

## Mandatory Rules

| Rule | Details |
|------|---------|
| Secrets only via env vars | No hardcoded passwords, tokens, or API keys |
| .gitignore | .env, *.pem, *.key, credentials.json |
| .env.example without secrets | Only CHANGE_ME placeholders |
| Log sanitization | Automatic masking via structlog |
| Validation at boundaries | Pydantic, Fail Fast |
| Parameterized SQL | SQL injection is a blocker |
| CORS (no `*` in prod) | Explicit list of origins |
| Rate limiting | For public endpoints |
| HTTPS only in prod | Unencrypted traffic is unacceptable |
| Pre-commit hooks | Automatic secret leak detection |

## Review evidence

Keep a review read-only. For each category below record pass, fail, inapplicable
with a reason, or missing evidence. Report the affected path and line, trust
boundary, severity, confidence, impact and a verifiable correction. Mark unknown
coverage explicitly. Preserve any stricter project reporting requirements.

## OWASP Top 10

| # | Vulnerability | Prevention |
|---|--------------|------------|
| 1 | Injection | Parameterized queries, ORM |
| 2 | Broken Auth | bcrypt/argon2, sessions with timeout |
| 3 | Sensitive Data | HTTPS, masking in logs |
| 4 | XXE | Disable external entities |
| 5 | Broken Access | Permission checks, deny by default |
| 6 | Misconfiguration | No default passwords, debug=False |
| 7 | XSS | Escaping, CSP |
| 8 | Insecure Deserialization | Pydantic for validation |
| 9 | Known Vulnerabilities | Dependency updates |
| 10 | Insufficient Logging | Logging security events |

Secrets management (Pydantic Settings, rotation): see [reference/secrets-management.md](reference/secrets-management.md)
Full security rules: see [reference/security.md](reference/security.md)
