# Audit-loop smoke-test fixture

This disposable Python project contains known findings and historical XML examples.
The XML and the `docs/superpowers/.keep` path illustrate the older project layout. They
are historical data and are unnecessary for audit-loop discovery or a valid review.
The pre-commit configuration is fixture data. Run only the locally available project
checks authorized for the experiment.

## Planted findings

1. **`fetch_user`** omits `await` on `client.get(...)` (critical, category `bug`, kind `missing-await`).
2. **`dedupe_emails`** duplicates normalization steps (medium, category `principle`, kind `dry-violation`).
3. **`classify_priority`** places the `score > 100` branch after the broader returning `score > 50` branch (medium, category `bug`, kind `dead-branch`).

## Offline execution tests

From the audit-loop skill directory, run:

```bash
python3 -m pytest -q tests
```

The scripted capture tests create a disposable Git repository with no legacy workflow
directories and run the documented review commands with a local stand-in. They exercise
valid, failed, missing and stale response paths, and dry-run isolation. Lock tests use
real subprocesses. No provider is needed for either check.

For a separately authorized live smoke test, make a disposable copy of this fixture.
Declare `project_type: dev` and the available local baseline checks in its root
instructions. Record a baseline commit and run `/audit-loop --dry-run --max-rounds=1`. Verify findings against the
list above and confirm the accepted report is under `docs/audit-loop/dry-run`. Check
that ordinary state and commits are untouched. For a fix-and-review rehearsal, authorize
the selected fixes and the independent reviewer in the disposable repository.
