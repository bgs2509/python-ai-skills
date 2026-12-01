# Launch Codex with Qwen

## Shared launch procedure

1. Use `codex-qwen` with profile `spark-qwen` and reasoning effort `medium`. This requirement takes precedence over general role-based routing. Open the catalog referenced by the profile's `model_catalog_json` setting and select the Qwen model variant whose `default_reasoning_level` matches the required effort.
2. If the current session already uses the required model and effort, execute the authorized scope directly. Otherwise, start a delegated run with `codex --profile <profile> --model <model> -c model_reasoning_effort=<effort> exec`. Use the values selected above and add the inputs and options required by the calling skill.
3. If the calling skill permits resuming a delegated run, use `exec resume` with the same profile, model, and explicit effort. Follow the calling skill's rules for interruptions and unavailable runners.
4. Independently verify the result of delegated work using the calling skill's checks. Follow that skill's timing and evidence requirements.

## Background delegation

Use the shared launch procedure for an explicitly eligible mechanical step in a skill or for public web lookup below. The skill's own instructions define the eligible inputs and output. Keep audits, substantive reviews, research analysis, planning, and other work requiring deep reasoning in the calling workflow. The calling agent owns decisions, approvals, and final verification.

Pass the minimum inputs and a bounded output request. Use `exec --sandbox read-only` and ask the worker to return data or a draft. The calling agent verifies the response against the sources and saves or publishes the result.

Start the worker only if independent work can proceed immediately. Use the calling session when there is no independent work or the runner is unavailable. If a delegated result is still pending when needed, continue locally and discard the late result. These rules cover background delegation and public lookup. The documented launch and interruption policies for `git-finish` and `vacancy-intake` govern those runs.

## Public web lookup

Delegate a concrete public query to collect source URLs, dates, and passages that support the requested facts. Keep the research question, source evaluation, and synthesis in the calling session. Follow its source, connector, and documentation requirements.

Use the worker's connected public search tool, such as `search_service.web_run` in Codex Apps. Add `--json` to the `exec` command and confirm a successful search event. Independently open the relevant sources before relying on them. If search is unavailable or the worker cannot return sources, use the calling session's normal search path.
