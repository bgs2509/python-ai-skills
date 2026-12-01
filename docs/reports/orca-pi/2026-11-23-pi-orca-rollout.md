# Pi and Orca rollout: acceptance report

Task: `python-ai-skills-pd0`. Baseline: `de98c79`. Tested versions: Pi 1.6.0, Orca IDE 1.4.269, Bubblewrap 0.9.0. Scope: local rollout and verification; no remote write, service restart, or device setting change was authorized or performed.

See the [stages 3–6 follow-up](2026-11-23-pi-orca-follow-up.md) for the later offline launcher and service feasibility results.

**Verdict: partial rollout.** The effective Git hook chain was fixed and verified in a disposable checkout. The shared instructions were installed and verified in the real default Pi profile. The permanent Orca launch policy, service gateways, background and restore paths, and administrative profile were not deployed. Do not use the temporary probes as production launchers.

## Scoring

Each row is one acceptance check. **100% = 1 of 1 criteria passed** in the environment named in the row. **0% = 0 of 1 criteria verified**; this includes blocked or unrun checks, not just observed failures. Prototype or direct-host evidence is listed separately and does not raise the score of a permanent-profile check. The report measures verified criteria, not estimated completion effort.

**Overall: 16 of 43 listed checks passed (37.2%).** This includes prototype and direct-host rows; it is not a production-readiness score.

## Stage 1 — Git checks (`pd0.4`)

| Check | Success | Evidence |
| --- | ---: | --- |
| Reproduce the original bypass in an ordinary commit | 100% | In a disposable clone with `core.hooksPath` selecting `.beads/hooks`, malformed `settings.json.template` advanced `HEAD` before the fix. |
| Preserve the managed Beads block and the project check on reinstall | 100% | The source diff only adds a tail outside the block; `bd hooks install --beads` in the clone preserved the fixed hook byte-for-byte. |
| Reject malformed JSON through ordinary `git commit` | 100% | `settings-template-json` failed and `HEAD` was unchanged, including after Beads reinstallation. |
| Accept a valid template through ordinary `git commit` | 100% | `HEAD` advanced. JSON, settings-render, gitleaks and staged glossary checks passed; out-of-scope hooks skipped normally. |
| Keep Beads usable in the same checkout | 100% | `bd hooks list` reported all five shims installed; a disposable task remained readable after the commit. |
| Run the staged glossary check without Claude's home | 100% | The positive commit ran `glossary-check` with a temporary `HOME`, no `.claude`, and only the host's Python package directory supplied for pytest. |

The tracked shim uses `pre-commit` from `PATH` and does not fall through if it is missing. The repository-local glossary is invoked by `.pre-commit-config.yaml`. The shared dirty checkout was not used to make a verification commit.

## Stage 2 — Shared instructions (`pd0.1`)

| Check | Success | Evidence |
| --- | ---: | --- |
| Load shared instructions from the installed default Pi profile inside the repository | 100% | Actual Pi SDK system prompt included the platform applicability section. |
| Load them outside the repository | 100% | Same assertion in a disposable external working directory. |
| Respect a custom `PI_CODING_AGENT_DIR` | 100% | Installer and Pi SDK verified a directory with a space, inside and outside a fixture checkout; the project marker appeared only inside. |
| Preserve existing instructions and support reinstall | 100% | Installer regression tests for unmanaged `AGENTS.md` and `AGENTS.override.md`, plus a repeated custom installation, passed. |
| Load the same instructions read-only in the permanent Orca profile | 0% | A directory named for an Orca fixture is not an Orca-managed profile. The native launch policy is not deployed. |
| Verify Pi stops when a required control is unavailable | 0% | Platform applicability explicitly separates instructions from enforcement; no model-driven acceptance run was executed. |

Local deployment: `~/.pi/agent/AGENTS.md` points at `claude-home/CLAUDE.md`. No full installer rerender was applied to the real Claude or Codex profiles.

## Stage 3 — Basic Orca launch and role isolation (`pd0.2`)

| Check | Success | Evidence |
| --- | ---: | --- |
| Start the three fixture roles from live Orca terminals | 100% | Repeated with local Orca, disposable workspace and real Pi RPC. |
| Stop the fixture and terminate its processes | 100% | Closing the test tabs terminated all tracked launcher processes. |
| Verify access in the fixture | 100% | Worker wrote its fixture checkout. Coordinator and tester read it and could not write it. |
| Reject an invalid mount in the fixture without fallback | 100% | Temporary launcher refused Pi startup. |
| Enforce independent worker clones and integration/review scopes in the permanent profile | 0% | Fixture directories do not prove assignment or enforcement in the installed profile. |
| Enforce isolation on the normal native launch path and reject unconfigured entry points | 0% | No persistent launcher or policy installed. Both terminal and native chat paths need an explicit decision by the policy rather than an implicit fallback. |
| Enforce `N-BRANCH` in Orca and Pi | 0% | Not implemented. Verify `workspace.create.before`, direct Pi calls, nested `codemode`, and `N-BRANCH: off`. Do not rely on Orca's `agent.tool.before` to block Pi. |

