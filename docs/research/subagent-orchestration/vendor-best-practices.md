# Vendor best practices: orchestrating agents and long multi-phase tasks

Snapshot date: 2026-10-13. The original researcher fetched the cited pages using WebFetch. WebFetch returns a model-extracted rendering of each page, so the quotes below are the extracted text, not byte-verified copies. Items marked **[snippet]** come only from search result summaries and were not fetched. Items marked **[unverified]** are secondary or aggregator claims. See the [research report](report.md) for the synthesis.

## 1. Anthropic: multi-agent research system

Source: https://www.anthropic.com/engineering/multi-agent-research-system (published Jun 13, 2025)

### Takeaway
Multi-agent pays off only for breadth-first, heavily parallel work, and it costs far more tokens.

### Cited findings
- Pattern: "orchestrator-worker pattern, where a lead agent coordinates the process while delegating to specialized subagents"; subagents return "condensed findings" to the lead.
- Helps: "multi-agent systems excel at valuable tasks that involve heavy parallelization"; "most coding tasks involve fewer truly parallelizable tasks than research".
- Hurts: domains where all agents must share the same context or have many dependencies are poor fits; agents are "not yet great at coordinating and delegating in real time".
- Cost: "agents typically use about 4× more tokens than chat interactions"; "multi-agent systems use about 15× more tokens than chats".
- Result: the multi-agent setup "outperformed single-agent Claude Opus 4 by 90.2% on our internal research eval"; on BrowseComp, "token usage by itself explains 80% of the variance" (three factors together explained 95%).
- Parallelism: "the lead agent spins up 3-5 subagents in parallel rather than serially"; "cut research time by up to 90% for complex queries".
- Subagent brief: "Each subagent needs an objective, an output format, guidance on the tools and sources to use, and clear task boundaries."
- Effort scaling: "Simple fact-finding requires just 1 agent with 3-10 tool calls".
- Tools: "each tool needs a distinct purpose and a clear description"; rewriting tool descriptions "resulted in a 40% decrease in task completion time for future agents".
- Evaluation: started with "about 20 queries representing real usage patterns"; LLM-as-judge with a 0.0-1.0 score plus pass/fail was most consistent with humans; for state-changing agents the authors favor end-state evaluation.

### Inferences
- The 90.2% and 15x numbers are for read-only research on one internal eval. They do not transfer directly to sequential code-writing work; the article itself says coding has fewer parallelizable tasks.

### Gaps
- No single-agent versus multi-agent token multiplier is given separately from the chat comparison.

## 2. Anthropic: effective harnesses for long-running agents

Source: https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents (published Nov 26, 2025)

### Takeaway
The harness keeps state outside the context window through an initializer session, a JSON feature list, a progress file, and git checkpoints.

### Cited findings
- Initializer: "The very first agent session uses a specialized prompt that asks the model to set up the initial environment", including "an initial git commit that shows what files were added".
- Feature list: a JSON file where each entry has "category", "description", "steps", and "passes"; all start as failing. Agents may "edit this file only by changing the status of a passes field". "It is unacceptable to remove or edit tests because this could lead to missing or buggy functionality." JSON was chosen because "the model is less likely to inappropriately change or overwrite JSON files".
- Progress file: "write summaries of its progress in a progress file" (`claude-progress.txt`), kept "alongside the git history".
- Git: "commit its progress to git with descriptive commit messages", so the model can "revert bad code changes and recover working states".
- Testing: "Only mark features as 'passing' after careful testing"; test "as a human user would" with browser automation.
- Session start: read git logs and progress files, read the feature list, choose "the highest-priority feature that's not yet done", start with an `init.sh`.
- Failure modes named: "Claude declares victory on the entire project too early"; "Claude marks features as done prematurely"; "leaves the environment in a state with bugs or undocumented progress"; spends time "figuring out how to run the app".

### Inferences
- The structure matches the GRACE pattern of a plan file plus a status-only edit rule. The article gives no evidence on whether the JSON-format choice improves outcomes beyond the authors' observation.

### Gaps
- No numeric success rates in the fetched text.

## 3. Anthropic: effective context engineering for AI agents

Source: https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents (published Sep 29, 2025)

### Cited findings
- "Context is a critical but finite resource for AI agents." Context "must be treated as a finite resource with diminishing marginal returns."
- Compaction: "summarizing its contents"; "The art of compaction lies in the selection of what to keep versus what to discard".
- Structured note-taking: "the agent regularly writes notes persisted to memory".
- Sub-agents: return "only a condensed, distilled summary of its work (often 1,000-2,000 tokens)".
- Just-in-time retrieval: agents keep references and load data "dynamically... at runtime using tools", rather than "pre-processing all relevant data up front".

## 4. Anthropic: building effective agents

Source: https://www.anthropic.com/engineering/building-effective-agents (published Dec 19, 2024; the page notes that "much of the tooling landscape described in this post has changed")

