# python-ai-skills

A collection of 71 skills (Python development and documentation, GRACE, `best-*`, `do-*`, Git and sync, audit and progress, business), 6 specialized agents, and a 9-phase development pipeline for Python 3.11+ projects in Claude Code. Enforces code quality, security, testing, and documentation standards throughout the entire development lifecycle.

The completed Orca/Pi experiment used a separate desktop profile. Its [project materials](docs/reports/orca-pi/) include the [manual visible-window demo](docs/reports/orca-pi/orca-pi-visible-demo.md) and the [host transport runbook](docs/reports/orca-pi/orca-pi-host-transport.md).

## Features

- **15 Python development and documentation skills** covering the development lifecycle:
  - Code quality (`code-quality`) — 17 principles: DRY, KISS, YAGNI, SOLID, SRP, LoD, Fail Fast
  - Security (`security`) — OWASP Top 10 checklist, input validation, secrets management
  - Testing (`testing`) — 3-level test strategy, pytest, AAA pattern, coverage target >= 90%
  - Error handling (`error-handling`) — AppException hierarchy, HTTP mapping, retry strategies
  - Database (`database`) — Repository pattern, Alembic migrations, transactions, N+1 prevention
  - HTTP clients (`http`) — httpx AsyncClient, timeout, retry, Circuit Breaker
  - Caching (`caching`) — Redis, Cache-Aside, TTL, invalidation, graceful degradation
  - Docker (`docker`) — multi-stage Dockerfile, Compose, health checks, graceful shutdown
  - Architecture (`architecture`) — DDD, Hexagonal, monolith vs microservices
  - Logging (`logging`) — structlog, JSON, Correlation ID, 11 Log-Driven Design principles
  - Linters (`linters`) — Ruff, Mypy, Bandit, pre-commit hooks, CI pipeline
  - Documentation workflow (`docworkflow`) — TASK -> REQ -> PLAN -> ADR -> CHANGELOG -> REPORT -> COMMIT
  - ADR generator (`adr`) — Architecture Decision Records with context, alternatives, consequences
  - Completion report (`report`) — post-implementation summary with review and test results
  - Project init (`python-init`) — interactive new project scaffolding

- **6 specialized agents** (via Claude Code Agent Teams):
  - `py-quality` — code quality review against 17 principles
  - `py-security` — security audit using OWASP Top 10
  - `py-test-writer` — automated test generation (pytest, AAA, fixtures)
  - `py-doc-manager` — documentation pipeline (backlog, plans, ADRs, changelogs, reports)
  - `py-supervisor` — post-hoc audit of pipeline compliance
  - `do-feature-clean` — full do-feature lifecycle for one bd issue in a fresh context

- **9-phase development pipeline** (`/pipeline`):
  1. INTAKE — task analysis, skill routing
  2. REQUIREMENTS — FR/NFR formulation and approval
  3. EXPLORATION — codebase analysis
  4. PLANNING — implementation design with mandatory review
  5. IMPLEMENTATION — code writing with skill guidance
  6. QUALITY GATE — parallel review by 3 agents (quality + security + tests)
  7. FIX — resolve blockers and warnings
  8. DOCUMENTATION — changelog, completion report
  9. COMMIT + AUDIT — commit with checklist, post-hoc supervisor audit

- **Routing Table** — automatic skill selection based on task context (DB work, HTTP integrations, CI/CD, Docker, etc.)

## Technologies Used

- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) — CLI, Agent Teams, Skills system, Plugin architecture
- **Python 3.11+** — target runtime for all skills
- **Ruff** — fast Python linter and formatter (referenced in `linters`)
- **Mypy** — static type checking (referenced in `linters`)
- **Bandit** — security-focused static analysis (referenced in `linters`, `security`)
- **pytest** — testing framework (referenced in `testing`)
- **httpx** — async HTTP client (referenced in `http`)
- **Redis** — caching backend (referenced in `caching`)
- **Docker** / **Docker Compose** — containerization (referenced in `docker`)
- **structlog** — structured logging (referenced in `logging`)
- **Alembic** — database migrations (referenced in `database`)
- **Pydantic Settings** — configuration and secrets management (referenced in `security`)

## Installation

### Prerequisites

