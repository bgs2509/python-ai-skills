# Coordinator-verified facts

Research snapshot dated **2026-10-13**. The project and issue data below reflect the research coordinator's direct checks. See the [research report](report.md) for the synthesis.

## Last-push dates and project metadata

These dates use the GitHub Search API's `pushed_at` field as returned via GitHub MCP.

- Superpowers was last pushed on 2026-10-10. The latest release was v7.0.0, published on 2026-10-10. The repository had 298,492 stars at the first check. [Repository](https://github.com/obra/superpowers), [releases API](https://api.github.com/repos/obra/superpowers/releases/latest).
- Spec Kit was last pushed on 2026-10-13. [Repository](https://github.com/github/spec-kit).
- GSD Core was last pushed on 2026-10-13. Its default branch was `next`. [Repository](https://github.com/open-gsd/gsd-core).
- Claude Task Master was last pushed on 2026-04-28, about 5.5 months before the snapshot. It had 28,215 stars. GitHub labeled the license Other / NOASSERTION. The license text is MIT with Commons Clause. `TASKMASTER_TASKS_FILE` in `src/constants/paths.js` gives the default tasks file as `.taskmaster/tasks/tasks.json`. The legacy path is `tasks/tasks.json`. [Repository](https://github.com/eyaltoledano/claude-task-master).
- Ruflo was last pushed on 2026-10-13. [Repository](https://github.com/ruvnet/ruflo).
- BMAD Method was last pushed on 2026-10-12. [Repository](https://github.com/bmad-code-org/BMAD-METHOD).
- Get Shit Done was last pushed on 2026-05-31. The GitHub page says the owner archived it on 2026-06-26 and it is read-only. [Repository](https://github.com/gsd-build/get-shit-done).

## Open issue titles checked on GitHub

The coordinator checked the titles of five pages. Descriptions below paraphrase those titles. The issue bodies and reported behaviors were outside the check.

- Superpowers #2481 reports that a five-round limit per task lies beyond the 20,000-character reattachment limit after context compaction. [Issue #2481](https://github.com/obra/superpowers/issues/2481).
- Superpowers #2450 reports that an interface change in a fix round can leave later plan tasks calling the old interface. [Issue #2450](https://github.com/obra/superpowers/issues/2450).
- Superpowers #2430 reports that the implementer may still have running processes after it reports DONE. [Issue #2430](https://github.com/obra/superpowers/issues/2430).
- Spec Kit #4269 reports that rerunning `/speckit-converge` appends duplicate remediation tasks. [Issue #4269](https://github.com/github/spec-kit/issues/4269).
- Spec Kit #4271 reports that `/speckit-taskstoissues` matches task IDs across features and skips valid tasks. [Issue #4271](https://github.com/github/spec-kit/issues/4271).

## Repository workflow described at the time

The coordinator used this repository's `CLAUDE.md` to establish the comparison context.

- `do-feature` coordinates Discovery → Brainstorming → GRACE plan → Writing Plans → Execution → Review → Finish, with user approval gates.
- `do-autopilot` breaks drafts into steps sized for the context window and reassesses the remaining plan after each step.
- `do-multiagent` dispatches subagents in Git worktrees over a Beads dependency graph. Its controller owns the merge queue and verifies each branch.
- The GRACE workflow uses `docs/knowledge-graph.xml`, `development-plan.xml`, `verification-plan.xml`, and `MODULE_CONTRACT` headers. The repository description says `grace-refresh` updates its graph against the code.
- Beads (`bd`) records task dependencies and authoritative task status.
- The workflow uses the Superpowers skills `writing-plans`, `subagent-driven-development`, and `executing-plans`.
- The phase sizing rule reserves about 60% of the smallest executing model's context window.
