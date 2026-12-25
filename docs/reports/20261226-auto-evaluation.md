# Automatic session routing evaluation

26 December 2026 · python-ai-skills-924 · Codex CLI 0.180.0

## Decision

Use the personal automatic preference with explicit recipient checks and independent
acceptance. Keep GLM Flash high for implementation. Keep Spark medium for bounded,
checkable transformations. Keep the primary model unchanged. No measured reduction
in the weekly subscription limit has been established.

## Live synthetic comparison

Each arm ran the five dependency requirements from [the earlier trial](20261222-local-session-results.csv)
twice, using K = 13 through 17 and then 18 through 22. Each task had a new isolated
workspace, an unchanged read-only rules file, one writable Python function and one
immutable check. The objective was supplied directly. The check accepted only the
expected literal expression with the requested signature and formatting. Each successful
delivery was verified against its bound patch digest and the expected added return line.
The harness recorded coordinator feedback only after both checks. No proposed code ran
in the coordinator. An attempt had 45 seconds and up to three model turns. Arm order
alternated. The configured models are request coordinates, not attestations of weights.

| Requested worker | Checked deliveries | Turns | Input tokens | Output tokens | Median time per assignment |
| --- | ---: | ---: | ---: | ---: | ---: |
| GLM-5.3 Flash high | 10/10 | 10 | 14,110 | 3,035 | 5.37 s |
| GLM-5.3 Flash low | 7/10 | 18 | 26,084 | 1,299 | 5.15 s |
| Spark Qwen medium | 10/10 | 11 | 17,452 | 1,899 | 3.94 s |

All reported cached input counters were zero. Times and tokens include failed assignments
in the comparison. The low effort variant was enabled only in the isolated comparison
using the local catalog. Two failures repeated unchanged text, one reached the correction
limit. There was no automatic provider fallback. An earlier setup probe used a malformed
checker and a second probe hit the normal registry's effort restriction. Neither probe
is part of the frozen comparison. A separate preliminary high and Spark trial also delivered
ten checked outputs per worker. The results are development measurements, taken before
the final offline and complexity repairs. The checks are deliberately narrow. They
do not establish general task acceptance, production defect rates or equivalent GPT cost.

## Trial receipts

Round numbers start at zero. Time is in milliseconds. Each row gives the round, task
number, requested arm, outcome, optional diagnostic, turns, time, input, cached input
and output tokens. Local denotes Spark medium. The other arms use GLM Flash.

```text
0 26 low handoff - 2 5328 2901 0 96
0 26 high handoff - 1 5981 1401 0 467
0 26 local handoff - 1 3394 1563 0 150
0 27 local handoff - 1 4680 1567 0 306
0 27 high handoff - 1 3344 1396 0 143
0 27 low handoff - 2 5289 2909 0 104
0 28 low handoff - 1 2172 1415 0 28
0 28 high handoff - 1 2906 1409 0 102
0 28 local handoff - 1 4840 1590 0 217
0 29 local handoff - 1 2999 1585 0 125
0 29 high handoff - 1 3476 1429 0 157
0 29 low handoff - 1 2423 1414 0 28
0 30 low failed-twice - 3 12283 4384 0 506
0 30 high handoff - 1 11288 1409 0 882
0 30 local handoff - 1 3440 1588 0 57
1 26 local handoff - 2 6231 3250 0 282
1 26 high handoff - 1 6778 1411 0 249
1 26 low replace.invalid_text - 2 5016 2904 0 62
1 27 low handoff - 3 10638 4404 0 347
1 27 high handoff - 1 4764 1410 0 286
1 27 local handoff - 1 3744 1567 0 177
1 28 local handoff - 1 4270 1571 0 252
1 28 high handoff - 1 7800 1419 0 383
1 28 low handoff - 1 2419 1420 0 28
1 29 low handoff - 1 3374 1415 0 28
1 29 high handoff - 1 3349 1408 0 120
1 29 local handoff - 1 4145 1586 0 260
1 30 local handoff - 1 3445 1585 0 73
1 30 high handoff - 1 6097 1418 0 246
1 30 low replace.invalid_text - 2 5850 2918 0 72
```

