# Independent review of one authorized change

Review the frozen change within the supplied authorization. Inspect it read-only.
Use only the supplied tools and run allowed checks in isolation. Record unavailable
checks and their impact on the verdict.

- Change and issue: {FEATURE} ({BD_ID})
- Authorized range and paths: {RANGE}, {FILES}
- Requirements and design: {DISCOVERY}, {DESIGN}
- Approved plan and revision: {PLAN}
- Current phase receipts and their revision-bound coverage: {PHASE_VERDICTS}

The range identifies the approved base and candidate revision. Compare the candidate
with the authorized scope and check the union of the verified phase receipts.
When a receipt is missing, stale or uncertain, inspect the full authorized range.
Always verify overall requirements, cross-phase interactions and edits after earlier
reviews. Report the paths and requirements actually checked against this revision.

## Applicable code principles

{PRINCIPLES}

## Review procedure

{REVIEW_PROCEDURE}

Verify each finding with an exact location and an observed or reproducible failure.
State the concrete scenario, impact, proposed fix and evidence. Label an unverified
observation `HYPOTHESIS` and identify any required evidence it leaves unproven.

## Final answer

For a Markdown consumer, use the headings below and put the verdict on the last line.
Write `none` for an empty section. List each open finding under its severity and each
unproven requirement under **Not proven by tests**. Use `READY` only when all required
evidence is current and the findings and unproven sections are empty. Use
`READY WITH FIXES` when fixes are required and `NOT READY` if a blocker or missing
required evidence prevents acceptance.

```markdown
## Findings
### Critical
none
### Important
none
### Minor
none
## Not proven by tests
none
## Verdict
READY
```

For the bounded offline operation adapter, supply the final findings, unproven
requirements, actual path coverage and a single verdict in the structured review
object required by the adapter. Its `coverage` reports the paths assigned for direct
inspection. Capture the overall requirement and interaction checks in the answer and
independent evidence. Keep verdict tokens out of diagnostics and the answer body.
