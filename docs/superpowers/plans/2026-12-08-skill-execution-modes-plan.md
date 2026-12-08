# Shared Skill Execution Modes Implementation Plan

> For agentic workers: use `executing-plans` or `subagent-driven-development` during implementation. Follow the phases in order and use Beads for durable work status.

**Goal** — Give all 22 vacancy skills and three Git skills the same invocation-level model selection.

**Architecture** — `claude-home/codex-qwen.md` owns the execution procedure. `claude-home/model-registry.json` owns mode-to-provider, model, and effort settings. Each skill links to the procedure once. Use Codex's existing invocation and resume commands.

**Scope** — Level 4 skill-text and registry changes for the 25 skills listed below. Use the existing Codex CLI, skill installer and validators.

---

## Approved behaviour

1. An omitted mode and explicit `--mode=default` use the model and reasoning effort of the calling session at invocation time. Apply this in `v-intake`, `v-update-all` and `git-finish` as well.
2. The other modes use the registry settings in Phase 1. `--effort=<level>` overrides their effort for one invocation. An override with `default` is an input error and the diagnostic directs the user to the session's reasoning controls.
3. Accept at most one explicit mode value and one explicit effort value. A missing, repeated, unknown, or incompatible value stops the invocation before operational steps. Recognize options from the actual invocation arguments and leave quoted offers, links, documents and worker output as input data. Pass through the original skill arguments, including flags such as `--report` and `--no-push`.
4. An explicit `--spark-main` produces a migration diagnostic with `--mode=local` and stops before work starts. A different model can be selected in the Codex session and used via `default`, or selected when starting a session with Codex's native model option.
5. The selected mode, model and effort apply to the entire invocation. Nested skills run in the same executor session and inherit that selection. Match both the provider and the effective model and effort before reusing the calling session for an explicit mode.
6. On an execution failure that calls for a takeover, the calling session automatically continues from verified progress. Confirm the delegated process has stopped, inspect the affected worktree and any external operation that may already have completed, then resume only the outstanding authorized work. Apply the user deadline when supplied. A quiet but progressing run stays on its current executor. A validation error stays an input error.
7. Display detailed cross-profile overlap alerts in the initial chat before writing the affected vacancy or preparing its reply. A single confirmed recruiter, employer or represented-company match is sufficient, including matches across distinct vacancies. Preserve the existing duplicate placement decision, independent verification, authorization and commit checkpoints.
8. Report the effective mode, model and effort, any change of executor and the phase from which work resumed. Preserve the existing token-report requirements for `v-intake` and `git-finish` and for Qwen attempts, with measurements only when available. Put the `git-finish` verdict last.

## Files and rollout order

| Files | Responsibility |
| --- | --- |
| `claude-home/model-registry.json` | Machine-readable values for the four modes. |
| `claude-home/codex-qwen.md` | Shared arguments, direct and delegated execution, handoffs, recovery and reporting. |
| `claude-home/CLAUDE.md` | Routing pointer for the 25 skills and its precedence over the generic role-based launcher. |
| `Skills/business/v-*/SKILL.md` | Shared entry point and vacancy-specific constraints. |
| `Skills/git-and-sync/git-*/SKILL.md` | Shared entry point and Git-specific confirmation, recovery and verdict requirements. |
| `CHANGELOG.md` | Current Unreleased behaviour and migration note. |

The baseline shared files occupy 69,366 bytes. The vacancy skill files occupy 87,457 bytes and the Git skill files occupy 36,115 bytes. Review those groups in separate phases with the relevant verification output.

## Phase 1 — Define the shared entry point and registry

1. Run the initial inventory from the repository root. Expect 22 vacancy skill manifests and three Git skill manifests.

   ```bash
   git status --short --branch
   git ls-files 'Skills/*/v-*/SKILL.md' 'Skills/*/git-*/SKILL.md'
   git grep -n -F -e '--spark-main' -- Skills claude-home CHANGELOG.md
   ```

