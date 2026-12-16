# Shared Instructions Reference

The [shared instructions](AGENTS.md) contain standing policy. Follow these references as
needed. Resolve the instruction file's symbolic link before resolving relative references.

## Explanations

Use ordinary Russian. Introduce a technical term when it is needed and give its Russian
equivalent immediately. Name the documentation that establishes the term or identify
it as accepted industry usage. Use an established term literally. Use the same name for
the same concept throughout the explanation.

Introduce concepts from simple to complex. Name the entity and then its role on first
use in each answer. Specify what a role relates to and what an action affects. If a
role has a precise meaning in a schema or interface, give the corresponding field or
value and its limits. Describe states using the fields and values they contain. Avoid
invented labels and metaphors. For a selected sample or measurement, state the selection
rule so the reader can reproduce it.

Use canonical terms from the project's `## Glossary` in user-facing content and
documentation. A shared terminology domain should use a single glossary. If the glossary
exceeds 200 lines or 8,000 characters, keep it in `glossary.md` at the project root and
use ``Glossary file: `glossary.md` `` in the section. The
[portable glossary procedure](../Skills/python-development/linters/reference/linters.md#project-glossary-and-local-checks)
explains validation and exceptions for quoted terms and identifiers.

## First Contact with Tools and Formats

Before producing or validating a new-format artifact, use the first authoritative source
that resolves the question.

1. Read the actual tool's help, schema, examples, or manual.
2. Consult the current installed skill or the tool's procedure contract.
3. Use official documentation. For libraries, use documentation retrieval such as Context7.
4. Check version-specific release notes or issues when the documentation leaves a gap.
5. Consult another project only after checking that its relevant example passes validation
   with the same major version of the tool.

If these sources leave a material ambiguity, show what is unverified and ask before creating an
artifact based on that assumption. Read code and existing files before editing them. Check for an
existing path before creating a file, and inspect callers and references before deleting one.

## Documentation Naming

Use the repository's existing structure and naming overrides. Conventional locations
are `docs/adr/ADR-NNN-*.md` for decision records and
`docs/reports/YYYYMMDD-<subject>-report.md` for dated completion reports. Preserve the
established `YYYYMMDD-<subject>-discovery.md`, `YYYYMMDD-<subject>-design.md`, and
`YYYYMMDD-<subject>-plan.md` names where the repository uses those artifacts. The
[plan procedure](../Skills/development-workflows/procedures/prepare-plan.md) owns the
contents and division of a plan. The
[decision record skill](../Skills/development-workflows/adr/SKILL.md) owns the ADR format.

Keep one authoritative source for each requirement, decision, code interface, or tracker
status. Link recorded decisions and issue state to current revisions and observed checks.
Keep planned and observed results separate. Early design should establish material interface
choices before they become implementation contracts. Choose design detail and executable
evidence for the actual project's scope.

## Pre-commit and Verification

Use the [verification procedure](../Skills/python-development/testing/verification.md)
for acceptance evidence and recovery from interrupted work. Keep fast staged checks in
the commit gate and broader suites in project test targets or CI.

Use plain, unfiltered commands for acceptance evidence. If RTK is configured, use it explicitly
where only abbreviated output is needed. Use `cmp` for byte-for-byte comparison or
`rtk proxy diff` for a native diff. An empty RTK search can omit ignored paths and cannot
establish absence. Keep ordinary Git calls standalone where a client matches sandbox exceptions
against the command string.

Inventory the existing Git hooks before adoption. Git templates copy hooks into new checkouts
when configured, and the portable skill installer leaves Git configuration and hooks in place.
Use the [project-local hook procedure](../Skills/python-development/linters/reference/linters.md#project-glossary-and-local-checks)
to verify checks with harmless fixtures. Path restrictions, sandbox configuration, and content
scanning provide different protections. Verify which boundaries the current client actually enforces.

## Routing and Evidence

Use the [read-only route preview](../claude-home/codex-qwen.md#read-only-route-preview)
when the skill's contract calls for it. Scope any authorized delegation by inputs,
working paths, effects, and expected evidence. Select verification separately from planning,
and exclude the actual planner across aliases and fallbacks when review must be independent.
The coordinating agent verifies the current artifacts and tool results before accepting
a claim from another agent. Follow the [shared worktree procedure](../claude-home/worktree-lifecycle.md)
when assignments use linked checkouts.
