# Installed host transport: pane-bound completion and exact-revision packets

**Environment:** Linux, Orca IDE 1.4.269, Pi 1.6.0, existing direct Spark API, synthetic local repositories. Issue `python-ai-skills-pd0.2`. The previous trial ran dispatch, completion and Git transfer in a temporary host script. This change installs those operations from repository sources. Exercising the commands still requires a trusted coordinator-side driver or operator; the installer does not grant authority, choose a project, evaluate code quality or install a generic model event loop.

See the [operator runbook](../runbooks/orca-pi-host-transport.md) for inputs, limits, data placement and recovery rules. Task text goes to Orca and the assigned Pi; no prompt or tool output is written to the host control records. The host-only status sender handles a fixed `worker_done` operation in the actual dispatch pane. It is not an LLM proxy.

The [sanitized evidence index](2026-11-25-pi-installed-transport.json) ties native Run/task/Dispatch, hashed pane, Pi UUID and revision to each observed outcome. In the first complete packet run the SHA was `af33ef2052988be9309175ab6b5c4abc96b8d3ac`. In the final installed build it was `2b1ae8a2715abd9a4035bce6224914c6fc802500`, based on `646105863cf9371b2dc2de0930098822fa460a49`. The latter ran in fresh `proof-*` clones on the restarted persistent desktop. Its checkout and all three native receipts passed; its original assistant reply missed the strict text delimiter. These are separate checks. In the index, `failure: coordinator_integrated` is the original combined harness assertion, retained as recorded; `separateIndependentRecheck` gives the independently measured facts.

## Per-criterion results

| Stage | Criterion | Success | Observation |
| --- | --- | ---: | --- |
| Installation | Install from source without grants; preserve a worker-only profile | 100% | Separate profiles and pins. Extra files and host control directory are opt-in; an in-place attempt to add the option to a pinned, role-only profile refused before leaving those files. |
| Startup | Reject byte or permission drift before starting the desktop | 100% | Separate automated controls corrupted each optional module; another removed execute permission without changing the sender bytes. Startup refused, and the desktop directory remained empty. |
| Dispatch | Call the installed host command from a real coordinator terminal | 100% | The command derived its origin and dispatched only to a granted checkout; `worker-show` agreed with its Run, task, Dispatch and terminal. The model sandbox was not given the host CLI control path. |
| Replay | Do not send a second start for the same request ID | 100% | Real reissue refused. A simulated lost native acknowledgement also consumed the request ID; a second invocation did not call the native start. This is not cross-ID deduplication. |
| Worker | Attribute the actual revision and regression result | 100% | Worker terminal read with `sourceExact=true` and its own final Spark transcript identified the candidate; only `bounds.py` changed, the original test first failed and the unchanged file subsequently passed. |
| Completion | Persist success only after both native state checks | 100% | Worker, reviewer and tester each sent from their own pane. Both `succeeded` dispatch and `completed` task were observed; model finals alone were not used to release a packet. A repeat finish was refused. |
| Staging | Publish two new independent clones, not grants or overwritten checkouts | 100% | Installed `freeze` refused an existing name, then created two clean clones on the exact candidate with no review/test grants. Dedicated offline tests also checked that indexes do not share an inode and that a symlink tree is refused. |
| Review/test | Use separate read-only role sessions on the staged SHA | 100% | Distinct Pi UUIDs/Dispatches produced matching full SHAs. Each ran the unchanged assertions; actual write attempts were denied and Git still reported clean checkouts. |
| Release | Reject missing votes, crossed roles, foreign revisions/runs or changed packet | 100% | Live: no artifact before both votes, reversed review/test inputs refused. Automated controls additionally rejected a different Run, SHA, checkout, repeated voter or mismatched digest. No destination or release intent on those mismatch checks. |
| Delivery | Release exactly the verified artifact once | 100% | Successful installed `release`, repeated release refused. The material delivered to coordinator state is a separate copy, not a hard link to the authoritative packet. |
| Integration | Have the coordinator Pi fast-forward and test the result | 100% | After release the model fetched the local bundle and merged it in its own checkout; independent HEAD, clean worktree and passing test confirmed integration. Neither `release` nor the host observer merged the code. |
| Confirmation text | Return the **literal** compact integration marker on the original final-build turn | 0% | The final named the correct full SHA and integration, but did not contain the exact contiguous `INTEGRATED-<sha>` string. The combined automation assertion failed. Did not infer a failed Git merge from this text mismatch. |
| Confirmation retry | Obtain the exact marker from the same coordinator UUID on a new read-only turn | 100% | A newly authorized explicit restore returned the same UUID. It read the existing HEAD and returned precisely the expected line. This is not retroactive success for the earlier strict check. |
| Failure | A real red test stays failed in Orca and cannot authorize staging | 100% | An independent tester reported the failing assertion. The installed sender recorded `failed` dispatch and `failed` task. Failed-test input was refused for staging; no reviewer clone or approved bundle appeared. |
| Withdrawal | Refuse a success report for a withdrawn assignment | 100% | Separate live worker reached ready, grant withdrawn before finish; the command refused without publishing an intent, and the native worker was not succeeded. A unit test separately replaced the coordinator grant between intent and pane consumption; the sender did not start. |
| Isolation | No host control/coordinates in Pi; no write access for the tester | 100% | A real assigned Pi RPC probe checked absence of the host control and desktop directories, installed transport path, terminal handle and desktop environment variable; source write was denied. Probe exited on revocation. |
| Regression | Run automated quality checks | 100% | Focused launcher, profile, transport and packet tests, full branch suite, Ruff, diff checks and commit-time hooks. Counts below. |
| Cleanup and install integrity | Park test desktops, remove grants and check the retained profile | 100% | Seven installation pins matched in the final profile, and all five installed code files matched the branch byte-for-byte. No literal Spark key in 29 control, 41 role-state/history and 24 non-Git checkout files inspected. The scan does not rule out encoded secrets or constitute provider-side revocation. |
| Workflow | Invoke literal `do-feature --lite` | 0% | Disabled here; `get_commands` did not list it. Receipt transport is not a substitute for the skill. |
| Workflow | Run full `do-feature` with all mandatory gates | 0% | Not attempted; scoped Beads context and review/skill prerequisites remain separate work. |
| Deployment | Switch the normal desktop or install a general model coordinator | 0% | Neither performed. The transport is versioned and installed in acceptance; task-specific event handling, evidence collection, grants and desktop provisioning are not a general coordinator installation. |
| Lifecycle | Prove orderly desktop Quit or automatic crash recovery of pending mutations | 0% | Not tested. A timeout reserves the request rather than blindly retrying; this is not crash-atomic delivery. |

