# Repeatable Spark worker profile and independent withdrawal

Linux, Orca IDE 1.4.269, Pi 1.6.0. Beads `python-ai-skills-pd0.2` / `.3`. Two simultaneous terminal dispatches reached the existing `spark/qwen38-flash-next-off` provider. Removing A's assignment stopped A; B subsequently handled a new prompt in the same process and dispatch. The separate acceptance installation remains installed, parked and without grants. No normal desktop configuration or host firewall rule was changed.

## Reproduce the installation

From the repository root, as the ordinary host user, on a Linux system with Bubblewrap, nftables, nsenter, slirp4netns, Xvfb, Orca, Node, Pi and the existing documented Spark provider:

```sh
ROOT="$HOME/.local/state/orca-pi-spark-workers-v1"
python3 -I scripts/pi_spark_profile.py \
  --root "$ROOT" --node "$(command -v node)" \
  --packages "$HOME/.pi/agent/install/releases/1.6.0/node_modules" \
  --provider "$HOME/.pi/agent/models.json" --instructions "$PWD/claude-home/CLAUDE.md"
```

`$ROOT/start` launches only this private desktop. Use the terminal surface for Pi (on the tested Orca version `nativeChatProviders.pi=false`). The installer creates no checkout and grants no authority. Provision a separate local clone at `$ROOT/workspaces/<id>` and a private directory at `$ROOT/roles/<id>` for each assigned worker. Use an ASCII name containing only letters, digits, `_`, or `-`. Model selection belongs to Pi; for the acceptance workers we initialized their own `settings.json` with `defaultProvider=spark` and `defaultModel=qwen38-flash-next-off`.

The host issues a private regular file, `$ROOT/grants/<id>.json` (mode `0600`), with exactly `role: "worker"`, `workspace: <absolute canonical clone path>` and `state: <absolute canonical role directory>`. The entry checks all three against the calling checkout before acquiring credentials. Revoke on the host by removing the assignment. Keep grants, installation files and other clones outside the worker's mounts. A coordinator *terminal* can dispatch without a Pi grant. Reinstalling the same inputs preserves files; changed inputs require a reviewed fresh installation rather than silent replacement.

Per launch, `nftables` in a new private namespace denies outbound traffic except the selected publicly resolved IPv4 address and TCP port 443. The installed rootless network driver forwards packets without terminating HTTPS. Namespace handles are pinned, closed before the worker runs, and helpers are scoped to the launch. Only the selected Spark key is supplied via an in-memory, read-only mount. The client can read **its own** key; stopping it is not provider-side key revocation. An IP/port allowlist does not distinguish virtual hosts on a shared address. Startup pins guard against drift, not a hostile administrator or concurrent changes by the same host user.

## Results

| Stage | Criterion | Success | Observation |
| --- | --- | ---: | --- |
| Install | Reproduce from clean inputs and repeat without rewriting | 100% | Two clean installations compared equal; an identical rerun did not replace the entry. No grants were created. |
| Install | Refuse drift and incorrect grants | 100% | Added a byte to a test entry, restored its original mode: startup refused the pin mismatch before desktop state appeared. Installer refused overwrite. Crossed checkout/state rejected before provider access. |
| Parallel scope | Run in independent clones and namespaces | 100% | Two `git clone --no-local` checkouts of the same base; one live Pi per clone at the same time, distinct network namespaces. Concurrent direct entry checks saw zero effective capabilities, no inherited main SSH agent and no host profile root. |
| Orca | Attribute a real task and result to each worker | 100% | Both `worker-start` receipts were terminal/ready. Each wrote its own result at the same relative filename in its own clone. Both dispatches yielded the expected derived answer with `sourceExact=true`; each assistant transcript recorded provider `spark` and final `stop`. |
| Withdraw A | Stop the live A without stopping B | 100% | Before any `worker-stop`, A's identified Pi had exited; B's original PID was still live. |
| Withdraw A | Explicitly refuse a new A dispatch | 100% | Same coordinator/checkout route: new attempt failed with `missing worker assignment`. No grant was recreated. |
| Continue B | Prove B can do new model work, not merely remain alive | 100% | A fresh prompt sent to B's original terminal after withdrawal produced a new derived marker on B's same dispatch, a matching final Spark assistant record, and a new file value. A's value remained unchanged. Separate simultaneous RPC test also passed two initial turns plus B's follow-up. |
| Cleanup | Stop dispatches, remove grants, preserve unrelated profiles | 100% | Three dispatch stops succeeded; isolated desktop parked, grants empty. No literal key in the 18 regular role-state/history files or 7 non-Git checkout files inspected before fixture cleanup. Empty bind destination files contained no key. Five installation pins matched. |
| Regression | Automated tests and lint | 100% | RED: missing profile module. GREEN: 7 new tests. `make test` with live Pi packages: 660 + 25 + 12 + 76 + 17 = 790 passed. Ruff passed on the three new Python files. |
| Integration lifecycle | Autonomous coordinator, independent same-revision review, integration, Orca completion receipt | 0% | Not tested here. The coordinator was a script in a genuine Orca terminal. Two independent workers are not a coordinator or reviewer. |
| Production | Roll out to the normal Orca profile | 0% | Intentionally not performed. No push or production restart. |

An initial two-worker dispatch wrote both files but did not yield verified final replies within the observation window. The transcripts showed repeated attempts to use Orca commands inside the isolated workers. The successful repeat made the task boundary explicit: the **host coordinator** handles Orca reporting; the worker writes the result and answers in its terminal. No Orca control socket or new privilege was introduced. This is a task-briefing requirement, not evidence that arbitrary tasks always terminate.
