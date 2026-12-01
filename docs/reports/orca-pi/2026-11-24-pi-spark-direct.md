# Configured Qwen service: host positive control and worker network boundary

Scope: `python-ai-skills-pd0.3`. The existing Pi provider is `spark`, API `openai-completions`. The selected model alias for this check was `qwen38-flash-next-off`. No endpoint path, resolved address, credential command, token or raw transcript is published.

| Stage / criterion | Success | Evidence and limit |
| --- | ---: | --- |
| Respect the owner's exclusion throughout the experiment | 0% | The assistant mistakenly started another disposable Ollama CPU sweep. Stopped its own sandbox before the full-input run completed, verified the processes and temporary input file were gone. Excluded all sweep measurements from acceptance. They do not establish scaling or performance of Spark. |
| Identify the existing Pi provider | 100% | Matched the installed provider configuration and service project's Pi setup documentation; no new serving software or intermediary needed. |
| Establish an accessible HTTP endpoint from the host | 100% | Unauthenticated model catalog request returned HTTP 401. This is not a successful model call. |
| Obtain a correct authenticated model answer in Pi on the host | 100% | Host Pi CLI used only the configured Spark provider in a temporary agent directory, existing host authentication, no tools, project context, skills, extensions, MCP or saved session. A fresh synthetic arithmetic question returned the exact expected integer. Assistant metadata: `spark`, `qwen38-flash-next-off`, `stop`, 3 output tokens; Pi exit 0. Wall time 1.33 s for one short CLI run, not a full-prompt benchmark. |
| Locate the network boundary | 100% | Host TCP connection to one resolved service address succeeded. The real acceptance role entry launched Pi in the assigned worker checkout; its RPC shell reported DNS lookup failure (`EAI_AGAIN`) and TCP failure (`ENETUNREACH`, errno 101) using the same numeric destination. No host credential was given to the worker. This entry check was not an Orca dispatch. |
| Get a model reply from the isolated worker | 0% | Blocked before authentication by the current network boundary. No worker inference latency is available. |
| Complete the coordinator-to-worker coding task using Spark | 0% | Not run; host model success cannot qualify a worker dispatch, fix, review, or integration. |
| Revoke temporary assignment and leave the profile parked | 100% | Removed the test grant; same entry refused a fresh worker with exit 2. Grants empty. No host service restarted or network setting changed. |

Next decision: whether to authorize an acceptance-only, destination-scoped path and separately scoped model authentication for the worker. Do not share the host network, primary credentials, or a whole model provider configuration as a shortcut. Keep the existing endpoint and the normal desktop unchanged.
