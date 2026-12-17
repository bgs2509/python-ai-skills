# Audit checks reference

For each check: what it measures, source of truth, how to act on FAIL.

| ID | Tool | Required | Measures | Action on FAIL |
|----|------|----------|----------|----------------|
| 01 | `ruff check` | yes | Lint errors (E/F/I/N/B/UP/RUF/ASYNC/S/SIM) | `uv run ruff check . --fix` |
| 02 | `ruff format --check` | yes | Formatting drift | `uv run ruff format .` |
| 03 | `mypy <targets>` | yes | Static type errors for declared mypy files, project package paths or collection-owned scripts | Fix type errors in the selected targets |
| 04 | `gitleaks` | yes | Committed secrets in git history | Rotate secret + rewrite history |
| 05 | filename allowlist | yes | Tracked secret-pattern files outside allowlist | `git rm --cached` + .gitignore |
| 06 | `make test` or `pytest <target>` | yes | Results of the selected project test entry point, with coverage for conventional source targets | Fix failures in the selected suite |
| 07 | `pytest tests/integration` | no | Integration tests (DB, HTTP) | Bring up `make test-up` & rerun |
| 08 | `grace lint` | yes | GRACE markup integrity (XML, contracts, anchors) | Fix per `grace lint` output |
| 09 | `grace status` | no | Artefact health snapshot | Informational |
| 10 | `check_ssot.py` | yes | Graph drift when graph and source targets exist. XML freshness when a spec/XML pair exists in an adopted GRACE project or an active pre-commit entry invokes `md_to_xml.py`. | Use the project-owned generation or validation command |
| 11 | `check_anchors.py` | yes | START_BLOCK_/END_BLOCK_ paired & unique in derived dirs (none — SKIPPED) | Fix anchors in source |
| 12 | `check_contracts.py` | yes | MODULE_CONTRACT presence in derived dirs (none — SKIPPED) | Add contract block to module |
| 13 | `bd doctor / stale / orphans` | no | Beads sync issues, stale issues, broken deps | `bd dolt push`, close/clean |
| 14 | `radon cc -n C` | no | Cyclomatic complexity ≥ rank C | Refactor function |
| 15 | `radon mi -n B` | no | Maintainability index ≤ B | Split module / reduce complexity |
| 16 | `vulture` | no | Dead code: the project's `[tool.vulture]` when present, else ≥80% confidence | Delete unused symbols |
| 17 | `interrogate -f 70` | no | Docstring coverage < 70% | Add docstrings to public API |
| 18 | `pip-audit` | no | Known CVEs in pinned deps | Bump dep / pin secure version |
| 19 | `check_pins.py` | yes | Runtime deps pinned with `==` | Replace `>=`/`~=`/`^` with `==` |
| 20 | sentrux rules | no | Architectural boundary/layer rules — `sentrux check .` via CLI in `run.sh`. NOT `mcp__sentrux__check_rules`, whose free edition checks a subset and answers `pass: true` for the rest. WARN not FAIL; compare the violation LIST against the project's documented baseline, never the count | `run.sh` (id `20-sentrux-rules`) |
| 20m | sentrux MCP | no | File and import graph diagnostics for scan, test gaps, DSM and Git statistics | Invoke from agent via MCP |
| 21 | `make total-test` | no | Project's own e2e quality gate | Run individually & fix |

## Repository capabilities

- A collection with `Skills/*/*/SKILL.md` and a Makefile `test` target runs `make test` once. In conventional layouts, pytest runs all non-integration tests once. It uses `tests/unit` when all non-integration tests are there, and otherwise uses `tests` with `tests/integration` excluded. The integration suite runs separately when present. Source directories determine whether the runner adds coverage arguments.
- The type check expands project-owned literal paths and globs from `[tool.mypy].files`, including recursive `**` patterns. It keeps safe directory arguments and uses regular local Python files when a directory contains links or unsafe entries. Directory discovery applies the configured `exclude` patterns. Explicitly selected files remain eligible, and files already covered by a retained directory are supplied once. A genuinely empty selection is `SKIPPED`. If discovery is incomplete, the check is `FAIL` and preserves any available type diagnostics in the report and journal. Without a declaration, the audit uses discovered source paths or, for a skills collection, tracked top-level non-test Python files in `scripts/`. Standalone snapshots without Git use the files present under that directory.
- A root `docs/knowledge-graph.xml`, `docs/development-plan.xml`, or `docs/verification-plan.xml` enables project GRACE checks. An installed executable, nested fixtures and historical requirements or technology XML summaries provide no evidence of GRACE adoption. The historical `docs/superpowers/specs` lookup is a compatibility path for XML pairs in these applications or in projects that retain an active `md_to_xml.py` hook. It requires no plugin or skill from that package.
- Architecture rule evidence requires a project rules file and a CLI result reporting a positive number of checked rules. A Beads doctor result that reports an unsupported operation is also missing evidence. The report retains the original diagnostic and exit code.

## Status semantics

- **PASS** — the applicable check returned success with its expected evidence
- **FAIL** — exit ≠ 0 AND check is in `REQUIRED_IDS` (see `lib/render.py`)
- **WARN** — exit ≠ 0 but check is optional
- **SKIPPED** — the report gives the reason for an absent target, an unsupported diagnostic, an unavailable optional tool or an explicit opt-out

## Skill exit code

- `0` — zero required FAILs
- `1` — at least one required FAIL
- `2` — pre-flight refused because the project classification excludes this audit