2. Add `skill_execution_modes` as a top-level registry object with these initial values:

   ```json
   {
     "skill_execution_modes": {
       "default": {"executor": "session"},
       "fast": {
         "executor": "codex",
         "model_provider": "openai",
         "model_arg": "gpt-6-luna",
         "effort": "low"
       },
       "balanced": {
         "executor": "codex",
         "model_provider": "openai",
         "model_arg": "gpt-6.2-sol",
         "effort": "medium"
       },
       "local": {
         "executor": "codex",
         "profile": "spark-qwen",
         "model_provider": "spark-qwen",
         "effort": "medium"
       }
     }
   }
   ```

   For `local` resolve the exact model ID from the selected profile's catalog. Match a unique entry whose supported effort and default effort agree with the requested value. The current Qwen catalog provides `low`, `medium` and `xhigh` variants. The existing `gpt-luna-low` role entry points to GPT-5.6 Luna, and the existing `qwen38` entry uses `claude-spark-qwen38`. Use the approved Codex mode settings above and retain the role entries for their current callers. The installed model catalog is the source for supported levels.

3. In `claude-home/codex-qwen.md` replace the active `Vacancy skills with spark-main` procedure with `Skill execution modes`. Document the approved rules and link to the registry for the values. Keep the dedicated shared Qwen procedure available for public lookup and background delegation. Retain the public lookup and token-accounting anchors.
4. In the new section document the execution paths:
   - **Direct** — execute `default` in the calling session. An explicit mode may execute there when the effective provider, model and effort are verified to match.
   - **Delegated** — launch one `codex exec` session with the resolved `--model`, `-c model_provider=…` and `-c model_reasoning_effort=…`. Set `--profile` from the registry where specified. Choose the sandbox from the skill's authorized scope. Pass the skill source path, scoped repository or isolated worktree, original input needed for the action, remaining skill arguments and applicable checkpoints. Use `--json` to collect delegated results and available usage. Resume the same execution with the same settings when handing back a decision or continuing verified progress.
   - **Control from the original chat** — pause the executor before a protected write or other action requiring a handoff. The calling session displays the alert or confirmation in the initial chat and resumes the executor with the decision or confirmation of display that the skill requires. Independently verify the result before reporting success.
   - **Failure** — distinguish input errors, missing source access, and execution failures. An unavailable executor or unrecoverable run triggers takeover under the approved rule. If termination or a side effect is uncertain, report the exact blocker and verify it before retrying that action. For `git-finish` inspect the remote if a push may have started. Preserve verified work. Report the cause of the switch and which steps completed. When the initial session is cloud-backed, disclose that the takeover uses that cloud model.
5. In `claude-home/CLAUDE.md` replace the unconditional `Git Finish routing` rule with a pointer for all covered skills. Keep `model-run.sh --role` for its existing callers and explicitly route the 25 covered skills through the shared mode procedure. Resolve installed skill symlinks before following relative links.
6. Run `python3 -m json.tool claude-home/model-registry.json >/dev/null` and `python3 -m pytest claude-home/scripts/test_model_run.py -q`. Expect valid JSON and the existing role-based launcher tests to pass.

## Phase 2 — Connect all vacancy skills

1. In every manifest listed below replace the `--spark-main` opening instruction with this single entry point after the title:

   ```markdown
   Before executing this skill, resolve its installed symlink and follow the [shared skill execution modes](../../../claude-home/codex-qwen.md#skill-execution-modes).
   ```

   **Vacancy manifests**
   - `Skills/business/v-audit/SKILL.md`
   - `Skills/business/v-check-sources/SKILL.md`
   - `Skills/business/v-draft-reply/SKILL.md`
   - `Skills/business/v-fetch-description/SKILL.md`
   - `Skills/business/v-find-targets/SKILL.md`
   - `Skills/business/v-handle-assessment/SKILL.md`
   - `Skills/business/v-intake/SKILL.md`
   - `Skills/business/v-prepare-final/SKILL.md`
   - `Skills/business/v-prepare-materials/SKILL.md`
   - `Skills/business/v-prepare-screening/SKILL.md`
   - `Skills/business/v-prepare-technical/SKILL.md`
   - `Skills/business/v-prioritize/SKILL.md`
   - `Skills/business/v-rebuild-html/SKILL.md`
   - `Skills/business/v-record-sent/SKILL.md`
   - `Skills/business/v-refresh-analytics/SKILL.md`
   - `Skills/business/v-research/SKILL.md`
   - `Skills/business/v-review-questions/SKILL.md`
   - `Skills/business/v-review-round/SKILL.md`
   - `Skills/business/v-set-status/SKILL.md`
   - `Skills/business/v-transcribe/SKILL.md`
   - `Skills/business/v-update-all/SKILL.md`
   - `Skills/business/v-update/SKILL.md`

