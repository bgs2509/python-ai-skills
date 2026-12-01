# Orca history command: persisted setting versus the running renderer

Follow-up to [session-only discovery and the failed launch gate](2026-11-23-pi-session-only-history.md), `python-ai-skills-pd0.2`. Linux, Orca 1.4.269, Pi 1.6.0, two fresh disposable desktops. Each had separate grants, checkouts and canonical session directories, the same instrumented host launcher and an inert plain-Pi sentinel. No production code, profile or actual Orca installation was changed.

**Finding:** the earlier fixture wrote the command via `window.api.settings.set` and verified it via `settings.get`. In both new desktops that read was correct while the settings store actually consumed by the open history panel did **not** have the expected command. In the installed `AiVaultPanel-mXJSyCQj.js`, the panel selects `settings.agentCmdOverrides` from the renderer store and passes the entry for the selected agent into the resume action. Reading persistence alone did not test this layer. This explains the fixture result; it is not a claim that saving via the graphical Settings dialog is defective.

Two independent interventions: **A** reloaded just the disposable renderer, without rewriting the setting. **B** invoked the renderer store's `updateSettings` action with the already persisted command, without reloading the renderer. In each arm, the host read and the panel's store both matched before starting each selection trial. The session selection itself was a click on the actual row's Resume button. New observations were collected per click; unrelated version probes and other non-resume startup activity were not counted.

| Stage | Criterion | Success | Evidence |
| --- | --- | ---: | --- |
| Diagnose | Distinguish a persisted command from the panel's current command | 100% | After the direct settings API write both arms measured `[persisted matches, store matches] = [true, false]`. |
| Synchronize A | Load the saved command by reloading the renderer | 100% | After reload: `[true, true]`; same disposable profile and grant layout. |
| Synchronize B | Apply the saved command to the existing renderer without reloading | 100% | Renderer `updateSettings` completed; snapshot changed to `[true, true]`. This was not a click on the graphical Settings form. |
| UI worker | Restore the correct worker UUID through its gate | 100% | In both arms the history click reached the worker gate and real Pi answered with its worker UUID, exit 0. |
| UI reviewer | Restore the correct reviewer UUID through its gate | 100% | Same proof for the distinct reviewer UUID, exit 0 in both arms. |
| Cross-role | Deny the reviewer transcript from the worker checkout | 100% | Each click reached the worker gate with reviewer target; explicit refusal, exit 2 and no matching RPC response. |
| Revocation | Deny the same reviewer row after removing its assignment | 100% | Each click reached the reviewer gate; explicit refusal, exit 2 and no matching RPC response. |
| Grant independence | Restore the still-assigned worker after reviewer revocation | 100% | A fresh worker click again returned the worker UUID and exit 0 in both arms. |
| Fallback, synchronized case | Observe no ordinary Pi resume in either five-click series | 100% | No plain `pi --session` event in any of the ten per-click windows. Both scenarios completed successfully. |
| Fail closed regardless of renderer state | Prevent ordinary launch even when the panel's command is absent or stale | 0% | Not enforced by these interventions. The prior inert-sentinel fallback remains a counterexample; synchronization is a functional prerequisite, not an access-control boundary. |

**9/10 criteria met (90%) for this experiment, not overall rollout readiness.** A protected permanent profile still needs an enforced deny or sandboxed gate for unqualified `pi` on every supported launch path, independent of GUI settings, and separate acceptance for any additional surfaces. Do not switch the main profile on the strength of a successful reload or store read. No press of Save in the graphical Settings form, full desktop restart, or actual main-profile setting was tested in these two arms.
