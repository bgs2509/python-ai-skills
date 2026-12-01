# Claude Code plugins and workflows for subagent orchestration

Research snapshot dated **2026-10-13**. The researcher read GitHub repository pages and official Claude Code documentation. The GitHub CLI was unavailable in the research environment. GitHub displays rounded star counts. The extracted pages did not provide last-push or release dates for this inventory. The coordinator subsequently checked some dates and issue titles. The researcher used explicit archive notices and inferred the plan structure only where the pages supplied relevant details. The Workflow tool, hooks reference, and worktrees reference were outside this reading. [Coordinator-verified facts](coordinator-verified-facts.md), [research report](report.md).

## 1. Tool inventory

A dash indicates information the researcher did not collect from the repository page. Dates checked separately appear in the [coordinator's note](coordinator-verified-facts.md).

| Repository | GitHub stars | License shown | Archive status shown | Workflow from the repository page |
| --- | ---: | --- | --- | --- |
| [obra/superpowers](https://github.com/obra/superpowers) | 298.5k stars | MIT | — | Two- to five-minute tasks, a subagent per task, and review of each task |
| [github/spec-kit](https://github.com/github/spec-kit) | 141.1k stars | MIT | — | Constitution → specify → plan → tasks → implement → converge |
| [open-gsd/gsd-core](https://github.com/open-gsd/gsd-core) | 10.5k stars | MIT | — | Discuss → Plan → Execute → Verify → Ship, parallel waves, `STATE.md`, and `CONTEXT.md` |
| [gsd-build/get-shit-done](https://github.com/gsd-build/get-shit-done) | 64.3k stars | MIT | Archived 2026-06-26 | Development moved to GSD Core |
| [bmad-code-org/BMAD-METHOD](https://github.com/bmad-code-org/BMAD-METHOD) | 54.1k stars | Unconfirmed. A secondary summary said MIT. | — | Clarify → Plan → Build and verify → Learn and adjust. Product, architecture, UX, development, and test perspectives. Stable v6.12 and v7 preview alpha. |
| [eyaltoledano/claude-task-master](https://github.com/eyaltoledano/claude-task-master) | 28.2k stars | MIT with Commons Clause | — | Tasks, `expand_task` subtasks, and explicit dependencies |
| [ruvnet/ruflo](https://github.com/ruvnet/ruflo) | 74.5k stars | MIT | — | Advertises more than 100 agents, swarm topologies, and a goals plugin |
| [automazeio/ccpm](https://github.com/automazeio/ccpm) | 8.4k stars | MIT | — | PRD → epic → task files, GitHub Issues sync, and a worktree per task |
| [wshobson/agents](https://github.com/wshobson/agents) | 40.6k stars | MIT | — | Marketplace with 94 plugins, 202 agents, 184 skills, and 105 commands |
| [Yeachan-Heo/oh-my-claudecode](https://github.com/Yeachan-Heo/oh-my-claudecode) | 39.9k stars | MIT | — | `team-plan` → `team-prd` → `team-exec` → `team-verify` → `team-fix` loop, state in `.omc/` |
| [SuperClaude-Org/SuperClaude_Framework](https://github.com/SuperClaude-Org/SuperClaude_Framework) | 23.9k stars | MIT | — | 20 agents, seven modes including Orchestration, and 30 commands including `/spawn`, `/workflow`, and `/task` |
| [Pimzino/claude-code-spec-workflow](https://github.com/Pimzino/claude-code-spec-workflow) | 3.9k stars | MIT | — | Requirements → Design → Tasks → Implementation, with `/spec-status` |
| [VoltAgent/awesome-claude-code-subagents](https://github.com/VoltAgent/awesome-claude-code-subagents) | 25.7k stars | — | — | The badge showed 161 subagents and the list contained 167 entries, including four external repository links |
| [hesreallyhim/awesome-claude-code](https://github.com/hesreallyhim/awesome-claude-code) | 55.6k stars | License file shown, type unconfirmed | — | Curated skills, agents, status lines, and plugins |
| [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official) | 37.8k stars | Apache-2.0 | — | Official marketplace with `plugins/` and `external_plugins/`. The page did not confirm `feature-dev`. |

The address initially used for SuperClaude, `SuperClaude-Org/SuperClaude`, returned HTTP 404. The `_Framework` repository above was accessible. Ruflo's page said it succeeded Claude Flow. Its badges and support links still referenced `ruvnet/claude-flow`, a repository address the researcher did not open separately.

## 2. Mechanisms described by the projects

### Superpowers

The `writing-plans` skill uses tasks estimated at two to five minutes. The README describes `subagent-driven-development` as its most thorough execution option, with a fresh subagent and review for each task. The page leaves the file format and plan updates unspecified. A flat list is the researcher's inference from the description. [Superpowers](https://github.com/obra/superpowers).

### GitHub Spec Kit

A project writes its constitution once. Each feature moves through specification, planning, tasks, implementation, and convergence via `/speckit-*` skills. Convergence follows implementation. The README leaves dispatch, task format, and plan updates unspecified. [Spec Kit](https://github.com/github/spec-kit).

### GSD Core and its archived predecessor

GSD Core plans work to fit a fresh context and dispatches parallel waves. Each worker starts with a fresh 200,000-token context. Verify checks the work and generates repair plans before a phase can close. `STATE.md` and `CONTEXT.md` persist across sessions. The README shows waves and leaves the plan file format and dependency graph unspecified. The previous Get Shit Done repository became read-only on June 26, 2026, and points to GSD Core as the active project. [GSD Core](https://github.com/open-gsd/gsd-core), [Get Shit Done archive](https://github.com/gsd-build/get-shit-done).

### BMAD Method

A brief leads to a specification, architecture, and plan. The page mentions a choice of planning paths, specialized product, architecture, UX, development, and test perspectives, a Build and verify phase, and persistent records of decisions. Named agents and artifact details were outside the extracted material. The page identified v6.12 as stable and v7 as an alpha preview. [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD).

### Claude Task Master

The task manager exposes tasks and subtasks to IDE agents. `--with-dependencies` and `--ignore-dependencies` on tag-to-tag moves indicate explicit task relationships. The README leaves the task file layout, dispatch, verification, and state updates unspecified. The repository's license adds a Commons Clause restriction to MIT terms. [Task Master](https://github.com/eyaltoledano/claude-task-master), [coordinator follow-up](coordinator-verified-facts.md).

### Ruflo

The project describes a layer around Claude Code and Codex with more than 100 agents and hierarchical, mesh, and adaptive swarm topologies with consensus. Its goals plugin decomposes objectives and tracks progress. The format is unspecified. The page warns that creating a mission records intent and leaves implementation to later work. [Ruflo](https://github.com/ruvnet/ruflo).

### CCPM

CCPM writes PRDs under `.claude/prds/`, epics under `.claude/epics/<feature>/epic.md`, and separate files for tasks. The task fields `depends_on`, `parallel`, and `conflicts_with` express dependencies, opportunities to run concurrently, and file conflicts. A task runs in its own Git worktree. The GitHub sync uses `gh-sub-issue` to create sub-issues under the epic issue, with a task-list fallback. The page records state in files and issues and gives no detailed account of verification or plan updates. [CCPM](https://github.com/automazeio/ccpm).

### Agents marketplace

The repository describes 94 plugins, 202 agents, 184 skills, and 105 commands. It presents commands as named workflows and agents as instructions for specialists. The page documents a library and leaves any execution engine unconfirmed. [Agents](https://github.com/wshobson/agents).

### oh-my-claudecode

Team mode runs the staged `team-plan`, `team-prd`, `team-exec`, `team-verify`, and `team-fix` loop. The README lists tmux panes for Codex, Gemini, Antigravity, Grok, and Cursor. Its persistent mode continues until verification confirms completion. `.omc/` may contain plans, logs, handoffs, prompts, and transcripts. The README recommends treating it as local state. The plan format was unverified. [oh-my-claudecode](https://github.com/Yeachan-Heo/oh-my-claudecode).

### SuperClaude Framework

The README reports seven modes, 20 agents, and 30 commands. It describes context-sensitive coordination and lists commands such as `/brainstorm`, `/design`, `/estimate`, `/spawn`, `/task`, and `/workflow`. Plan format and gates were unverified. [SuperClaude Framework](https://github.com/SuperClaude-Org/SuperClaude_Framework).

### Claude Code Spec Workflow

Its requirements stage captures user stories and acceptance criteria, followed by design, tasks, and implementation. A dashboard and `/spec-status` display task state. How it writes status was unverified. Development moved to an MCP version, with limited updates to the Claude Code version. [Claude Code Spec Workflow](https://github.com/Pimzino/claude-code-spec-workflow).

### Catalogs and official marketplace

VoltAgent and Awesome Claude Code organize public agent definitions and resources. The former lists 167 entries alongside a badge of 161. The latter page did not expose its full README taxonomy. The official Anthropic marketplace page showed two plugin directories without confirming individual plugin contents. [VoltAgent](https://github.com/VoltAgent/awesome-claude-code-subagents), [Awesome Claude Code](https://github.com/hesreallyhim/awesome-claude-code), [official marketplace](https://github.com/anthropics/claude-plugins-official).

## 3. Official Claude Code mechanisms

### Subagents

- Invoke a subagent through its `description`, an @-mention, or `claude --agent <name>` for a session. Definitions are Markdown with YAML front matter in project or user agent directories, or supplied through `--agents`.
- The documentation gives a default limit of 20 concurrent subagents controlled by `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`. The default nesting limit is three levels. A value of 1 for `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` disables nesting.
- Each subagent gets its own context and returns a summary. A `/subtask` fork inherits the session history.
- `isolation: worktree` creates a temporary Git worktree from the default branch. The documentation warns that detailed results from many subagents consume context and suggests separate sessions for large parallel assignments.
- The guide describes chaining and a read-only Plan subagent. It leaves orchestration policy to the workflow.

[Subagent documentation](https://code.claude.com/docs/en/sub-agents).

### Agent teams

- Agent teams are experimental and disabled by default. The documentation enables them with `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`.
- A lead and teammates each use a session. They communicate through a shared task list and a mailbox stored as JSON files in the local team inbox directory.
- Shared tasks have pending, in-progress, or completed states and dependencies. A pending task becomes available when its dependencies close.
- `TeammateIdle`, `TaskCreated`, and `TaskCompleted` hooks can reject or return feedback with exit code 2.
- A teammate can send a plan to the lead for approval. The documentation describes an automatic lead review path.
- `/resume` does not restore in-process teammates in this snapshot. Task state can lag. The guide describes one team per session and no team nesting. Split panes need tmux or iTerm2 and are unavailable in the VS Code terminal, Windows Terminal, and Ghostty.
- Team sessions cost substantially more than one session. The guide suggests three to five teammates and recommends a single session or subagents for work that is sequential or touches the same files.

[Agent teams documentation](https://code.claude.com/docs/en/agent-teams).

### Plugins

A plugin uses a `.claude-plugin/plugin.json` manifest and can contain skills, agents, hooks, MCP servers, or mods. A marketplace uses `.claude-plugin/marketplace.json`. Claude Code links the official marketplace when an interactive session starts for the first time. The name and description of each automatically invoked skill or agent occupy context on each turn. The full text loads on use. [Plugin documentation](https://code.claude.com/docs/en/plugins).

The Workflow tool or `workflow-authoring` skill, hooks reference, and worktree reference were outside the original reading. The worktree statements above came from the subagent documentation. [Worktrees documentation](https://code.claude.com/docs/en/worktrees).

## 4. Dependency graphs, waves, and checklists

- **Explicit dependencies** are documented by CCPM, Claude Task Master, and native agent teams.
- **Parallel waves** are documented by GSD Core. The reviewed material leaves their underlying dependency representation unconfirmed.
- **Phases with unverified task formats** appear in Spec Kit, Claude Code Spec Workflow, BMAD, and oh-my-claudecode.
- **Small tasks that may form a linear list** appear in Superpowers. The inference comes from its README description and the lack of visible dependencies.
- **Plan structure unverified** applies to Ruflo and SuperClaude. The Agents marketplace primarily supplies agent and workflow definitions.

## 5. Constraints to check before adoption

The archive notice and migration details matter when choosing between GSD Core and its predecessor. Claude Code Spec Workflow also moved active development to its MCP version. Task Master's Commons Clause changes the licensing terms. Ruflo distinguishes task creation from completion. `.omc/` may contain prompt and transcript data. The agent-team documentation describes an experimental interface, delayed task state, and resume limits. The subagent documentation gives context costs as a reason to limit the number of verbose workers. [GSD archive](https://github.com/gsd-build/get-shit-done), [Claude Code Spec Workflow](https://github.com/Pimzino/claude-code-spec-workflow), [Task Master](https://github.com/eyaltoledano/claude-task-master), [Ruflo](https://github.com/ruvnet/ruflo), [oh-my-claudecode](https://github.com/Yeachan-Heo/oh-my-claudecode), [agent teams documentation](https://code.claude.com/docs/en/agent-teams), [subagents documentation](https://code.claude.com/docs/en/sub-agents).

The researcher did not sample user reports from each project. One proposed follow-up was to read highly reacted-to open issues. The coordinator checked five issue page titles separately. [Coordinator-verified facts](coordinator-verified-facts.md).

## 6. Shortlist by workflow requirement

For a dependency graph, CCPM documents files and GitHub sub-issues, while native agent teams document a shared task graph with experimental status. For phase-based development, Spec Kit had the most stars among the sampled tools with explicit specification phases, and GSD Core documents phase verification and repair plans. For agent dispatch and a verify-and-fix loop, oh-my-claudecode is a candidate based on its README. Ruflo describes greater scale and cautions that recorded mission state does not establish completed work. Worktree-isolated subagents provide an official Claude Code option.

The sampled repository pages left last-push dates unresolved. The coordinator's check resolved seven of those dates across the archive. The underlying plan formats for Spec Kit, BMAD, Ruflo, and GSD Core, the Workflow tool, and a systematic review of issue reports remain open.