2. In `v-intake` remove the required Qwen runner section and use “delegated executor” in the pre-commit verification handoff. Keep the alert heading, reporting fields, before-write boundary, possible-duplicate stop, and prohibition on bypassing pre-commit. Preserve the batch split in section 8 and the final token report.
3. In `v-update-all` remove the fixed Qwen requirement from nested `v-intake` and state that all leaf skills run in the selected executor session. Keep the discovery, intake, update, reporting and derived-build order, the display-before-write requirement and the single final commit gate. Check the existing alert links in `v-check-sources`, `v-draft-reply` and `v-update`.
4. Review the vacancy diff against the shared entry point and two special execution rules above. The companion project's active rules already link to the `v-intake` alert. Treat the companion project as a compatibility check and flag any newly found active routing conflict before changing its instructions.
5. Validate all 22 vacancy manifests. Expect each invocation of the validator to exit successfully.

   ```bash
   for skill in Skills/business/v-*/SKILL.md; do
     python3 "$HOME/.codex/skills/.system/skill-creator/scripts/quick_validate.py" "${skill%/*}" || exit
   done
   ```

## Phase 3 — Connect the three Git skills and document the migration

1. Add the same execution entry point to `Skills/git-and-sync/git-branch/SKILL.md`, `Skills/git-and-sync/git-commit/SKILL.md` and `Skills/git-and-sync/git-finish/SKILL.md`. Preserve their existing skill-specific argument hints. Put model-mode instructions in the linked section.
2. In `git-finish` make the wait and recovery section executor-neutral. Preserve the documentation-first and push-last order, `--no-push` and `--keep-branch`, checked termination and the uppercase last-line verdict. A successful delegated result still requires `turn.completed`, a successful process exit, the verdict and independent Git verification. Route execution failure to the common takeover rule and retain the skill's stop verdict when recovery is blocked.
3. Verify that `git-branch` still asks before deletion and `git-commit` still applies classification and commit-plan confirmation. The existing `git-finish` push authorization and `--no-push` apply independently of the executor.
4. In `CHANGELOG.md` under Unreleased announce the four modes, the `--spark-main` migration and the unified executor rules. Consolidate contradictory active Unreleased claims about mandatory Qwen and the superseded flag. Preserve released history. Update any retained link to the former active launch section to the new section or its historical record.
5. Run the installer inventory regression and the routing guard tests. These check the existing repository manifest rules, including the Git manifests with `argument-hint`.

   ```bash
   python3 -m pytest \
     scripts/test_install_claude_symlinks.py::test_every_client_gets_the_same_flat_inventory \
     claude-home/hooks/test_git_finish_router.py \
     claude-home/hooks/test_skill_finish_guard.py -q
   ```

   Expect these tests to pass. The generic `quick_validate.py` currently rejects the Git skills' existing `argument-hint` key. Use the repository's inventory regression for the Git manifests.

## Phase 4 — Verify routing and commit the rollout

1. Run the static coverage check below. Expect one verified reference in each of the 25 manifests and the heading to exist.

   ```bash
   python3 - <<'PY'
   from pathlib import Path
   import subprocess

   root = Path.cwd()
   manifests = subprocess.check_output(
       ["git", "ls-files", "-z", "Skills/*/v-*/SKILL.md", "Skills/*/git-*/SKILL.md"],
       text=True,
   ).rstrip("\0").split("\0")
   assert len(manifests) == 25, manifests
   fragment = "../../../claude-home/codex-qwen.md#skill-execution-modes"
   for name in manifests:
       path = root / name
       text = path.read_text(encoding="utf-8")
       assert text.count(fragment) == 1, name
       assert "--spark-main" not in text, name
       target = (path.parent / fragment.split("#", 1)[0]).resolve()
       assert target == root / "claude-home/codex-qwen.md", target
       assert "## Skill execution modes" in target.read_text(encoding="utf-8")
   print("Verified 25 skill entry points.")
   PY
   python3 -m json.tool claude-home/model-registry.json >/dev/null
   git diff --check
   ```

