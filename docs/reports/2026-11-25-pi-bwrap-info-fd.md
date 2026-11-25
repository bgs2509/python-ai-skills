# Bubblewrap startup: bounded read of a complete info record

Issue: `python-ai-skills-pd0.2`. Scope: the assigned Linux Spark launcher and its shared assignment reader. [Original failed start](2026-11-25-pi-start-observation.md). A later inspection of the historical worker terminal checkpoint found `Pi launch refused: JSONDecodeError`. That exception identifies the launcher, not the input that failed. No historic request was retried.

`network()` now closes the host copy of Bubblewrap's info pipe writer immediately after spawn. The launcher waits for EOF, not the first readable fragment, before parsing the single JSON document. It accepts at most 4096 bytes in a single 6-second monotonic time budget and requires `child-pid` to be a positive integer (not a boolean). This change applies only to `--info-fd`, not to the readiness signals from the filter and network helper. The packet filter, namespace checks, provider, grants and Orca readiness timeout are unchanged. Policy, assignment and info-record decode errors have distinct fixed messages; they contain no input text.

| Check | Result | Evidence |
| --- | ---: | --- |
| Historical launcher exception identified | 100% | Exactly one checkpoint for the `c-positive` worker checkout contains the generic JSON refusal. |
| Prove that the historical malformed input was `--info-fd` | **0% — not established** | The old refusal has no stage label; the native receipt only says `agent_readiness`. Do not infer the specific input or child exit code. |
| Real Bubblewrap pipe closes while keeper is alive | 100% | In an isolated namespace, closing the host writer allowed receipt of EOF and a positive PID before the keeper exited. |
| Fragmented document and size boundary | 100% | Test with real pipe, short reads (7 bytes) and exactly 4096 bytes; accepted correct PID. In a separate run of the actual private network setup, the real Bubblewrap record was forced into 33 nonempty reads, then EOF. Both helpers were alive after setup and stopped on cleanup. No model or external request in this control. |
| Invalid input and resource cleanup | 100% | Empty/truncated JSON, extra garbage, invalid encoding, wrong PID types/values and 4097 bytes refused. A real child emitting an incomplete record was stopped; no network driver or Pi was started in that test. |
| Deadline | 100% | A valid-looking record with no EOF times out; incremental reads cannot renew the time budget (controlled monotonic clock). |
| Source-specific errors, no contents | 100% | Direct invocation of an installed disposable entry with corrupt policy or assignment returned exit 2 and exactly the corresponding stage label. The info-record tests check its fixed failure labels. |
| Fresh installed worker, ordinary launch path | 100% | Pi 1.6.0 / Orca 1.4.269: native `worker-show` confirmed `ready` for Dispatch `ctx_dc3d0a2a6509` with matching Run/task/terminal. The assigned Spark worker produced a fresh computed response to a read-only arithmetic task. The stopped model reply and exact terminal output matched. This verifies a new launch, not recovery of the old one. |
| Native completion | 100% | Worker clean at the synthetic base `66a0a36e5294fc756eb39b438d0f141e7c8cba0c`; exact native receipt `succeeded` / `completed` before cleanup. |
| Automated regression | 100% | `python3 -m pytest -q scripts/test_pi_spark_profile.py`: 31/31. Full `make test` with the installed Pi packages: 881/881 (751 + 25 + 12 + 76 + 17). Ruff and `git diff --check` passed. |
| Cleanup and pins | 100% | Acceptance desktop stopped, zero grants, zero active pane registrations. All 8 installed pins matched and both launcher modules were byte-identical to this worktree. |

Deployment scope: fresh acceptance installation only. Do not replace pinned files in an existing profile; no normal desktop migration, host firewall change or push was performed.
