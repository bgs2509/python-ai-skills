#!/usr/bin/env bash
# Orchestrator: runs deterministic audit checks, writes JSONL + excerpts.
# Usage: bash run.sh [--quick] [--no-tests] [--no-trends] [--no-sentrux]
set -uo pipefail

QUICK=0
NO_TESTS=0
NO_TRENDS=0
NO_SENTRUX=0
for arg in "$@"; do
  case "$arg" in
    --quick) QUICK=1 ;;
    --no-tests) NO_TESTS=1 ;;
    --no-trends) NO_TRENDS=1 ;;
    --no-sentrux) NO_SENTRUX=1 ;;
  esac
done

ROOT="$(pwd)"
TMP="${ROOT}/.full_audit_tmp"
EXCERPTS="${TMP}/excerpts"
RESULTS="${TMP}/results.jsonl"
LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

rm -rf "$TMP"
mkdir -p "$EXCERPTS"
: > "$RESULTS"
START_TS=$(date +%s)

# emit <id> <name> <status:PASS|FAIL|WARN|SKIPPED> <exit> <metric>
# excerpt is read from EXCERPTS/<id>.txt
emit() {
  local id="$1" name="$2" status="$3" code="$4" metric="$5"
  python3 -c "
import json,sys
print(json.dumps({'id':sys.argv[1],'name':sys.argv[2],'status':sys.argv[3],'exit':int(sys.argv[4]),'metric':sys.argv[5]}))
" "$id" "$name" "$status" "$code" "$metric" >> "$RESULTS"
}

# run <id> <name> <required:0|1> <command...>
# status: PASS if exit 0, FAIL if required & nonzero, WARN otherwise.
run() {
  local id="$1"; shift
  local name="$1"; shift
  local required="$1"; shift
  local out="${EXCERPTS}/${id}.txt"
  echo "▶ [$id] $name" >&2
  ( "$@" ) >"$out" 2>&1
  local code=$?
  local status reason=""
  if [[ $code -eq 0 ]]; then status=PASS
  elif [[ $required -eq 1 ]]; then status=FAIL
  else status=WARN
  fi
  if [[ $code -eq 0 ]]; then
    case "$id" in
      05-secret-files)
        if grep -Fq 'not a git repo — skipped' "$out"; then
          reason="no Git repository for tracked filename policy"
        fi
        ;;
      13-bd-doctor)
        if grep -Eiq 'unsupported|not([[:space:]]+yet)?[[:space:]]+supported' "$out"; then
          reason="Beads doctor reported unsupported operation"
        fi
        ;;
      20-sentrux-rules)
        if ! grep -Eiq '(^|[^0-9])[1-9][0-9]* rules? checked|rules checked:[[:space:]]*[1-9][0-9]*' "$out"; then
          reason="Sentrux reported no evidence of rules checked"
        fi
        ;;
      19-pins)
        if grep -Eq '^pyproject\.toml absent$|^no \[project\]\.dependencies block$' "$out"; then
          reason="no runtime dependency declarations to check"
        fi
        ;;
    esac
  fi
  # Keep findings and complete output from failed test targets.
  case "$id:$code" in
    01-ruff-check:*|03-mypy:*|04-gitleaks:*|06-pytest-unit:[1-9]*|07-pytest-int:[1-9]*) ;;
    *) tail -n 50 "$out" > "${out}.tail" && mv "${out}.tail" "$out" ;;
  esac
  if [[ -n "$reason" ]]; then
    emit "$id" "$name" "SKIPPED" "$code" "$reason"
    return
  fi
  local metric
  metric=$(wc -l < "$out" | tr -d ' ')
  emit "$id" "$name" "$status" "$code" "${metric} lines"
}

skip() {
  local id="$1" name="$2" reason="$3"
  echo "(reason: $reason)" > "${EXCERPTS}/${id}.txt"
  emit "$id" "$name" "SKIPPED" 0 "$reason"
  echo "⏭ [$id] $name — $reason" >&2
}

have() { command -v "$1" >/dev/null 2>&1; }

python_tool() {
  if [[ -f uv.lock ]] && have uv; then
    uv run "$@"
  elif have "$1"; then
    "$@"
  elif [[ -f pyproject.toml ]] && have uv; then
    uv run "$@"
  elif [[ "$1" == pytest ]]; then
    python3 -m "$@"
  else
    "$@"
  fi
}

# ── 0. context
AUDITED_COMMIT="$(git rev-parse HEAD 2>/dev/null || echo none)"
{
  echo "commit: $AUDITED_COMMIT"
  echo "branch: $(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo none)"
  echo "dirty:"
  git status --porcelain 2>/dev/null | head -50
} > "${EXCERPTS}/00-context.txt"
emit "00-context" "git context" "PASS" 0 "captured"

