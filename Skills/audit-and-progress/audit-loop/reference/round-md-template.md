# Per-round markdown report template — `docs/audit-loop/round-${N}.md`

```markdown
# Audit Loop — Round N

## Accepted review summary
Reviewer identity and pinned revision: <evidence references>
critical: X | medium: Y | minor: Z
stagnation_with_prev: bool

## Authorized auto-applied decisions
### <issue-id> [<fingerprint>]
- decision: <what>
- confidence: <NN%>
- breakdown: context7 +20, principles +20, precedent +20, interfaces +20, reversibility +0
- evidence: <links>
- commit: <sha>

## Asked decisions
### <issue-id> [<fingerprint>]
- options shown: [...]
- user chose: <option>
- rationale: <why>
- commit: <sha>

## Deferred / documented
### <issue-id> [<fingerprint>]
- reason: <why not fix>
- ADR: docs/adr/ADR-NNN-*.md (if created)

## Applicable verification
- Check, current revision, result and evidence
- Independent review coverage and verdict
- Unresolved requirements and next checks

## Context7 docs cited (DRY for next rounds)
- <library>@<version>: <inline excerpt>
```
