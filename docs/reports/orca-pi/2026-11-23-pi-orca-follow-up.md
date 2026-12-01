# Pi and Orca follow-up: stages 3–6

Baseline: [rollout acceptance report](2026-11-23-pi-orca-rollout.md). Issues: `python-ai-skills-pd0.2`, `pd0.3`, `pd0.5`. The offline launcher is implemented and accepted locally. The permanent integration is **not** accepted. Each row below is independently scored: **100% = 1 of 1 criteria confirmed** in the stated environment; **0% = 0 of 1 criteria confirmed**. A passing host or fixture criterion is not a production criterion.

For subsequent native-terminal and restore-command tests, see the [Orca assignment gate report](2026-11-23-pi-orca-native-gate.md). The scores below record this earlier run.

## Stage 3 — launch and role isolation

| Check | Success | Evidence |
| --- | ---: | --- |
| Run the repository launcher in an explicit Orca terminal | 100% | `terminal create` with `--environment local` started Pi in a disposable checkout; Pi RPC wrote markers to its checkout and state. Closed the test tab. |
| Isolate worker, reviewer and tester | 100% | Real Pi RPC: worker can write to its checkout; reviewer and tester cannot; every role can write its own state. |
| Deny host loopback and hide a file outside the mounts | 100% | A listening host TCP socket was unreachable in all three roles. A nearby fixture file and an inherited marker were absent; shared instructions were readable and not writable. |
| Reject invalid launch inputs | 100% | Missing assignment, public assignment permissions, assignment symlink, overlapping mounts, linked worktree, and unsupported role each failed. |
| Make the gate mandatory for all native Orca launch paths | 0% | Explicit terminal command is supported, but native terminal/chat launch is not bound to it. No fallback policy installed. |
| Cover `N-BRANCH` from Orca to Pi, including nested `codemode` and the project override | 0% | `workspace.create.before` can gate early workspace creation; Orca's `agent.tool.before` is not sufficient for Pi. A Pi-side check and corresponding tests are still needed. |

### Offline launcher contract

`scripts/pi_isolated_launch.py` takes absolute paths to a private JSON assignment (`role`, `workspace`, `state`), a trusted Node executable, the installed Pi `node_modules` directory, and the canonical instructions. It accepts `worker`, `reviewer`, and `tester`; the latter two get a read-only checkout. State must be separate and private. Provide one fresh clone and state directory per assigned writing role. Use paths controlled by the launcher operator, with no host mounts or service sockets nested inside the checkout or state. Do not point it at the installation's normal Pi agent directory. Run from a trusted host entry point, not from code in a worker checkout. The launcher mounts `/usr` read-only and assumes the host's installed runtime contains no private user data there.

`--rpc` selects RPC; `--resume` asks Pi to continue the last session for the supplied profile after revalidating the assignment. Do not treat this as automatic Orca restore or as revocation of a process that is already running. The launcher has no service socket, credential, model route, MCP, or extension. Do not weaken those defaults to work around missing integration.

## Stage 4 — service access

| Check | Success | Evidence or blocker |
| --- | ---: | --- |
| Discover a working Context7 endpoint and perform a real documentation lookup | 100% | Direct host MCP `initialize`, `tools/list`, `resolve-library-id`, and `query-docs` returned Bubblewrap documentation. No API key was sent for this trial. |
| Context7 through restricted Pi | 0% | Host MCP success does not prove mediated access; no scoped broker in the launcher. |
| SearXNG through restricted Pi | 0% | The working search channel of this coding session is not accessible from the offline launcher; the web search had degraded engines. |
| Model request through the permanent gateway | 0% | No credential-bearing gateway configured. |
| LSP definitions, references and diagnostics | 0% | `isaacphi/mcp-language-server` offers these operations, but also exposes writes. Needs a pinned build, a language server, tool allowlist and a read-only checkout. No local server was installed. |
| Disposable browser MCP for permitted targets only | 0% | Playwright MCP's origin switches do not cover redirects and are not a security boundary. Use a clean browser in a separate network policy; verify approved navigation and denied redirects before enabling. |
| Empty-cache package build | 0% | No registry gateway or build run. |
| Scoped GitHub access | 0% | Permanent broker not installed. |
| Scoped diagnostics on all seven approved VPS targets | 0% | Permanent broker not installed. |
| Write confirmation and replay/target denial in the permanent broker | 0% | No permanent broker; no remote write. |

