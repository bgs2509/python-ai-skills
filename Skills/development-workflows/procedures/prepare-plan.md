# Prepare a change plan

**Inputs** include the approved requirements, selected design, known interfaces, existing behavior, allowed write paths, and applicable verification gates. The caller supplies the current revision and authority.

1. List the changed behavior and the compatible behavior that needs evidence. Use the [Inline procedure: acceptance evidence](../../python-development/testing/verification.md#map-acceptance-criteria) to associate every criterion with a check.
2. State ordered implementation steps and dependencies. For each step, identify intended files or boundaries, changes to behavior, the verification command or observation, expected evidence, and any gate or recovery action. Include only snippets necessary to clarify an interface or a critical check. Keep complete source in its implementation files.
3. Divide work at verifiable boundaries. Record dependency order and overlapping writable paths before choosing concurrency. Keep assumptions and unverified tools visible. When a capability or design assumption changes, return the affected step to the coordinator.

**Output** is a plan that a worker can execute from the pinned revision and scoped inputs, plus an explicit list of decisions and checks still pending. Plan preparation grants no authority to implement a proposed change.
