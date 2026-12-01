# Persistent acceptance profile: both histories restored and both grants revoked

`python-ai-skills-pd0.2`. Linux, Orca 1.4.269, Pi 1.6.0. This is the same installation and desktop data directory as the [persistent startup test](2026-11-23-pi-persistent-startup.md), not a disposable replica. The ordinary profile was not used.

**Local change:** moved the two original transcripts, retaining all prior records and both UUIDs, into `~/.local/state/orca-pi-acceptance-v1/home/.pi/agent/sessions/{worker,reviewer}/`. A session-info display name was appended to each synthetic history. The locally pinned launcher now mounts only the assigned role's canonical history directory inside its sandbox; scratch and other state remain outside the scanner root. Its pinned digest was updated. For UI automation only, the private starter can accept two inherited debugging pipes; no TCP debugging port is used. The repository launcher and default Orca installation were not changed.

| Stage | Criterion | Success | Evidence |
| --- | --- | ---: | --- |
| Preparation | Preserve both prior histories and identities | 100% | Byte prefix retained; 5 pre-existing worker records and 4 reviewer records; UUIDs unchanged. |
| Discovery | Find both records in the actual persistent history panel | 100% | Opened `Agents` → `All`, refreshed. Matched two visible, enabled `Resume in New Tab` buttons by each rendered row's exact session UUID **and** canonical file path. Both visible previews use the same synthetic first prompt; display text alone is not a reliable selector. |
| Worker grant | Restore worker through its row | 100% | Exactly one new terminal handle in the worker workspace. Sent only an RPC `get_state` query to this new handle; real Pi returned `worker-session-uuid`. No terminal launch command was substituted for the click. |
| Reviewer grant | Restore reviewer through its row | 100% | One new reviewer terminal; the response reported `reviewer-session-uuid`. |
| Reviewer revoked | Repeat the click on the same row after deleting the reviewer grant | 100% | New reviewer terminal showed `Pi launch refused` and the missing `reviewer.json`. Opening a tab was not counted as a successful restore. |
| Independence | Restore worker again after reviewer revocation | 100% | Fresh worker terminal returned the original worker UUID. |
| Worker revoked | Repeat the worker click after deleting its grant | 100% | New worker terminal showed explicit refusal for missing `worker.json`. |
| Park | Retain histories, stop this desktop and leave no active assignments | 100% | Both grants absent, no matching acceptance desktop processes at cleanup; both transcript files retained. |

**8/8 (100%) for these criteria.** The final complete run had five clicks: three matching UUID responses and two explicit missing-grant refusals. An early attempt read whichever terminal was active and was discarded: its output belonged to a different workspace. The final test subtracted the pre-click terminal list from the post-click list scoped to the selected workspace and used only the unique new handle. Successful sessions were closed before the subsequent trial. The denial observation is terminal output; exit codes and Bubblewrap process counts were not measured in this run. No claim is made about native chat, plugin `agent.resume`, automatic startup restore, or coordinator worker launches.