### Cited findings
- Workflows: "orchestrated through predefined code paths"; agents: "dynamically direct their own processes and tool usage".
- Orchestrator-workers: "a central LLM dynamically breaks down tasks, delegates them to worker LLMs, and synthesizes their results"; subtasks "determined by the orchestrator based on the specific input".
- Default advice: "we recommend finding the simplest solution possible, and only increasing complexity when needed."
- Cost: "Agentic systems often trade latency and cost for better task performance"; "compounding errors".
- Tools: "plan to invest just as much effort in creating good agent-computer interfaces (ACI)"; "Poka-yoke your tools"; "always require absolute filepaths".

## 5. Anthropic: Claude Code best practices

Source: https://code.claude.com/docs/en/best-practices (official docs, current; no publication date shown in the fetched text)

### Cited findings
- Core constraint: "The context window is the most important resource to manage."
- Verification: "Give Claude a check it can run: tests, a build, a screenshot to compare." Without a check, "'looks done' is the only signal available". Options listed: prompt-level criteria, `/goal` condition, a Stop hook that blocks until the check passes, or a verification subagent.
- Explore, plan, code: plan mode for exploration; the page says planning "adds overhead" and to skip it "if you could describe the diff in one sentence".
- Writer/Reviewer pattern: one session writes, a fresh session reviews. "A fresh context improves code review since Claude won't be biased toward code it just wrote."
- Subagents for investigation: "Since context is your fundamental constraint, use subagents to keep research out of it."
- Spec handoff: "have Claude interview you... write a complete spec to SPEC.md", then "start a fresh session to execute it."
- Clearing: "If you've corrected Claude more than twice on the same issue in one session... `/clear` and start fresh."
- Adversarial review: "Before treating a task as done, have a subagent review the diff in a fresh context and report gaps." The same page warns that a reviewer "will usually report some" gaps, so tell it to flag only correctness and requirement gaps.
- Fan-out: `claude -p` in a loop with `--allowedTools` and `--permission-mode dontAsk`, test on 2-3 files first.

## 6. Anthropic: Claude Code subagents and agent teams docs

Sources: https://code.claude.com/docs/en/sub-agents and https://code.claude.com/docs/en/agent-teams (current official docs; the fetched text carries no publication date).

### Cited findings
- Subagent use: "Use one when a side task would flood your main conversation with search results, logs, or file contents you won't reference again". Keep the main conversation for tasks needing "frequent back-and-forth", "multiple phases share significant context", or a quick targeted change.
- Isolation: a subagent "doesn't see your conversation history... or the files Claude has already read"; it returns "one summary".
- Nesting: by default a subagent "can spawn subagents of its own, up to three layers below the main conversation"; `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1` turns nesting off. Note: an earlier draft of this note said subagents cannot spawn subagents; the fetched page corrects that.
- Concurrency: "when 20 subagents are running in a session, spawning another... fails".
- Cost: subagents "spend tokens of its own while it runs"; a fork "costs less than a fresh subagent" because it reuses the prompt cache.
- Agent teams: "experimental and disabled by default"; "Agent teams add coordination overhead and use significantly more tokens than a single session. They work best when teammates can operate independently. For sequential tasks, same-file edits, or work with many dependencies, a single session or subagents are more effective."
- Teams: "Start with 3-5 teammates for most workflows"; "Having 5-6 tasks per teammate"; "Avoid file conflicts... Break the work so each teammate owns a different set of files."
- Limitations: no session resumption for in-process teammates; no nested teams; task status can lag.
- Token multipliers for teams: the docs defer to a costs page that the original researcher did not read. The "three to four times" and "near 7x in plan mode" figures are third-party or unconfirmed **[unverified]**.

## 7. Cognition: "Don't build multi-agents"

Source: https://cognition.com/blog/dont-build-multi-agents (fetched via 301 redirect from cognition.ai; byline date 06.12.25, i.e. Jun 12, 2025, by Walden Yan)

### Cited findings
- Principle 1: "Share context, and share full agent traces, not just individual messages".
- Principle 2: "Actions carry implicit decisions, and conflicting decisions carry bad results".
- Recommendation: "you should by default rule out any agent architectures that don't abide by them"; "in 2025, running multiple agents in collaboration only results in fragile systems".
- Example: a Flappy Bird clone where one subagent built a Super Mario-style background and another built a bird that "doesn't look like a game asset".

