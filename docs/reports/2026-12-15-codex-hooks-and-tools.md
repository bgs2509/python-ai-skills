# Codex hooks and development tools audit

Audit date: 2026-12-15. Scope: the current checkout and its effective local Codex configuration. The recommendations below implement the direction in [ADR-006](../adr/ADR-006-modular-codex-workflows.md). This audit records observations and proposed changes. Runtime migration is pending.

## Effective Codex hooks

Codex CLI 0.177.4 returned 19 enabled, trusted handlers and zero configuration errors from `hooks/list` for this checkout. Fifteen handlers came from the user file `~/.codex/hooks.json` and four from [the project](../../.codex/hooks.json). The [project configuration](../../.codex/config.toml) enables hooks. A trusted handler can run when its matcher and internal conditions match. The inventory establishes eligibility, not invocation counts. [Codex hook loading and trust](https://learn.chatgpt.com/docs/hooks)

| Source and event | Handler | Disposition and evidence |
|---|---|---|
| Project · SessionStart | `bd codex-hook SessionStart` | Keep. Covers startup, resume and clear. |
| Project · PreCompact | `bd codex-hook PreCompact` | Keep. Checks Beads context before manual or automatic compaction. |
| Project · PostCompact | `bd codex-hook PostCompact` | Keep. Schedules Beads context refresh after compaction. |
| Project · UserPromptSubmit | `bd codex-hook UserPromptSubmit` | Keep with the compaction handlers. Verify restoration on the next prompt when migrating. |
| User · SessionStart | `bd prime --hook-json` | Deduplicate for projects with native Beads hooks. Preserve coverage for other checkouts that rely on the global hook. |
| User · SessionStart | Workflow reminder | Retire. Hard-coded GRACE steps repeat the workflow and conflict with ADR-005. |
| User · PreToolUse, Bash | `rtk-announce.sh` | Retire. It announces a potential rewrite. Codex has no corresponding rewrite handler in this inventory. |
| User · UserPromptSubmit | `USER PROMPT DETECTED` | Retire. Constant diagnostic output provides no task context. |
| User · UserPromptSubmit | Transcript line count | Retire. Counts file lines on each prompt. The count cannot measure context use or message count. |
| User · UserPromptSubmit | MarkItDown | Keep for document intake. Check the existing path-resolution issue `python-ai-skills-1ds` before relying on @-prefixed paths. |
| User · SessionStart, UserPromptSubmit, PreToolUse, PermissionRequest, PostToolUse, SubagentStart, SubagentStop, Stop, Interrupt | Orca bridge, nine handlers | Keep under Orca ownership while using Orca. The handlers forward lifecycle events conditionally. Avoid copying this integration into the skill collection. |

The two read-only Beads startup commands returned identical additional context of 5,769 characters each with the same synthetic startup input. Both registrations match startup and resume. Client-side deduplication and actual billed tokens were outside this check. Changes to trusted definitions require a fresh trust check. The user file affects other repositories.

## Git and pre-commit

Git resolves `core.hooksPath` to [the Beads hooks](../../.beads/hooks/). All five wrappers are executable and `bd hooks list` reports them installed. Retain the managed wrappers. The separate `.git/hooks/pre-commit` is dormant here. The [bootstrap template](../../claude-home/git-template/pre-commit) still matters for new checkouts that use it.

| Event | Decision |
|---|---|
| pre-commit | Preserve both the Beads handler and the explicit repository pre-commit invocation. This is the active commit gate. |
| prepare-commit-msg | Keep the Beads-managed message handler. |
| post-checkout | Keep Beads integration for checkout changes. |
| post-merge | Keep Beads integration for merges. |
| pre-push | Keep Beads integration for authorized pushes. |

The [pre-commit configuration](../../.pre-commit-config.yaml) contains seven checks. Keep `gitleaks-staged`, `glossary-check`, `principles-ssot` and `scripts-regression-tests`. Adapt path filters and the principles test as sources move. Preserve `hook-regression-tests` for retained hooks. Retire `settings-template-json` with the Claude template. Split `settings-render-tests` before retiring its Claude cases because the [installer tests](../../scripts/test_install_claude_symlinks.py) also check shared skill discovery, links and client-specific behavior. The inventory assertion currently expects 71 skills.

## Claude template inventory

The [template](../../claude-home/settings.json.template) defines 22 event registrations. These are separate from the Codex inventory. Shared implementations can have another caller. The [source directory](../../claude-home/hooks/) includes launchers, helper modules and tests. Count registrations by event, not by file.

| Event | Registrations | Recommendation for Codex |
|---|---|---|
| SessionStart | Workflow reminder, hook statistics digest | Retire the duplicate reminder. Keep statistics only as an on-demand diagnostic if retained hooks still produce data. |
| PreCompact | `bd prime` | Use the project Beads hooks already loaded. |
| PreToolUse · Bash | `block-no-verify.sh` | Preserve the protection. A Codex-specific implementation needs tests against actual shell event payloads. |
| PreToolUse · Bash and EnterWorktree | `branch-name-check.sh` twice, backed by `branch-name-check.py` | Reuse the branch policy and check real Codex branch creation paths. These handlers currently enforce nothing in Codex. |
| PreToolUse · Bash | `rtk-rewrite.sh`, `rtk-announce.sh` | Retire automatic rewriting and announcements. Keep raw verification output. |
| PreToolUse · Agent and Write | Independent verification reminder, XML reminder | Put verification in the shared procedure. Retire the broad XML reminder with the legacy workflow. |
| PreToolUse · Read and Task | `big-read-nudge.sh`, `delegation-pool-nudge.sh` | Retire client-specific hints. Use scoped retrieval and central model selection. |
| PreToolUse · Skill | `skill-finish-guard.sh`, `principles-inject.sh`, `task-level-inject.sh` | Keep the canonical Git finish path and references to principles and risk rules. Retire injection tied to the old client. |
| PostToolUse · Edit or Write | `regen-xml-on-spec-edit.sh` | Retire after checking generated XML consumers. The two generated summaries have a separate purpose from GRACE markup. |
| Stop | `explanation-terms.sh` with its Python helper, `glossary.py stop` | Keep terminology policy and staged glossary enforcement. Reconsider additional reminders only after measuring missed violations. |
| UserPromptSubmit | Transcript count, `git-finish-router.sh`, `question-memo-inject.sh`, `glossary.py memo` | Retire the counter and repeated instructions. Preserve Git routing, question conventions and the project glossary in their canonical sources. |

The hook regression suite passed 420 tests. These validate the existing code. Codex event coverage requires separate integration checks. No checkout, merge, push or live compaction was triggered for this inventory.

## Model routing observations

The [registry](../../claude-home/model-registry.json) currently starts the planner and reviewer lists with the same binding. Its full GLM reviewer uses a Claude-based runner. The local Codex profile `glm` selects full GLM 5.3 with high effort, while the repository's `--mode=glm` mapping selects Flash. The local model catalogs confirm supported settings. No live GLM review was attempted. The previous Qwen search attempt lacked a public web search tool. Test capabilities before assigning work and pass only the inputs needed for that operation.

## Search probes

The test used three known targets from this investigation. Each service received the same objective and search terms via its anonymous hosted MCP endpoint. Exa was asked for five results. Parallel used its default output. Counts below are characters in returned text, not model tokens. The initial local capture truncated Parallel responses, so the complete paired requests were repeated with a larger capture limit.

| Target | Exa | Parallel |
|---|---|---|
| [Superpowers benchmark](https://github.com/rhiever/superpowers-benchmark) | Repository found, 13,668 characters | Repository found, 27,886 characters |
| [ProgramBench TDD archive](https://github.com/kunchenguid/programbench-bench) | Repository found, 13,733 characters | Repository found, 28,586 characters |
| [AI Projects post 5779](https://t.me/turboproject/5779) | Matching channel and post number via tg.me, 13,863 characters | Related republication, 27,067 characters |

The Telegram mirror could not be opened independently during this probe. Both services located both GitHub targets. This small sample tests retrieval of known sources. Different result limits prevent generalizing the size difference. Pilot [Exa MCP](https://exa.ai/mcp) for bounded retrieval and [Parallel MCP](https://docs.parallel.ai/integrations/mcp/quickstart) as a second index for gaps. Both offer rate-limited keyless access. Compare matched answer quality and actual model usage before committing to a provider. [Exa prices](https://exa.ai/pricing) · [Parallel prices](https://docs.parallel.ai/getting-started/pricing)

## Code navigation probe

The checkout had 259 tracked Markdown files and 85 Python files before this report. Use text search for prose, configuration, commands and literal strings. For symbol references in larger Python projects, pilot [Serena](https://oraios.github.io/serena/01-about/020_programming-languages.html) with the [ty language server](https://docs.astral.sh/ty/features/language-server/). The probe exercised ty 1.4.0 directly over LSP, with no persistent client configuration. Serena integration remains untested.

Scope was the [audit-loop skill](../../Skills/audit-and-progress/audit-loop/). The [parser](../../Skills/audit-and-progress/audit-loop/lib/codex_parse.py) contains a repeated entry-point name and a function whose name is also a data field. These cases test false matches and missed imports.

- Whole-word search for `main` returned 10 Python lines. LSP returned the selected declaration and its call, both in the parser.
- Whole-word search for `fingerprint` returned 32 Python lines. LSP returned only the declaration and one local call until the library directory was added to the import path. With that path it also found six calls in [the tests](../../Skills/audit-and-progress/audit-loop/tests/test_codex_parse.py) and resolved the definition from the test. The tests modify the import path dynamically.

Use semantic results together with text search when renaming, especially for dynamic imports and string references. An empty reference list is inconclusive until the import paths and workspace root are verified. A [preliminary study](https://arxiv.org/abs/2608.13568) on other models also found that the benefit depends on the task.
