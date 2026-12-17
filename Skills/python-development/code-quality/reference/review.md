# Review a change against evidence

**Inputs** include the candidate revision or range, requirements, authorized scope, applicable principles, and verification already observed. The caller identifies material contributors and any independence requirement.

1. Inspect actual changes and their callers. Trace changed behavior through normal entry points. Check compatibility, failure paths and authority boundaries applicable to the change.
2. Match findings to reproducible evidence, using exact locations or an authorized isolated check. Give the file and line, impact, a concrete failing scenario, confidence with supporting evidence and a corrective action. Keep review read-only. Flag uncertain observations and report tests that could not run. Use the [code principles](../principles.md) for maintainability and scope.
3. List criterion coverage and gaps. Separate blockers from minor findings. Return the review scope, verified findings, missing evidence and a verdict. For independent review, follow the [shared review policy](../../../../shared/codex-qwen.md#review-locality-and-approvals). Keep the verdict pending if the review itself or required checks are incomplete.

The review operation returns evidence. The coordinator decides whether to approve fixes, re-review, or advance.