## Stage 4 — Permanent service access (`pd0.3`)

| Check | Success | Evidence or blocker |
| --- | ---: | --- |
| Ordinary model request via the permanent gateway | 0% | Prototype carried a fixed request; no production credential mechanism was installed. |
| SearXNG through the permanent profile | 0% | Prototype and current session access are not proof of access from the permanent profile. |
| Context7 through the permanent profile | 0% | No Context7 tool was discoverable in this session; the mandatory integration is not configured. |
| LSP definitions, references and diagnostics through MCP | 0% | A server was not selected or installed. |
| Browser MCP in a restricted test profile | 0% | Test profile and destination restrictions were not deployed. |
| Cold-cache build from an approved package registry | 0% | No package gateway or empty-cache acceptance run. |
| Deny arbitrary destinations, direct host/LAN connections and unassigned paths in the permanent profile | 0% | Permanent network and mount policy not in place. |
| Scoped GitHub reads and fetch/pull | 0% | Disposable GitHub pilot passed earlier; no permanent GitHub gateway here. |
| Diagnostics on all seven approved VPS targets, without granting jump-host operations | 0% | Earlier pilot reached all seven aliases. Permanent scopes and credentials were not installed or exercised. |
| Verify scoped write confirmation, denial without approval, target binding and replay denial | 0% | A prior disposable VPS pilot tested binding and one-use approval. No permanent broker or acceptance run. |
| Real remote push or restart | 0% | Not run; requires separate authorization of the exact target and operation. |

## Stage 5 — Background, restoration and workflows (`pd0.2`)

| Check | Success | Evidence or blocker |
| --- | ---: | --- |
| Restore the same Pi session on controlled relaunch in a live Orca terminal | 100% | Repeated with the disposable launcher; the Pi session ID was unchanged. This was not native automatic restoration. |
| Run a background worker with explicit owner, cancellation and result retention | 0% | Not deployed. |
| Native restore revalidates the assignment and rejects a revoked profile before launch | 0% | Native Orca restore is not covered by the known `agent.launch.before` path. No supported fail-closed alternative is deployed. |
| Hand off a specific commit to independent review and integrate it in order | 0% | No permanent assigned-clone or result handoff path. |
| Send minimal authenticated status and cover wait, settle, stop, failure and reload | 0% | Earlier test receiver saw `session_start` only; stock payload can contain prompt and tool data. No production outbound filter or sender binding. |
| Send only the current Beads assignment; run `bd prime` on authorized request | 0% | Orca context delivery not wired. |
| Run `do-feature --lite` with approval, RED → GREEN and independent review of the same revision | 0% | Not executed in the accepted profile. |
| Run the full `do-feature` workflow in the same profile | 0% | Not executed. |

## Stage 6 — Device diagnostics (`pd0.5`)

| Check | Success | Evidence or blocker |
| --- | ---: | --- |
| Verify direct-host diagnostic prerequisites without changing device state | 100% | `wpctl get-volume` queried input and output; `nmcli` returned connected; `lpstat -r` returned scheduler running. These are not calls from an administrative Pi profile. |
| Read assigned audio and Wi-Fi state through the administrative profile | 0% | No scoped administrative profile installed. |
| Validate a VPN configuration without applying it from that profile | 0% | The earlier synthetic parser check never brought up an interface; it did not validate this profile. |
| Read the assigned printer queue and router status | 0% | No named device scopes selected. CUPS scheduler status does not prove queue or router diagnostics. |
| Reject unassigned targets and application requests without changing state | 0% | No permanent enforcement to exercise. Do not test against real settings until the scoped diagnostic path exists. |

## Quality gates and handoff

- `make test`: **761 of 761 tests passed** across five suites. `pre-commit validate-config`, shell syntax checks and `git diff --check` passed.
- Before continuing, provide a supported Orca launch and restore path that can refuse launches before any unconfined Pi process starts. Next define the actual service and device operation inventory and validate the mandatory integrations. Neither a Git hook nor an `AGENTS.md` paragraph is an isolation boundary.
- `pd0.4` was closed with the disposable acceptance evidence. The other children remain open. No repository changes were committed in the shared checkout or pushed; it contains pre-existing changes unrelated to this rollout.
- No credentials, raw transcripts or temporary probe code are included. `python-ai-skills-hpk` was not changed.
