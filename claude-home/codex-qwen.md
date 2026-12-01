# Launch Codex with Qwen

1. Use `codex-qwen` with profile `spark-qwen` and reasoning effort `medium`. This requirement takes precedence over general role-based routing. Open the catalog referenced by the profile's `model_catalog_json` setting and select the Qwen model variant whose `default_reasoning_level` matches the required effort.
2. If the current session already uses the required model and effort, execute the skill directly. Otherwise, start a delegated run with `codex --profile <profile> --model <model> -c model_reasoning_effort=<effort> exec`. Use the values selected above and add the inputs and options required by the calling skill.
3. If the calling skill permits resuming a delegated run, use `exec resume` with the same profile, model, and explicit effort. Follow the calling skill's rules for interruptions and unavailable runners.
4. Independently verify the result of delegated work using the calling skill's checks. Follow that skill's timing and evidence requirements.
