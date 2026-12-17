---
name: adr
description: >
  Record an important engineering decision and its known alternatives and
  consequences, after its context and approval status are established. Use for
  a durable ADR or an explicit ADR request. Use a decision analysis skill when
  the choice is still open, and report when summarizing finished work.
---

# Creating an ADR

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

> Capture important architectural decisions: WHAT was decided, WHAT alternatives existed, WHY it was chosen.

## When to Create

- Choosing a technology or library
- Architectural pattern selection
- Deviating from an established standard
- Decision that is hard to reverse
- Decision someone will ask about in 6 months

## Actions

Format the decision from the context and evidence supplied by the caller. The caller confirms the status and verifies the record. Use the repository's [documentation language rules](../../../AGENTS.md#language-standards). A customer-facing artifact follows its requested audience and language.

1. Determine the next ADR number in `docs/adr/`
2. Ask the user about the decision context (if not obvious)
3. Create a file using the template below
4. Save to `docs/adr/ADR-NNN-{name}.md`

## Template

```markdown
# ADR-{NNN}: {Decision Title}

## Task
{TASK-NNN or "Standalone decision"}

## Status
{Proposed | Accepted | Deprecated | Superseded by ADR-XXX}

## Context
What is the problem? What are the constraints? What are the requirements?

## Considered Alternatives

### Option 1: {Name}
- Pros: ...
- Cons: ...

### Option 2: {Name}
- Pros: ...
- Cons: ...

## Decision
Option {N} was chosen because {rationale}.

## Consequences
- What becomes easier
- What becomes harder
- What constraints are introduced
```

## Rules

| Rule | Description |
|------|-------------|
| Numbering | ADR-001, ADR-002, ... |
| Storage | `docs/adr/` |
| Immutability | An accepted ADR is not modified — create a new one with Superseded status |
| Brevity | Context and decision — 3-5 sentences |

Full version: see [reference.md](reference.md)
