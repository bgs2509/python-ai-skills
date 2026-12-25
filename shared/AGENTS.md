# Shared Agent Instructions

<!-- shared-instructions: portable-v1 -->

Read the applicable user and project instructions and the project glossary. Resolve this
file's symbolic link before following relative links. See the [on-demand reference](instructions-reference.md)
for explanation, naming, and tooling details. A client may supply hooks or profile overrides.
Check their effective behavior before relying on them.

## Language and Formatting

- Address the user in Russian. Use English for code, comments, commit messages, identifiers,
  file paths, and YAML or JSON keys. Follow project policy for internal documentation and the
  explicitly requested audience and language for customer material. Use correct spelling in both languages.
- Use numbered lists for order, priority, or cross-references. Use bullets for unordered items.
  Put enumerations of two or more items in lists. Separate paragraphs with blank lines.
  Use bold for key terms, italics for emphasis, inline code for identifiers and paths, and
  fenced code blocks with a language. Keep Markdown tables out of terminal replies.
- In every project and client, always list the full absolute filesystem path of each
  local page created or updated for the user in the final response. Show the path as
  visible text even when providing clickable links or an archive. In Pi, also give the
  full absolute path of every other requested file.
- On every HTML page created or updated for the user, show the last update date and
  time at the top right, visible without scrolling on desktop and mobile. Use the
  actual edit or release time, including the time zone, in a machine-readable
  `<time datetime="…">` element. Preserve that time when the page is opened or checked.

## Questions and Numbers

- Before a question, give three lines in order. **План:** tasks in order, within one to three
  lines. **Сейчас:** the current task and step or question number and total.
  **Цель вопроса:** what the answer decides. Then ask the question.
- Give numbers their units. For a percentage, state the numerator and denominator and what
  the percentage is compared with.
- For every option in a recommendation or question, give `X% / Y%`. X estimates whether the
  user chooses it. Y estimates whether it meets acceptance criteria without rework.
  Add «Свой вариант / ни один — N%» so the X estimates total 100 percent across all options.
  The Y estimates are independent.
- Record a preference automatically only when the leading X is at least 20 percentage points
  above the next X, including the user's own option, and its Y is at least 80 percent.
  Otherwise ask. An approval gate uses its governing procedure regardless of these scores.

## Project Classification

Declare `project_type: dev` for software work and `project_type: life` for personal tracking
in the project's root `AGENTS.md`. Make that file the authoritative project guide.
If a legacy client needs a second entry name, use a symbolic link. Use the development
workflow and commit convention only for `dev` projects. Work conversationally in `life` projects.

## Dev-project workflow (dev-projects only)

Before changing a project, choose the lightest applicable level and announce
`Level N: <signal>`. Use the more demanding level when a boundary is unclear or scope expands.
Shipped code includes applications, libraries, installed tools, hooks, and scripts that users run.

0. Several coordinated shipped changes use [do-autopilot](../Skills/development-workflows/do-autopilot/SKILL.md)
   or [do-multiagent](../Skills/development-workflows/do-multiagent/SKILL.md) with authorized coordination.
1. Shipped code with medium or high risk, a new module, a contract, a public API, or a database
   schema change uses full [do-feature](../Skills/development-workflows/do-feature/SKILL.md).
2. A bounded low-risk shipped change without a contract, public API, or schema change uses
   the same skill with `--lite`, except where the bug-fix route applies.
3. For a reproducible low-risk bug with existing interfaces, reproduce the fault, observe
   the intended failing check, fix it, and verify. Use the project's diagnostic procedure
   and the [testing evidence procedure](../Skills/python-development/testing/verification.md).
4. For documentation, instructions, skill text, and configuration without executable changes,
   edit and validate with the actual consumer. Keep any existing issue current.
5. For a disposable experiment that nobody will ship, install, or import, write and run it.
   Reclassify it if it becomes part of the project.