## Earlier attempts (not counted as a pass)

| Attempt | Criterion | Success | Observation |
| --- | --- | ---: | --- |
| First packet desktop | Obtain the worker's final vote within the observation deadline | 0% | Worker created the bundle but continued trying Orca commands. No final vote: no successful receipt, stage or release. A fresh fixture made the host/worker reporting contract explicit in its project instructions. |
| First task on the final installation | Receive a valid pair of independent review and test appointments | 0% | Worker completion and staging succeeded, but the coordinator did not emit the two appointments accepted by that event driver. No release or integration on this attempt. The subsequent proof used fresh checkouts/requests and explicit phase prompts, not a synthetic success flag for the earlier run. |
| First final-build failure-control startup | Obtain a responding coordinator Pi | 0% | Coordinator process exited before a transcript/dispatch. Cause was not established; not counted as a grant refusal or a Spark timeout. Repeating on that separate desktop produced the actual failed task and withdrawal observations. |

## Verification commands

```sh
PI_TEST_PACKAGES="$HOME/.pi/agent/install/releases/1.6.0/node_modules" \
  python3 -m pytest -q scripts/test_pi_{isolated_launch,spark_profile,orca_transport,revision_packet}.py
PI_TEST_PACKAGES="$HOME/.pi/agent/install/releases/1.6.0/node_modules" make test
```

Focused suites: **60/60 passed**. `make test`: **688 + 25 + 12 + 76 + 17 = 818 passed** on the clean implementation branch. Ruff, `git diff --check` and the effective commit-time checks passed. No aggregate percentage of system readiness is derived from these counts.

The retained installed profile is `~/.local/state/orca-pi-handoff-acceptance-v1/`, with empty grants. Earlier test-only installations are not the normal desktop. The host controller in the native test still provided the synthetic task, read the final Spark messages, checked the regression independently and applied grants at the correct points. It invoked the **installed commands** for the host mutations listed here. No host firewall change, remote Git operation, Ollama process or normal-desktop restart was part of this acceptance.
