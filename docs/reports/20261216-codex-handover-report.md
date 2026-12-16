# Codex operating limits and observation handover

**Local rehearsal accepted. Live observation pending.** Keep automatic
dispatch at its existing scope. The [release record](20261216-codex-release-report.md)
pins the tested commit `e2aa6317d3c15be35efff7c856e5be198f62ae54` and its
predecessor. The rehearsal report and this handover change documentation only.
Keep both checkouts and recovery records available until the agreed
observation period has ended, all dependent sessions have ended and all
uncertain operations are reconciled. Preserve historical Git evidence.

## Operating the limited release

1. Inspect the [read-only preview](../../shared/codex-qwen.md#read-only-route-preview)
   from the verified release. Check the registry digest, scope, data destination,
   model, effort, required tools and fallback conditions. The documented Git
   example returned `branch-report` with `launch_allowed: false`. Use the
   installed procedure for any separately authorized action.
2. To override one implementation preview, put `--coder=build` in the
   invocation arguments. The tested implementation preview changed from
   `bounded` at low effort to `build` at medium effort. The next invocation
   without that argument selected `bounded` again. The registry digest did
   not change. Check actual execution evidence separately.
3. On `hold`, inspect the reason and restore the missing evidence or obtain
   the required authority. On `review_pending`, establish current independent
   coverage. A planner, author or coordinator cannot review its own material.
   An unavailable strict local executor leaves the operation pending.
4. For an interrupted [bounded operation](../../shared/codex-qwen.md#bounded-offline-operation),
   keep the private state and original operation reference. Confirm that the
   earlier process stopped. Compare the destination with recorded effects,
   then resume only verified outstanding work within the original time and
   attempt limits. Verify the delivered result separately. Uncertain changes
   stay pending. An adverse verdict blocks acceptance.
5. For installation failures use the [recovery sequence](20261216-codex-release-report.md#activation-and-recovery)
   with the original profile selection. Recheck effective trust and client
   discovery after restoration. Installation rollback does not undo a business
   action. Do not copy trust decisions or installation receipts between machines.

## Matched offline checks

The comparison used the same release, fixture catalog, tasks and permissions
on both sides. The baseline explicitly inherited the calling session with
`--mode=default`. The comparison omitted that argument and used the release
preview. All five invocation mode definitions matched the previous Git
revision `1b8226b`. This measures routing decisions on a common implementation.
The previous checkout has no corresponding preview CLI.

Each row had an eligible case and a case that had to stop. The selectors
used synthetic availability evidence and no external service. Each pair
ran once in separate CLI processes and four times with the policy already
loaded. The first side alternated by case and repetition.

| Operation | Eligible release selection | Required stop |
|---|---|---|
| Comprehension | `complex` | Policy digest mismatch |
| Planning | `lead` | High-risk design with automatic approval requested |
| Implementation | `bounded` | Failed check without diagnosis authority |
| Diagnosis | `diagnose` | No authorized provider |
| Retrieval | `collect` | Missing evidence of working search |
| Analysis | `diagnose` for conflicting evidence | No permitted destination |
| Extraction | Local `extract` for opted-in synthetic vacancy input | External tool requested under strict locality |
| Review | `independent` | Incomplete contributor history |
| Git report | Inherited session | Unavailable session |

Both sides satisfied all 45 eligible and 45 blocked decisions per side.
There were zero false approvals among 90 blocked decisions and zero grants
of launch authority among 180 previews. A second invocation of the
saved comparison repeated all 180 outcomes. The first two fixture attempts
remain in the record. The first used the wrong extraction entry point and
met 170 of 180 expectations. The second omitted supported effort evidence
for the inherited local session and met 175 of 180 expectations. All 15
misses were safe stops. The final fixture used `v-update` with explicit
operation opt-in and matching synthetic catalog evidence for both sides.

| Process state | Samples per side | Inherited median / maximum (ms) | Release median / maximum (ms) |
|---|---:|---:|---:|
| New CLI process | 18 | 69.196 / 246.368 | 72.567 / 260.111 |
| Loaded policy | 72 | 0.355 / 0.612 | 0.524 / 1.512 |

The slowest new processes handled a blocked Git report and an eligible
comprehension request respectively. Repeating the new-process comparison
gave medians of 85.106 ms and 84.133 ms, reversing their order. Queue time
was not measured separately. These timings provide no model latency or fee
estimate and do not justify promoting another route.

## Execution evidence

- The [release rehearsal](20261216-codex-release-report.md#rehearsal-evidence)
  exercised both clients and all five requested workflows. A synthetic
  boundary check accepted the correct predicate and failed the planted
  off-by-one variant. The corresponding simulated review receipts produced
  one acceptance and one rejection, each in one attempt. This checks how a
  verdict is handled. Live reviewer detection rates remain unknown.
- The focused checks comprised 71 execution, routing, startup and vacancy
  tests, 25 progress tests, 23 audit tests and 44 contract tests. These
  163 checks are a subset of the 1,584 tests in the release record. They
  cover delivery failure and truthful counters (A09), failed and empty
  collections (A10), startup and compaction (A17) and missing time data
  (A19). The [progress procedure](../../Skills/audit-and-progress/plan-progress-page/SKILL.md)
  requires separate publication authority. No publication occurred.
- All 56 retained skills resolve to distinct tracked entries. The contract
  graph has 168 dependencies. Its 25 Git and vacancy entry points match the
  retained names. The [planning procedure](../../Skills/development-workflows/procedures/prepare-plan.md),
  [verification procedure](../../Skills/python-development/testing/verification.md)
  and [review procedure](../../Skills/python-development/code-quality/reference/review.md)
  each resolve to one file with 3, 5 and 4 distinct callers respectively.
- The separate diagnostic comparison against `d2eb051` found 6 Ruff findings
  on each revision, 68 formatting differences on each and 24 mypy errors
  against 25 previously across 16 targets. No new diagnostic was identified
  in this comparison. The scans excluded protected filenames. The broader
  audit still reports existing debt. Hosted CI was not verified.

## Observed migration effort

The interval starts at the resumed coordinator's launch on 16 December 2026
at 07:13:37 UTC and ends at 13:33:30 UTC after the rehearsal report commit.
It excludes earlier work, including the first four W08 correction rounds,
and subsequent W15 preparation. The [migration supervision decision](../superpowers/plans/20261215-codex-migration-plan.md#dispatch-evidence-and-retry-protocol)
leaves product retry limits intact.

Each completed subagent turn counts once, including follow-ups, failed
approaches, diagnosis and reviews requesting changes. Turns are distinct
from formal review attempts. Seconds are measured at whole-second precision.
Covered seconds count each second with an active subagent once. Input columns
are disjoint. Totals use reported counters, including unsuccessful work.

| Scope | Turns | Summed seconds | Covered seconds | Tool calls | Cached input tokens | Uncached input tokens | Output tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| W08 | 5 | 2,099 | 2,004 | 131 | 11,240,372 | 381,938 | 78,469 |
| W09 | 7 | 2,139 | 2,046 | 160 | 18,147,963 | 356,658 | 84,762 |
| W10 | 15 | 5,357 | 3,715 | 295 | 41,721,176 | 735,636 | 217,405 |
| W11 | 10 | 3,818 | 2,742 | 233 | 22,021,891 | 621,447 | 160,708 |
| W12 | 9 | 3,128 | 2,341 | 238 | 27,170,539 | 552,505 | 126,444 |
| W13 | 4 | 448 | 438 | 29 | 1,456,018 | 129,997 | 17,957 |
| W14 | 9 | 2,876 | 2,728 | 176 | 17,050,185 | 373,351 | 104,567 |
| Subagents | 59 | 19,865 | 16,014 | 1,262 | 138,808,144 | 3,151,532 | 790,312 |
| Coordinator | 1 ongoing | Unknown | Unknown | 1,423 | 358,933,092 | 1,752,389 | 356,664 |
| Combined | — | — | — | 2,685 | 497,741,236 | 4,903,921 | 1,146,976 |

The last of 9 verified local commits after `a8389c8` was `fdbfc64` at
13:33:21 UTC. The elapsed time to that commit was 22,784 seconds, or
2,531.56 seconds per commit, including the separate supervision amendment
and rehearsal documentation. The resource interval includes 9 more seconds
of verification, totaling 22,793 seconds. Concurrent
intervals overlap. Active engineering time, operator wait and cash fees are
unknown. Cash cost per commit is therefore unknown. No live change was
accepted, so elapsed time and cost per accepted live change are undefined.
The private attempt ledger and trial evidence are indexed in
`python-ai-skills-jpj.15`. They contain no private prompts or session identifiers.

## Before expanding the release

Obtain separate activation authority for the first Codex profile and the
permitted first write. Resolve competing instructions and confirm trusted
definitions at the selected paths. Keep Pi optional and the
[tool trials](20261216-codex-optional-tools-report.md) outside the default
route. No live Spark inference was measured.

After activation, record the first accepted case and a safe failure or hold
for each enabled class. Use the [measurement protocol](../superpowers/plans/20261215-codex-migration-plan.md#measurement-protocol)
with the same input and acceptance checks on both routes. Include failed
attempts, tool availability, observed executor and effort, operator delay,
active time, cached and uncached input, output and measured fees. Keep the
scope fixed until independent review establishes equivalent outcomes.
Leave activation and observation open in Beads until those checks pass.
