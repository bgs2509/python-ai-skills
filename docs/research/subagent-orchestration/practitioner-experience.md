# Practitioner experience: multi-agent / plan-driven AI coding on large applications

Snapshot date: 2026-10-13. The [research report](report.md) combines this account with the other research notes. Evidence labels used below
- **[FETCHED]** primary page read by the original researcher via WebFetch.
- **[SNIPPET]** only search-result text seen; not opened. Treat as unverified.
- **[ANECDOTE]** a single practitioner's report, not measured.
- No measured comparisons across tools were found. All tool-vs-tool statements are opinions.

Gaps in coverage: Steve Yegge's Gas Town post returned HTTP 403 (not read). No HN thread, X thread, or YouTube talk was opened. Reddit results were mirrors with unreliable dates. Jesse Vincent's own repo/blog was not opened. No measured cost or defect-rate data for plan-driven workflows was found.

## Which workflows practitioners report using

### Spec -> plan -> execute with small loops (Harper Reed, Feb 2025)

Takeaway: a three-file pipeline (spec.md, prompt_plan.md, todo.md) executed in short loops is the earliest widely cited plan-driven workflow. The author reports it works for solo greenfield work and poorly for teams.

Cited findings:
- Spec is produced by having an LLM interview the author one question at a time, saved as `spec.md` in the repo — [Simon Willison's repost of Reed's post, 2025-02-21 [FETCHED]](https://simonwillison.net/2025/Feb/21/my-llm-codegen-workflow-atm/)
- A reasoning model turns the spec into `prompt_plan.md` (per-step prompts) and `todo.md` (low-level steps). Code-editing models tick off `todo.md`; the author describes this as persisting state across model calls — [Willison repost [FETCHED]](https://simonwillison.net/2025/Feb/21/my-llm-codegen-workflow-atm/)
- Execution mostly by copy-paste into Claude with repomix as context packer — [Willison repost [FETCHED]](https://simonwillison.net/2025/Feb/21/my-llm-codegen-workflow-atm/)
- Author reports "these workflows work poorly for teams: bots collide, merges are painful, and context is hard to manage" and calls for multiplayer tooling — [Willison repost [FETCHED]](https://simonwillison.net/2025/Feb/21/my-llm-codegen-workflow-atm/) (author's own claim, anecdote)
- Author reports an empty to-do list and fast solo building — [Willison repost [FETCHED]](https://simonwillison.net/2025/Feb/21/my-llm-codegen-workflow-atm/) (anecdote)

Inferences:
- The file-based plan with checkboxes is the same progress-file mechanism later used by Ralph and Beads; the state lives in files, not in the model.
- The workflow's own author flags the team/merge problem, which matches the parallel-agent failure modes below.

Gaps:
- Harper Reed's original post was not fetched; the Willison repost was used as the primary text.

### Ralph loop (Geoffrey Huntley, 14 Jul 2025)

Takeaway: a bash loop that re-runs the same prompt with a fresh context each iteration, using files as memory and tests as backpressure. The author says it fits greenfield work and says he would not use it on an existing codebase.

Cited findings:
- Core loop is "a Bash loop": `while :; do cat PROMPT.md | claude-code ; done` — [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/)
- Each iteration starts with a new context; state lives in `@fix_plan.md` (shared task list), `specs/`, and `AGENT.md` (build/run notes), updated by the agent — [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/)
- One task per loop iteration; the agent chooses which task — [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/)
- Backpressure: compilers, type checkers, and tests reject bad output; the author tunes by adding prompts or "signs" when the agent repeats a mistake — [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/)
- Stated fit: "deterministically bad in an undeterministic world"; greenfield, aiming for "90% done" — [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/)
- Known failure: agent concludes code is missing after a search, then writes duplicate implementations; also placeholder code — [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/)
- Author says he would not use Ralph in an existing codebase — [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/)
- Secondary blogs claim one contract finished for $297 in API cost and a hackathon team got 1,000+ commits overnight — [SNIPPET, secondary blogs, unverified](https://futureagi.com/blog/loop-engineering/ralph-loop/) (anecdote; not checked against Huntley's posts)
- Secondary guide says Ralph struggles with judgment-heavy or ambiguous work and fits mechanical tasks with automatic verification — [SNIPPET, secondary guide](https://www.codesota.com/explainers/ralph-loop) (opinion)

Inferences:
- Ralph's fresh-context-per-iteration design is the mitigation for context rot. Its duplicate-implementation failure is the mitigation's cost: the agent can't see prior work unless it reads the plan or the code.

Gaps:
- No measured success rate for Ralph exists in what was found.

### Spec-driven development: the tools, critiqued (Birgitta Böckeler, Martin Fowler site, 15 Oct 2025)

Takeaway: the most careful practitioner comparison found. Böckeler evaluates Kiro, spec-kit, and Tessl. Her conclusion: the term is unsettled, the tools are over-heavy for small changes, and generated markdown is hard to review.

Cited findings:
- Kiro: Requirements -> Design -> Tasks; a small bug became four user stories with 16 acceptance criteria — "a sledgehammer to crack a nut" — [martinfowler.com sdd-3-tools [FETCHED]](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)
- spec-kit: Constitution -> Specify -> Plan -> Tasks; felt like overkill for a 3–5 point feature; generated repetitive, verbose markdown that was tedious to review; the agent ignored notes about existing classes and regenerated them, creating duplicates; she concludes it is spec-first, not spec-anchored — [martinfowler.com [FETCHED]](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)
- Tessl (private beta): the only one aiming for spec-as-source; generated files carry "GENERATED FROM SPEC - DO NOT EDIT"; regenerating from the same spec gave different code even at per-file granularity — [martinfowler.com [FETCHED]](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)
- Two of three tools were harder to introduce into existing codebases — [martinfowler.com [FETCHED]](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html)
- She prefers small iterative steps that keep the developer in control over heavy up-front specs — [martinfowler.com [FETCHED]](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html) (opinion)
- Thoughtworks podcast (May 2026) with Böckeler and Laura Tacho on competing SDD definitions — [SNIPPET](https://www.thoughtworks.com/en-in/insights/podcasts/technology-podcasts/what-is-spec-driven-development)
- Secondary commentary says Kent Beck criticized up-front full specs (Jan 2026) — [SNIPPET, Medium-style commentary, unverified](https://levelup.gitconnected.com/sdd-kent-beck-and-martin-fowler-why-spec-anchored-development-wins-a4c838d5be11)

Inferences:
- Her review-burden point bears on any plan-driven workflow: a plan that is longer than the code it governs gets skimmed.

Gaps:
- She did not name spec-code drift as its own problem, though she touches on spec maintenance.

### Beads (Steve Yegge): git-backed issue store as agent memory

Practitioners describe Beads as a dependency graph that persists across agent sessions and can replace Markdown task lists. This source sample found no measured outcome data.

Cited findings:
- Tasks have hash IDs, priority, status, and typed dependency links; agents query for the highest-priority unblocked task at session start — [SNIPPET, morphllm.com](https://www.morphllm.com/beads-agent-memory)
- This older storage description reports SQLite locally with JSONL in Git for sync. The repository README reviewed in the [planning graph notes](plan-graph-tools-formats.md) describes Dolt as the authoritative store in October 2026 — [SNIPPET, morphllm.com / virtuslab.com](https://virtuslab.com/blog/ai/beads-give-ai-memory/)
- README: humans rarely use it directly; the agent files and manages issues; set up via AGENTS.md or CLAUDE.md — [SNIPPET, project README excerpts via third-party listing](https://tangled.org/gdiazlo.tngl.sh/atproto/raw/main/.beads/README.md)
- Package README flags alpha status, API changes expected before 1.0 — [SNIPPET, pkg.go.dev v0.16.0](https://pkg.go.dev/github.com/steveyegge/beads@v0.16.0)
- Claims of "built in six days" and 17.9K stars come from one blog — [SNIPPET, unverified](https://www.morphllm.com/beads-agent-memory)

Inferences:
- A dependency-graph store solves "what is unblocked next" in a way a prose plan cannot. Evidence that it outperforms a checkbox file was not found.

Gaps:
- Steve Yegge's own Gas Town writing (multi-agent orchestration) returned 403; not read.

### Compound engineering (Kieran Klaassen, Every)

Takeaway: plan -> work -> review -> compound, where learnings are written into docs that future sessions read. Shipped as an open-source Claude Code plugin.

Cited findings:
- Sub-agents research the codebase first; Claude asks clarifying questions before building; review agents check security and architecture; learnings saved to docs read next session — [SNIPPET, Every podcast/video summaries](https://every.to/source-code/how-i-use-claude-code-to-ship-like-a-team-of-five-6f23f136-52ab-455f-a997-101c071613aa)
- Plugin packages brainstorm, plan, work, review, compound skills; a third-party guide says ~33 skills and ~24.5k stars as of Aug 2026 — [SNIPPET, third-party guides, unverified](https://skillselion.com/marketplace/EveryInc/compound-engineering-plugin)
- Klaassen quoted (via secondary summary): Claude Code opens 100 percent of his pull requests — [SNIPPET, unverified quote, do not reuse verbatim without source](https://videohighlight.com/v/g6z_4TMDiaE)

Inferences:
- The "compound" step is a written-knowledge loop, the same mechanism as Ralph's AGENT.md and Harper Reed's todo.md. It is a progress file with a retrieval rule.

### Superpowers (Jesse Vincent, obra)

Takeaway: a composable skills plugin for Claude Code whose subagent-driven development skill runs brainstorm -> plan -> TDD execution with review between tasks.

Cited findings:
- First released Oct 2025; MIT licensed — [SNIPPET, third-party guides](https://www.developersdigest.tech/blog/claude-code-superpowers-plugin-guide)
- Skills include TDD, systematic debugging, git worktrees, verification-before-completion — [SNIPPET](https://emelia.io/hub/superpowers-claude-code-framework)
- Star counts conflict across sources (40k in Feb 2026 vs 93k by Mar 2026) — [SNIPPET](https://www.heyuan110.com/posts/ai/2026-02-01-superpowers-deep-dive/) — treat as unverified

Inferences:
- Its "verification before completion" skill is a direct mitigation for the false-done failure mode, but the claim that it works was not measured.

## Scale evidence: multi-agent cost and fit

Takeaway: the one vendor-sourced data point says multi-agent systems spend far more tokens and suit parallel, read-heavy work, not tightly coupled coding. The practitioner researcher did not open the original post. The [vendor notes](vendor-best-practices.md) checked it directly.

Cited findings:
- Anthropic's multi-agent research system outperformed a single-agent setup on research tasks, with the gain attributed largely to token spend — [SNIPPET, secondary summaries; primary not fetched](https://www.anthropic.com/engineering/multi-agent-research-system)
- Multi-agent systems use roughly 15x the tokens of chat; best when the task's value justifies the cost — [SNIPPET, secondary summary (aktagon / ByteByteGo / Pat McGuinness); figure unverified against primary](https://signals.aktagon.com/articles/2026/03/how-we-built-our-multi-agent-research-system/)
- Approach works for parallel research strands and is less effective for tightly interdependent tasks such as coding — [SNIPPET, secondary summary](https://blog.bytebytego.com/p/how-anthropic-built-a-multi-agent)
- Lead agent saves its plan to memory so it survives context overflow — [SNIPPET, secondary summary](https://blog.bytebytego.com/p/how-anthropic-built-a-multi-agent)

Inferences:
- For coding, where subtasks touch the same files, the vendor's own fit statement argues against wide fan-out.

## Parallel agents: failure modes and mitigations

Takeaway: practitioners converge on one worktree per agent, one owner per task, and serialized integration. Worktrees fix file collisions, not semantic conflicts. Reported practical ceiling is about 3–5 parallel agents.

Cited findings:
- Worktrees stop agents overwriting each other's files but do not resolve merge conflicts or isolate ports, databases, or external services — [SNIPPET, blog guides](https://aident.ai/blog/run-parallel-claude-code-agents-git-worktrees)
- One owner integrates; land branches one at a time and re-test after each merge — [SNIPPET, blog guide](https://www.aibuilderclub.com/blog/claude-code-worktree-parallel-agents)
- Reported ceiling of roughly 3–5 parallel agents before coordination and review overhead cancel the speed gain — [SNIPPET, blog post](https://towardsdatascience.com/how-to-run-claude-code-agents-in-parallel/) (anecdote)
- A shared goal file assigning each task to exactly one agent reportedly cut duplicated work; author treats agents as disposable — [SNIPPET, Reddit mirror, unreliable date](https://reddit.sentinel-team.org/posts/1qzduim/snapshots/2026-02-08T20%3A03%3A51.59357Z) (anecdote)
- Claude sometimes kept working in the main repo instead of its worktree, causing conflicts until `--worktree` was used — [SNIPPET, blog guide](https://codingwithroby.substack.com/p/git-worktrees-are-the-future-parallel) (anecdote)

Inferences:
- Duplicate work and collisions are a coordination problem, which a dependency graph (Beads-style) addresses more directly than worktrees do.

## Failure modes reported across sources

Each row: failure, where it was reported, mitigation reported.

1. **Duplicate implementation after a missed search** (Ralph; spec-kit regenerated existing classes) — [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/), [martinfowler.com [FETCHED]](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html). Mitigation: plan file plus notes that name existing code; backpressure via tests.
2. **Placeholder code** (Ralph) — [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/). Mitigation: tests and type checks as gates.
3. **Plan/spec review burden** (spec-kit; Kiro over-sized for small bugs) — [martinfowler.com [FETCHED]](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html). Mitigation: scale process to change size; review code, not markdown.
4. **Non-deterministic regeneration from the same spec** (Tessl) — [martinfowler.com [FETCHED]](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html). Mitigation: none reported as proven.
5. **Team merge collisions and bots colliding** (Harper Reed) — [Willison repost [FETCHED]](https://simonwillison.net/2025/Feb/21/my-llm-codegen-workflow-atm/). Mitigation: worktrees, single owner per task (snippet-level, see above).
6. **Context overflow in long runs** (Anthropic multi-agent; Ralph) — [SNIPPET, bytebytego](https://blog.bytebytego.com/p/how-anthropic-built-a-multi-agent); [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/). Mitigation: plan saved to disk; fresh context per iteration; one task per loop.
7. **Cost blowup** — [SNIPPET, ~15x tokens](https://signals.aktagon.com/articles/2026/03/how-we-built-our-multi-agent-research-system/); Ralph hackathon claim ($297 vs $50k contract) is [SNIPPET, unverified](https://futureagi.com/blog/loop-engineering/ralph-loop/). Mitigation reported in community forks: spend limits, circuit breakers, git checkpointing — [SNIPPET, futureagi.com](https://futureagi.com/blog/loop-engineering/ralph-loop/).
8. **False "done" claims** — no source found that quantifies this. Mitigation reported: verification-before-completion skill (Superpowers) — [SNIPPET](https://emelia.io/hub/superpowers-claude-code-framework). Not measured.
9. **Plan drift** — not directly reported in any fetched source. Böckeler notes spec maintenance over time is not addressed — [martinfowler.com [FETCHED]](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html).

## Tool comparisons (opinions only)

Takeaway: the only comparison found is a tutorial that maps tools to use cases. No head-to-head test with results was found.

- Superpowers suggested for solo work in one repo; spec-kit when the spec must live in Git for non-Claude readers; BMAD paired with spec-kit for long greenfield projects (spec-kit as constitution, BMAD as delivery cycle) — [SNIPPET, DataCamp (May 2026)](https://www.datacamp.com/tutorial/spec-driven-development-with-claude-code); [SNIPPET, claude-codex.fr overview](https://claude-codex.fr/en/advanced/methodologies-ecosystem/)
- Superpowers paired with a strict TDD phase suggested by the same overview — [SNIPPET](https://claude-codex.fr/en/advanced/methodologies-ecosystem/)
- Böckeler's ranking by spec strictness: Kiro (lightest, spec-first) < spec-kit (spec-first, most customizable) < Tessl (spec-anchored, private beta) — [martinfowler.com [FETCHED]](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html). Not a verdict on quality.
- GRACE, BMAD, GSD, and task-master were not compared in any source read. Claims about them here would be unverified; none are made.

## Plans as graphs vs prose

Takeaway: the evidence is thin. Practitioners who use graphs (Beads) report agents pick unblocked work correctly; no comparative measurement was found. Prose plans are the common default in fetched sources (Ralph's fix_plan.md, Reed's todo.md, Böckeler's markdown specs), and Böckeler flags their size as a review burden.

- Beads gives typed dependency links and a "highest-priority unblocked" query — [SNIPPET, morphllm.com](https://www.morphllm.com/beads-agent-memory)
- Ralph and Reed use flat checkbox lists; neither reports dependency-ordering problems — [ghuntley.com/ralph [FETCHED]](https://ghuntley.com/ralph/), [Willison repost [FETCHED]](https://simonwillison.net/2025/Feb/21/my-llm-codegen-workflow-atm/)
- No source found that compares Mermaid diagrams against prose plans or DAG trackers on outcome.

## Gaps summary

- No measured outcome data for any tool or workflow on large apps was found.
- Not read: Yegge's Gas Town post (403), any HN thread, any X thread, any conference talk, Huntley's later posts, Klaassen's own Every articles, the Anthropic primary post.
- Reddit results had unreliable dates.
- Secondary-source figures ($297 contract, 15x tokens, 24.5k stars, 93k stars, "six days") are unverified and must not be quoted without checking the primary.
