---
name: full-audit
description: >
  Read-only, deterministic full audit of code AND documentation in a dev-project.
  Aggregates exit codes / JSON from project tooling (make lint, mypy, pytest --cov,
  grace lint, pre-commit, gitleaks, sentrux, bd doctor, radon, vulture, pip-audit,
  SSoT-drift checks) into a single markdown report under docs/reports/. AI is used
  ONLY for residual semantic gaps after objective metrics are collected.
  TRIGGER: user invokes /full-audit (or asks "сделай полный аудит кода и документации").
  SKIP: life-projects. Detect supported checks from the repository's actual targets.
argument-hint: "[--ai] [--quick] [--no-tests] [--cli-only|--no-ai] [--no-sentrux] [--no-trends] [--out=docs/reports/YYYYMMDD-audit.md]"
---

# /full-audit — Full deterministic code+docs audit

Read the [procedure contract](contract.json) for permitted inputs, callers, effects and failure behavior.

The [local audit runner](lib/run.sh) runs the selected project checks.

> **Apply only to dev-projects.** Read the project classification in its root instructions.

## Принципы

1. **Detеrministic-first, AI-second.** Сначала CLI/MCP/exit codes (объективные метрики), затем AI deep analysis для того, что инструменты в принципе не ловят (cross-module conflicts, spec↔code mismatch, тонкие security/concurrency баги).

1a. **Finding-level granularity.** Каждая check'а emits findings в нормализованном виде `{check_id, file, line, severity, rule_id, message_raw}`. Это позволяет diff'ать findings между прогонами через стабильные fingerprint (`sha1(check_id + file + line_bucket + canonical_message)`).

1b. **Trend detection is read-only.** Skill сравнивает текущий набор findings с историей `docs/reports/.audit-history.jsonl` и репортит три категории: **sticky** (повторение ≥ 3 раз подряд), **oscillating** (циклическое появление-исчезновение), **cross-breaking pairs** (A исчезает + B появляется в том же модуле, повторяется ≥ 2 раз). Никаких auto-fix'ов — только секция `## Trends` в отчёте.

## Флаги управления AI-стадией (важно — читать внимательно)

Skill различает **три режима**:

| Флаг           | AI deep analysis | Enforcement |
|----------------|------------------|-------------|
| `--ai`         | **обязателен**   | **HARD GATE**: после AI-стадии запускается [lib/check_ai_section.py](lib/check_ai_section.py); если в отчёте нет валидной секции `## AI deep code analysis` — skill exit 1. Никакие отговорки («pipeline чистый», «недавно был аудит», «low-effort run») не принимаются. |
| (без флага)    | рекомендован     | soft — агент может пропустить с явным обоснованием. Используется только для черновых прогонов. |
| `--cli-only` / `--no-ai` | пропущен | разрешённый явный skip; `check_ai_section.py` не запускается. |

**Правило:** при сомнении — всегда запускать с `--ai`. Без флага агент склонен экономить.
2. **Read-only.** Никаких `--fix`, никаких коммитов, никаких записей в код. Skill пишет только в `docs/reports/<date>-audit.md` и временные файлы в `.full_audit_tmp/`.
3. **Idempotent.** Повторный запуск перезаписывает отчёт того же дня. Старые отчёты не трогает.
4. **No bypass.** Если у проекта есть `make total-test` / pre-commit hooks — запускаются как есть, без `--no-verify`/`SKIP=`.
5. **Fresh checks and scope.** Run each applicable check for the current audit. Record a skipped check with its specific reason, including a missing target, an unsupported diagnostic, an unavailable optional tool or an explicit opt-out. Keep failed required checks visible even when other checks are skipped. Do not reuse `.full_audit_tmp/results.jsonl` as evidence for another run.

## Output

Один файл: `docs/reports/$(date -I)-audit.md` (или `--out=…`).

Формат:
```
# Full audit — <repo> — <date>

## Summary
| # | Check                  | Status   | Metric              |
|---|------------------------|----------|---------------------|
| 1 | ruff check             | ✓ PASS   | 0 issues            |
| 2 | ruff format            | ✗ FAIL   | 3 files unformatted |
| 3 | mypy (strict on shared)| ⚠ WARN   | 12 errors           |
…

Total: <N pass> / <M total>, <K critical>, <L warnings>

## Details
### 1. ruff check — PASS
<command>: uv run ruff check .
<exit>: 0
<excerpt>: All checks passed!

### 2. ruff format — FAIL
…
```

