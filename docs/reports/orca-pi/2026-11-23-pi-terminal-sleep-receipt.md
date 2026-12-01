# Pi terminal selection and workspace sleep receipt

Issue: `python-ai-skills-pd0.2`. Follow-up to the [orderly quit report](2026-11-23-pi-orca-orderly-quit.md). Real Pi 1.6.0 and Orca 1.4.269 in disposable Git workspaces, private desktop profiles and virtual displays. No change to the user's Orca profile. Each row is a separate criterion: 100% means the observation was made in this fixture; 0% means not demonstrated.

| Stage | Criterion | Success | Evidence |
| --- | --- | ---: | --- |
| Identify | Capture the launched terminal identity | 100% | The host launcher received the terminal handle, pane key, tab ID and worktree ID. The actual Pi session UUID matched its saved transcript. |
| Identify | Independently obtain the pre-sleep visual terminal list via CLI | 0% | `terminal list --include-visual-layouts` timed out after 15 seconds. This auxiliary inventory was not used to infer a match. |
| Select | Match the pane that Orca recorded to the launch | 100% | In both detailed trials the saved record with the exact provider UUID matched the launch's pane key, tab ID and worktree ID. |
| Sleep | Obtain the full workspace operation's receipt | 100% | Local `worktree.sleep` targeted the Git workspace; the reply matched its worktree ID, with `chatFailed: false`, `executionHostId: local`, `stoppedSessionIds: []`. The receipt did not name a terminal PID. |
| Sleep | Verify the specific terminal Pi stopped | 100% | The original Pi process was not running after sleep in both trials. The exact matching `workspaceSession` record had `origin: worktree-sleep`, `state: done`, a transcript path and `restoreOnTabOpenOnly: true`. Neither the receipt alone nor an empty stopped-session list proves process termination. |
| Activate with grant | Observe Orca invoking the gate for the recorded session | 100% | After `worktree activate`, one new launcher invocation used `--session` with the exact saved transcript. The command reported `activated: true`, `sleepingAgentWake: not-applicable`; the actor that opened the pane was not separately traced. |
| Activate with grant | Confirm a new Pi answered for the original UUID | 100% | 24 matching RPC replies in the detailed positive trial; no invocation of the plain Pi sentinel. An earlier positive trial produced 23 replies. |
| Activate after revocation | Observe an attempted restore without a usable Pi session | 100% | Removed the assignment after sleep and before activation. One post-activation invocation requested the stored transcript. The recorded launcher exits were all 2; no matching RPC response and no raw-Pi sentinel during the observation. Exit samples were aggregate, not keyed to individual requests. |

**7 of 8 checks met (87.5%).** The selection/termination question is resolved for native Git workspace sleep. This is not automatic cold restore on desktop restart. The tests activated the workspace explicitly; they did not prove that an inactive tab resumes on startup, that native chat/workers are protected, or that the main profile is configured. The host status sender timed out in these detailed trials; the saved pane record is independent evidence, not a claimed status delivery acknowledgment.
