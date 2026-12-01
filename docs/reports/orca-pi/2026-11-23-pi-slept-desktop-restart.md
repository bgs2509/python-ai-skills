# Restarting Orca with a sleeping Pi terminal

`python-ai-skills-pd0.2`; follow-up to the [workspace sleep test](2026-11-23-pi-terminal-sleep-receipt.md). Real Orca 1.4.269 and Pi 1.6.0 on Linux; each trial used its own desktop, profile, checkout, role state and launcher. The desktop crash was induced **after** confirmed workspace sleep, not by killing a live Pi in place of workspace sleep. No ordinary Quit, main profile switch, or network service was tested.

| Stage | Criterion | Success | Evidence |
| --- | --- | ---: | --- |
| Sleep | Old Pi stopped and the intended terminal was captured | 100% | Before restarting the desktop the old Pi was no longer running; the record matched pane, tab, workspace, provider UUID and exact transcript path, with `origin=worktree-sleep` and `restoreOnTabOpenOnly=true`. |
| Restart | Start a different Orca process on the same profile and reread that exact sleeping record | 100% | New desktop PID and profile verified; the complete record still matched under both grant conditions. |
| Startup alone | Demonstrate an automatic resume without workspace activation | 0% | During the first 12 seconds after detecting the new desktop there were zero launcher calls, replies or fallback invocations in both cases. Not a permanent prohibition and not a revocation test. |
| Activation | Explicitly activate the same Git workspace after restart | 100% | `worktree activate --environment local` acknowledged the original worktree in both cases (`activated=true`, `sleepingAgentWake=not-applicable`). Earlier 15-second client timeouts were not counted as confirmations. |
| Valid grant | Observe an exact resume request and a new responding worker | 100% | One invocation contained `--session` and the exact transcript. The new worker returned 22 responses with the original UUID during the 10 seconds after activation was acknowledged. The original Pi had already exited. |
| Revoked grant | Observe rejection of the actual resume, separately from other launcher calls | 100% | A repeat with per-kind exit tracking recorded two `--version` probes and one `--session` invocation; the latter used the exact transcript and returned 2 (`resume:2`). No RPC response. Revocation occurred after confirmed sleep, before restart. |
| Fallback | Detect any ordinary Pi invocation during these measurements | 100% | The plain-Pi sentinel remained untouched under both conditions. This result is scoped to the monitored launch path. |

**6/7 criteria demonstrated (85.7%).** Post-crash explicit activation is verified; unconditional desktop-start resume is not. The saved record indicates tab-open-only handling, but this experiment did not trace a renderer tab-open event separately from workspace activation. The observed version probes are not extra session resumes. This does not establish orderly Quit behavior, history UI behavior or support for other launch surfaces. No production launcher change was needed.
