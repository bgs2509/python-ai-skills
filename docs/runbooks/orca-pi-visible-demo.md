# Try an Orca/Pi worker in a visible window

Scope: one supervised, synthetic terminal task; Beads `python-ai-skills-pd0.2.1`. This is not a native Chat integration, a migration of the everyday Orca profile, or a requirement for unattended operation.

## On the Linux validation machine

The local helper is `~/.local/share/orca-pi-manual/a543dde/orca-pi-manual`. This is a machine-local prototype, not a distributed command. It uses committed launcher sources at `a543dde`, a fresh private Orca profile, and `Xephyr` with X authority (no TCP listener). Pi still runs under the assigned sandbox. Launch from a local graphical session with `DISPLAY` available; do not use `sudo`. The ordinary desktop may stay open.

1. In a regular terminal, run `H="$HOME/.local/share/orca-pi-manual/a543dde/orca-pi-manual"`, then `"$H" prepare` once and `"$H" open`. The fresh root is `~/.local/state/orca-pi-manual-v1`. Do not overwrite an existing profile or reuse a conflicting display. In the new window select **Terminal UI**, not Chat, and **Pi**; complete onboarding. Keep the launcher terminal open.
2. In a second regular terminal run `"$HOME/.local/share/orca-pi-manual/a543dde/orca-pi-manual" connect`. This registers the two independent demo clones, opens **Manual Pi coordinator**, and issues only those two grants.
3. In the **Manual Pi coordinator** shell run `orca-pi-demo ask`. When prompted, type: `Read units.txt, multiply units_per_box by boxes, and return the product as a number. Do not edit any files.` Select the `worker` workspace and inspect the new Pi terminal. Expected final line: `ANSWER-…-323` (17 × 19). The unique prefix is assigned by the helper. `ready` alone is not task completion.
4. Return to the *original* coordinator terminal. Run `orca-pi-demo status`, then `orca-pi-demo done 323` after inspecting the response, then `orca-pi-demo status` again. `done` checks the fresh assigned Spark final, the exact native terminal evidence, and the original clean checkout before calling `finish`. The success receipt is `{"dispatchState":"succeeded","taskState":"completed"}`. This numeric-answer verifier is only for the demo, not arbitrary coding work.
5. If start is uncertain, use `orca-pi-demo inspect` from the original terminal. Do not resend. Revoke the demo grants with `"$HOME/.local/share/orca-pi-manual/a543dde/orca-pi-manual" revoke` in the second regular terminal, then close the nested window or interrupt the launcher.

## Verification boundaries

| Check | Result | Evidence |
| --- | ---: | --- |
| Local bootstrap and pins | 100% | `prepare` on a disposable home produced independent clones, matching pins and no grants. |
| Displayed window and coordinator shell | 100% | A disposable nested X session showed an Orca window; `connect` registered the clones and created the coordinator terminal. This was not the user's graphical session. |
| Assigned Spark worker and native completion | 100% | Separately verified by the [installed transport acceptance](../reports/2026-11-25-pi-bwrap-info-fd.md), not by the manual GUI helper sequence. |
| Human operates the full sequence in their local GUI | 0% | Not yet run. Do not claim GUI-only or regular-profile support. |

See the [host transport runbook](orca-pi-host-transport.md) for the actual dispatch, evidence and completion contracts.
