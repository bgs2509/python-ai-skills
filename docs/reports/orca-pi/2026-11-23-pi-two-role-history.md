# Two Pi roles in one Orca history panel

Follow-up to [single-role history resume](2026-11-23-pi-orca-history-ui.md), `python-ai-skills-pd0.2`. Orca 1.4.269, Pi 1.6.0, Linux; private desktop, synthetic home, independent Git checkouts, separate assignments and writable states. No change to the main profile or launcher. Two synthetic transcripts had different UUIDs/titles and the normal sandbox `cwd=/workspace`.

**Decision: do not deploy whole role profiles under Orca's history scan root.** It made discovery work without copies or symbolic links, but the scanner also indexed a session-shaped file deliberately placed outside the role's history directory. This is a host indexing boundary, not evidence that one sandbox read another sandbox's files.

| Stage | Criterion | Success | Evidence |
| --- | --- | ---: | --- |
| Discovery control | Compare an unconfigured layout with a known-positive scan | 100% | The installed Orca scanner process returned zero Pi rows with both fixture states outside its scan root. Moving the same trees under the root yielded both rows. This is not proof about all Orca configurations. |
| Scanner | Discover both exact original paths, not copies or aliases | 100% | With private role directories under the synthetic host's `.pi/agent/sessions/`, both returned UUID/path pairs exactly matched their files. |
| Desktop UI | Display both role histories in one panel | 100% | Actual `Agents` → `All` → refresh on the private desktop displayed both distinct fixture titles at once. The final repeat completed with exit 0 including cleanup. |
| Restore: worker | Open the discovered worker path for its assigned checkout | 100% | The launcher consumed the scanner result directly; real sandboxed worker Pi returned the worker UUID over RPC. |
| Restore: reviewer | Open the discovered reviewer path for its assigned checkout | 100% | Same test with the reviewer grant returned the distinct reviewer UUID. |
| Isolation | Keep both writable states private to their respective roles | 100% | Both running Pi processes wrote under their own `/profile`; neither saw the other transcript, sibling host state or host scan root at the tested paths. |
| Authorization | Reject the other role's discovered path in both directions | 100% | Worker with reviewer path and reviewer with worker path each got explicit refusal, exit 2. |
| Scan boundary | Index only files in each role's assigned session directory | 0% | Negative control **failed**: a third valid-looking synthetic transcript in `reviewer/scratch/`, not in `reviewer/sessions/`, appeared as a third row. Both original rows remained. This was measured with the installed scanner, not inferred from code. |
| Desktop launch | Select either UI row and route it to the correct assignment automatically | 0% | Not tested with two assignments in a single desktop. The two RPC runs supplied the proper assignment explicitly. The single-role UI click from the previous report does not establish multi-role routing. |

**7/9 criteria demonstrated (77.8%).** The next experiment should expose only the two assigned session directories to the host scanner, leave other role state outside that view, and repeat the scratch-file negative control. Only after that should the same UI selection be tested against both assignments. A visible title or a transcript UUID must not grant access by itself.
