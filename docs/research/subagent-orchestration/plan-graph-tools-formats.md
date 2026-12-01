# Planning graph tools and formats for LLM agents

Research snapshot dated **2026-10-13**. **[README]** indicates a repository page read during the original research. **[snippet]** indicates an excerpt from search results. **[blog]** identifies a third-party account or index. The original search made about 19 tool calls. The Beads author post returned HTTP 403. The researcher did not open the Aider implementation or the Task Master and Linear documentation indicated below. See the [research report](report.md) for the synthesis.

## 1. Task trackers and dependency graphs

Of the trackers sampled here, Beads explicitly calculates readiness from blocking relationships and presents that graph as persistent agent memory. The reviewed Task Master and CCPM material names dependency fields. It leaves the algorithms for computing readiness and detecting cycles unverified.

### Beads

- `bd ready` lists tasks with no open blockers. Closing a task releases its dependents. Graph relationships include `blocks`, `related`, and `parent-child`. The README describes `bd dep add <child> <parent>` and relationship types including `relates-to`, `duplicates`, `supersedes`, and `replies-to`. Hierarchical task IDs appear as `bd-a3f8`, `bd-a3f8.1`, and `bd-a3f8.1.1`. Cross-repository dependencies use `external:` references resolved through `external_projects`. [Beads README](https://github.com/steveyegge/beads) [README].
- The experimental HTTP mode uses `bd serve` and `bd connect`. It updates `is_blocked` on writes, so `bd recompute-blocked` has no effect in that mode. The README leaves the embedded calculation unspecified. [Beads README](https://github.com/steveyegge/beads) [README].
- Dolt is a versioned SQL database with cell-level merges. The default `bd init` stores the embedded database under `.beads/embeddeddolt/` with one writer. `bd init --server` supports concurrent writers. Synchronization uses `bd dolt push` and `bd dolt pull` with `refs/dolt/data` on the Git remote. `.beads/issues.jsonl` is an export. References to an authoritative JSONL file and an SQLite cache describe earlier versions. The inspected README revision was not recorded. [Beads README](https://github.com/steveyegge/beads) [README].
- Beads describes summarizing closed tasks through memory decay to conserve context. The README supplied no figures and linked to a `BENCHMARKS.md` file outside the research scope. It showed 27.8k stars, while search excerpts showed 17.9k and 25.7k stars. [Beads README](https://github.com/steveyegge/beads) [README].
- A search excerpt of the Beads introduction said Steve Yegge had accumulated 605 Markdown plan files at varying degrees of staleness and that agents forgot state between sessions. The article returned HTTP 403. A secondary article also argues that flat Markdown plans often lack explicit priority and dependency data and agents rarely update them as work progresses. [Yegge's introduction](https://steve-yegge.medium.com/introducing-beads-a-coding-agent-memory-system-637d7d92514a) [snippet], [secondary account](https://levelup.gitconnected.com/a-coding-agent-framework-with-memory-and-issue-tracking-combined-b75122828ee1) [snippet] [blog].

### Claude Task Master

- Dependencies use lists of predecessor IDs in `tasks.json`. Subtasks use dotted IDs such as `"1.1"`. The task structure evidence came from an indexed excerpt. [Task structure index](https://glama.ai/mcp/servers/@eyaltoledano/claude-task-master/blob/2d1211bfb32752b2b1130c9ce7f49b6217244f60/docs/task-structure.md) [snippet].
- `task-master next` reports the next task. The reviewed README did not disclose the selection algorithm, and the researcher did not find `validate-dependencies` or `fix-dependencies` there. It documents `--with-dependencies` and `--ignore-dependencies` on `task-master move`. The researcher inferred a default file of `.taskmaster/tasks/tasks.json` from an excerpt. The coordinator subsequently checked that default and its legacy counterpart against the repository. [Task Master README](https://github.com/eyaltoledano/claude-task-master) [README], [indexed instructions](https://cdn.jsdelivr.net/npm/task-master-ai-notion@0.26.0/assets/AGENTS.md) [snippet], [coordinator follow-up](coordinator-verified-facts.md).

### CCPM

- In the reviewed version, natural-language instructions invoke the skill. The older v1 branch used `/pm:*` commands. The documented workflow moves from a PRD under `.claude/prds/<name>.md` to an epic under `.claude/epics/<name>/epic.md` and task files with acceptance criteria and estimates. The default is up to ten tasks per epic. GitHub synchronization creates an issue for the epic and sub-issues, names local task files by issue number, and creates a worktree. It uses `gh-sub-issue` for issue hierarchy and falls back to task lists if the extension is missing. [CCPM README](https://github.com/automazeio/ccpm) [README].
- Task files include `depends_on`, `parallel`, and `conflicts_with`. `parallel: true` identifies candidates for simultaneous execution. The README identifies files as the source of truth and also describes GitHub Issues as holding project state and comments as an audit trail. It leaves conflict resolution between local and GitHub state unspecified. [CCPM README](https://github.com/automazeio/ccpm) [README].

### Linear and Backlog.md

- Linear offers a hosted MCP server at `mcp.linear.app/mcp`. The official documentation for blocking relationships and sub-issues was not checked. An indexed third-party server listed `create-issue-relation`, `view-issue-relations`, and `delete-issue-relation` for relationships such as blocks and duplicates. Parent-child support varied across indexed servers. [Hosted server account](https://docs.mcpbundles.com/blog/linear-mcp-server), [relationship tool index](https://policylayer.com/tools/tacticlaunch-mcp-linear/linear-createissuerelation), [server documentation index](https://glama.ai/mcp/servers/@cosmix/linear-mcp/blob/8593fc468966c2d9e1d9d429ad578469c6073644/README.md) [snippet] [blog].
- Backlog.md stores Markdown tasks in Git with IDs such as `TASK-1`. Its CLI covers tasks, documentation, and architecture decision records. Setup offers CLI instructions, an MCP connector, or neither. The excerpt recommends CLI instructions. The original search left the dependency graph and on-disk task format unverified. [Backlog.md README excerpt](https://cdn.jsdelivr.net/gh/MrLesk/Backlog.md@main/README.md) [snippet].

### Inferences and limits

A new session can use `bd ready` to find work without reading a full plan. The Task Master and CCPM descriptions leave some readiness and cycle behavior open. Hosted trackers offer human-facing issue visibility, while a repository-local tracker keeps task state near the code and may need explicit synchronization between machines. The research did not compare the effects of those choices.

## 2. Codebase representation and code knowledge

### GRACE

- The MIT-licensed GRACE 4.2.1 README describes a contract-first methodology using semantic markup. Context files for requirements, technologies, and principles live under `.grace/context/`. `.grace/graph/index.xml` and the documents it references use `GD-*`, `M-*`, and `DF-*` anchors. `.grace/verification/index.xml` uses deterministic `V-M-*` anchors. Active and archived changes live under `.grace/changes/`. [GRACE marketplace](https://github.com/osovv/grace-marketplace) [README].
- The workflow initializes GRACE, fills in context, specifies and plans the change, then executes it with `$grace-init`, `$grace-spec`, `$grace-plan`, and `$grace-execute`. The README describes `grace-refresh` as identifying drift and proposing reconciliations, without implementation detail. `grace status` reports stale plans, scope conflicts, and whether observed Git drift is explained. [GRACE marketplace](https://github.com/osovv/grace-marketplace) [README].
- `grace lint` checks markup, contract completeness, and the shape of `MODULE_MAP`. Export verification covers TypeScript and JavaScript with partial support for Python and Dart. Other languages rely on the declared map. The README reported a command timeout of 600 seconds and the repository showed 253 stars. The README supplied no measured effectiveness, benchmark, or case study. [GRACE marketplace](https://github.com/osovv/grace-marketplace) [README].
- Public skill indexes describe `MODULE_CONTRACT`, `MODULE_MAP`, and `START_BLOCK` / `END_BLOCK`. One index suggested blocks of about 500 tokens could be navigated effectively, without providing evidence. The similarly named arXiv entries 2609.04442 and 2607.09175 concerned other subjects. [GRACE explainer index](https://skills.cat/skills/osovv/grace-marketplace/grace-explainer), [secondary project index](https://awesome.ecosyste.ms/projects/github.com%2Fosovv%2Fgrace-marketplace) [snippet] [blog].

The initial search examined the GRACE 4 layout and could not trace the `docs/*.xml` layout used by the repository. The coordinator's later check traced it to GRACE 3.x. The code implementing `grace-refresh` and `MODULE_MAP` was outside the search. [Coordinator follow-up in the report](report.md#comparison-with-this-repositorys-workflow-in-october-2026).

### Aider repository maps, Serena, and Graphiti

- A secondary Aider account describes tree-sitter building a graph of definitions and references, with personalized PageRank using identifiers in the chat. The map includes high-ranking definitions up to a token budget. RepoMapper independently implements a similar approach using NetworkX, grep-ast, tiktoken, and a disk tag cache invalidated when files change. Its author says it uses no Aider code. The original `repomap.py` was not read. [Aider overview](https://pyshine.com/aider/), [RepoMapper index](https://glama.ai/mcp/servers/@pdavis68/RepoMapper/tree/3ef8914b3a2271695ac9e4b07ce1e8bf5a4c9be6), [token-budget discussion](https://github.com/NousResearch/hermes-agent/issues/535) [snippet] [blog].
- Serena exposes MCP tools that operate on symbols, backed by a language server or a paid JetBrains plugin. Indexed counts of supported languages differed between more than 40 and more than 20. Another excerpt warned of obsolete commands in marketplace installs. Serena's official README and the installation warning were outside direct verification. [Serena listing](https://docsearch.algolia.com/mcp/docs/repo/oraios/serena), [installation account](https://alguidelines.dev/docs/agentic-coding/communityresources/tools/serena-mcp/) [snippet] [blog].
- Graphiti tracks the time of an event and the time it was recorded and supports queries about a particular point in time. Its MCP server exposes episodes, entities, relationships, and hybrid search. The excerpts described starting Neo4j in Docker. A vendor listing says conflicting facts are marked superseded, a claim the original research did not independently verify. Graphiti is designed for facts and conversations. [Graphiti](https://github.com/getzep/graphiti), [Graphiti Core 0.18.6](https://pypi.org/project/graphiti-core/0.18.6/), [Zep listing](https://thegtmdirectory.com/tools/zep) [snippet].

### Inferences and limits

GRACE describes modules, and Aider ranks code symbols. Beads and CCPM describe planned work. Comparing plan and code state requires access to both representations. GRACE's structure checks validate the form and completeness of artifacts. Export checks have the language coverage described above. The research found zero independent evaluations of task selection quality or stale-plan frequency for these tools.

## 3. Evidence on the format an agent reads and updates

| Source | Finding | Evidence |
| --- | --- | --- |
| [2026 SQL study](https://arxiv.org/pdf/2605.29676) | Across 11 models and YAML, Markdown, JSON, and TOON, the study found no significant overall effect on accuracy from format. Per-model changes ranged from −7.7% to +2.7%. TOON was compact, but models unfamiliar with it during pretraining produced less structurally sound outputs. The gap was smaller for larger models. | [snippet]. The archived excerpt did not preserve the comparison base for the range. |
| [Let Me Speak Freely?](https://arxiv.org/pdf/2408.02442) | Costs per 1,000 records were close for text, JSON, XML, and YAML. YAML was least expensive on LLaMA 3 8B. For Claude 3 Haiku, structured formats cost about USD 0.29–0.30 per 1,000 records compared with USD 0.20 for plain text. | [snippet]. |
| [Markdown token estimate](https://tianpan.co/blog/2026/04/23/markdown-beats-json-output-format-tax) | A blog estimated 34–38% fewer tokens for Markdown than JSON with the same nested content, and said XML used the most tokens. | [blog], numbers unverified. |
| [Public Markdown-KV experiment](https://claude.ai/public/artifacts/9b26cb0b-55ea-4bb5-82f6-58ae97a3a265) | The artifact reported that Markdown-KV had the highest accuracy across 1,000 queries and used about 2.7 times as many tokens as CSV. The artifact labels its own content unverified. | [blog], numbers unverified. |
| [TOON comparison](https://medium.com/softserve-technical-communication/rethinking-llm-inputs-json-against-toon-and-markdown-kv-b713bcbe7eb5) | A secondary account says the official benchmark showed about 40% fewer tokens than JSON and slightly higher accuracy. Its October 2025 experiment reported lower accuracy and concluded that results depend on the input structure and model. | [blog]. |
| [Format selection blog post](https://tianpan.co/blog/2026/05/07/context-format-decision-agent-reasoning-json-markdown-plain-text) | Recommends strict JSON or enforced schemas for outputs consumed by a parser. | [blog]. |

The researched tasks were SQL generation and extraction. No study here measures the rate of edits made incorrectly when updating a Markdown checklist versus an XML plan or the accuracy of selecting ready tasks from a dependency graph. A controlled comparison would hold the coding tasks fixed and measure edit accuracy and task selection in each format. An explicit schema supports executable validation regardless of model performance.

## 4. Keeping plan state synchronized with code and execution

- Beads recalculates `is_blocked` on writes in HTTP mode and releases blockers when tasks close. A generated export of task state reduces reliance on manually synchronized copies. [Beads README](https://github.com/steveyegge/beads) [README].
- GRACE 4 documents lint stages named current, baseline, target, and final. It describes failing validation when the runtime is absent. `grace status` reports Git drift. The reviewed description of `grace-refresh` gives no implementation details. [GRACE marketplace](https://github.com/osovv/grace-marketplace) [README].
- CCPM records progress locally and synchronizes it to GitHub. Its convention names commits `Issue #N: ...`. [CCPM README](https://github.com/automazeio/ccpm) [README].

These checks cover task state, artifact validation, or explicit drift reporting. The study found neither a general mechanism that automatically rebuilds a plan graph from code nor a measurement of how long a plan stays current. GRACE's export checks provide a narrower check against code for the supported languages.

## 5. Questions for this repository's workflow

1. Compare Beads task readiness with the repository's existing checks before changing the workflow.
2. Check the GRACE artifact layout and CLI version. The coordinator's follow-up established the origin of the October 2026 layout. [GRACE version follow-up](report.md#comparison-with-this-repositorys-workflow-in-october-2026).
3. Compare equivalent tasks in Markdown and YAML or JSON if format accuracy matters. Record edit errors, correct task selection, and token use for the models that will execute the plans.
4. Treat blog token savings as hypotheses until measured in that setup.