- Claude Code CLI installed (`claude --version`)
- Git installed (`git --version`)
- **A non-root user.** The rendered `settings.json` sets
  `permissions.defaultMode: bypassPermissions`, and Claude Code refuses to start
  in that mode as `root` ("--dangerously-skip-permissions cannot be used with
  root/sudo privileges"). On a fresh VPS create a regular user first and install
  everything under it.
- Tools the hooks, the sandbox and the skills call, on `PATH` for that user:
  `make`, `python3`, `jq`, `bubblewrap` + `socat` (Linux sandbox), `gitleaks`,
  `rtk` (`rtk-ai/rtk`), `bd` (`@beads/bd`), `dolt`, `node`/`npx` (MCP servers),
  `uv` + `pre-commit`, `bun` + `grace` (`@osovv/grace-cli`).
- An SSH key the user can reach GitHub with — `bd` syncs issues through
  `git+ssh` remotes, and a clone without it shows empty issue databases.

### Steps

1. **Clone the repository**

   ```bash
   git clone <repository-url> python-ai-skills
   cd python-ai-skills
   ```

2. **Install symlinks into `~/.claude`**

   ```bash
   make install-symlinks
   ```

   This links every skill, agent, command, and the global instruction files
   (`CLAUDE.md`, `CLAUDE-APPENDIX.md`, `output-styles/`) into `~/.claude`, links
   the same skills into `~/.codex/skills` for Codex and `~/.pi/agent/skills`
   for Pi. Source skills live in `Skills/<topic>/<name>/`, but installed paths
   stay flat (`skills/<name>/`). It also renders `settings.json` from
   `claude-home/settings.json.template` and installs the `pre-commit` bootstrap
   hook (into `~/.git-template` for new repos and into this checkout).

   When Git selects `.beads/hooks`, the Beads pre-commit hook delegates to
   the checkout's `pre-commit` configuration. Install both `pre-commit` and
   `gitleaks` locally. Git refuses the commit if either is unavailable or
   the staged secret scan fails.

   For Pi, this links the skills and the shared `AGENTS.md` in an existing
   profile. `PI_CODING_AGENT_DIR` takes precedence over the installer fallback
   `PI_HOME` and the default `~/.pi/agent`. If the selected profile has its own
   instruction file, the installer prints its path and skips that profile.
   Claude Code and Codex installation continues. Use a separate directory for
   each client. The installer refuses a Pi profile that resolves to the same
   directory as Claude Code or Codex. See the [prototype report](docs/reports/orca-pi/pi-sandbox-acceptance.md)
   for the historical isolation experiment.

   Re-running updates symlinks owned by this checkout. On upgrade from the
   underscore-prefixed names, the installer removes old links only if they
   point back to this checkout. An unmanaged entry with a conflicting new name
   is reported before any skill links change. See the
   [layout and migration decision](docs/adr/ADR-004-thematic-skill-layout.md)
   for category boundaries and rollback.

   The render refuses to overwrite a hand-edited `settings.json`. Keys Claude
   writes itself (`model`, `enabledPlugins`) and known Orca-managed hook groups
   are carried over, not treated as hand edits. Change Claude-owned values
   through `/model` and `claude plugin enable`, not by editing files.

   On a machine where Claude Code already wrote its own `settings.json` (no
   previous render to compare against), the drift guard stops the first run.
   Back the file up and use `make install-symlinks-force` once.

3. **Set up what the installer does not carry** — all machine-local:

   - Plugins: `claude plugin marketplace add anthropics/claude-plugins-official`,
     then `claude plugin install superpowers@claude-plugins-official --scope user`.
   - MCP servers: `claude mcp add -s user ...` for each server listed by
     `claude mcp list` on an existing machine.
   - Project memory: copy `~/.claude/projects/<key>/memory/` per project; the
     key is the project's absolute path with every non-alphanumeric character
     replaced by `-`, so it changes when the path does.
   - Issue databases: `bd bootstrap` in every clone that has `.beads/`. Run
     `bd dolt push` on the source machine first. If bootstrap reports pending
     schema migrations on a remote-backed database, migrate on exactly one
     machine (`BD_ALLOW_REMOTE_MIGRATE=1 bd migrate`, then `bd dolt push`) and
     bootstrap everywhere else.
   - Secrets (`~/.config/zai/glm.env`, `~/.codex/auth.json`, ...): only where
     that pool is used; never through git.

4. **Restart Claude Code**

   ```bash
   exit
   claude
   ```

## Usage

### Full pipeline

Run the complete 9-phase development pipeline for a task:

```
/pipeline <task description>
```

The pipeline orchestrates all phases automatically — from task intake through code review, testing, documentation, and commit.

### Individual skills

Invoke any skill directly as a slash command:

```
/code-quality    # Code quality review (17 principles)
/security        # Security audit (OWASP Top 10)
/testing         # Test strategy and generation
/database        # Database patterns and migrations
/docker          # Containerization guidance
/http            # HTTP client patterns
/caching         # Caching strategies
/logging         # Structured logging setup
/linters         # Linter configuration
/architecture    # Architecture design
/error-handling  # Exception hierarchy
/docworkflow     # Documentation pipeline
/adr             # Architecture Decision Record
/report          # Completion report
/python-init            # New project scaffolding
```

### Agents

Specialized agents are available through Claude Code Agent Teams:

- `py-quality` — review files for code quality issues
- `py-security` — security vulnerability scan
- `py-test-writer` — generate and run tests
- `py-doc-manager` — manage documentation artifacts
- `py-supervisor` — audit pipeline compliance

## Result

Using python-ai-skills provides:

- **Standardized development** — consistent code quality, security, and architecture across all Python projects
- **Automated code review** — parallel quality and security audits with severity classification (Must Fix / Should Fix / Optional)
- **Automated test generation** — pytest tests following AAA pattern with coverage targets
- **Full documentation trail** — every task produces TASK, REQ, PLAN, CHANGELOG entry, and Completion Report
- **Compliance audit** — post-hoc verification that all pipeline phases were followed correctly
- **Knowledge codification** — 71 skills encode best practices (SOLID, OWASP, DDD, GRACE) as reusable, versionable artifacts
- **Gated workflow** — mandatory approvals at requirements and plan stages prevent wasted implementation effort

## License

Private project.

## Version

1.3.0
