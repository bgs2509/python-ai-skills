# Orca: workspace sleep and orderly quit observations

Later verification in a disposable Git workspace: [matched terminal, sleep receipt and post-activation outcomes](2026-11-23-pi-terminal-sleep-receipt.md).

Follow-up to [provider-record inspection](2026-11-23-pi-orca-provider-record.md), `python-ai-skills-pd0.2`. Real Pi, disposable Orca 1.4.269 desktop profiles and isolated X displays. No main-profile operations. A row scores 100% only for its stated observation or acceptance criterion, not for issuing a request.

| Stage | Criterion | Success | Observation |
| --- | --- | ---: | --- |
| Setup | Match live Pi session ID to saved transcript | 100% | Fixture Pi RPC matched the transcript header. |
| Setup | Obtain a confirmed host-side session start | 100% | HTTP 204 and matching ID/path in `provider_links` and `last-status` in successful trials. Trials without confirmation were excluded from downstream conclusions. |
| Persistence | Find a real pane record for the exact Pi ID | 100% | Parsed `workspaceSession` in `profile-state.db / profile_state_document_parts`: `origin=live`, `state=working`, transcript path present, `restoreOnTabOpenOnly` absent. The record also appeared before a quit attempt in a separate run; its later appearance is not evidence that sleep created it. |
| Sleep | Obtain the response from the session runtime operation | 100% | `agentSession.sleepWorkspace` with `markAsleep=true` returned `stoppedSessionIds: []`. The original Pi PID remained alive. An earlier attempt timed out. This operation alone does not prove the terminal slept. |
| Sleep | Obtain an acknowledged workspace sleep that stops the terminal Pi | 0% | The full workspace UI operation (`window.api.worktrees.sleep`, as used by the renderer) did not acknowledge within 50 seconds. A separate repeat did not pass the session-start precondition. |
| Quit | Confirm an orderly application exit with the active Pi session | 0% | Ctrl+Q on the private display did not exit the desktop within the test deadline. The attempted native menu invocation also did not confirm exit. Forced fixture cleanup is not a successful quit. |
| Persistence | Verify a pane record captured for sleep or quit | 0% | The observed matching record had origin `live`, not `worktree-sleep` or `quit`. An absent tab-only field is not a measured activation policy. |
| Restore | Restore the exact Pi session by waking the workspace or opening its tab after a verified stop | 0% | No verified sleep/quit and termination pair. No positive activation trial was counted. |
| Revocation | Observe assignment denial on that same restore path | 0% | No positive control on this path. |

**4 of 9 criteria demonstrated (44.4%); production acceptance remains open.** New evidence is the actual saved pane record; further searches for its mere existence are unnecessary. Inspect the full workspace-sleep operation's target and terminal shutdown receipts (not the structured session operation's stopped IDs). Test activation only after a receipt and original process exit. No production configuration or source code changed in this observation.
