# Local session delegation trials

22 December 2026 · python-ai-skills-jdg · base `46e8811`

## Decision

Keep Spark opt-in. The trials did not demonstrate equal acceptance or a reliable
tenfold reduction in GPT tokens. For small edits, asking GPT to restate a task
can cost about as much as solving it. Use a prewritten objective when it is already
sufficient, pin independently owned checks, and retain review. A rejected packet
stops the assignment. The controller does not silently forward it to another model.

Across the 16 tasks accepted in all three compared workflows, the prepared
Spark workflow used 21,192 net GPT tokens. This saved 149,065 versus direct GPT
and 47,677 versus the GLM workflow. Gross GPT use roughly halved. The prepared
Spark workflow accepted only 19 of 30 assignments overall, compared with 29 for
direct GPT and 25 for GLM. Only one of five dependency cases passed. Do not
default to unattended Spark execution on the basis of these results.

## Method

The [sanitized trial records](20261222-local-session-results.csv) cover 30 distinct
synthetic tasks in five runs. Each starts from the same fixture for that task.
These are small, isolated Codex CLI 0.179.0 exercises. They exclude development of
the controller and harness, task authoring, setup probes and this project's own review.
Each trial used an ephemeral GPT-6.2 Sol low process for each GPT call. Workers
requested GLM-5.3 Flash high or Spark `qwen38-flash-next-medium`. Model names describe
requested settings. The CLI did not attest the serving weights.

1. `default` asked GPT to return the replacement file directly.
2. `glm` asked GPT to phrase the objective, then used supervised GLM work.
3. `local` used the same GPT preparation step with Spark and automatic checks.
   This was a development run. A JSON reminder was added during the run after
   malformed replies. It should not be treated as a frozen release benchmark.
4. `ready` gave Spark the original prepared task directly with explicit worker
   instructions. No GPT dispatch call was needed. This changes two variables.
5. `structured` used that same prepared input and added an action schema for
   Spark. This exercises the implementation selected for local work. Runtime
   validation remains authoritative. During this run the controller also began rejecting actions
   outside the schema even if the provider ignores it. The arm is a development
   measurement, with no claim that every trial ran at the final commit.

The coordinator harness selected the same file boundaries and deterministic
checker without model calls. GLM used an equivalent manually constructed manifest.
Spark used `prepare`. Each delegated result required patch verification on the same
snapshot before application in a disposable directory. The harness independently
reran the checker. A separate GPT call saw the original requirement, inputs and
candidate for each passing result. Only an exact YES after stripping outer
whitespace counted. No review was requested after a hold. Multiple worker turns
including repairs count toward one assignment. No automatic provider fallback ran.

- Fixes and functions used Python examples, type checks and input preservation.
- Tests had to pass with a reference function and reject a specific faulty version.
- Documentation required the supplied literals, a length limit and a single line.
- Dependency cases needed a constant from a second, read-only file.

## Token accounting

The [Codex JSON event stream](https://developers.openai.com/codex/noninteractive)
provided per-process `turn.completed` usage. The experiment reads terminal receipts
directly. It is separate from the [interactive monitor](../../shared/codex-qwen.md#local-session-accounting).
Gross GPT tokens count input and output, including review. Net GPT tokens subtract
cached input. Reasoning is included in output. The per-accepted figure divides
all GPT net tokens in an arm, including failed attempts, by accepted outcomes.
It excludes the cost of finishing unsolved tasks. The worker column uses the
same net convention. A missing receipt is blank in the CSV. A lower bound includes
only measured worker calls. Zero in an uninvoked stage means there was no call.

| Arm | Accepted | GPT gross | GPT net | GPT net per accepted | Worker net | Worker turns | Median seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `default` | 29/30 | 918,091 | 272,203 | 9,386 | 0 | 0 | 10.1 |
| `glm` | 25/30 | 874,031 | 167,983 | 6,719 | 199,852 | 122 | 42.0 |
| `local` | 14/30 | 740,939 | 240,971 | 17,212 | 79,618 | 35 | 19.2 |
| `ready` | 12/30 | 199,034 | 20,858 | 1,738 | ≥ 62,494 | 33 | 10.1 |
| `structured` | 19/30 | 336,813 | 38,829 | 2,044 | 69,867 | 37 | 10.5 |

| Arm | Fixes of 10 | Functions of 5 | Tests of 5 | Docs of 5 | Dependencies of 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `default` | 10 | 4 | 5 | 5 | 5 |
| `glm` | 7 | 5 | 3 | 5 | 5 |
| `local` | 3 | 1 | 3 | 4 | 3 |
| `ready` | 3 | 3 | 0 | 4 | 2 |
| `structured` | 7 | 4 | 3 | 4 | 1 |

## Matched outcomes

For the 12 tasks accepted by `default`, `glm` and the initial `local` (IDs 1, 4, 12, 18, 19, 22, 23, 24, 25, 26, 27, 28), GPT usage was as follows.

- `default` consumed 367,139 gross tokens and 105,763 net tokens.
- `glm` consumed 367,923 gross tokens and 43,571 net tokens.
- `local` consumed 368,501 gross tokens and 114,805 net tokens.

For the 16 tasks accepted by `default`, `glm` and `structured` (IDs 1, 2, 4, 6, 8, 10, 12, 13, 15, 18, 19, 22, 23, 24, 25, 26), GPT usage was as follows.

- `default` consumed 489,489 gross tokens and 170,257 net tokens.
- `glm` consumed 490,501 gross tokens and 68,869 net tokens.
- `structured` consumed 244,936 gross tokens and 21,192 net tokens.

The first comparison includes GPT-generated dispatch in both delegated arms.
In the second comparison prewritten input eliminates one GPT call in `structured`.
GLM could also receive a prewritten objective. The comparison cannot assign that
saving to the model choice. Cache reuse varied sharply between processes. Use gross
counts to see that effect and avoid projecting these net counts onto a long-lived
chat or estimating financial savings.

## Non-accepted outcomes

- `default` had 1 × `review`.
- `glm` had 1 × `action.unsupported`, 2 × `replace.not_authorized`, 2 × `review`.
- `local` had 1 × `reply.fenced`, 2 × `reply.invalid_json`, 4 × `review`, 9 × `worker.rejected_output`.
- `ready` had 1 × `reply.fenced`, 2 × `reply.invalid_json`, 1 × `review`, 1 × `work.unavailable`, 13 × `worker.rejected_output`.
- `structured` had 2 × `failed-twice`, 3 × `review`, 6 × `worker.rejected_output`.

The missing worker receipt came from the `ready` run of task 11. Only that
arm's worker total is partial. The CSV's `first` columns count solving or
dispatching. The `review` columns count GPT review. Each `worker` field counts
delegated calls. The suffixes `in`, `cache` and `out` denote input, cached input
and output respectively. The `turns` column excludes GPT calls.

A review miss includes a negative or nonconforming response. A rejected worker
event can include an unexpected tool request. A hold provides no accepted code.
The checkers are narrow, the reviewer is another call to the same GPT family,
and trial runs overlapped. There was one observation per task per arm. These
results measure throughput on these examples, with no production defect-rate
guarantee. Full project tests and any required independent expert review remain
mandatory for real changes.
