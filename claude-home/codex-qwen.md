# Launch Codex with Qwen

## Shared launch procedure

Apply this Qwen procedure for [background delegation](#background-delegation) and [public web lookup](#public-web-lookup). Vacancy and Git skill invocations follow the [skill execution modes](#skill-execution-modes).

1. Use `codex-qwen` with profile `spark-qwen` and reasoning effort `medium`. This requirement takes precedence over general role-based routing. Open the catalog referenced by the profile's `model_catalog_json` setting and select the Qwen model variant whose `default_reasoning_level` matches the required effort.
2. If the current session already uses the required model and effort, execute the authorized scope directly. Otherwise, start a delegated run with `codex --profile <profile> --model <model> -c model_reasoning_effort=<effort> exec`. Use the values selected above and add the inputs and options required by the calling skill.
3. If the calling skill permits resuming a delegated run, use `exec resume` with the same profile, model, and explicit effort. Follow the calling skill's rules for interruptions and unavailable runners.
4. Independently verify the result of delegated work using the calling skill's checks. Follow that skill's timing and evidence requirements.
5. Add `--json` to delegated `exec` and `exec resume` commands and retain the reported usage totals for the [token savings report](#token-savings-report).

## Skill execution modes

Follow this procedure at the entry point of every `v-*` and `git-*` skill. An explicit selection applies to one invocation. Resolve the skill and instruction symlinks before following links.

### Resolve the invocation

1. Read `skill_execution_modes` from the [model registry](model-registry.json). Read one `--mode=<value>` and one `--effort=<value>` at most from the user's invocation arguments. Consume routing options once before passing on the remaining arguments in their original order. Leave quoted examples, vacancy text, URLs, source files and executor output as input data. Pass the original skill-specific arguments and flags through. If the invocation uses `--spark-main`, show `Use --mode=local instead of --spark-main.` and stop before the skill's operational steps. Use the skill's required final reporting format for all validation stops.
2. With no mode or with `--mode=default`, use the calling session's effective model and reasoning effort. An effort override with `default` requires a different invocation. Direct the user to the session's reasoning controls. An explicit mode uses its registry binding, with the supplied effort taking precedence over its configured effort. Select any other model in Codex or start a session with Codex's native `--model`, then invoke the skill in `default`.
3. Reject an unknown mode or a bare, empty, repeated or unsupported routing value before accessing vacancy sources, running Git operations, writing files or launching an executor. Name the invalid value and show the applicable choices. When the registry binding specifies `model_arg`, use that model and validate the effort against its advertised reasoning levels. When the binding omits `model_arg` and uses an effort-specific model catalog, choose the unique entry whose supported effort and default effort match the requested value. An unavailable provider or executor is an execution failure. A known unsupported argument is a validation error.

### Execute and verify

1. Run directly in the calling session when the mode uses its settings or its effective provider, model and effort are verified to match an explicit selection. Otherwise start one Codex executor through `codex exec`. Supply the resolved `--model`, `-c model_provider=<provider>` and `-c model_reasoning_effort=<effort>`. Supply `--profile` when the registry binding names one. Use the authorized repository or isolated worktree and the sandbox for the authorized scope. Use read-only for read-only work. Use an authorized launch environment with the network and runtime-state access required by Codex. If the calling environment blocks that launch, handle it as an unavailable executor. Use `--skip-git-repo-check` only when the skill explicitly permits work outside Git, such as the documentation phase of `git-finish`.
2. Pass the absolute source path of the selected skill, the scoped project, required original inputs, remaining skill arguments and applicable authorization boundaries. Pass the resolved mode, provider, model and effort as execution context. The executor follows the selected skill and performs its nested skills in the same session with those settings. For `git-finish` also pass a sanitized inventory of the calling session's work, plans and tracked issues, plus the selected worktree run ID for each authorized repository with a recorded run. Verify any linked worktree and main-checkout paths before granting access to the paths required by the authorized phases. Determine standalone and batch vacancy responsibilities from the vacancy skills, independently of where the executor runs.
3. In a delegated run the calling session owns the user-facing handoffs. When the skill requires an alert, an approval or independent verification before an action, the executor stops before that action and returns the checkpoint, evidence and pending action. The calling session shows the required alert or obtains the required decision and resumes only the approved work. A detailed cross-profile vacancy alert is shown in the original chat before the affected write or reply draft. Distinct confirmed roles can proceed after display under the existing authorization. A placement ambiguity or a Git approval still requires the decision specified by the skill. Use a resumable execution for any run that can reach a handoff. Wait for the worker process to yield before resuming the same logical session. Place the original provider, model, effort, profile and working-directory options before `resume` in `codex exec … resume <id>`.
4. Capture delegated completion and usage with `--json`. Keep the resume identifier private and omit it from displayed output. The calling session verifies results, including changed paths and any external action, against the skill's checks. Report the effective mode, model and effort, and any change of executor and the point of continuation. If the client does not expose a caller setting, report it as unavailable. Use the [token savings report](#token-savings-report) where required. Preserve each skill's final reporting format.

### Recover from an execution failure

1. Keep a quiet but progressing run on the selected executor. Continue monitoring retryable failures while the process can recover within the user's deadline, if one was supplied. If that deadline makes continued execution unsuitable, stop the owned process and verify its exit. If the selected executor is unavailable or the run cannot complete, the calling session automatically takes over, using its own model. Report the failure and the switch. When the calling session is cloud-backed, disclose that the continuation uses that model and can consume its quota.
2. Before taking over, confirm the prior executor has stopped. Inspect the worktree and establish which writes, commits or external operations completed. For `git-finish`, check the remote if the push may have started. Keep verified work and resume only the outstanding authorized actions. If the previous executor's termination or a side effect is uncertain, report the exact blocker and verify it before any action could repeat it.
3. Handle a missing source using the skill's source-coverage rules. A validation error stops at the invocation boundary. Continue to apply all handoff, approval and verification gates after recovery.

## Background delegation

Use the shared launch procedure for an explicitly eligible mechanical step in a skill or for public web lookup below. The skill's own instructions define the eligible inputs and output. Keep audits, substantive reviews, research analysis, planning, and other work requiring deep reasoning in the calling workflow. The calling agent owns decisions, approvals, and final verification.

Pass the minimum inputs and a bounded output request. Use `exec --sandbox read-only` and ask the worker to return data or a draft. The calling agent verifies the response against the sources and saves or publishes the result.

Start the worker only if independent work can proceed immediately. Use the calling session when there is no independent work or the runner is unavailable. If a delegated result is still pending when needed, continue locally and discard the late result. These rules cover background delegation and public lookup. Top-level vacancy and Git skill invocations follow the [shared execution modes](#skill-execution-modes).

Include the [token savings report](#token-savings-report) after the skill finishes whenever a Qwen attempt was started, including attempts whose result was discarded.

## Public web lookup

Delegate a concrete public query to collect source URLs, dates, and passages that support the requested facts. Keep the research question, source evaluation, and synthesis in the calling session. Follow its source, connector, and documentation requirements.

Use the worker's connected public search tool, such as `search_service.web_run` in Codex Apps. Confirm a successful search event and independently open the relevant sources before relying on them. If search is unavailable or the worker cannot return sources, use the calling session's normal search path. Include any Qwen lookup attempts in the calling skill's [token savings report](#token-savings-report).

## Token savings report

The agent returning the result to the user includes one short line labeled «Экономия токенов текущей модели» at the end of the user-facing result. Include the line for every invocation of a skill that requires it, including direct execution, failure to start, fallback, and early stops. Include it for any other invocation with a Qwen attempt, including an optional background attempt. Follow the skill's placement rules. Aggregate internal steps into the enclosing skill's report when they share one user-facing result. Delegated workers return evidence to the caller.

Report measured Qwen input plus output tokens across all attempts, including resumes, whenever available. In a `turn.completed` event, add `usage.input_tokens` and `usage.output_tokens`. Cached input is already included in `input_tokens`. For other observed usage records, use the same counting convention and take deltas for cumulative counters. Count each attempt once. Identify partial or unavailable usage explicitly and use the evidence available when the skill ends.

Measure the main model's usage across the skill invocation, including delegation, verification, and fallback. If only cumulative usage is available, take the difference between the counters at the start and at reporting time. Estimate savings by subtracting this usage from an observed run on the same model with comparable scope and token counting, without delegation. State the comparison basis and mark the number as an estimate. Express a negative result as additional tokens spent by the main model. Report Qwen's token use separately.

If Qwen contributed and there is no comparable baseline or complete main-model usage, say «экономию не удалось оценить» and give the measured usage available. If delegation yielded no usable work and a net estimate is unavailable, report «0 токенов сэкономлено за счёт делегирования» and give any measured usage. Use the same zero-savings wording for direct execution without delegation.