## Stage 5 — background, restore, status and workflows

| Check | Success | Evidence or blocker |
| --- | ---: | --- |
| Reject explicit resume after withdrawal of a local assignment | 100% | After a successful live terminal launch was closed, removing the assignment made the same launcher exit before Pi with status 2 on `--resume`. |
| Validate a bounded local background supervisor primitive | 100% | An inert `systemd-run --user` fixture with runtime and task limits started; `systemctl --user stop` removed its PID. No agent was started in the unit. |
| Native Orca restore revalidates authorization before launch | 0% | Orca 1.4.269 exposes `agent.resume`, but its native restore path has not been bound to the gate. Do not enable restore on the assumption that `agent.launch.before` covers it. |
| Orca worker ownership, bounded execution, results and cancellation | 0% | The CLI lists `orchestration worker-start` and `worker-stop`; no test proved they use the isolated launcher. No job or artifact retention policy deployed. |
| Same-revision commit handoff and independent review | 0% | No permanent result handoff and integration path. |
| Minimal status stream, sender binding, reload and failure lifecycle | 0% | Existing adapter payload can include prompt and tool data; no outbound filter deployed. |
| Current Beads assignment and authorized `bd prime` | 0% | No native adapter wiring tested. |
| Lite and full `do-feature` in the accepted profile | 0% | Offline launcher cannot yet use the model or services required for these workflow checks. |

## Stage 6 — device administration

| Check | Success | Evidence or blocker |
| --- | ---: | --- |
| Repeat direct read-only audio, Wi-Fi manager and CUPS checks | 100% | `wpctl get-volume` read both defaults; `nmcli` showed connected state; `lpstat -r` showed the scheduler running. No settings were changed. |
| Named audio and Wi-Fi access through an administrative Pi role | 0% | No allowlisted host diagnostic adapter deployed. A host CLI success does not grant Pi access to desktop or system buses. |
| Validation of VPN files from that role, without activation | 0% | `wg-quick` unavailable on current host `PATH`; earlier synthetic check remains separate evidence. |
| Named queue and router diagnostics | 0% | No named queue/router or approved read-only endpoint. CUPS scheduler status is not queue status. Use a fixed queue with `lpstat -p`, not discovery or unrestricted job listings. |
| Reject unassigned targets and all application requests | 0% | No administrative adapter is exposed. Do not give the development profile device operations as a shortcut. |

## Online sources and implementation directions

- [Bubblewrap upstream](https://github.com/containers/bubblewrap#readme) and [Pi isolation guide](https://pi.dev/docs/latest/containerization): isolate the whole process, not just a shell tool; Bubblewrap's policy is its argument list. [Orca upstream](https://github.com/stablyai/orca) and the installed `orca-host.d.ts` are the sources for launch and restore capabilities. A mandatory host entry point is preferable to relying on a post-launch event.
- [Pi MCP](https://pi.dev/docs/latest/mcp), [Context7](https://github.com/upstash/context7), [MCP language server](https://github.com/isaacphi/mcp-language-server), and [Playwright MCP](https://github.com/microsoft/playwright-mcp): use standard MCP transports, but enforce destination and filesystem boundaries outside the model and MCP tool descriptions.
- [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html) supports transient service limits and native stop. [OpenPrinting lpstat](https://openprinting.github.io/cups/doc/man-lpstat.html) supports reading a named queue independently of modifying it.

## Verification

`PI_TEST_PACKAGES=... make test`: **770 of 770 tests passed**, including all nine launcher tests, three of them with real Pi RPC inside Bubblewrap. `git diff --check` and `pre-commit validate-config` passed. No changes to Orca's normal launch or restore settings, production services, or device settings. No push.
