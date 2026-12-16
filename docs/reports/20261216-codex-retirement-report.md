# Candidate retirement and recovery

## Release scope

The candidate supports a clean Codex profile and optional explicitly selected Pi.
The [audited baseline](../../scripts/skill_inventory_a47f2cb.txt) and the reviewed
exact path delta in [skill_inventory.py](../../scripts/skill_inventory.py) define
the release. Starting with 71 names, retire 14 GRACE entry points and quarantine
the TASK-only documentation workflow. The result is 56 managed skills plus one
instruction link per selected profile. The original checkout, user profiles,
application checks and installed tools are outside this change.

Keep the previous installed release at Git revision
`1b8226b4c49163da1f75f3a7145771d3af66919e` and the pre-retirement source at
`cb20e1f149b73e3647df1c368e539f9d79505d5a`. Pin an independent checkout for the
new release. Never remove source files underneath an installed link. Inspect
each previous target and the installer preview before an authorized change.
Follow [upgrade and reversal](../../README.md#upgrade-or-recover-an-installation).
A rollback restores original link text, including an originally dangling target.
Retain the original checkout at its original path for a usable recovery.

## Checks and boundaries

- In a disposable home with no provider credentials or network, a new Codex
  app server returned 56 managed names, correct physical sources, nonempty
  descriptions, no duplicates and no discovery errors. Six additional client
  entries were outside the managed set. Pi RPC with extensions disabled returned
  the same 56 managed names and physical sources through `get_commands`.
- A synthetic broad `using-superpowers` trigger under the disposable home's
  `.agents/skills` remained visible after changing only `CODEX_HOME`.
  Giving the new session its own home and profile removed the trigger from
  discovery while preserving the original file and inode. Check both user
  and project sources and effective instructions before allowing work.
  Hold a competing trigger until isolated or separately authorized for removal.
- [Installer controls](../../scripts/test_install_skills.py) cover both clients
  and every excluded name with valid, dangling and relocated previous links,
  user directories and links from another checkout. Compare exact targets
  after installation, an unchanged second apply and reversal. Foreign
  destinations block the whole selection before writes.
- Use the [transition table](../superpowers/plans/20261215-codex-migration-plan.md#superpowers-transition-by-installed-name)
  to check the replacement behaviors. The workflow, routing, Git state,
  receipt, skill contract and startup suites exercise the gates independently
  of any external workflow package. The 14 installed external skills were
  visible through a read-only link in a disposable profile. An isolated home and profile discovered
  none of them, with all original entry files and inodes unchanged. Inspect
  external hooks and trust separately on each target.

## Retained behavior and historical sources

- The former `agents/do-feature-clean.md` safeguards belong to the shared
  authorization policy and the single-change workflow. The quality, security
  and test writer prompts now rely on the corresponding Python skill for
  read-only findings, scope, severity, remediation and measured tests.
  Recover the TASK pipeline, documentation manager, supervisor and
  `Skills/development-workflows/docworkflow` from the pre-retirement revision
  only for a separately identified caller. No active registration remains.
  Customer specifications use available project documentation and history,
  with XML optional. Git file selection also works by explicit text reply.
- [Shared policy](../../shared/AGENTS.md), [routing](../../shared/codex-qwen.md)
  and the [worktree procedure](../../shared/worktree-lifecycle.md) resolve
  from their physical sources. The registry retains historical coordinates
  for validation and alias exclusion. Historical role launch is disabled.
  The [bounded adapter](../../shared/codex-qwen.md#bounded-offline-operation)
  and receipt checks replace the old shell launcher. Preserve pending
  operations with their pinned release and private state until reconciled.
  Keep simulation records separate from actual provider failures.
  Use [model statistics](../../shared/scripts/model-stats.py) and
  [skill statistics](../../shared/scripts/skill-stats.py) with explicit
  operation or archive paths. Progress reports also support explicit historical
  transcripts. Audit state readers retain old field names for recovery.
- The [audit procedure](../../Skills/audit-and-progress/audit-loop/SKILL.md)
  checks the installed prompt version against the active cycle and project
  settings. A previous version requires a separate authorized cycle.
  Keep earlier evidence available. Require a new successful receipt for
  baseline and closing checks. A missing command or failed required
  pre-commit check blocks the round even after an earlier success.
- [Staged checks](../../.pre-commit-config.yaml) cover the portable Git
  guard, glossary, project wrapper and template. Tests specific to the
  retired settings renderer, event adapters and shell launcher leave with
  their consumers. The [startup record](20261216-codex-startup-report.md)
  identifies machine registrations and trust limits. The checkout's old
  `.claude/settings.json` startup event and background worktree setting
  leave with the renderer. The separate Codex project events remain active
  only under the verified installation and trust conditions. The root instruction
  alias, generated aliases and historical instruction reader preserve
  compatibility. Fixture mentions also test collisions or absent profiles.
- Under `claude-home/`, preserve `housekeeping/`, `rtk/config.toml`, the
  independent `git-template/pre-commit` with its optional machine checker,
  and the standalone XML generator. The portable installation does not
  register them. The Docker ignore example protects local profile data.
  Existing names in the glossary, profile write boundaries, historical
  reports, decisions, XML and plans retain their original meaning.
- [Full audit](../../Skills/audit-and-progress/full-audit/references/checks.md)
  detects application-owned markup and source/output pairs. Its optional
  GRACE commands, historical check IDs, sample XML, fixture exclusions in
  `.grace-lint.json` and the `docs/superpowers/specs` layout do not require
  an external workflow package for this repository.
