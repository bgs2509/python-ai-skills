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
Include the affected file and line, the observation that supports the finding, its
concrete impact, and the next check that would verify a fix. Include the proposed
fix in that check when you can identify one. Label an unverified observation `HYPOTHESIS` and name the required evidence it leaves unproven.

## Final answer

For a Markdown consumer, use the headings below and put the verdict on the last line.
Write `none` for an empty section. List each open finding under its severity as a
single bullet and each unproven requirement under **Not proven by tests**. Use the same
finding text in the structured `findings` array, without the Markdown bullet prefix.

```text
src/file.py:42 | Evidence: check reproduces the failure | Impact: startup fails | Next check: rerun the startup test after the fix
```

- `READY` requires current evidence and empty findings and unproven sections.
- `READY WITH FIXES` requires at least one finding in the format above. Each listed
  check must verify the corresponding fix against a new candidate revision before
  the reviewer can return `READY`.
- `NOT READY` records blocking findings or missing required evidence. Preserve the
  findings and identify the checks that are required for reconsideration.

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
<verdict>
```

For the bounded offline operation adapter, supply the final findings, unproven
requirements, actual path coverage and a single verdict in the structured review
object required by the adapter. Its `coverage` reports the paths assigned for direct
inspection. Capture the overall requirement and interaction checks in the answer and
independent evidence. Declare the verdict only in the structured `verdict` field.
For Markdown, declare it only on the line under **Verdict**. Put diagnostics in
the separate diagnostic channel.
