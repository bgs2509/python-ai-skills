# Spark and Codex routing evaluation

Measured on 2026-12-15 at commit `36ea82d`. This follows [ADR-006](../adr/ADR-006-modular-codex-workflows.md) and the [hooks and tools audit](2026-12-15-codex-hooks-and-tools.md). The implementation epic is `python-ai-skills-jpj`. These results inform routing decisions. The [registry](../../claude-home/model-registry.json) remains the authority for active bindings.

## Routing recommendations

- Keep the optional local mode for the three Git and 22 vacancy skills. Retain medium reasoning for a whole local task. Limit automatic delegation to bounded operations with independently checkable output.
- For Git, use the shared inspector for facts and a model for formatting or a commit message draft. Require independent checks for branch eligibility, staging, integration, deletion and remote actions.
- For vacancies, use local extraction of source passages, candidate dates and draft material. Verify dates and exact text mechanically where possible. Resolve conflicts, history, status, consent, sending and writes separately. Preserve the existing review and authorization boundaries.
- Extend local execution first to draft documentation from approved facts, summarize test failures with source references, and implement small pure functions against independent tests. These are candidates for reuse through shared skills. Do not copy model-selection switches into every caller.
- Use Sol with low effort as the current starting point for interactive mixed tasks and approved implementation. Keep Astra for demanding planning. These small tasks do not establish a quality advantage for Astra. Select a reviewer distinct from the actual planner. The full GLM profile worked for focused reviews. Its latency makes it a conditional choice. Use the independent eligible alternative if the selected reviewer cannot finish.
- Prefer short, validated data packets for local batch work. Direct inference lacks the skill context and controls a Codex session supplies. Keep repository operations with the orchestrator.

## Environment and interpretation

The Spark host reported an NVIDIA GB10. Its running Infernix container loaded a Qwen4-35B-A3B NVFP4 model with a 262,144-token context and advertised the older model ID `qwen38-lil`. Codex profile names also retain the older spelling. The configured and observed names alone cannot attest which weights served each individual gateway request.

The median of 143 decode-rate samples from the last 240 server log lines at inspection was 124 tokens per second. These samples include other traffic. Codex timings below include client startup, instructions, tools and response generation. Direct timings measure server-local HTTP time and exclude SSH startup. Token counts are provider-reported cumulative usage across calls, including cached inputs. Local usage has no per-token provider fee under the owner's deployment. No subscription price or monetary saving was inferred.

The comparison used ephemeral read-only Codex sessions, with no production vacancy data. Some runs on different providers overlapped. Repeats used a smaller synthetic Git checkout. Cache state, queueing and prompt size varied. Results are small diagnostic samples. Each timing is an observation, not an expected service level.

## Mixed task battery

One prompt requested seven independent outputs. The expected results were fixed by the input rules. Six checks covered branch classification, sent-message deduplication, a reschedule with conflicting pay data, action ordering, faulty source lines and dependency waves. The last check was a Python function filtering unique non-null integer IDs by exact status in input order. The test enumerated all input sequences of length zero through four over eight rows, including missing fields, null, zero, duplicates and incorrect statuses. It checked output and input preservation.

| Model and effort | Elapsed | Exact fields out of six | Code |
|---|---:|---:|---|
| Spark medium | 98.10 s | 2 | 4,681 cases passed |
| Spark low, smaller checkout | 45.98 s | 2 | 4,681 cases passed |
| GPT-6 Luna low | 25.35 s | Invalid JSON | 4,681 cases passed after extracting the function |
| GPT-6 Luna low, smaller checkout | 14.51 s | 1 | 4,681 cases passed |
| GPT-6.2 Sol low | 23.88 s | 6 | 4,681 cases passed |
| GPT-6.2 Sol low, smaller checkout | 15.68 s | 6 | 4,681 cases passed |
| GPT-6.3 Astra high | 24.85 s | 6 | 4,681 cases passed |
| GLM-5.3 high | Stopped after 142.20 s | No answer | No output |
| GLM-5.3 high, smaller checkout | 184.11 s | 4 | 4,681 cases passed |

Markdown fences were stripped before scoring JSON fields. A wrong container type failed the field even when the underlying order was right. Both local reasoning levels incorrectly marked a rescheduled call as having happened. A direct mixed request hit the 1,100-output-token cap. A separate direct code-only request used 104 input tokens and 108 output tokens in 0.65 s and passed the same 4,681 cases. All these cases concern one function.

## Real skill instructions

The [branch report](../../Skills/git-and-sync/git-branch/SKILL.md) ran in the actual checkout. The baseline was one protected local main branch, one worktree, two commits ahead, no remote HEAD and no deletion candidates. The [shared inspector](../../claude-home/scripts/git-worktree-state.py) independently confirmed the local base and inventory.

