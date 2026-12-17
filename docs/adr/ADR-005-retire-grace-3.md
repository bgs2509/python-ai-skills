# ADR-005: Retire GRACE 3 from the active skill collection

## Status

Accepted on 2026-12-15. [Candidate implementation and reversal](../reports/20261216-codex-retirement-report.md) are tracked in Beads issue `python-ai-skills-eeo`.

## Context

This repository distributes [GRACE 3 skills](../research/subagent-orchestration/report.md#comparison-with-this-repositorys-workflow-in-october-2026) to multiple clients. Its own [commit checks](../../.pre-commit-config.yaml) operate independently of GRACE. The shared development workflows still rely on GRACE for planning, execution and review.

## Considered alternatives

- Keeping GRACE 3 preserves compatibility but requires maintaining its markup and shared XML documents.
- [Migrating to GRACE 4](https://github.com/osovv/grace-marketplace/blob/v4.2.1/README.md#grace-4-model) changes the project format and requires adapting the workflows. The benefit for this collection is unproven.

## Decision

Retire GRACE 3 from the active skills distributed by this repository. The maintenance burden of mandatory GRACE-specific documentation outweighs its demonstrated benefit here.

## Consequences

Retirement includes updating shared instructions and dependent workflows, preserving acceptance criteria and executable checks, and reconciling installed links. Existing application repositories require separate decisions about their own documents and checks. The choice of a successor and the policies for Superpowers and test-driven development are independent decisions.
