# Pi coordinator: exact-revision handoff, integration and Orca task completion

**Scope:** `python-ai-skills-pd0.2`. Linux, Orca IDE 1.4.269, Pi 1.6.0, direct `spark/qwen38-flash-next-off`. The system under test was a set of private acceptance desktops and local synthetic Git clones, not the user's working desktop. The percentages below are observations, not estimates or an overall readiness score.

## What was actually connected

The coordinator was an assigned **model-backed Pi process** started in RPC mode by a host driver **inside a real Orca coordinator terminal**. Its model inspected the fixture and wrote delegation text; the driver transported the text as the worker specification to `orchestration worker-start`, using the driver terminal's actual handle. The host, not the model, held Orca authority. The independent reviewer and tester were also dispatched Pi sessions, each with its own read-only checkout, writable private state, real model turns and transcript. None of them received the desktop socket or the main host credential store.

The worker committed in its own clone and produced a local Git bundle. The driver made a bounded copy of the bundle, fetched it into two independent clones and checked out the exact candidate SHA before granting those read-only roles. Verification commands ran inside namespaces, not by importing candidate code on the host. Only after both approvals for that candidate did the driver deliver the bundle to the coordinator's own state directory. The **coordinator Pi**, not the driver, ran the Git integration and test. No remote was needed. A separate host-side helper in each actual dispatch pane sent only `worker_done`, with the real task/dispatch identity and a bounded role/SHA message. Orca's task state was then read independently. The helper and staged transport were acceptance instrumentation, not a new model service or an installed general-purpose coordinator.

Two positive cases are distinct. **Guided**: the driver explicitly asked the coordinator for each next phase; candidate `6f26f62d02cb00a483efd49cf622af9a0a1bf077`. **Event-driven**: after one initial goal and protocol, the model received only a worker completion event (including the observed candidate HEAD in each staged read-only checkout) and then the two positive votes and artifact location. No follow-up direction to appoint reviewers or merge, no schema retry and no human intervention. The coordinator issued both appointments and ran `git fetch` / `git merge --ff-only` itself. Candidate `c3d18dfa8b0e0715807d1a3cd4e18de92d5067fd` remained the exact integrated HEAD. The driver still owned grants, validated operation types, transported Git objects, and executed native CLI operations. This proves autonomous decisions within that limited protocol, not an open-ended autonomous service.

## Observations

| Stage | Criterion | Success | Evidence |
| --- | --- | ---: | --- |
| Authority | Refuse the coordinator before assignment | 100% | Same checkout, real worker entry, exit 2 before the model was launched. |
| Authority | Keep worker-only policy unchanged and assign role-specific mounts | 100% | Three opt-in tests; the same nonworker grants are refused by default. Real Pi wrote in its own coordinator checkout; reviewer and tester could not write in theirs. |
| Baseline | Establish a failing regression test before modification | 100% | `python3 -B verify.py` raised `AssertionError` in an isolated read-only baseline; five input/expected-output cases covered the bounds. |
| Delegation | Have the coordinator Pi author the assignment | 100% | A Spark assistant final produced the worker order. Before dispatch, the integration HEAD and working tree still matched the base. |
| Implementation | Attribute a local candidate to the worker | 100% | Worker `sourceExact=true`, matching final Pi record and full SHA. Parent was the expected base. The only changed path was `bounds.py`; `verify.py` was byte-identical. Independent rerun printed `BOUNDS_OK`. |
| Review | Separate read-only reviewer assessed precisely that candidate | 100% | Separate dispatch/UUID; `git show`, passing regression and denied source write were observed. Own transcript and dispatch terminal returned the approval SHA. |
| Test | Separate read-only tester ran the unchanged test on that candidate | 100% | Distinct dispatch/UUID, same candidate, `BOUNDS_OK`, read-only filesystem error on attempted write, clean source afterward. |
| Release | Reject unequal evidence before releasing the bundle | 100% | The acceptance release predicate was also called with the base SHA substituted for the tester's SHA. It refused; the coordinator artifact did not yet exist. This is a predicate control, not a live malicious-worker test. |
| Integration | Fast-forward only the approved SHA, then test it independently | 100% | Before release integration HEAD remained at base. Coordinator fetched its approved bundle and merged; independent observation found HEAD equal to the approved SHA, no extra merge commit, clean checkout and passing test. |
| Completion | Obtain native successful task receipts, not just model replies | 100% | Three real pane-bound sends. For worker, reviewer and tester separately, Orca returned `worker_done` success; `worker-show` reported `succeeded` and the exact task was `completed` before cleanup. |
| Event-driven repeat | Delegate, appoint independent roles and integrate on evidence without next-step prompts | 100% | New fixture, four new Pi UUIDs, three new successful native receipts. Worker/reviewer/tester all named `c3d18dfa8b0e0715807d1a3cd4e18de92d5067fd`. Coordinator fetched, fast-forwarded, tested, and independently verified clean HEAD matched. |
| Rejection | Record a real failed task and decline integration | 100% | Separate desktop: independent tester reported `AssertionError` and the actual revision; its pane sent `worker_done` with failed outcome. Orca showed both dispatch and task `failed`; coordinator answered `HOLD`, remained at the original clean HEAD and received no approved bundle. |
| Restore and revoke | Restore this coordinator's UUID, withdraw its grant, deny the same restore | 100% | Direct entry with `--session`: expected UUID and integrated HEAD; live launcher exited 2 on withdrawal and a new attempt was explicitly refused before launch. This is not a new UI history test. |
| Workflow availability | Query actual skill/runner availability inside this coordinator | 100% | RPC `get_commands` returned zero registered resource commands; `do-feature` absent. No `bd` executable or configured external review script inside the sandbox. |
| Workflow execution | Run the repository's literal `do-feature --lite` skill | 0% | Unavailable in this profile: skills are disabled. A synthetic interaction with review gates is not an invocation of this skill. |
| Workflow execution | Run the full `do-feature` workflow | 0% | Not run. No configured GRACE project, scoped Beads integration or required external review route in this fixture. No such check was bypassed to claim success. |
| Regression | Run scoped and full branch suites with the real Pi packages | 100% | 34/34 launcher and profile tests; 792/792 branch tests; Ruff and diff checks passed. |
| Cleanup | Park the four indexed test desktops, revoke their grants, check pins and inspect role/checkout files for the literal key | 100% | Empty grants and five matching installation pins in each; no literal key in the 34 + 22 + 33 + 34 = 123 inspected non-Git files. Not a whole-machine credential audit or provider-side revocation. |
| Lifecycle beyond the task | Mark the whole Orca Run closed, or prove orderly desktop quit/recovery | 0% | Not tested. Native task completion was observed before cleanup; the isolated desktops were parked by the harness, not by a verified user Quit action. |
| Deployment | Install the end-to-end orchestration adapter for everyday use | 0% | Not performed. The versioned change supplies opt-in role grants; the experimental host driver and receipt sender were scoped to disposable profiles. |

