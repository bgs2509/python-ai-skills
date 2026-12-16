# AI deep code analysis

Use this checklist for the [semantic review](../SKILL.md#procedure).
Work within the authorized read-only scope and identify the audited Git commit.

## Inputs

1. Read the current run's `.full_audit_tmp/results.jsonl` and relevant excerpts.
2. Use available Sentrux diagnostics for discovery. The CLI receipt
   `excerpts/20-sentrux-rules.txt` is architecture rule evidence when its result
   confirms which project rules it checked. File and import graph diagnostics
   supply observations for source inspection, including test gap hypotheses.
3. Identify the applicable requirements, accepted decisions and interfaces from
   project instructions and supplied scope. Application-owned XML can supply evidence
   of requirements or architecture when the project still maintains it. Record
   missing documents and limits in the inspection coverage.
4. Identify source and tests through the project's actual layout and selected test
   targets. Inspect modules along the behavior described by each requirement.

## Checklist

Record exact committed evidence locations and short observations, the effect of
each verified finding, and a concrete correction or next check. Avoid repeating
findings already recorded by the deterministic checks. Record uncertainty as an
open question with the evidence needed to resolve it.

1. **Requirements and implementation.** Trace user-visible requirements and
   operational limits through implementation paths. Check missing or contradictory
   behavior, including timeouts, retention, throughput and retry limits.
2. **Cross-module behavior.** Trace shared state, duplicated invariants and dependencies
   across actual call sites. Check whether equivalent domain operations agree and whether
   responsibility for writing shared state is explicit.
3. **Architecture drift.** Compare actual module boundaries and dependency directions
   against applicable architecture decisions and rules. Check introduced modules and
   direct access to infrastructure governed by an interface.
4. **Test semantics.** Inspect assertions, mocks and uncovered cases against the
   requirement. Verify that targeted tests exercise the normal entry point and fail
   for the relevant regression. Record untested behavior and failure conditions.
5. **Security and concurrency.** Inspect parameterization, path validation,
   resource lifetime, concurrent state updates, blocking calls in asynchronous
   paths and handling of confidential data. Use the same evidence rules and report
   reproducible impact without exposing confidential contents.
6. **Documentation accuracy.** Check actual commands, file paths and configuration
   against examples and applicable decisions. Trace contradictions to source lines.
7. **Operational hygiene.** Verify required trace information and project conventions
   for constants, configuration and outstanding work wherever they affect operation.

## Visible findings

After the JSON fence, place each finding under its severity heading. Use the same rule
identifier and committed evidence location in the prose and the corresponding object.

```markdown
### Critical
1. **[fr-12-missing-clamp]** Behavior conflict at `src/processor/scorer.py:142`
   - Evidence: the requirement clamps the score to [0,1] and the return expression leaves it unchanged.
   - Impact: the downstream notifier receives invalid negative scores.
   - Next check: verify boundary values through the notifier's normal input path after correcting the return value.
```

## Required machine-readable output

Directly under `## AI deep code analysis` (BEFORE the `### Critical` / `### Middle` / `### Minor` subsections), emit a fenced JSON block exactly like this:

    ```json
    [
      {"file": "src/foo.py", "line": 42, "severity": "critical", "check_id": "ai-spec-conflict", "rule_id": "fr-5-missing", "message": "FR-5 requires retry but code has no retry path"},
      {"file": "src/bar.py", "line": 88, "severity": "middle",   "check_id": "ai-arch-drift",     "rule_id": "layer-leak",    "message": "domain imports infrastructure adapter"}
    ]
    ```

Use one JSON object per finding. The same finding must appear in one text bullet under its severity heading. Put **[rule_id]** and the first evidence location on the bullet's first line. Use a backticked `path:line` or `path:start-end`, with a matching optional integer `end_line` in JSON. Put additional evidence and proposed fixes on indented lines.

Use the `check_id` values in checklist order.

1. `ai-spec-conflict`
2. `ai-logic-conflict`
3. `ai-arch-drift`
4. `ai-test-gap`
5. `ai-security`
6. `ai-doc-drift`
7. `ai-hygiene`

Use a severity from `critical`, `middle`, `minor` or `open`, and the corresponding heading `Critical`, `Middle`, `Minor` or `Open questions`. Avoid duplicate findings at the same evidence coordinates for the same rule.

Keep the report's audited Git commit in its Context or historical Snapshot. Cite regular tracked files in that commit using repository-relative paths and inclusive line numbers starting at one. Use the audited commit when inspecting evidence.

For an explicitly empty result, emit `[]` in the same JSON fence. Follow it with the two lines below. Replace the sample paths with at least three distinct tracked files that were inspected.

```markdown
No findings after full pass through 7 categories.
Modules inspected: src/app.py, docs/design.md, Makefile
```
