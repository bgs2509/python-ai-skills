# Acceptance evidence and verified execution

## Map acceptance criteria

1. Take the approved criteria, known compatibility requirements, applicable authority and actual project validation targets. Assign a stable criterion identifier or keep its original identifier if supplied.
2. For each criterion, record the relevant test or observation, the expected behavior and the relevant revision. Include failure or recovery cases when material. Use the narrowest test that verifies the behavior and add boundary coverage where the change can break existing callers.
3. Keep planned, passed, failed and unavailable evidence distinct. The required result for each criterion includes the verification command or inspection procedure, observed result, and outstanding gap. A claim of completion without an observed result is pending evidence.

## Verify execution

1. Confirm the working revision, allowed writes and any required starting state. For a reproduced defect or when the project requires test-first work, observe the relevant test fail for the intended reason before applying the fix. Follow the project policy for other changes.
2. Apply the authorized step within its scope. Inspect affected interfaces, run the focused check, then run each applicable project gate. Capture exact commands, outputs and exit statuses. On interruption, inspect current effects and rerun only the unverified or invalidated checks.
3. Return affected paths, revision, observed results tied to criteria, and outstanding items. A failed gate, unapproved deviation or missing capability returns a hold. The coordinator independently verifies required evidence before advancing, merging or reporting completion.