### Follow-up
- A tweet dated Apr 22, 2026 links to a post titled "Multi-Agents: What's Actually Working" by Walden Yan. The [attempted Cognition follow-up](https://cognition.com/blog/multi-agents-whats-actually-working) returned HTTP 404, so the text was not read.
- Only aggregator summaries were found **[unverified]**. They say Devin keeps writes single-threaded, uses code-review loops between separate coding and review agents, and "smart friend" escalation from small to large models. Also "hierarchical delegation" with manager agents. One aggregator reports "2 bugs per PR with 58% being severe" for Devin Review, with no primary source.

## 8. OpenAI: long-horizon tasks with Codex

Sources: https://developers.openai.com/blog/run-long-horizon-tasks-with-codex (no publication date on the page; it references GPT-5.2 from Dec 2025, so likely early 2026, and press coverage dates it to Feb 2026 **[unverified]**) and https://developers.openai.com/cookbook/articles/codex_exec_plans (ExecPlans, archived)

### Cited findings
- Loop: "It's better at multi-step execution (plan → implement → validate → repair)"; "if validation fails, repair before moving on"; "Run validation after each milestone".
- Durable memory: "The most important technique was durable project memory." Spec, plan, constraints, and status are written in markdown that the agent "could revisit repeatedly".
- Documentation.md: "the shared memory and audit log"; Plan.md with "Milestones small enough to complete in one loop".
- Numbers: "about 25 hours uninterrupted, used about 13M tokens, and generated about 30k lines of code". The author calls it an experiment.
- ExecPlan (cookbook): "a design document that a coding agent can follow". Required sections include `Progress`, `Surprises & Discoveries`, a `Decision Log`, and `Outcomes & Retrospective`. "Every stopping point must be documented here"; "Validation is not optional"; include how to run tests and observe the system.
- The cookbook page says it "has enabled Codex to work for more than seven hours from a single prompt". It is archived, with no date.
- Parallelism: the blog gives no subagent advice; it mentions worktrees to "isolate runs, keep diffs reviewable".

### Snippet-only [snippet]
- Codex CLI `/goal` command shipped in v0.128.0 (Apr 30, 2026), per press coverage. Not verified against the OpenAI changelog.
- OpenAI paper (Jun 2026) on user request lengths: 25.6% of sampled users had at least one request estimated over eight hours of human work. Not fetched.

### Gaps
- OpenAI Agents SDK handoff docs were not fetched in this session.

## 9. Cursor

Source: https://cursor.com/blog/agent-best-practices (found via search; not fetched) **[snippet]**
- Plan mode toggled with Shift+Tab; "the agent then researches the codebase, asks clarifying questions, and drafts a plan, pausing for your sign-off". Plans are editable markdown saved to the workspace.
- For a bad result, the advice is to revert, tighten the plan, and rerun rather than patch with follow-ups.
- Background agents: no best-practice text found.

## 10. Gaps not closed

- Factory (factory.ai), Amp (ampcode.com), Google developers blog: not searched in this session.
- Cognition follow-up text: not retrieved (404).
- Cursor background agents: not found.
- Anthropic costs page ("agent team token costs"): not fetched.
- OpenAI Agents SDK handoffs: not fetched.

## 11. Where sources agree and disagree

Agreement:
1. Externalize state: Anthropic's harness (progress file, feature JSON, git) and OpenAI's (plan.md, Documentation.md, ExecPlan) both keep status in files and git, not in the context window.
2. Verify per step: the OpenAI loop, Anthropic's "test before passing", and Claude Code's verification advice all require a runnable check after each milestone.
3. Fresh-context review: Claude Code's writer/reviewer advice and Anthropic's harness both favor a separate context for judging the work.
4. Use subagents to keep bulk reading out of the main context (Claude Code docs, context-engineering article).

Disagreement or tension:
1. Parallel subagents for research vs for code writing: Anthropic's research system relies on parallel subagents and reports large gains; its own article says coding has fewer parallelizable tasks. Cognition says shared context is needed and parallel writers produce conflicting decisions. Anthropic's agent-teams docs agree with Cognition for writes: avoid same-file edits and use teams only for independent work.
2. Multi-agent by default: Anthropic's research system uses it; Cognition says rule it out by default (2025), and its 2026 follow-up reportedly narrows that position **[unverified]**.
3. Token cost: Anthropic reports 4x for agents and 15x for multi-agent versus chat. The team-token multipliers quoted by third parties are unverified.

## 12. Published numbers (summary)

| Claim | Value | Source | Status |
|---|---|---|---|
| Multi-agent vs single-agent Opus 4 on internal research eval | +90.2% | Anthropic, Jun 2025 | fetched; internal eval |
| Token use vs chat | agents ~4x, multi-agent ~15x | Anthropic, Jun 2025 | fetched |
| Research time cut | up to 90% | Anthropic, Jun 2025 | fetched |
| Tool-description rewrite | -40% task time | Anthropic, Jun 2025 | fetched |
| Subagent summary size | ~1,000-2,000 tokens | Anthropic, Sep 2025 | fetched |
| Codex 25 h run | ~13M tokens, ~30k lines | OpenAI blog | fetched; single experiment |
| Agent teams token cost | "3-4x" and "~7x in plan mode" | third-party | unverified |
| Devin Review bugs per PR | 2, 58% severe | aggregator | unverified |

## Sources

- https://www.anthropic.com/engineering/multi-agent-research-system
- https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents
- https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- https://www.anthropic.com/engineering/building-effective-agents
- https://code.claude.com/docs/en/best-practices
- https://code.claude.com/docs/en/sub-agents
- https://code.claude.com/docs/en/agent-teams
- https://cognition.com/blog/dont-build-multi-agents
- https://developers.openai.com/blog/run-long-horizon-tasks-with-codex
- https://developers.openai.com/cookbook/articles/codex_exec_plans
- https://cursor.com/blog/agent-best-practices (snippet only)