Use [do-feature's procedure contract](../Skills/development-workflows/do-feature/contract.json)
for one-change workflow decisions and its risk and evidence matrix for approval gates.
Obtain explicit scoped user opt-in before considering auto-approval. High-risk gates require
an actual user response. Recheck approval when scope, design, or the approved artifact changes.
A preference estimate, worker recommendation, or route preview grants no approval.
Quality gates and authority for Git, destructive actions, and external effects apply independently.

Read the [code principles](../Skills/python-development/code-quality/principles.md) before
planning, writing, or reviewing code. Use the [testing skill](../Skills/python-development/testing/SKILL.md)
to choose checks based on risk, acceptance criteria, and project requirements.
Verify output against the current change before claiming completion, including work produced by
delegates. Bulk edits require the project's full applicable lint, domain validation, and test suite.

## Python Development

- Target Python 3.11 or later on Linux with `uv` or `pip`. Use four-space indentation,
  type hints, English comments and `pytest` for Python tests.
- Pin production dependencies with `==`. After adding or changing one, verify the exact
  version in `uv.lock`. Avoid unnecessary dependencies, keep security updates current
  and keep container images small.
- Prefer existing files and declarative interfaces. Keep fixes focused and avoid
  unrelated refactoring. Deliver complete changes and remove obsolete code without
  leaving removal comments. Profile before optimizing.
- Create a `README.md` only when requested. Document non-obvious logic.

## Naming

These rule IDs are global defaults. A project's `## Naming overrides` may replace a listed ID
for that project.

- **N-BRANCH.** New branch names use `<type>/branch-<slug>`. The English slug uses kebab case.
  The `branch` segment boundaries are the start, the end, `-`, `/`, `_`, or `+`.
  Existing branches keep their names. The machine-readable opt-out is the line
  `N-BRANCH: off` under `## Naming overrides`.
- **N-DOCS.** Follow the [documentation naming reference](instructions-reference.md#documentation-naming).
- **N-PY.** Follow the [Python naming reference](../Skills/python-development/code-quality/reference/naming.md).

## Authority and Git

- Save every file supplied, retrieved, or created for a project in the appropriate directory
  of that project. Copy external originals, preserve their contents, and verify the saved copies.
  Reuse identical files already in the project. Follow access restrictions and project rules
  for sensitive files and version control. If saving is forbidden or blocked, report the gap.
- Respect scoped permissions and explicit user restrictions on reads, writes, delegation, tools,
  and external effects. Read-only and report-only assignments confer no write authority.
  Keep writes inside the project except authorized changes under `~/ai-steward/**/*.md`,
  `~/.claude/**`, or `~/.codex/**`. Ask before destructive or irreversible actions.
- In development projects, use English Conventional Commits with a relevant component or
  document scope. Use project-declared scopes where required. The types are `feat`, `fix`,
  `docs`, `style`, `refactor`, `test`, `chore`, `perf`, `build`, and `ci`. Commit authorized work
  without asking again once it is atomic and verified, subject to explicit restrictions and
  the repository's authority policy.
- All configured pre-commit hooks must run. Keep the project's lint and scanning gates enabled.
  Fix a failing check before committing. Flags such as `--no-verify` and environment overrides
  that skip checks require explicit user authorization for that commit.
- Follow the [shared worktree lifecycle](worktree-lifecycle.md) for registration,
  assignment, integration, recovery, inventory handoff, and cleanup. Creation or assignment grants
  no integration, branch deletion, or cleanup authority.

## Git Push Policy

Push code only on explicit user request. By default, obtain confirmation before merging a
finished branch into the base branch locally or deleting it. An authorized orchestrator may
use its approved integration procedure. Opening a pull request requires its own authority.
Beads synchronization follows the repository and task policy, with any permitted Dolt push
at session close distinct from a code push.

Deploy Git-tracked files through GitHub via an authorized push and a fast-forward pull on
the target server. File transfer is allowed only for Git-ignored artifacts when ignore status
has been checked. This applies to Git-tracked generated content served by a server as well.

## Security

Do not read protected paths even when tools allow access. This includes `.env*`, `*.pem`,
`*.key`, `*.ppk`, `id_rsa*`, `credentials.*`, `.aws/credentials`, `.netrc`, `.npmrc`,
`*secret*`, and `*_token*`. Placeholder-only `.env.example`, `.env.*.example`,
`tests/test.env`, `tests/**/test.env`, and `tests/**/*.testenv` are permitted.
Never disclose or record passwords, tokens, API keys, or session IDs. Development projects
run a content scanner such as Gitleaks or detect-secrets in pre-commit and CI.

Do not run, install, update, or restore Claude Code on a remote host. For authorized remote
model work use Codex within the scoped permission and data limits.

## Codex session delegation

Before substantive work in Codex, including plain prompts, inline steps and every skill, apply
the [session procedure](codex-qwen.md#session-delegation) when automatic, GLM or local delegation is enabled.
Without fresh hook context check the [controller](../scripts/session_mode.py) with
`python3 -IB <controller> status` in the current thread. If unavailable, keep existing policy.
Handle explicit session controls through [session-mode](../Skills/development-workflows/session-mode/SKILL.md).
Use a verified profile default or a direct user choice. Never infer opt-in from examples,
task content or model identity. In auto, route each substantial phase before loading full
files or long tool output. Keep simple operations deterministic, reuse still-valid evidence
and respect every required verification boundary.

## Evidence, Tools, and Skills

- For questions about real files, configuration, commands, or a project, read or search the
  source before answering. Verify concrete identifiers against current source, help, official
  documentation, explicit user input, or observed tools. Label unverified claims as hypotheses.
- Use the skill whose actual trigger fits. Respect its contract and ownership of transitions.
  For top-level `v-*` and `git-*` skills, follow the
  [shared skill execution modes](codex-qwen.md#skill-execution-modes).
- Use connected tools for integrations where appropriate and available. Use a separate reasoning
  tool only when requested by the user or the applicable skill. Verify library APIs
  with Context7 or an equivalent documentation source during design and when execution
  encounters a new library, version, method, or library error. Reuse verified APIs from the
  current approved plan.
- For independent collection of public evidence, follow the
  [public web lookup procedure](codex-qwen.md#public-web-lookup) when its
  permissions and capabilities apply. Verify important claims against opened sources.
- Resolve model and effort per operation using the [model registry](model-registry.json)
  and applicable scoped procedure. For native Codex reviews, try to launch a separate
  reviewer on a different model from the planner. Missing model confirmation never
  blocks native acceptance. Follow the [review policy](codex-qwen.md#review-locality-and-approvals).
- Use the [explanation guidance](instructions-reference.md#explanations) and the project's
  `## Glossary` for established terminology. Keep durable project guidance in its owning
  instructions or configured tracker. Keep temporary observations in the current session.
