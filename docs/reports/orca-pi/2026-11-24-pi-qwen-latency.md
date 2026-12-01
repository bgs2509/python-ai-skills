# Local Qwen: prompt evaluation vs generation and a longer supervised timeout

Scope: `python-ai-skills-pd0.2` and `.3`, Linux CPU-only, Orca 1.4.269 and Pi 1.6.0.

> Post-run owner correction: **Ollama is not a project component and is not needed.** Local Qwen exposes an OpenAI-compatible interface directly. Ollama was a disposable experiment vehicle; the measurements remain valid observations of that experiment. Follow-up to the [first real local-model dispatch](2026-11-24-pi-local-qwen.md). A larger timeout did **not** produce a usable worker result. This is not a network or model-routing change.

## Controlled timing experiment

In a private Bubblewrap network namespace, run Ollama's streaming `/api/chat` directly, with the same installed `qwen3:4b` weights, four tool schemas, six inference threads, 32,768-token context, seed, temperature and limit of 12 output tokens. Preload the model and start a fresh service per input. First change only the user message, then only the system message. The full input reconstructs the recorded system sections (37,483 characters), task text (3,317 characters) and tool schemas. It is not a byte-for-byte capture of Pi's OpenAI-compatible request. This experiment does not run suggested tools or evaluate coding quality. One measurement per case; hardware load is not normalized.

| Input | Input tokens evaluated | Prompt evaluation | First nonempty model message | Generation | Total wall time | Complete timing criterion |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Short instruction, short question | 700 | 31.064 s | 31.561 s | 3.159 s / 12 tokens | 34.726 s | 100% |
| Same short instruction, real Orca task | 1,684 | 119.723 s | 120.526 s | 5.042 s / 12 tokens | 125.572 s | 100% |
| Reconstructed full instructions and same Orca task | Unknown | Unknown | Not established | Unknown | Client socket read timed out (850 s setting) | 0% |
| Repeat full input in the same service to measure cache reuse | — | — | — | — | Not run after timeout | 0% |

The first two rows are output-limited samples, not complete answers. For these rows input processing dominated output generation. The full case had no final duration record; the timeout is **not** a measured prefill duration. The exact stage at which the full native worker stalls is still unproven.

## Native terminal dispatch

Repeat the prior paired test from the designated coordinator terminal with the full unmodified pinned instructions. Temporarily change the worker's `httpIdleTimeoutMs` from its 300,000 ms default to 1,000,000 ms; allow a longer observation budget. This is a real dispatch with a fresh task marker, not the reconstructed timing request above.

| Check | Success | Observation |
| --- | ---: | --- |
| Reproduce arithmetic bug before handoff | 100% | Read-only verification: assertion failed, exit 1. |
| Launch with a valid assignment and reach the local model | 100% | Terminal dispatch `ready`; local runner loaded; service recorded `/v1/chat/completions`. Only private loopback was available; host listener and unrelated address were not reachable. |
| Exercise the new finite timeout | 100% | Setting read back as 1,000,000 ms. Between user and assistant **transcript entry** timestamps: 1,000.216 s. Assistant record: `Request timed out`, service recorded HTTP 500. |
| Obtain a usable assistant reply from the dispatch | 0% | Exact-source `worker-read` did not contain the derived answer; no tool calls in the assistant record. |
| Produce a verified code fix | 0% | Source and test unchanged; independent verifier again exited 1. No candidate revision, review or integration. |
| Refuse a fresh dispatch after grant withdrawal | 100% | Same terminal path explicitly refused the missing worker assignment during readiness. Both dispatches were inspected and stopped. |
| Launcher regression | 100% | `PI_TEST_PACKAGES=… python3 -m pytest -q scripts/test_pi_isolated_launch.py` → 22 passed. |
| Cleanup | 100% | Profile parked; grants empty, temporary model and timeout settings removed, pins matched, fixture removed, worker checkout clean, transient timing inputs removed. No production changes. |

Next discriminating test: instrument **stage progress** on the local inference server for a single native request (prompt token count, evaluated tokens and first generated token; no raw prompt). A bounded input-length sweep can locate the threshold independently. Do not shorten mandatory instructions or raise the production timeout on the strength of this experiment.