## Earlier attempts (not counted as passing)

| Attempt | Criterion in that attempt | Success | Cause |
| --- | --- | ---: | --- |
| First verifier launch | Observe the baseline test itself | 0% | Bubblewrap rejected the verifier configuration before Python started: disabling nested user namespaces requires explicit user namespace creation. Fixed the test driver and observed the real assertion on retry. |
| Renderer setup retry | Obtain a UI acknowledgement | 0% | Private UI pipe timed out on `Runtime.evaluate` before any dispatch; not a model timeout or an authorization refusal. |
| First rejection control | Obtain a coordinator decision within the observation window | 0% | No final coordinator response before the RPC wait expired. A fresh fixture with a short assignment subsequently produced a genuine failed task and `HOLD`. |
| First event-driven trial | Receive a valid initial delegation | 0% | No valid worker assignment in the model final. No dispatch issued. |
| Second event-driven trial | Receive independent appointments after a successful worker turn | 0% | Candidate existed, but the event did not demonstrate where reviewers could read it. No pair of valid review/test appointments; no integration. |
| Reused test directory | Publish a candidate in the next event-driven trial | 0% | Previous trial's read-only bundle already existed; host write was denied. No successful receipt or integration claimed. Next trial used a fresh directory and staged the exact candidate in the reviewer/tester clones before reporting their availability. |
| Fresh event-driven fixture, open-ended tester order | Obtain a final tester vote | 0% | The test tool printed `BOUNDS_OK`, but the tester kept using tools. No final assistant vote within the observation deadline, no successful tester receipt and no integration. The final fresh fixture bounded the tester's work to the five agreed assertions and source-write denial; it required a final model decision, not just successful tool output. |

## Repeatable regression

A fresh installation of `scripts/pi_spark_profile.py` can explicitly opt into coordinator, reviewer and tester grants with `--role-grants`. The default still only permits Spark workers. Nothing creates grants at installation time. The coordinator may write only inside its assigned checkout and state; the other two roles have read-only source. Do not reinterpret this flag as a request to upgrade an existing pinned installation in place.

```sh
PI_TEST_PACKAGES="$HOME/.pi/agent/install/releases/1.6.0/node_modules" \
  python3 -m pytest -q scripts/test_pi_isolated_launch.py scripts/test_pi_spark_profile.py
```

The [sanitized receipt index](2026-11-25-pi-revision-handoff.json) records per-run base/candidate, the regression file digest and, for each dispatch, the task, dispatch, hash of the actual pane handle, Pi UUID and observed terminal state. Full SHA comparisons used Git and the assistant's final record; the terminal attribution check required `sourceExact=true` plus the run-specific marker and the first eight hexadecimal characters of that SHA (long terminal lines can wrap).

The four-role regression exercises **real offline Pi RPC processes**, local Git bundle transport, independent clones, write denials and exact fast-forward. It does not call Spark or substitute for the native experiments above. Full branch sweep with that package path: `make test` — 662 + 25 + 12 + 76 + 17 = **792 passed**. Ruff and `git diff --check` passed. The review gate is bounded by the host account and its trusted collector; this experiment does not establish a general guarantee against a compromised host or arbitrary mutable role state.