В конце — раздел **AI deep code analysis** (если не `--cli-only` / `--no-ai`): Claude по [чек-листу](lib/ai_review_prompt.md) находит то, что детерминированные проверки не ловят — конфликты между модулями, расхождения spec↔code, архитектурный drift, тонкие security/concurrency дефекты, semantic gaps в тестах. Каждая находка имеет `file:line`, `severity`, `evidence`, `why`, `fix`.

## Pipeline (фиксированный порядок)

Run `bash lib/run.sh [--quick] [--no-tests]` using the skill's script from the audited repository root. See [check applicability and status semantics](references/checks.md).

| # | Группа       | Команда                                                       | Источник истины                       |
|---|--------------|---------------------------------------------------------------|---------------------------------------|
| 1 | lint         | `ruff check . --output-format=concise`                        | exit and findings                     |
| 2 | lint         | `ruff format --check .`                                       | exit and list of files                |
| 3 | types        | `mypy <targets> --no-error-summary` using [lib/source_dirs.py](lib/source_dirs.py) | exit and diagnostics |
| 4 | secrets      | `uv run pre-commit run gitleaks --all-files` (или `gitleaks detect`) | exit                                  |
| 5 | secrets-fs   | grep policy: `*.env`, `*.pem`, `*.key`, `id_rsa*` outside `.env.example`/`tests/test.env` | поиск через `git ls-files`            |
| 6 | tests        | `make test` once for a segmented skills collection, or pytest against the detected test target | exit and coverage when collected |
| 7 | tests-int    | `pytest tests/integration -q` for a separate integration test target when applicable | exit |
| 8 | grace        | `grace lint --format=text` for an adopted project             | exit and diagnostics                  |
| 9 | grace        | `grace status`                                                | stdout                                |
| 10| docs-ssot    | `python lib/check_ssot.py` for an available graph/source pair or managed spec/XML pair | self-test |
| 11| docs-anchors | `python lib/check_anchors.py <dirs>` — `START_BLOCK_*`/`END_BLOCK_*` paired & unique (`<dirs>` — row 14; none — SKIPPED) | self-test                              |
| 12| docs-contracts| `python lib/check_contracts.py` — каждый `*.py` в `<dirs>` (row 14; none — SKIPPED; кроме `__init__.py`, alembic/versions) имеет `START_MODULE_CONTRACT` | self-test                              |
| 13| beads        | `bd doctor`, `bd stale`, `bd orphans` when Beads is available | exit and diagnostic support           |
| 14| complexity   | `uvx radon cc <dirs> -n C -a` (если доступен `uvx`; `<dirs>` as in row 3 without `tests`; none — SKIPPED) | stdout (CC > C = warn)                |
| 15| complexity   | `uvx radon mi <dirs> -n B` (`<dirs>` — row 14)            | stdout                                |
| 16| dead-code    | `uvx vulture` + args from `lib/source_dirs.py --vulture`: with `[tool.vulture] paths` — none (the project config decides); `[tool.vulture]` without `paths` — `<dirs>` only; no `[tool.vulture]` — `<dirs> --min-confidence 80` (`<dirs>` — row 14) | exit + stdout                         |
| 17| docstrings   | `uvx interrogate <dirs> -q -f 70` (`<dirs>` — row 14)     | exit                                   |
| 18| deps-audit   | `uvx pip-audit -r <(uv export --no-dev)` или `uv export \| uvx pip-audit -r /dev/stdin` | exit + JSON                           |
| 19| deps-pinned  | `python lib/check_pins.py` — все runtime зависимости через `==` | self-test                              |
| 20a| sentrux     | `mcp__sentrux__scan` (полный архитектурный скан)                       | JSON в `.full_audit_tmp/sentrux/scan.json`        |
| 20b| sentrux     | `sentrux check .` — **CLI, запускает `lib/run.sh`**. Правила границ/слоёв. `mcp__sentrux__check_rules` для этого НЕ использовать: бесплатная редакция проверяет часть правил и отвечает `pass: true` за остальные (замер Sensedar 2026-08-21: MCP `rules_checked: 3` из 39, 0 нарушений — против CLI `32 rules checked, 5 violation(s)`). Статус WARN, не FAIL: в проекте могут быть осознанно принятые нарушения — сравнивать **список**, а не число | excerpt `20-sentrux-rules.txt` |
| 20c| sentrux     | `mcp__sentrux__test_gaps` (file-level test discovery heuristic)        | JSON in `.full_audit_tmp/sentrux/test_gaps.json` |
| 20d| sentrux     | `mcp__sentrux__dsm` (dependency structure matrix — циклы/слои)         | JSON в `.full_audit_tmp/sentrux/dsm.json`         |
| 20e| sentrux     | `mcp__sentrux__git_stats` (churn / hotspot модулей)                    | JSON в `.full_audit_tmp/sentrux/git_stats.json`   |
| 21| project      | `make total-test` (если есть и не `--quick`) — финальный e2e gate | exit                                   |
| 22| trends       | `aggregate_findings.py` + `history_store.py append` (best-effort)        | `.audit-history.jsonl` (append-only)  |