| Mode | Time | Outcome |
|---|---:|---|
| Spark, reasoning off | 71.00 s | Correct divergence and no candidates. Used the remote tracking branch as the base. |
| Spark medium | 34.00 s | Correct local base, divergence and no candidates. The command trace did not establish that the required shared inspector ran. |
| Sol low | 28.75 s | Correct base and divergence. Trace included the inspector. Reported ignored files. |

Neither local trace established the mandated inspection step. The simple checkout cannot test complex branch cleanup. No branch was modified.

The [vacancy priority skill](../../Skills/business/v-prioritize/SKILL.md) read a synthetic Git checkout with nine event lines. Four pending actions should appear in order F, A, C, D after UTC conversion and ID tie-breaking. One owner was missing. A tentative event had expired and two records contradicted each other.

| Mode | Time | Outcome |
|---|---:|---|
| Spark, reasoning off | 52.94 s | Wrong ordering and first action. Included the conflicting event as confirmed. |
| Spark medium | 24.21 s | Correct order, missing owner and conflict handling. Omitted some secondary time conversions. |
| Sol low | 24.59 s | Correct order, missing owner, conflict handling and source times. |

The local medium run reported 263,623 cumulative input tokens, including 240,938 cached tokens. This is a multi-call usage total. Both skill probes supplied the real skill path and the preselected executor context. Other Git and vacancy skills were inspected for mode support only. No write-capable workflow was exercised.

## Narrow extraction and review

Six synthetic Russian notes described moved, held, cancelled, planned and uncertain calls. With the original order, Spark medium, Spark without reasoning and Sol low each returned six correct records in 70.37 s, 11.84 s and 13.20 s respectively. Luna low returned five correct records in 12.88 s. The medium Spark trace included an extra MCP call despite the no-tools instruction. Enforce tool restrictions at the runner when needed.

The direct server used 305 input tokens for the original extraction versus 83,170 cumulative input tokens in Codex without reasoning. Three orderings took 0.47–1.10 s on the server. Two violated the array format and one misclassified a planned call. Repeating the three orderings with a strict JSON schema produced three valid objects but still misclassified that call twice. A syntactically valid record can contradict its own completion flag.

Switching to literal evidence extraction yielded 18 exact records out of 18 presentations in three batches (12 distinct notes, six repeated in reverse order). An independent comparison checked ID, verbatim quote and all date strings in source order. Each batch took 1.89–2.15 s of server-local HTTP time. Use deterministic parsing alone when the input is already regular.

On a focused three-defect review, Sol low, GLM-5.3 high and GLM-5.3 Flash high all identified the same exact lines in 9.29 s, 16.22 s and 42.53 s. On four further snippets, all three and Astra high identified the premature collision check, alias comparison and zero-ID bug, and cleared the correct control. Elapsed times were 15.55 s, 30.95 s, 32.80 s and 20.24 s respectively. Direct local inference missed the alias error. These are short reviews, not a production defect-recall estimate.

## Retrieval, navigation and hook checks

- Used the three earlier known targets plus the [ty configuration](https://docs.astral.sh/ty/reference/configuration/), [OpenAI skill evaluation guide](https://developers.openai.com/blog/eval-skills) and [Serena language support](https://oraios.github.io/serena/01-about/020_programming-languages.html). Counted the expected domain and path among the first five results, treating the Telegram mirror as an ID match only. Exa returned five matches in six attempts with one free-tier limit. Parallel responded six times and matched five targets. Their union covered all six target identifiers. This measures discovery, not the truth of a claim or access to the full article.
- Estimated model input with the same `o200k_base` tokenizer. For five successful Exa responses, returning only the first five URLs, titles and at most 360 excerpt characters per result reduced 17,010 tokens to 3,036. For six Parallel responses it reduced 46,325 tokens to 4,035. The shorter packets preserved every matched URL. Different raw result limits and sample counts preclude comparing totals as equal workloads.
- With Exa attached only for the test, Luna low and Sol low found the benchmark, both suites and the correct task count in 17.40 s and 17.54 s. Spark medium succeeded in 49.21 s. Spark without reasoning made no MCP call and reported unavailable. Prefer bounded retrieval followed by independent verification. Use a second index on gaps or throttling.
- On a copy of nine Python files, Serena 2.1.0 in Codex context with explicit tool interface, ty 1.4.0 and the library import path found one reference to the selected main function and seven references to the parser fingerprint function. The default interface offered a REPL. Explicit tools exposed the requested symbol actions. First result took 8.65–9.60 s from startup, the next took 0.20–0.23 s. Keep the service optional for repeated semantic lookups. The test used only read operations.
- For a synthetic session, Beads 1.3.4 returned 5,769 context characters on startup, zero on a normal prompt, zero for both compaction events, 5,769 on the next prompt and zero on the following prompt. Keep the four project handlers and deduplicate the global startup injection. This exercised the handlers directly. No live conversation was compacted.
- Codex also warned about deprecated user settings for hooks and multi-agent operation and oversized combined instructions. Address those in the client migration. Preserve the project hook configuration.
