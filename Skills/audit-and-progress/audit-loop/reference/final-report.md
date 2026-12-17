# Final report template — `docs/reports/YYYYMMDD_audit-loop.md`

Produced at the configured round limit or on `--finish`.

````markdown
# Audit Loop — Final Report

## Cycle metadata
- Started / ended: <ISO> / <ISO>
- Rounds: <n>
- Total findings: critical X / medium Y / minor Z
- Closed: ... | Open: ... | Documented (ADR): ...

## Per-round trend
(Plain list, not table — Telegram-friendly)
- R1: <c>c / <m>m / <min>min · stagnation: n/a
- R2: ...
- R5: ...

## Cycle metrics
- median time per finding
- auto / asked / deferred ratio
- top-3 stagnation modules
- top-3 repeated kinds
- Context7 libraries seen

## Why errors didn't end (if applicable)
Stagnation episode analysis and the recorded decision about continuation.

## Review and verification history
- Observed reviewer identities and checked revisions
- Applicable gate results and receipts by round
- Missing coverage and next checks

## Auto-applied decisions for review (manual git revert if needed)
List authorized auto-applied decisions with evidence, fingerprint and commit SHA.
To inspect a possible reversal, set `FINGERPRINT` to the recorded finding fingerprint.
The helper prints a newest-first plan. Obtain separate authorization before executing
any proposed revert.

```bash
python3 "$AUDIT_SKILL_DIR/lib/revert_finding.py" "$FINGERPRINT"
```

## Open issues — Beads creation
After printing the list, the skill prompts:
> Create N Beads issues automatically for these open findings? [y/N]

If yes — execute `bd create` for each open critical/medium with:
- title: short kind summary
- description: finding description + evidence + audit-loop reference
- type: bug, priority: 1 for critical, 2 for medium

If no — print ready-to-paste `bd create` commands instead.

## ADRs created in cycle
- docs/adr/ADR-NNN-*.md — list

## Recommendations
- next steps
- bug patterns worth preventing via lint/hook rules
````
