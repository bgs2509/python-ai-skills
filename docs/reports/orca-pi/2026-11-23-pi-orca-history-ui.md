# Orca Agent Session History: resume a Pi terminal from the UI

`python-ai-skills-pd0.2`. Linux, Orca 1.4.269, Pi 1.6.0, separate desktop, synthetic transcript with a known UUID, disposable Git checkout and synthetic host home. The positive and revoked trials clicked **Resume in New Tab** on the same unique row in the actual renderer. No terminal creation, hand-built resume command, provider database injection or plugin API call was substituted for the click. Results apply to the history UI, not `agent.resume` or the user's main profile.

| Stage | Criterion | Success | Evidence |
| --- | --- | ---: | --- |
| UI | Reach the actual history panel | 100% | Dismissed first-run onboarding on the private display. The Agents panel showed `Agent Session History`, `Local Linux` and a refresh action. A click behind onboarding was not counted. |
| Discovery | Automatically discover arbitrary isolated role state with no host-side setup | 0% | Not demonstrated. Successful discovery used the fixture host's Pi history location. No host-wide history access was given to Pi. |
| Discovery | Find and select the intended history entry | 100% | In `All` scope after refresh the panel showed one Pi session with the unique fixture title and enabled `Resume in New Tab`. The workspace view did not establish this result. |
| Directory guard | Refuse history resume from outside the assigned checkout | 100% | First click opened a new terminal in the synthetic home; the launcher refused the working directory, exit 2. Opening a terminal tab alone was not success. |
| Path guard | Refuse a noncanonical transcript alias even from the assigned checkout | 100% | After activating the correct Git workspace, Orca supplied the transcript via a symbolic link from the fixture home into the assigned state. One exact-ID request, exit 2, no matching RPC response. No path check was relaxed. |
| Valid grant | Restore the selected session with matching checkout and canonical transcript | 100% | Made the scanned directory itself the disposable assignment's state (no symbolic link). The same UI action issued one exact `--session` request in the assigned checkout; real sandboxed Pi returned 22 matching UUID replies. |
| Revoked grant | Reject the same UI action for the same session | 100% | Removed the assignment, verified the prior RPC wrapper exited and the stream stopped, then repeated the click. One request in the same checkout, explicit missing-assignment refusal, exit 2, zero matching replies. |
| Fallback | Verify no plain-Pi fallback on the measured history clicks | 100% | The ordinary Pi sentinel remained untouched on the positive and revoked paths and on the alias refusal. |

**7/8 demonstrated (87.5%).** This validates history selection and authorization under the stated configuration. It does not provide a permanent discovery design across separate role states. Do not put several roles in a shared writable Pi profile or permit arbitrary path aliases to reproduce this result. No production code or default Orca profile changed. See also the independent [sleep/restart/activation tests](2026-11-23-pi-slept-desktop-restart.md).
