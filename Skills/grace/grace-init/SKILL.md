---
name: grace-init
description: Bootstrap GRACE framework structure for a new project. Use when starting a new project with GRACE methodology - creates docs/ directory, AGENTS.md with a `CLAUDE.md` symlink, and XML templates for requirements, technology, development plan, verification plan, knowledge graph, and operational packet contracts.
---

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

Initialize GRACE framework structure for this project.

## Template Files

Read each template file, replace the `$PLACEHOLDER` variables with actual values gathered from the user, and create the result when the target path is absent.
Resolve the physical path of this installed `SKILL.md` first. The release root is
three directories above the skill directory. Read and verify the tracked
[glossary template](../../../shared/glossary-section.md.template) from that root before writing project files.
Keep existing project files and stop for conflicting symbolic links or directory types.
Check destination paths and the `CLAUDE.md` compatibility link before writing any file.

| Template source                          | Target in project           |
|------------------------------------------|-----------------------------|
| [assets/AGENTS.md.template](assets/AGENTS.md.template)              | `AGENTS.md` (project root) + `CLAUDE.md -> AGENTS.md` symlink |
| `shared/glossary-section.md.template` (release root) | append verbatim to a new `AGENTS.md` |
| [assets/docs/knowledge-graph.xml.template](assets/docs/knowledge-graph.xml.template) | `docs/knowledge-graph.xml`  |
| [assets/docs/requirements.xml.template](assets/docs/requirements.xml.template)    | `docs/requirements.xml`     |
| [assets/docs/technology.xml.template](assets/docs/technology.xml.template)      | `docs/technology.xml`       |
| [assets/docs/development-plan.xml.template](assets/docs/development-plan.xml.template)| `docs/development-plan.xml` |
| [assets/docs/verification-plan.xml.template](assets/docs/verification-plan.xml.template)| `docs/verification-plan.xml` |
| [assets/docs/operational-packets.xml.template](assets/docs/operational-packets.xml.template)| `docs/operational-packets.xml` |

> **Important:** Never hardcode template content inline. Always read from the `.template` files — they are the single source of truth for document structure.

## Steps

1. **Gather project info from the user.** Ask for:
   - Project name and short annotation
   - Main keywords (for domain activation)
   - Primary language, runtime, and framework (with versions)
   - Key libraries/dependencies (if known)
   - Testing stack (test runner, assertion style, mock/fake approach)
   - Observability stack (logger, structured log fields, redaction constraints)
   - High-level module list (if known)
   - 2-5 critical flows or risky surfaces that must be verifiable early

2. **Create `docs/` directory and populate documents from templates:**

    For each `assets/docs/*.xml.template` file:
    - Read the template file
   - Replace `$PLACEHOLDER` variables with user-provided values
   - Create the corresponding `docs/` file if absent. Report preserved files.

3. **Create or verify `AGENTS.md` at project root:**
    - If `AGENTS.md` does not exist — read `assets/AGENTS.md.template`, fill in `$KEYWORDS` and `$ANNOTATION`, and write to project root
    - Preserve an existing `AGENTS.md` and report it
    - Append `shared/glossary-section.md.template` verbatim when creating `AGENTS.md`
    - Create the symlink `CLAUDE.md -> AGENTS.md` (`ln -s AGENTS.md CLAUDE.md`) when `CLAUDE.md` is absent; a link already pointing to `AGENTS.md` stays as is; when a regular `CLAUDE.md` or any other link exists, stop and ask the user to merge it into `AGENTS.md` first.

4. **Print a summary** of all created files and suggest the next step:
    > "Run `$grace-plan` to design modules, data flows, and verification references. Then use `$grace-verification` to deepen tests, traces, and log-driven evidence before large execution waves. Use `docs/operational-packets.xml` as the canonical packet and delta reference during execution and refactors."