`--quick` skips the separate integration suite, dependency audit and `make total-test` when explicitly requested.
`--no-tests` пропускает 6, 7, 21 — только при явном указании.
`--no-sentrux` пропускает 20a–20e — только при явном указании; в обычном прогоне sentrux MCP suite **обязателен**, статус `SKIPPED (MCP not available)` запрещён, отсутствие MCP = exit 1.
`--no-trends` skips the runner's history write. The renderer can use previously recorded history.

## Algorithm (для агента)

Использовать checklist через TaskCreate (по одной задаче на каждый шаг ниже).

1. **Pre-flight.**
   - Прочитать `CLAUDE.md`/`AGENTS.md` корня проекта. Если `project_type: life` — отказать.
   - Inspect the supplied capabilities with `python3 <skill-directory>/lib/source_dirs.py --capabilities` from the audited repository root. Use installed or project-managed tools for the supported targets.
   - **Очистить старые артефакты прогона**: `rm -rf .full_audit_tmp/` (НЕ переиспользовать `results.jsonl` от предыдущего запуска — это даст устаревшие данные и превратит аудит в перепечатку отчёта).
   - `mkdir -p docs/reports .full_audit_tmp`.
   - Зафиксировать `git rev-parse HEAD` и `git status --porcelain` в отчёт.
   - Report any missing tool needed for an applicable required check. Unsupported optional diagnostics and absent project targets carry explicit reasons in the report.

2. **Run CLI pipeline.** Run `bash lib/run.sh <flags>` on every audit. If semantic analysis is planned, pass `--no-trends` to the runner so the journal is written once after semantic verification. A CLI-only run keeps its normal journal step unless the user opted out.
   - `.full_audit_tmp/results.jsonl` — по строке на check (`{id, name, status, exit, metric}`)
   - `.full_audit_tmp/excerpts/<id>.txt` — complete Ruff, mypy and Gitleaks diagnostics and complete output for failed project and integration test targets. Other checks retain their last 50 output lines.
   - В конце сам печатает colored brief с classification (CRITICAL/MIDDLE/MINOR) + remediation hints (через [lib/summarize.py](lib/summarize.py)).

3. **Run Sentrux MCP diagnostics** unless the user requested `--no-sentrux`. Save the results in `.full_audit_tmp/sentrux/`.
   - `mcp__sentrux__scan` → `scan.json`
   - `mcp__sentrux__test_gaps` → `test_gaps.json`
   - `mcp__sentrux__dsm` → `dsm.json`
   - `mcp__sentrux__git_stats` → `git_stats.json`

   Append a row for each diagnostic with `python lib/append_result.py <id> <name> <status> <metric>`. Mark unavailable or unsupported results `SKIPPED` and invalid or failed results `WARN`. A successful scan, import matrix or file-level test heuristic describes only that diagnostic. Use the actual project suites and collected test identities for procedure coverage. Architecture rule evidence comes from row `20-sentrux-rules`. Name the missing evidence when the project defines no rules.

4. **Render markdown.** `python lib/render.py .full_audit_tmp/results.jsonl > docs/reports/<date>-audit.md`.

