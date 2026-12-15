# python-ai-skills

A collection of 71 skills (Python development and documentation, GRACE, `best-*`, `do-*`, Git and sync, audit and progress, business), 6 specialized agents, and a 9-phase development pipeline for Python 3.11+ projects in Claude Code. Enforces code quality, security, testing, and documentation standards throughout the entire development lifecycle.

The completed Orca/Pi experiment used a separate desktop profile. Its [project materials](docs/reports/orca-pi/) include the [manual visible-window demo](docs/reports/orca-pi/orca-pi-visible-demo.md) and the [host transport runbook](docs/reports/orca-pi/orca-pi-host-transport.md).

## Features

- **15 Python development and documentation skills** covering the development lifecycle:
  - Code quality (`code-quality`) — 17 principles: DRY, KISS, YAGNI, SOLID, SRP, LoD, Fail Fast
  - Security (`security`) — OWASP Top 10 checklist, input validation, secrets management
  - Testing (`testing`) — test selection, pytest, acceptance evidence and project coverage policy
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

Use a local Git checkout, Python 3.11 or later, and Linux with a filesystem that
supports no-replace renames. Run the installer as the account that owns the
client profile. Launch Codex separately after installation to load the skills.

### Install into Codex

From the checkout, preview the selected destinations and then apply the changes.

```bash
python3 scripts/install_skills.py preview
make install-symlinks
```

The default profile is `$CODEX_HOME`, with `~/.codex` as the fallback. Supply
`--codex-home` to the Python installer for a different absolute profile path.
The installer links `AGENTS.md` and the tracked skills under `skills/<name>/`
directly to this checkout. Parent directories must be physical directories.
The skills directory must be on the same mount as the profile. A conflicting
entry blocks the installation and the installer reports its exact path.

To include Pi, supply an absolute Pi profile path explicitly and use the same
profile selection for preview, apply and rollback.

```bash
python3 scripts/install_skills.py preview --pi-home /absolute/path/to/pi-profile
python3 scripts/install_skills.py apply --pi-home /absolute/path/to/pi-profile
```

### Upgrade or recover an installation

For the first upgrade from the historical bootstrap, supply the absolute path
that appears in the old links and the full commit ID of the installed release.
The commit must be available locally. An existing previous root must be a Git
checkout with that release in its history. A missing previous root can be used
to retire a dangling link when its exact recorded target matches the verified
release mapping.

```bash
python3 scripts/install_skills.py preview \
  --previous-root /absolute/path/to/previous-checkout \
  --previous-revision FULL_PREVIOUS_COMMIT_ID
python3 scripts/install_skills.py apply \
  --previous-root /absolute/path/to/previous-checkout \
  --previous-revision FULL_PREVIOUS_COMMIT_ID
```

Subsequent upgrades use the private installation receipt. Applying the same
release again with the same profile selection leaves the profile unchanged.
For an interrupted apply or rollback, run `recover` with the same profile
selection. Repeat it if recovery is interrupted. When the latest installation
is complete or the interruption happened before the pending journal was
registered, recovery reports zero paths and keeps the previous installation.

```bash
python3 scripts/install_skills.py recover
```

Use `rollback` to intentionally undo the latest completed apply. Use the same
profile selection as for that apply.

```bash
python3 scripts/install_skills.py rollback
```

Recovery and rollback restore the recorded links. If a destination or its
recorded link metadata has changed, the installer preserves the current entry
and reports the pending recovery path. Keep the `.skills-install` directories
for recovery. They contain private receipts and staged links. Created profile
directories remain available after rollback.

### Repository checks and historical compatibility

Repository contributors need `pre-commit` and `gitleaks` for the configured
Git hooks and PyYAML for native frontmatter validation. Run `make check-skills` to validate the [procedure contracts](docs/skill-contracts.md).
The historical Claude settings and Git template bootstrap are exercised by
`scripts/test_install_claude_symlinks.py` in disposable profiles. Codex and Pi
skills use the installer above.

### Portable project generation

The installed [Python initialization skill](Skills/python-development/python-init/SKILL.md)
creates project instructions, a glossary, and a local hook configuration using
the physical release source. Activate the generated checks using the
[local and CI procedure](Skills/python-development/linters/reference/linters.md#project-glossary-and-local-checks).

Git copies the template hook during repository initialization. Existing copies
need a separate inventory before migration. Inspect the repository's effective
hook path and its contents before changing any copy. The skills installer
leaves Git hooks in place.

### Generated XML summaries

The repository's `docs/requirements.xml` and `docs/technology.xml` are
historical summaries. Use the source specs under `docs/superpowers/specs/` for
the requirements and design. The compatibility Claude post-edit hook can still
call `claude-home/scripts/generate_xml_from_md.py` for projects using that
workflow. The portable installer, bootstrap, and repository Git gates do not
regenerate the historical summaries. The tracked summaries differ from the
generator's output for the current specs. The
[full-audit freshness check](Skills/audit-and-progress/full-audit/lib/check_ssot.py)
compares modification times and may incorrectly report these historical files
as stale. Application XML remains under each application's own workflow.
[Migration package W10](docs/superpowers/plans/20261215-codex-migration-plan.md#w10--repair-audit-review-and-reporting-behavior)
will make the freshness check detect whether the audited project maintains the
generated summaries through its own workflow.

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