## Coordinator check

Two ephemeral read-only batches per requested GPT model each contained five expressions.
Each batch had two incorrect constants. Neither run used a tool. Both GPT-6.2 Sol low
and GPT-6.3 Astra medium classified 10 of 10 expressions correctly. Sol used 30,920
input tokens, zero reported cached input and 30 output tokens across both runs.
Astra used 27,042 input tokens, including 12,288 cached, and 22 output tokens.
The two samples per model took 29.45 and 23.95 seconds for Sol, and 24.38 and
24.47 seconds for Astra. Cache conditions differed. This tiny binary classification
check cannot support changing the primary model or estimating plan savings.

## Scope of verification

Across 60 project skill contracts and one ordinary prompt, 366 offline previews
covered three risk levels with and without local-only constraints. Low risk
selected 41 GLM drafts, 12 Spark drafts and eight coordinator operations without
a locality constraint. No high-risk preview dispatched a worker. Previews never
prove a provider ran. Skill-specific authority, permissions, approved inputs,
and independent checks remain necessary. The current controller does not
intercept arbitrary text and cannot force a client to follow coordinator guidance.

For a real savings measurement use [matched accepted intervals](../../shared/codex-qwen.md#local-session-accounting)
and account for failed work, review, recovery, gross and uncached GPT tokens,
and other activity in the same weekly window. Do not extrapolate the numbers above.

## Matched batch on the reviewed release

The five dependency tasks were repeated with K = 23 through 27 on the reviewed
controller at `7e206a1`. The two workers received the same requirements, input
fixtures, writable aliases, checks and action schema. Five fresh profiles per
worker used the normal GLM high route or the local-only route for Spark. Each
completed in one turn. The control used one direct GPT solving call for the
whole batch. All three arms used the same deterministic expected expressions
and one additional fresh GPT review of all five answers. The normalized code
matched exactly across arms. All 15 decisions accepted their candidates.

| Arm | GPT input | Cached GPT input | GPT output | GPT gross | GPT net | Worker net | Worker time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT direct plus review | 27,664 | 12,288 | 94 | 27,758 | 15,470 | 0 | 0 s |
| GLM high plus GPT review | 13,867 | 6,144 | 15 | 13,882 | 7,738 | 8,220 | 27.211 s |
| Spark medium plus GPT review | 13,867 | 6,144 | 15 | 13,882 | 7,738 | 8,629 | 17.876 s |

GPT-6.3 Astra medium was requested throughout. The direct solve took 7.07 seconds.
Review took 4.34 seconds for control, 5.76 seconds for GLM and 5.26 seconds for
Spark. Each GPT call reported 6,144 cached input tokens. Each delegated arm
removed one GPT call and saved 7,732 of 15,470 GPT net tokens. Both delegated
arms took longer than the direct control. No fivefold saving was observed.

This is a fixed synthetic batch with a prewritten objective, deterministic
preparation and external CLI usage receipts. It excludes development, orchestration
in the parent conversation, setup probes and unrelated concurrent activity.
It is not a measured reduction in account usage or a matched interactive monitor
comparison. Do not extrapolate to unprepared tasks, complex changes, or long chats.

## Installation

The reviewed release is `7e206a1408d3decf55eb34e6e3bcea3f19dc154f`.
A disposable profile upgraded 61 links from the previous release, reversed
all 61 and upgraded again. The personal installation replaced 61 managed
links. Its existing hook registrations resolve to the same controller. A new
ephemeral Codex process with shell tools disabled received the auto hook
context and created an inherited automatic preference. An isolated lifecycle
test exercised startup, resume, compact, clear, fork, pause, opt-out and
revocation. The previous release is retained. The [release audit](20261226-auto-audit.md)
records the full checks.
