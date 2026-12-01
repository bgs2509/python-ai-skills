# Session-only discovery passes; multi-role history launch does not

Follow-up to [two-role history discovery](2026-11-23-pi-two-role-history.md), `python-ai-skills-pd0.2`. Linux, Orca 1.4.269, Pi 1.6.0. Fixture-only launcher, two independent Git checkouts, host-owned assignments, synthetic transcripts and a private desktop. No main profile changes. The only scanned directories contained the assigned session files. Each sandbox mounted just its own session directory at `/profile/sessions/--workspace--` over its separate writable state. No copied transcripts or symbolic links.

| Stage | Criterion | Success | Evidence |
| --- | --- | ---: | --- |
| Control | Establish that the scratch transcript can be indexed | 100% | The installed scanner returned the control UUID when that very file was placed under the scan root. It was then moved unchanged into the reviewer's private scratch directory. |
| Scanner | Return both canonical history files and exclude scratch | 100% | The complete Pi result set was exactly the two expected UUID/path pairs. |
| UI discovery | See both intended titles and not the scratch title | 100% | Observed after `Agents` → `All` → refresh on the private desktop. |
| Worker sandbox | Restore worker UUID with separated state and sessions | 100% | Real Pi RPC matched the UUID; state and session write markers appeared only at their intended host locations, and the sibling paths were not visible. |
| Reviewer sandbox | Restore reviewer UUID with the same separation | 100% | Same checks passed with the distinct reviewer grant and UUID. |
| Direct authorization | Refuse both cross-role paths | 100% | The fixture launcher returned 2 with explicit refusal in both directions. |
| UI worker | Restore worker through the assigned launcher on history click | 0% | One plain `pi --session` call for the worker path in the worker checkout; no measured resume at the assigned launcher. |
| UI reviewer | Restore reviewer through the assigned launcher on history click | 0% | Same result for reviewer in its own checkout. |
| UI cross-role | Observe the launcher's refusal for reviewer history in the worker checkout | 0% | The plain command received the reviewer path from the worker checkout; the authorized gate did not deliver a refusal. |
| UI revoked | Observe an assignment refusal after revoking the reviewer | 0% | After deleting its grant, clicking the same reviewer row still delivered the exact session path to the plain command. |
| UI fallback | Ensure no plain Pi resume is attempted | 0% | A fixture-only inert `pi` executable recorded the working directory and exact target separately for each click and exited 82. The experiment did **not** launch a real unisolated Pi. |

**6/11 criteria met (54.5%).** The four history clicks were separately measured after their respective workspace activations, with fresh event offsets; unrelated version probes were not counted. The configured `agentCmdOverrides.pi` value was written and read back in this renderer before the trials. That round trip did not establish that the history row would use it. This result does not invalidate the [single-role success](2026-11-23-pi-orca-history-ui.md); the cause of the difference has not been isolated. Absence of a usable Pi behind the sentinel is not successful revocation.

The end-to-end run was **not green**: its final no-fallback assertion failed. Separately, `python3 -m pytest -q scripts/test_pi_isolated_launch.py` with the real installed packages passed 22/22 tests of the unchanged repository launcher. These tests do not cover the renderer's command choice. Keep the main profile unchanged; next trace the command selected for each specific history row and establish an enforced gate (or block that launch surface) before enabling it.