## Trend detection (step 22)

`/full-audit` после CLI/MCP pipeline (шаги 1–21) запускает aggregator + history append (шаг 22).

### `lib/aggregate_findings.py`

Source-of-truth для per-run finding-level данных. Читает:

1. `.full_audit_tmp/excerpts/01-ruff-check.txt` → `parse_ruff`
2. `.full_audit_tmp/excerpts/03-mypy.txt` → `parse_mypy`
3. `.full_audit_tmp/excerpts/04-gitleaks.txt` → `parse_gitleaks` (если файл JSON)
4. `.full_audit_tmp/sidecars/*.jsonl` → load as-is (self-check scripts emit нормализованные findings через `--json-out=` flag)
5. Explicit `--ai-report` plus `--revision` → verified findings for the supplied audited commit. The CLI-only runner uses its fresh excerpts and sidecars.

Каждый record обогащается:
- `message_canonical` — нормализованный текст для diff'инга
- `fingerprint` — strict (file:line_bucket:message)
- `fingerprint_loose` — rename-tolerant (module:message)
- `line_bucket` — `line // 5`

Output: `.full_audit_tmp/findings.jsonl`.

### Recording semantic findings

Defer the runner's history write with `--no-trends` when semantic analysis is planned. Once the current report passes the evidence gate, aggregate its semantic findings together with the deterministic results. Set `audit_skill_dir` to the skill directory, `audit_report_path` to the current report and `audit_commit` to the full commit captured at the start of the audit.

```bash
audit_sidecar_args=()
for sidecar in .full_audit_tmp/sidecars/*.jsonl; do
  if [[ -f "$sidecar" ]]; then
    audit_sidecar_args+=(--self-check-sidecar "$sidecar")
  fi
done
python3 "$audit_skill_dir/lib/aggregate_findings.py" \
  --excerpts .full_audit_tmp/excerpts --out .full_audit_tmp/findings.jsonl \
  --ai-report "$audit_report_path" --revision "$audit_commit" "${audit_sidecar_args[@]}" &&
python3 "$audit_skill_dir/lib/history_store.py" append \
  --history docs/reports/.audit-history.jsonl --findings .full_audit_tmp/findings.jsonl \
  --commit "$audit_commit"
```

The current report's trend section uses the history available when it was rendered. Later reports include this verified run.

### `lib/history_store.py`

`append_run(history_path, findings_path, commit, run_id)` пишет каждую строку из `findings.jsonl` в `docs/reports/.audit-history.jsonl` с обогащением `{commit, run_id, date}`.

Если findings = 0, пишет sentinel-row (`{"_sentinel": True, "run_id": ..., "commit": ..., "date": ...}`). Sentinel'ы нужны чтобы total_runs накапливалось даже на чистом codebase.

### `lib/check_trends.py`

Read-only детекторы поверх `.audit-history.jsonl`:

| Detector | Условие | Output |
|----------|---------|--------|
| `find_sticky(history, min_consecutive=3)` | fingerprint в последних 3 consecutive runs | List of sticky records |
| `find_oscillating(history, window=5, min_cycles=2)` | fingerprint pattern on/off/on в окне ≥ 2 циклов | List with `cycles`, `pattern` (e.g. `X.X.X`) |
| `find_cross_breaking(history, min_repeats=2)` | (A, B) пара в одном модуле, A исчез + B появился, повторяется ≥ 2 раз | List with `module`, `fingerprints`, `boundaries` |

Sentinel-rows фильтруются из fingerprint-индексов (`_index_by_run`, `_last_seen`, `_first_seen`, `find_cross_breaking`) — они только увеличивают `total_runs` count.

### `lib/render_trends.py`

`render_trends_section(sticky, oscillating, cross_breaking, total_runs) -> str` форматирует секцию `## Trends` markdown. Возвращает пустую строку если `total_runs < 3` (`MIN_RUNS_FOR_TRENDS`).

### Disable

`bash run.sh --no-trends` пропускает шаг 22 целиком. Не рекомендуется для регулярных прогонов — теряется trend signal.

### Per-tool parser coverage (current)

| check_id              | Source                         | Parser                       |
|-----------------------|--------------------------------|------------------------------|
| 01-ruff-check         | `excerpts/01-ruff-check.txt`   | `parse_ruff`                 |
| 03-mypy               | `excerpts/03-mypy.txt`         | `parse_mypy`                 |
| 04-gitleaks           | `excerpts/04-gitleaks.txt`     | `parse_gitleaks`             |
| 05-secret-files       | `sidecars/05-secret-files.jsonl` | direct JSON load           |
| 10-ssot-drift         | `sidecars/10-ssot-drift.jsonl`   | direct JSON load           |
| 11-block-anchors      | `sidecars/11-block-anchors.jsonl` | direct JSON load          |
| 12-contracts          | `sidecars/12-contracts.jsonl`    | direct JSON load           |
| 19-pins               | `sidecars/19-pins.jsonl`         | direct JSON load           |
| ai-*                  | explicitly supplied audited report | `check_ai_section.validate` and `normalize_ai_findings` |

Other checks (pytest, pip-audit, radon, vulture, interrogate, bd doctor, grace-lint, sentrux, make total-test) emit human-readable output that is not yet parsed into findings — they contribute only to check-level `results.jsonl` data. Adding parsers is the extension point: register new entry in `aggregate_findings.PARSERS` dict.