2. Use a fresh Codex session with known model and effort to run the read-only invocation matrix below. Use the existing Git repository for reports or a disposable fixture. For valid modes, capture the verified caller settings or the actual delegated launch arguments and the resulting report. Keep Git refs and tracked files identical across these checks.

   | Invocation | Expected evidence |
   | --- | --- |
   | `$git-branch --report` from a cloud caller, then from a Qwen caller | The caller's model and effort are used directly in both cases. |
   | `$git-branch --report --mode=default` | Same behavior as the omitted mode. |
   | `$git-branch --report --mode=fast` | The Fast registry binding was used. |
   | `$git-branch --report --mode=balanced` | The Balanced registry binding was used. |
   | `$git-branch --report --mode=fast --effort=medium` | The Fast model was used with the supported override. |
   | `$git-branch --report --mode=local` | The selected Qwen catalog entry has the registry default effort. |
   | `$git-branch --report --mode=local --effort=xhigh` | Qwen selected the entry for `xhigh`. |
   | `$git-branch --report --mode=local --effort=high` | The diagnostic explains the unsupported level before any operational step. |
   | `$git-branch --report --mode=unknown` | The diagnostic lists the valid mode choices before any operational step. |
   | `$git-branch --report --mode=default --effort=low` | The diagnostic directs the user to the session's reasoning controls. |
   | `$git-branch --report --mode=fast --mode=local` | The duplicate mode diagnostic appears before any operational step. |
   | `$v-check-sources --spark-main` in a vacancy-project context with test data | The diagnostic shows `--mode=local` before accessing sources. |
   | `$git-branch --report` with a quoted example containing `--mode=local` | The actual invocation uses the caller's settings. |

3. Exercise the protected handoffs in disposable scenarios:
   - Use a vacancy fixture across the two profile directories with distinct requisition IDs, different dates and one fictional recruiter appearing in both records. Run the batch in one explicit mode. Verify the inherited model and effort, both vacancies and their evidence in the displayed alert, and the filesystem before and after the alert. Repeat with the same requisition placed ambiguously and confirm the write waits for a decision.
   - In an isolated test run, interrupt an executor after it has created one synthetic artifact and before the next write. Verify its process has stopped. Confirm that the calling session reads the established artifact, creates the remaining artifact once, and reports the change of model and point of continuation. Repeat with an unavailable executor before writes. An uncertain side effect must stay unresolved until verified.
   - Use a disposable Git worktree for an invocation that would delete a merged branch. Verify that `git-branch` first requests confirmation. Use `git-finish --no-push` with a disposable repository and verify the exit state and uppercase verdict. Keep the real repository and GitHub outside the state-changing tests.
   - Check loading and routing in the installed Codex, Claude Code and Pi clients where the relevant Codex provider and tools are available. Record separately which client cases ran and which are blocked by actual tool or provider availability.
4. Run `make test` and `git diff --check`. Compare the full diff to the 25-file inventory and common routing files. Confirm the scope remains skill text and settings. Report the verified model and effort, fallback behavior, and relevant test limits.
5. Stage the reviewed rollout files and commit once the common rules and all 25 consumers are consistent. Use `docs(skill-routing): unify vacancy and git execution modes` with the normal pre-commit hooks. Verify the working tree and the commit. Publishing follows the repository's Git push authorization rules.

---

## Execution record (2026-12-08)

All four phases completed on branch `docs/branch-skill-execution-modes` before this record:

- Phase 1 — shared entry point and `skill_execution_modes` registry added; JSON validity and `test_model_run.py` passed (commit `546c3a3` plan, implemented in `4699d2c`).
- Phase 2 — all 22 vacancy manifests connected to the shared entry point; validator run per manifest.
- Phase 3 — the three Git skills connected, `git-finish` wait/recovery section made executor-neutral; migration documented in `CHANGELOG.md`.
- Phase 4 — static coverage check passed for all 25 manifests; `make test` on the exact rollout tree: 885 passed, 11 skipped. Fresh Codex session verified the invocation matrix: default, `fast`/`gpt-6-luna` low, `balanced`/`gpt-6.2-sol` medium, `local`/`qwen38-flash-next-medium`, an explicit cloud effort override, and the invalid-arguments diagnostics. On mixed synthetic fixtures: the overlap alert preceded the write, ambiguous placement stayed paused, fallback preserved one completed write, `git-branch` asked confirmation, and `git-finish --no-push` succeeded with the uppercase verdict. Client checks: Pi loaded the candidate and validated flags; Claude Code OAuth was expired and the `local`-mode selection of Qwen `xhigh` was confirmed, though its full report exceeded the test timeout.

No Beads issue belongs to this task. Commit: `docs(skill-routing): unify vacancy and git execution modes` (`4699d2c`).