# ── repository capabilities: determine targets before checking tool availability
NO_SRC_REASON="no source directory target"
CAPABILITY_OUT="$(python3 "${LIB_DIR}/source_dirs.py" --capabilities)" || {
  echo "lib/source_dirs.py failed (exit $?)" >&2
  exit 1
}
declare -A CAPABILITIES=()
MYPY_TARGETS=()
MYPY_PROBLEMS=()
METRIC_DIRS=()
while IFS=$'\t' read -r capability d; do
  case "$capability" in
    source) [[ "${d%%/*}" == tests ]] || METRIC_DIRS+=("$d") ;;
    mypy) MYPY_TARGETS+=("$d") ;;
    mypy-incomplete) MYPY_PROBLEMS+=("$d") ;;
    "") ;;
    *) CAPABILITIES["$capability"]=1 ;;
  esac
done <<< "$CAPABILITY_OUT"
supports() { [[ -n "${CAPABILITIES[$1]-}" ]]; }

mypy_check() {
  local code=0
  if ((${#MYPY_TARGETS[@]})); then
    python_tool mypy "${MYPY_TARGETS[@]}" --no-error-summary || code=$?
  fi
  if ((${#MYPY_PROBLEMS[@]})); then
    printf '<audit>:0: error: mypy target selection incomplete: %s  [audit-incomplete]\n' "${MYPY_PROBLEMS[@]}"
    ((code)) || code=1
  fi
  return "$code"
}

# ── 1-3. ruff + mypy
run "01-ruff-check"  "ruff check"          1 python_tool ruff check . --output-format=concise
run "02-ruff-format" "ruff format --check" 1 python_tool ruff format --check .
if ((${#MYPY_PROBLEMS[@]})); then
  run "03-mypy" "mypy (incomplete target selection)" 1 mypy_check
elif ((${#MYPY_TARGETS[@]})); then
  run "03-mypy" "mypy (${#MYPY_TARGETS[@]} targets)" 1 mypy_check
else
  skip "03-mypy" "mypy" "no project-owned type-check target"
fi

# ── 4. secrets via gitleaks (pre-commit hook OR direct binary)
if have gitleaks; then
  run "04-gitleaks" "gitleaks detect" 1 gitleaks detect --no-banner --redact --source .
elif [[ -f .pre-commit-config.yaml ]] && grep -q gitleaks .pre-commit-config.yaml; then
  run "04-gitleaks" "pre-commit gitleaks" 1 python_tool pre-commit run gitleaks --all-files
else
  skip "04-gitleaks" "gitleaks" "binary and pre-commit hook not found"
fi

# ── self-check JSON sidecars (for finding-level aggregation)
SIDECARS_DIR="${TMP}/sidecars"
mkdir -p "$SIDECARS_DIR"

# ── 5. filename policy
run "05-secret-files" "secret-file policy" 1 \
  python3 "${LIB_DIR}/check_secret_files.py" --json-out="${SIDECARS_DIR}/05-secret-files.jsonl"

# ── 6. tests + coverage
if [[ $NO_TESTS -eq 1 ]]; then
  skip "06-pytest-unit" "project tests" "--no-tests"
elif supports make-test; then
  run "06-pytest-unit" "make test (segmented project suite)" 1 make test
elif supports pytest-unit || supports pytest; then
  TEST_ARGS=(tests --ignore=tests/integration)
  if supports pytest-unit; then
    TEST_ARGS=(tests/unit)
  fi
  COV_ARGS=()
  if ((${#METRIC_DIRS[@]})); then
    COV_ARGS=("${METRIC_DIRS[@]/#/--cov=}" --cov-report=json:"${TMP}/cov.json" --cov-report=term)
  fi
  run "06-pytest-unit" "pytest ${TEST_ARGS[0]}" 1 python_tool pytest "${TEST_ARGS[@]}" -q "${COV_ARGS[@]}"
else
  skip "06-pytest-unit" "project tests" "no supported test target"
fi

# ── 7. integration tests
if [[ $NO_TESTS -eq 1 || $QUICK -eq 1 ]]; then
  skip "07-pytest-int" "pytest integration" "quick/no-tests"
elif supports make-test; then
  skip "07-pytest-int" "pytest integration" "project selects make test; no separate test entry point detected"
elif supports pytest-integration; then
  run "07-pytest-int" "pytest integration" 0 python_tool pytest tests/integration -q
else
  skip "07-pytest-int" "pytest integration" "no integration test target"
fi

# ── 8-9. grace
if supports grace; then
  run "08-grace-lint" "grace lint" 1 grace lint --format=text
  run "09-grace-status" "grace status" 0 grace status
else
  skip "08-grace-lint"   "grace lint"   "no GRACE governance artifacts"
  skip "09-grace-status" "grace status" "no GRACE governance artifacts"
fi

# ── 10-12. docs/SSoT/contracts/anchors
if supports ssot; then
  run "10-ssot-drift" "docs SSoT drift" 1 \
    python3 "${LIB_DIR}/check_ssot.py" --json-out="${SIDECARS_DIR}/10-ssot-drift.jsonl" "${METRIC_DIRS[@]}"
else
  skip "10-ssot-drift" "docs SSoT drift" "no graph/source or managed spec/XML pair"
fi

if supports grace && ((${#METRIC_DIRS[@]})); then
  run "11-block-anchors" "block anchors paired" 1 \
    python3 "${LIB_DIR}/check_anchors.py" --json-out="${SIDECARS_DIR}/11-block-anchors.jsonl" "${METRIC_DIRS[@]}"
  run "12-contracts" "MODULE_CONTRACT presence" 1 \
    python3 "${LIB_DIR}/check_contracts.py" --json-out="${SIDECARS_DIR}/12-contracts.jsonl" "${METRIC_DIRS[@]}"
else
  MARKUP_SKIP="$NO_SRC_REASON"
  supports grace || MARKUP_SKIP="no GRACE governance artifacts"
  skip "11-block-anchors" "block anchors paired" "$MARKUP_SKIP"
  skip "12-contracts" "MODULE_CONTRACT presence" "$MARKUP_SKIP"
fi

# ── 13. beads
if have bd && [[ -d .beads ]]; then
  run "13-bd-doctor"   "bd doctor"     0 bd doctor
  run "13b-bd-stale"   "bd stale"      0 bd stale
  run "13c-bd-orphans" "bd orphans"    0 bd orphans
else
  skip "13-bd-doctor" "bd doctor" "bd not installed or .beads/ missing"
fi

# ── 14-18. complexity / dead code / docstrings
if have uvx; then
  if ((${#METRIC_DIRS[@]})); then
    run "14-radon-cc"   "radon cc (high complexity)" 0 uvx --quiet radon cc "${METRIC_DIRS[@]}" -n C -a
    run "15-radon-mi"   "radon mi (maintainability)" 0 uvx --quiet radon mi "${METRIC_DIRS[@]}" -n B
    # vulture: a project's [tool.vulture] (paths, min_confidence, ignores) wins;
    # CLI options would override it, so the helper passes only what it lacks.
    mapfile -t VULTURE_ARGS < <(python3 "${LIB_DIR}/source_dirs.py" --vulture "${METRIC_DIRS[@]}")
    run "16-vulture"    "vulture dead code"          0 uvx --quiet vulture "${VULTURE_ARGS[@]}"
    run "17-interrogate" "interrogate docstring %"   0 uvx --quiet interrogate "${METRIC_DIRS[@]}" -q -f 70
  else
    for id in 14-radon-cc 15-radon-mi 16-vulture 17-interrogate; do
      skip "$id" "$id" "$NO_SRC_REASON"
    done
  fi
  if [[ $QUICK -eq 0 ]]; then
    # Export deps with colour cleared.
    # Layer 1: NO_COLOR=1 — official convention; uv respects it.
    # Layer 2: sed strips any ANSI escape sequences that leak through (some
    #          uv/wrapper combos still emit colour into pipes).
    # Layer 3 (below): sanity-assert the first non-comment line looks like a pin.
    # Background: ANSI bytes in req.txt make pip-audit error on "Invalid requirement"
    # and the step silently degrades to WARN, hiding real CVEs.
    if NO_COLOR=1 uv export --no-dev --no-emit-project 2>/dev/null \
         | sed -r 's/\x1b\[[0-9;]*m//g' > "${TMP}/req.txt" \
       && [[ -s "${TMP}/req.txt" ]]; then
      first_pkg_line=$(grep -v '^#' "${TMP}/req.txt" | head -1)
      if [[ "$first_pkg_line" =~ ^[a-zA-Z0-9_.-]+== ]]; then
        # --disable-pip: skip `ensurepip` bootstrap inside uvx's ephemeral env (was failing exit 127).
        # No --strict: torch CPU-variants (e.g. 2.x+cpu) live on a separate index and are
        #              correctly reported as "skipped" rather than fatal-erroring the whole audit.
        # Honour a project-owned ignore list: .pip-audit-ignore (one vuln ID per
        # line; '#' comments and blanks allowed). Lets a repo suppress
        # accepted/under-review CVEs without editing this shared script.
        PA_IGNORE=""
        if [[ -f .pip-audit-ignore ]]; then
          while IFS= read -r _vln; do
            _vln="${_vln%%#*}"; _vln="${_vln//[[:space:]]/}"
            [[ -n "$_vln" ]] && PA_IGNORE+=" --ignore-vuln ${_vln}"
          done < .pip-audit-ignore
        fi
        run "18-pip-audit" "pip-audit" 0 bash -c "NO_COLOR=1 uvx --quiet pip-audit -r '${TMP}/req.txt' --disable-pip${PA_IGNORE}"
      else
        # Infra error — surface as FAIL, not WARN. Operator must see red.
        {
          echo "INFRA FAIL: req.txt malformed (likely uv export contamination)."
          echo "First non-comment line: ${first_pkg_line}"
          echo "Hex dump of first 80 bytes:"
          head -c 80 "${TMP}/req.txt" | xxd
        } > "${EXCERPTS}/18-pip-audit.txt"
        emit "18-pip-audit" "pip-audit" "FAIL" 1 "req.txt malformed (export contamination)"
        echo "✗ [18-pip-audit] req.txt malformed — see excerpt" >&2
      fi
    else
      skip "18-pip-audit" "pip-audit" "uv export failed"
    fi
  else
    skip "18-pip-audit" "pip-audit" "--quick"
  fi
else
  for id in 14-radon-cc 15-radon-mi 16-vulture 17-interrogate 18-pip-audit; do
    skip "$id" "$id" "uvx not available"
  done
fi

# ── 19. dependency pins
run "19-pins" "runtime deps pinned (==)" 1 \
  python3 "${LIB_DIR}/check_pins.py" --json-out="${SIDECARS_DIR}/19-pins.jsonl"

# ── 20. sentrux architectural rules — CLI, NOT the MCP tool.
#
# The MCP server's free edition checks only a handful of the rules declared in
# .sentrux/rules.toml and answers {"pass": true, "violation_count": 0} regardless of the
# rest, disclosing the limit only inside a `truncated` sub-object. Measured on Sensedar
# 2026-08-21 at one commit: MCP said pass:true, rules_checked 3 of 39, 0 violations, while
# `sentrux check .` reported 32 rules checked and 5 violations. For eighteen months that
# made this audit's architecture section a section that could not fail.
#
# Status is WARN, not FAIL, on purpose: a project may carry deliberately accepted baseline
# violations (see the consuming project's AGENTS.md). The excerpt therefore carries the full
# LIST — compare it against the project's documented expected list, never against a count.
# A count is unchanged when one violation is fixed and another introduced.
if [[ $NO_SENTRUX -eq 1 ]]; then
  skip "20-sentrux-rules" "sentrux check . (architectural rules)" "--no-sentrux"
elif [[ ! -f .sentrux/rules.toml ]]; then
  skip "20-sentrux-rules" "sentrux check . (architectural rules)" "no architecture rules (.sentrux/rules.toml absent)"
elif ! have sentrux; then
  skip "20-sentrux-rules" "sentrux check . (architectural rules)" "sentrux CLI not installed"
else
  run "20-sentrux-rules" "sentrux check . (architectural rules — compare the LIST vs the project baseline)" 0 \
    sentrux check .
fi

# MCP-side sentrux calls (scan / test_gaps / dsm / git_stats) still run agent-side.
# check_rules is deliberately NOT among them any more — see the block above.
skip "20-sentrux-mcp" "sentrux MCP scan/test_gaps/dsm/git_stats" "invoked separately via MCP if available"

# ── 21. total-test (project-level e2e gate)
if [[ $QUICK -eq 0 && $NO_TESTS -eq 0 ]] && grep -qE '^total-test:' Makefile 2>/dev/null; then
  run "21-total-test" "make total-test" 0 make total-test
else
  skip "21-total-test" "make total-test" "quick/no-tests/absent"
fi

# ── 22. aggregate findings + append to history (best-effort, opt-out via --no-trends)
if [[ $NO_TRENDS -eq 0 ]]; then
  echo "▶ [22-aggregate] finding-level aggregation" >&2
  SIDECAR_ARGS=()
  for f in "${SIDECARS_DIR}"/*.jsonl; do
    [ -e "$f" ] && SIDECAR_ARGS+=(--self-check-sidecar "$f")
  done

  if python3 "${LIB_DIR}/aggregate_findings.py" \
      --excerpts "${EXCERPTS}" --out "${TMP}/findings.jsonl" "${SIDECAR_ARGS[@]}"; then
    python3 "${LIB_DIR}/history_store.py" append \
      --history docs/reports/.audit-history.jsonl \
      --findings "${TMP}/findings.jsonl" --commit "$AUDITED_COMMIT" \
      || echo "(history append failed — non-fatal)" >&2
  else
    echo "(aggregate failed — history was not updated)" >&2
  fi
fi

END_TS=$(date +%s)
DURATION=$((END_TS - START_TS))
echo ""
echo "✓ pipeline done in ${DURATION}s. Results: $RESULTS"

# Brief summary with critical/middle/minor classification + remediation hints.
python3 "${LIB_DIR}/summarize.py" "$RESULTS" "$DURATION"
SUMMARY_EXIT=$?
exit $SUMMARY_EXIT
