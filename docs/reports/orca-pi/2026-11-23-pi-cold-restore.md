# Cold restore of a saved Pi session in Orca

Subsequent evidence: [provider identity, persisted records and pane wake policy](2026-11-23-pi-orca-provider-record.md).

Issue: `python-ai-skills-pd0.2`. Versions: Orca 1.4.269 and Pi 1.6.0. Follow-up to the [native gate report](2026-11-23-pi-orca-native-gate.md). Main profile unchanged. Each percentage compares one observed criterion to its required outcome: 100% means fully demonstrated in the stated environment; 0% means not accepted (failure, timeout or not demonstrated).

| Stage | Check | Success | Evidence |
| --- | --- | ---: | --- |
| Preparation | Persist the fixture transcript and confirm the running Pi session ID matches its header | 100% | The private state directory contained a transcript with a user message. A real Pi RPC process reported the recorded ID before restart. This is not proof Orca indexed it. |
| Preparation | Stop the fixture desktop and prove the previous Pi process exited | 100% | Original Pi PID gone or zombie before the second desktop launch; the second desktop had a different PID and the same profile. |
| Restore arguments | Determine what the installed terminal restore builder requires | 100% | Real `getAgentResumeArgv('pi', ...)`: session ID alone returned `null`; with `transcriptPath` it returned `pi --session <transcriptPath>`. Unlike the previously tested history command, it does not pass the bare ID. |
| Restore arguments | Accept the assigned host or sandbox transcript path and return the exact session ID | 100% | Both live tests failed before the change. Both passed after it; the old UUID mode still passed. External paths, symlinks, mismatched headers and unassigned sessions remain rejected. The input is never forwarded verbatim: the launcher selects the unique regular transcript in the assigned state and passes its sandbox path. |
| Cold restart | Without opening a tab or requesting resume, start a new isolated Pi and restore the exact session with a valid grant | 0% | In two 12-second observation windows, no new RPC response. The first trial counted two wrapper invocations after restart; the repeat counted none. No evidence the first invocations were restore requests for this ID. |
| Cold restart | Prove automatic restore is refused by the gate after revocation | 0% | The revoked trial had no wrapper invocation after restart, no RPC reply and no raw executable sentinel. No attempt means no observed gate denial. |
| History | Restore by selecting the session in the actual history UI | 0% | The fixture verifies the Pi file, not Orca's persisted resumable record; native history selection was not exercised. The older command-level test remains separate. |
| Native chat | Demonstrate denial by the assignment gate | 0% | Explicit native chat request against the disposable profile timed out after 16 seconds. A timeout is not a gate decision. |
| Background worker | Demonstrate denial by the assignment gate | 0% | `worker-start` returned `no_active_sender_terminal` before reaching the gate. This must be exercised from an assigned coordinator terminal. |
| Regression | Run the full project suite with real launcher tests enabled | 100% | `make test`: 783 tests passed in five suites, including 22 launcher tests. |

The installed `shared/workspace-session/workspace-session-sleeping-agents.js` requires a resumable provider record and supports `restoreOnTabOpenOnly`. The offline launcher disables extensions, and these restart trials did not establish that Orca received or persisted a provider record with the authoritative transcript path. That is the next diagnostic, not a demonstrated exclusive cause. Test a minimal host-approved mapping of session ID, assigned workspace and transcript locator, inspect the actual restore policy, and repeat the cold restart. Do not enable broader status payloads or infer a successful restore from a saved file, a wrapper invocation or an absent process alone.