5. **AI deep code analysis** — запускается **всегда**, кроме случая `--cli-only` / `--no-ai`.

   **При флаге `--ai` стадия обязательна и enforced**. Агент НЕ имеет права её пропустить ни по одной из эвристик:
   - НЕ пропускать «потому что pipeline чистый»
   - НЕ пропускать «потому что недавно был audit»
   - НЕ пропускать «потому что HEAD не менялся» (нет такого правила в skill'е)
   - НЕ пропускать «low-effort run», «и так понятно», «нет смысла»

   Открыть `lib/ai_review_prompt.md` и пройти **все 7 категорий** чек-листа:
   1. Spec ↔ code conflicts (`discovery.md`/`design.md` vs реализация)
   2. Cross-module logical conflicts (дубликаты domain logic, shared state без owner'а)
   3. Architectural drift (слои DDD, модули вне `development-plan.xml`)
   4. Test semantic gaps (тесты есть, но проверяют не то)
   5. Security & concurrency anti-patterns (injection, race conditions, async-блокировки, утечки secrets в логи)
   6. Doc accuracy (примеры в docstring устарели, ADR противоречит коду)
   7. Operational hygiene (correlation_id, magic numbers, TODO без id)

   Каждая находка — `file:line`, `severity` (critical/middle/minor), `evidence` (цитата), `why`, `fix`.
   Append результат в `docs/reports/<date>-audit.md` как раздел `## AI deep code analysis` с подразделами `### Critical / ### Middle / ### Minor / ### Open questions`.

   **Жёсткие правила:**
   - Не дублировать находки CLI/MCP (если ruff/sentrux уже сказали — не повторять).
   - Не выдумывать. Без уверенности → `Open questions` с явной неопределённостью.
   - Без воды («возможно стоит», «было бы хорошо»). Только конкретные дефекты.
   - Минимум для качественного прогона — прочитать последний `discovery.md` целиком и обойти `src/` через `Glob`+`Grep` по доменным глаголам (calibration, ~5 мин).

   Use the [findings format](lib/ai_review_prompt.md#required-machine-readable-output) for both findings and an explicitly inspected empty result. Put the finding bullets or clean statement and inspection scope in visible prose. Cite committed files in the audited revision. Use the report's dirty-tree context to identify working-tree changes outside those coordinates.

5b. **HARD GATE** (только при `--ai`).

   Run the evidence gate from the audited repository root with the full commit captured at the start of the audit.
   ```bash
   python3 <skill-directory>/lib/check_ai_section.py <report-path> --revision <audited-commit>
   ```
   A failed evidence check blocks completion. For a historical report, the gate can use the full commit from its `Snapshot` line.

   If semantic analysis ran and the user requested trend tracking or left it enabled, [record the verified report](references/checks.md#recording-semantic-findings) after this check. Use the report rendered in the current run.

6. **AI brief append.** После AI-анализа — пересчитать общий severity и допечатать в stdout краткий блок:
   ```
   AI deep analysis: <C> critical · <M> middle · <Min> minor · <Q> open questions
   See: docs/reports/<date>-audit.md  §AI deep code analysis
   ```

7. **Exit code.**
   - `0` — no failed applicable required checks, no critical semantic findings, and valid evidence when `--ai` was requested. Report every skipped check and its reason.
   - `1` — a required check failed, a tool for an applicable required check was missing, a critical semantic finding remains, or the required semantic evidence is invalid.
   - `2` — the project classification excludes the audit.

8. **Report path.** Печатает `Report: docs/reports/<date>-audit.md` финальной строкой.

## Trend detection

Каждый прогон `/full-audit` записывает свои findings в persistent journal `docs/reports/.audit-history.jsonl` (append-only, одна JSON-строка на occurrence). Когда история содержит ≥ 3 runs, в рендере отчёта появляется секция `## Trends` с тремя подсекциями:

- **Sticky (repeated):** fingerprint присутствует в последних N=3 consecutive runs. Признак — fix не сработал или регулярно ломается обратно.
- **Oscillating (circular type 1):** fingerprint появляется → исчезает → появляется в окне последних K=5 runs (≥ 2 циклов). Признак — лечится симптом, не корень.
- **Cross-breaking pairs (circular type 3):** на границе run X→Y fingerprint A исчез + fingerprint B появился в том же `src/<module>/`, и это повторяется ≥ 2 раз. Признак — общий root cause, A и B надо чинить структурно.

### Storage

- `docs/reports/.audit-history.jsonl` — persistent journal. По умолчанию НЕ в git (см. ниже). Растёт линейно с количеством audit'ов. Manual rotation/archive — на стороне оператора.
- `.full_audit_tmp/findings.jsonl` — per-run normalized store. Эфемерный, перезаписывается каждым `/full-audit`.
- `.full_audit_tmp/sidecars/*.jsonl` — per-self-check sidecar emission. Эфемерные.

### .gitignore рекомендация

Добавь в `.gitignore` проекта:
```
# full-audit history grows commit-by-commit; rotate manually if needed
docs/reports/.audit-history.jsonl
```

Если хочешь хранить shared history (для коммитов между членами команды) — НЕ добавляй в gitignore. Размер контролировать manual rotation.

### Опт-аут

`--no-trends` пропускает шаг aggregator + history append. Используй на bootstrap-прогонах или для исследования без накопления.

### Fingerprint stability

Strict fingerprint `sha1(check_id|file|line_bucket|canonical_message)` стабилен против:
- сдвига строк ±5 (`line_bucket = line // 5`);
- мелких изменений в сообщении (`canonical_message` нормализует числа → `N`, пути → `<path>`, hex-id → `<id>`, lower-case, strip whitespace).

Не стабилен против:
- переименования файла (rename → новый fingerprint).
- Для частичного покрытия rename'ов вычисляется ещё `fingerprint_loose = sha1(check_id|module_top|canonical_message)` — сохраняется в истории как secondary key (детекторы пока его не используют — отложено в будущую итерацию).

### Sentinel rows

Run, выдавший 0 findings, всё равно пишет sentinel-строку в `.audit-history.jsonl` чтобы считаться в `total_runs`. Без sentinel'а чистый codebase никогда бы не накопил 3 runs для срабатывания trend detection.

## Не делает

- Не правит код. Не запускает `--fix`. Не коммитит.
- Не пушит. Не закрывает Beads-issue.
- Не приоритизирует findings — только собирает.
- Не заменяет `audit-loop` (тот — итеративный AI-cross-review с авто-фиксами).

## Когда использовать что

| Хочешь                                   | Skill            |
|------------------------------------------|------------------|
| Снимок здоровья проекта одной командой   | **full-audit**   |
| Итеративные AI-фиксы с rounds + rollback | `audit-loop`     |
| Только pre-commit checks                 | `pre-commit run` |
| Только e2e quality gate                  | `make total-test`|

## Severity calibration для AI findings

Используется при определении общего exit code и при добавлении в brief.

| Severity | Когда применять | Влияние на exit |
|----------|----------------|-----------------|
| **critical** | spec-violation меняющий поведение, security дефект, race condition с потерей данных, утечка secrets в логи, missing path в FR | **exit 1** |
| **middle** | architectural drift, semantic test gap на основном пути, doc accuracy с риском misuse | warning (exit 0) |
| **minor** | doc inaccuracy без риска, hygiene (TODO/magic numbers), стилистика с потенциалом ошибки | info |
| **open question** | агент не уверен, нужно подтверждение автора | info |

## References

- [references/checks.md](references/checks.md) — детальное описание каждой проверки и как её интерпретировать.
- `lib/run.sh` — оркестратор CLI pipeline.
- [lib/check_ssot.py](lib/check_ssot.py), [lib/check_contracts.py](lib/check_contracts.py), [lib/check_pins.py](lib/check_pins.py), [lib/check_anchors.py](lib/check_anchors.py), [lib/check_secret_files.py](lib/check_secret_files.py) — self-checks.
- [lib/append_result.py](lib/append_result.py) — добавление Sentrux/MCP результатов в общий JSONL.
- `lib/summarize.py` — colored brief в stdout с classification + advice.
- [lib/render.py](lib/render.py) — рендер markdown-отчёта из JSONL.
- `lib/ai_review_prompt.md` — чек-лист AI deep code analysis (7 категорий).
