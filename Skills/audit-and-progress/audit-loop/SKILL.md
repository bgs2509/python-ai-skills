---
name: audit-loop
description: >
  Coordinate bounded rounds of independent, read-only review and authorized fixes in a
  development repository. Validate each final answer against its exact round and Git
  snapshot, detect repeated findings, hold at approval gates, and report open work.
  Use when the user requests an iterative audit after a series of fixes. Skip life
  projects and requests for a single deterministic audit.
argument-hint: "[--max-rounds=5] [--start-round=N] [--finish] [--abort] [--resume] [--dry-run]"
---

# Coordinate an iterative audit

Read the [procedure contract](contract.json), the
[development and approval policy](../../../shared/AGENTS.md#dev-project-workflow-dev-projects-only)
and the [code principles](../../python-development/code-quality/principles.md).
Resolve the skill's symbolic link before following relative links. Run commands from the
audited Git checkout root with the skill directory supplied as an absolute path.
This procedure applies to dev projects with executable verification. A separate independent
reviewer inspects the pinned source. The controller owns acceptance, fixes and user decisions.

## Start and recover

For each revised candidate follow [local code navigation](../../../shared/code-navigation.md) to
recheck affected callers and discard stale snapshots. Keep independent reviewers within
their read-only scope. Never reuse a previous verdict on a different revision.

1. Read the project instructions. Confirm authorized paths, effects, project verification
   commands and actual reviewer capabilities. Identify whether the project requires
   pre-commit even if its configuration or installed hook is missing. When assigning a
   linked worktree, follow the [shared worktree lifecycle](../../../shared/worktree-lifecycle.md).
2. Load `docs/audit-loop/config.toml` when present, with omitted values supplied by the
   [configuration defaults](config.toml.template). Set `AUDIT_PARSER` to the absolute path
   of the [round output parser](lib/codex_parse.py). Before creating a lock, starting
   checks or changing round state for a review, verify the installed prompt version.

   ```bash
   AUDIT_VERSION_ARGS=(prompt-version)
   if [[ "${AUDIT_PREVIEW:-0}" == 1 ]]; then
     AUDIT_VERSION_ARGS+=(--preview)
   fi
   AUDIT_PROMPT_VERSION=$(python3 "$AUDIT_PARSER" "${AUDIT_VERSION_ARGS[@]}") || exit 2
   ```

   Set `AUDIT_PREVIEW=1` only for `--dry-run`. The guard reads the version from the
   shipped [review template](reference/codex-prompt.md). A project config can assert that
   version, and active state must match it. Preserve mismatched config, state and reports.
   Recheck after acquiring the lock before starting checks or changing state. On a
   fresh cycle, record the returned version as `prompt_version`. Authorize a separate
   new cycle before archiving an older one. Historical reports remain readable.
3. Start the checkout lock in a dedicated local process with a retained
   stdin and process handle. Wait for its `ok` line and verify the process stays live before
   modifying state. A concurrent holder exits with status 2. Keep the handle open across
   rounds, checks and approval waits.

   ```bash
   python3 "$AUDIT_SKILL_DIR/lib/lock.py" hold
   ```

   The [lock helper](lib/lock.py) holds an exclusive kernel lock on `docs/audit-loop`.
   Keep that directory in place while the lock is held. On every exit path, close the
   existing handle's stdin, send a newline to that handle, or terminate that owned process.
   Confirm exit. Process termination releases the lock, including after a crash. A lost
   lock pauses state changes until the controller reconciles any interrupted effects.
4. Read the [state schema](reference/state-schema.md). A new cycle starts at round 1. A
   completed round needs both its passing gate and its close record before increasing the
   round number. An incomplete round requires an explicit resume, restart or abort decision.
   `--start-round=N` selects a round only for authorized manual recovery. A reset or deletion
   of a start tag requires separate confirmation. Preserve the checkout on abort.
5. On `--resume`, reconcile the exact prior attempt, actual status and Git snapshot. Wait
   for any owned reviewer still active to terminate before starting a replacement. Before
   the acceptance checkpoint, require a recorded successful exit and matching snapshot to
   revalidate the existing capture. After that checkpoint verify the accepted report and
   already applied commits or receipts, then resume at the next pending finding. Hold on
   unexplained edits, unconfirmed effects or missing evidence.

Before recording an ordinary round's start or creating an authorized recovery tag, pass
the [baseline gate](#step-1-baseline-checks). Use the revision in the new gate receipt as
the round base. Record interruption or abort in state with the last confirmed checkpoint.
On stop, pause, abort, timeout or failure, stop owned reviewer processes, preserve evidence and release the lock.
Report recovery choices with the recorded base revision. Perform rollback only on explicit
authorization. Show step starts, results and failures as they occur. During long steps,
report a heartbeat at the configured interval with elapsed time and a brief sanitized status.

## Round procedure

### Step 1. Baseline checks

Use `AUDIT_DIR=docs/audit-loop` or `AUDIT_DIR=docs/audit-loop/dry-run` as appropriate.
Set `AUDIT_CHECK_COMMAND` to a nonempty Bash array containing the actual project verification
command and its arguments. Pre-commit is required by default, including when its files
have gone missing. Set `AUDIT_PRE_COMMIT_REQUIRED=0` only after verifying that the project
uses a different mandatory gate and that the array invokes it. Set `AUDIT_CHECK_PHASE=baseline`
for preflight. The [check runner](lib/check_round.sh) detects an adopted `.pre-commit-config.yaml`
and the configured executable Git pre-commit hook. Run `pre-commit run --all-files`
for the configuration and `git hook run pre-commit` for the executable hook. When both
are configured, the runner executes the all-files check first and the Git hook second.
Each records its own status. The runner executes an identical project command once.
An unavailable or failed required check holds the round. The runner also holds when
Git's hook path is ambiguous or the path or executability changes during verification.

```bash
if ! [[ $(declare -p AUDIT_CHECK_COMMAND 2>/dev/null) =~ ^declare\ -[a-z]*a[a-z]*\  ]] ||
   [[ -z "${AUDIT_CHECK_COMMAND[0]-}" ]]; then
  printf '%s\n' 'ERROR: set AUDIT_CHECK_COMMAND to a nonempty project check array' >&2
  exit 2
fi
AUDIT_GATE_RECEIPT=$(bash "$AUDIT_SKILL_DIR/lib/check_round.sh" "$AUDIT_DIR" "$N" \
  "${AUDIT_CHECK_PHASE:-baseline}" "${AUDIT_PRE_COMMIT_REQUIRED:-1}" \
  "${AUDIT_CHECK_COMMAND[@]}") || exit 2
AUDIT_REPORT="$AUDIT_DIR/round-${N}.json"
AUDIT_PREVIOUS_REPORT="$AUDIT_DIR/round-$((N-1)).json"
AUDIT_HOOKS="$AUDIT_GATE_RECEIPT/checks.txt"
```

The runner uses a new private directory on every invocation. It exposes the receipt
only after successful commands and recording their output and status for the checked
revision. Record the path and read its `statuses.tsv` alongside the output. A receipt
from a previous invocation cannot advance the current gate. Keep private captures out
of commits.

### Step 2. Capture the review

Apply the [shared independent-review policy](../../../shared/codex-qwen.md#review-locality-and-approvals)
and the [Inline procedure: review a change](../../python-development/code-quality/reference/review.md).
Choose a reviewer using eligible coordinates from the [model registry](../../../shared/model-registry.json).
For native Codex, record the attempt to select a different model from the planner and
any observed outcome. Apply strict identity checks to offline adapters. Hold if required
read-only tools or authorized locality cannot be verified. An audit
request supplies no additional authority for source disclosure or network tools.

Prepare a private directory before each attempt. Compare the snapshot revision to the
current baseline receipt before launching. If the revision changed, rerun the gate.
Preserve the path, snapshot, requested reviewer, available model and effort observations,
and status in the checkpoint. Mark missing observations as unknown. Reuse the round's
original hard deadline.

```bash
SNAPSHOT=$(python3 "$AUDIT_PARSER" snapshot) || exit 2
AUDIT_REVISION=$(jq -er '.revision' <<<"$SNAPSHOT") || exit 2
AUDIT_TREE=$(jq -er '.tree' <<<"$SNAPSHOT") || exit 2
IFS= read -r AUDIT_CHECK_REVISION < "$AUDIT_GATE_RECEIPT/revision" || exit 2
if [[ "$AUDIT_REVISION" != "$AUDIT_CHECK_REVISION" ]]; then
  printf '%s\n' 'ERROR: the snapshot does not match the baseline checks' >&2
  exit 2
fi
AUDIT_ATTEMPT=$(mktemp -d "$AUDIT_DIR/.round-${N}-XXXXXX") || exit 2
```

Populate `PROMPT` from the [review task template](reference/codex-prompt.md) with scoped
project inputs and the snapshot. Use an authorized read-only transport that exposes the
reviewer's final answer, diagnostics, owned process handle and actual exit status separately.
For the Codex CLI transport, set `CODEX_MODEL_ARGS` from the verified route. Launch in a
background process with those capabilities and monitor only sanitized diagnostics.

```bash
codex exec -s read-only --cd "$PWD" "${CODEX_MODEL_ARGS[@]}" \
  -o "$AUDIT_ATTEMPT/final-answer.json" "$PROMPT" \
  > "$AUDIT_ATTEMPT/codex.log" 2>&1
```

For any equivalent authorized transport, use these same capture paths and validation. Put the
single complete review document in `final-answer.json`. A process that fails or whose status
cannot be established stops the round even when there is a captured file.

### Step 3. Validate the final answer

With a confirmed zero exit, validate the dedicated final-answer file. The parser verifies
its schema, expected round, launched commit and tree, and current tracked checkout. Findings
must cite files in the pinned Git tree. The controller writes round artifacts under
`docs/audit-loop` and keeps private captures out of commits.

```bash
python3 "$AUDIT_PARSER" accept "$AUDIT_ATTEMPT/final-answer.json" "$AUDIT_REPORT" \
  --round "$N" --revision "$AUDIT_REVISION" --tree "$AUDIT_TREE"
```

Acceptance atomically writes the report with stable fingerprints. Record this checkpoint
only after successful validation. A missing, incomplete, malformed or stale answer
preserves the prior report and stops the round. Retain the diagnostic log, exit status and
reason. Resume only on new evidence or one fresh correction attempt explicitly requested by
the user within the remaining round budget. Use a new capture directory for that attempt.

### Step 4. Check for stagnation

Set `AUDIT_STAGNATION` to the [stagnation check](lib/stagnation.py) and
`STAGNATION_THRESHOLD` from the project configuration or defaults. Compare the accepted
report against the previous accepted report from the same directory.

```bash
if (( N > 1 )); then
  python3 "$AUDIT_STAGNATION" "$AUDIT_REPORT" "$AUDIT_PREVIOUS_REPORT" "$STAGNATION_THRESHOLD"
else
  python3 "$AUDIT_STAGNATION" "$AUDIT_REPORT"
fi
```

Report counts by severity and repeated findings. In ordinary mode, persist
`stagnation_with_prev`. When true, record the repeated findings, root-cause hypotheses,
evidence explaining why earlier fixes did not close them, and possible alternatives in
`stagnation_reasoning`. Ask the user whether to continue, finish or abort before proceeding.
Record the decision. Include the evidence in the final report.

### Step 5. Verify, triage and address findings

Process critical, medium and minor findings in that order. Examine the actual cited
location, reproduce defects where applicable, and name each concrete impact and next check.
Use the [one-change workflow](../../development-workflows/do-feature/SKILL.md) for task-level
selection, workflow gates and independent acceptance of individual fixes. Use the
[Inline procedure: verified execution](../../python-development/testing/verification.md#verify-execution)
for the current change and required receipts. Open questions and unsupported claims stay open
until verified. A finding is evidence for choosing work. Authority to change code follows
the project's workflow and the user's scope.

1. Before scoring a finding, use the [per-fingerprint budget](lib/budget.py) against the
   cycle state. Set `FINGERPRINT` to the accepted finding's fingerprint and
   `FINGERPRINT_LIMIT` to the configured per-fingerprint round limit.

   ```bash
   python3 "$AUDIT_SKILL_DIR/lib/budget.py" "$FINGERPRINT" "$FINGERPRINT_LIMIT"
   ```

   If over budget, defer the finding and record its appearances and next check.
   Include it in final triage.
2. Score up to 20 points each for verified guidance on the library API (or evidence the API
   is unaffected), the code principles, project precedent, verified interfaces and
   architecture documentation, and reversibility. Subtract 10 points per disputed factor
   and apply the signed category adjustment recorded in state. For applicable library
   decisions confirm current
   documentation on first contact, version change, library error, or when relying on
   the API for an auto-apply recommendation. Keep its references in the round report.
   Apply the configured ceiling for applicable library changes without that evidence.
   Require at least three supported factors with concrete references.
3. At or above the configured confidence threshold, recommend auto-apply only where the
   scope and the governing risk and evidence matrix actually authorize it. Present a
   bounded change preview before a commit. Queue lower-confidence and unapproved actions,
   and batch decisions when possible. Obtain actual user approval for every interactive
   gate and scope change. No confidence score grants gate approval.
4. Run the required targeted and project checks for each authorized fix. Update affected
   project-owned interfaces, architecture and verification documentation and run their
   configured consumers. Verify the changed paths and revision before advancing.
   Record the evidence, review verdict and commit or verification receipt. A fix with a
   missing or conditional independent verdict remains open until the required new checks
   and review pass. When a prior auto-applied finding repeats, record a 20-point penalty
   for its category for the rest of the cycle.

Before each attempt or finding, check elapsed time against the configured soft and hard
limits. Report the soft warning. At the hard limit, stop the owned process, checkpoint
the interruption and release the lock. Resume only under the recovery rules.

### Step 6. Close the round

Write the [round Markdown report](reference/round-md-template.md) with rationale for every
finding and the actual check outcomes. Run the [same gate](#step-1-baseline-checks)
again with `AUDIT_CHECK_PHASE=close` after the round's changes. Record the new receipt
for the revision being closed, including the adopted pre-commit result. A failed gate,
uncovered requirement or missing required independent review holds advancement. Verify documentation updates when
required by project rules. Record `completed_at` after the gate passes. Keep a verified
close record with the current revision, including the round-close commit when authorized.
Use the [round summary](reference/round-summary.md) to report progress before the next round.

## Finish, abort or preview

- At the configured maximum or `--finish`, write the [final report](reference/final-report.md)
  with current verification, unresolved findings, stagnation and applied change receipts.
  If closing early, state any pending checks. Report the local path and release the lock.
  Follow repository policy for local commits. Each applied finding may be committed
  atomically within scope. The [reversal helper](lib/revert_finding.py) prints a proposed
  revert plan from historical state. Request opt-in before opening Beads issues for
  remaining findings. A request to audit does not authorize push.
- `--abort` records the abort and exits after owned process and lock cleanup. Recover or
  roll back only with the separately approved operation.
- `--dry-run` performs baseline checks, review capture, validation and stagnation in
  `docs/audit-loop/dry-run`. Use the same checkout lock while those checks are active.
  Use read-only baseline checks or run checks with file effects in an authorized isolated
  checkout. Record checks that cannot run within preview authority. Write no ordinary cycle
  state, fixes, tags, commits or tracker changes. Report the resulting preview path.

Use the [synthetic smoke-test fixture](test/fixture/README.md) for reproduction. The offline
execution tests exercise the documented capture steps with a local reviewer stand-in.
