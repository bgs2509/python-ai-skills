# python-ai-skills

Reusable development and review procedures for Codex, with optional Pi installation.
Start with the [repository instructions](AGENTS.md). Follow the
[shared policy](shared/AGENTS.md) for workflow selection and approval.
The [procedure contracts](docs/skill-contracts.md) describe skill ownership and dependencies.

The completed Orca/Pi experiment used a separate desktop profile. Its [project materials](docs/reports/orca-pi/) include the [manual visible-window demo](docs/reports/orca-pi/orca-pi-visible-demo.md) and the [host transport runbook](docs/reports/orca-pi/orca-pi-host-transport.md).

## Features

- **14 Python development and documentation skills** covering the development lifecycle:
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
  - ADR generator (`adr`) — Architecture Decision Records with context, alternatives, consequences
  - Completion report (`report`) — post-implementation summary with review and test results
  - Project init (`python-init`) — interactive new project scaffolding

- **Development workflows** for one change, a sequence of changes or independent parallel work
- **Git and synchronization** with separate authority for local changes and external effects
- **Audit and reporting** with revision-specific evidence, progress and optional monitoring

## Technologies Used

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

## Session delegation in Codex

Use `$session-mode auto` to select an eligible worker before loading full files, for
ordinary requests and phases of project skills. An owner may enable this in a private
profile using [automatic routing](shared/codex-qwen.md#automatic-routing).
Hooks remind the coordinator to route. They never forward raw requests. The main
model retains decisions and checks. Use `$session-mode default` to opt out even
when the profile selects auto. Removing the profile marker revokes inherited auto.
The profile default and permission to send project data are separate decisions.

Send `$session-mode local` for Spark or `$session-mode glm` for GLM Flash. For eligible,
authorized assignments the current model delegates the edit and check cycle through one
[supervised assignment](shared/codex-qwen.md#supervised-assignments). All modes support
synthetic, authorized public and [approved private inputs](shared/codex-qwen.md#private-assignments).
GLM sends data to external ZAI. Spark uses a separate network endpoint.
The controller requires Linux with Bubblewrap for isolated Python checks and
`/usr/bin/gitleaks` with `detect --pipe` for screening. The scanner supplements
manual exclusion of credentials. A failed scan or provider call stops the assignment.
The controller returns a private patch for review. The current model retains application,
verification and Git authority. Text-only work keeps the existing draft path.
Use `$session-mode status`, `$session-mode stats`, `$session-mode pause` (next task)
and `$session-mode default` (off). A control by itself never sends a task to either provider.

Install the managed links below. The controller needs Python 3.11+, a Codex thread
identifier supplied by the client, and a writable private `$CODEX_HOME/delegation`
directory. The default profile root is `~/.codex`. The worker targets Linux Codex CLI
0.179.0. GLM requires the reviewed ZAI Responses endpoint, a matching Flash profile,
`models.json` catalog and an existing CLI-managed file authentication helper.
Spark uses the `spark-qwen` profile, its managed authentication helper and the unique
medium variant in `models-qwen.json`. This is a network call to the configured Spark
host. Use [local preparation](shared/codex-qwen.md#local-preparation) for scoped work.
A different provider configuration needs independent validation. No keys go into the
skills or task packet. Use only separately authorized inputs.

For automatic reminders and pause expiry, append one command handler to each of
`SessionStart` (matcher `startup|resume|compact|clear|fork`) and `UserPromptSubmit`
(no matcher) in the user profile's `hooks.json`. Both run
`/usr/bin/python3 -IB /absolute/verified/release/scripts/session_mode.py hook`.
Keep existing registrations. Review and trust the exact commands in `/hooks`, then
start a fresh client. Check activation and isolation in two conversations. Hooks supply
context to the coordinator. They never dispatch an arbitrary prompt. Without them the
installed instructions use the controller and keep task overrides in conversation context.

The [session procedure](shared/codex-qwen.md#session-delegation) describes authorization,
routing and recovery. Worker packets are limited to 128 KiB. Only an approved packet
goes to the isolated worker. The coordinator applies accepted edits. Counters cover
worker attempts and turns, including missing usage, and exclude the parent chat. Codex
may omit the model that served a request. Compare matched, accepted tasks before
estimating savings. The [measurement plan](docs/superpowers/plans/20261220-glm-executor-plan.md#measurement-and-recovery--c7)
defines the target and accounting.

Run `python3 -IB scripts/session_mode.py monitor` in the current Codex conversation
for a read-only breakdown of GPT, its subagents, GLM and Spark. Use
[`monitor --compare`](shared/codex-qwen.md#local-session-accounting) with two matched,
independently accepted intervals to measure GPT savings. A session total alone cannot
establish savings. Reading a live write-ahead log requires Bubblewrap. The command
works locally without installing a new profile or contacting a model.

To roll back, disable delegation, remove only the two matching handler registrations
and their corresponding trust entries, then follow the recorded link rollback below.
Recheck unrelated handlers and keep the previous release available.

## Installation

Use a local Git checkout, Python 3.11 or later, and Linux with a filesystem that
supports no-replace renames. Run the installer as the account that owns the
client profile. Launch Codex after installation to load the skills. An open client
may detect updated skill links while keeping its previous MCP tool list.

Install from a trusted, clean checkout of the approved commit outside the
selected profiles. Verify the installer itself before running it. Run the
[contract checks](#repository-checks-and-historical-compatibility) before the
preview. Keep generated files, including Python bytecode, outside the
release inputs. Use a separate checkout for development and tests. If the
installer reports a changed source or an unexpected file, preserve that
checkout and verify a fresh copy of the approved commit before trying again.

The checks cover the source at installation time. Keep that checkout unchanged
while links point there. Preserve the previous checkout and its commit until
reversal has been verified and observation is complete.
Profile hooks, trust settings and unrelated profile state are separate from
link installation. See the
[Codex startup and recovery procedure](docs/reports/20261216-codex-startup-report.md)
before changing those settings.

### Install into Codex

From the checkout, preview the selected destinations and then apply the changes.

```bash
python3 scripts/install_skills.py preview
make install-symlinks
```

The default profile is `$CODEX_HOME`, with `~/.codex` as the fallback. Supply
`--codex-home` to the Python installer for a different absolute profile path.
The installer links the profile's `AGENTS.md` to [the shared source](shared/AGENTS.md)
and the tracked skills under `skills/<name>/` directly to this checkout. Parent directories must be physical directories.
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

Subsequent upgrades use the private installation receipt for each profile.
Historical arguments cannot override a conflict with that receipt. Preserve
the conflicting entry and resolve its ownership before proceeding. Applying
the same release again with the same selection leaves the profile unchanged.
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
For the full audit, install `types-PyYAML==6.0.12.20260518` in the same environment as mypy.
The stubs are only needed for static checks.

The [retirement and recovery record](docs/reports/20261216-codex-retirement-report.md)
lists the reviewed distribution changes and historical consumers. Check discovery
in a fresh home and profile. Codex may discover external skills outside its own
profile. Isolate competing instructions before allowing writes.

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

The tracked requirements and technology XML files are historical summaries. Use
the specifications under `docs/superpowers/specs/`. The
[full audit](Skills/audit-and-progress/full-audit/references/checks.md) checks
freshness for maintained source and output pairs in applicable projects.

## Usage

Use a skill whose description matches the request. For example, use the
[testing skill](Skills/python-development/testing/SKILL.md) to choose acceptance
checks or [do-feature](Skills/development-workflows/do-feature/SKILL.md) for
one shipped change. Use [do-autopilot](Skills/development-workflows/do-autopilot/SKILL.md)
or [do-multiagent](Skills/development-workflows/do-multiagent/SKILL.md) for
authorized multi-change work. The workflow retains its approval and verification gates.

### Optional local code navigation

The skills installer updates links only. Configure the following tools separately
in the client profile if you need them.

- Use Codebase Memory to trace dependencies before assigning parallel work.
- Use Serena with Pyright to find Python symbols and callers in each worker's checkout.
- Use Graphr on demand to review a snapshot of a specific Git worktree.

Check the permitted paths before indexing. This repository's [index exclusions](.cbmignore)
apply to Codebase Memory only. If an open client lacks the tools, follow the
[local navigation fallback](shared/code-navigation.md#fallback-and-verification).
Keep the project's required tests and review gates.

### Repository checks

Run `make test-collection` to compare test identities with the main test recipe.
Run `make ci` for the local history scan, staged-check configuration validation,
skill validation, test suite and collection comparison. Set `PI_TEST_PACKAGES`
to the installed Pi `node_modules` directory and provide Node.js when verifying
Pi support. Use a disposable checkout for release rehearsals. Validate staged
content with the configured Git hooks before committing.

## License

Private project.

## Version

1.3.0
