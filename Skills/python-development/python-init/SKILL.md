---
name: python-init
description: >
  Initialize a new Python project. Creates project instructions, a glossary, a changelog,
  documentation directories, and a local pre-commit configuration. Invoke when starting a new project.
disable-model-invocation: true
---

# Project Initialization

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Use the [bootstrap program](bootstrap.py) with the verified project target.

Collect the project name, a one-line description, the architecture type, the framework, the database, and the cache.
Use `none` for an unused database or cache.

Run the bootstrap from this installed skill. Pass an existing target directory and the values agreed with the user.

```bash
python3 /absolute/path/to/skills/python-init/bootstrap.py /absolute/path/to/project \
  --name Example --description 'An example Python project.' \
  --architecture monolith --framework CLI --database none --cache none
```

The script resolves the physical skill source and reads `shared/glossary-section.md.template` and
`shared/glossary_check.py` from the same release before writing. It creates:

- `AGENTS.md` with `project_type: dev` and a reference to `glossary.md`.
- `CLAUDE.md` as the compatibility link to `AGENTS.md`.
- `glossary.md`, `CHANGELOG.md` and the documentation directories.
- `.pre-commit-config.yaml` and a project-local copy of the glossary checker at `tools/glossary_check.py`.

The bootstrap preserves existing regular files. It reports conflicting paths before writing and keeps an
existing `CLAUDE.md` link to `AGENTS.md`. A regular `CLAUDE.md` or a different link requires resolving
the project instructions before retrying. Before creating `AGENTS.md`, the bootstrap validates an existing
`glossary.md` with the same parser as the commit check. Resolve any glossary error before retrying.
Review any existing hook configuration before integrating the new checks. Repeating the bootstrap after
editing project files preserves the edits.

## Activate project checks

Use the [local and CI checks procedure](../linters/reference/linters.md#project-glossary-and-local-checks)
to activate the generated configuration. Run the Git hook installation as an explicit project setup step
after checking the repository's effective hooks. The bootstrap does not initialize Git, install dependencies
or register hooks.

Report created files, preserved files and any outstanding hook setup.
