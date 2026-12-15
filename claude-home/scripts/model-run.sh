#!/usr/bin/env bash
# model-run.sh — run a task on the first usable model of a role.
#
# The caller decides ONE thing: which role the task needs. Everything else
# (which model, which launch flags, how long to wait, what to do on failure,
# what to record) is decided here, deterministically, from the registry.
#
#   model-run.sh --role executor --task task.txt [--out result.md] [--expect REGEX]
#   model-run.sh --operation --help
#
# --expect REGEX — extended regex (grep -E) the final nonblank line must match.
#   When the expression rejects a complete review, selection ends and the
#   review is retained. An invalid expression or one matching the task file
#   is a usage error (exit 2).
#
# Outcomes per attempt, written to the journal one line each:
#   ok               — validated answer delivered. Independent acceptance is separate.
#   unavailable      — quota exhausted / 5xx / auth / network.
#   context_overflow — task does not fit this model's window.
#   timeout          — exceeded the effective timeout (role or model).
#   check_failed     — exit 0 but absent, malformed or missed --expect.
#   verdict_rejected — --expect rejected a complete review, which ends selection.
#   error            — anything else (bad flag, crash).
#   interrupted      — model-run.sh got SIGINT/SIGTERM mid-attempt; the model
#                      command is stopped and the run exits 130 / 143.
#   delivery_failed  — the answer remains private and recoverable after delivery failed.
#
# Answer file: each attempt gets MODEL_RUN_ANSWER_FILE in its environment. A
# command that writes its final answer there (the codex runner does, via -o)
# has that file taken as the answer — for the empty/--expect checks and for
# --out. Codex requires this file. Legacy non-Codex providers use their final
# stdout channel. Stderr is diagnostic and cannot satisfy an answer check.
#
# Timeout: all attempts share roles.<role>.timeout_seconds or the longest
# configured candidate timeout. The role setting overrides each model timeout.
#
# Penalties: an outcome listed in the registry's policy.penalize_on (default
# ["unavailable"]) penalises the whole model for policy.penalty_seconds; a
# timeout also does when the model sets penalize_on_timeout.
#
# Non-ok attempts that ran keep their output under $MODEL_OUTPUTS (default:
# next to the journal); the journal line's out_path/out_bytes point to it.
#
# Exit: 0 when some model answered, 1 when the role was exhausted, 2 on a
# usage or local error (bad flag, bad registry value, unusable outputs dir,
# unwritable --out).
set -uo pipefail
umask 077

SOURCE_DIR=$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")
if [ "${1-}" = --operation ]; then
  shift
  exec python3 -B "$SOURCE_DIR/../../scripts/run_operation.py" "$@"
fi

REGISTRY="${MODEL_REGISTRY:-$HOME/.claude/model-registry.json}"
JOURNAL="${MODEL_JOURNAL:-$HOME/.claude/model-journal.jsonl}"
PENALTIES="${MODEL_PENALTIES:-$HOME/.claude/model-penalties.json}"
# Average chars per token measured on coherent English prose (2026-09-22 sweep).
CHARS_PER_TOKEN="${MODEL_CHARS_PER_TOKEN:-4.45}"

die() { printf 'model-run: %s\n' "$*" >&2; exit 2; }
# A flag that takes a value must have one; without this check `shift 2` fails
# on the last argument and the parse loop never ends. Another flag in the value
# position (`--out --dry-run`) is a missing value too, not a path.
is_flag() { case "$1" in --role|--task|--out|--expect|--dry-run|-h|--help) return 0 ;; esac; return 1; }
need_value() { [ "$1" -ge 2 ] && ! is_flag "$3" || die "$2 needs a value"; }

ROLE=""; TASK=""; OUT=""; EXPECT=""; EXPECT_SET=0; DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --role)    need_value $# "$1" "${2-}"; ROLE="$2"; shift 2 ;;
    --task)    need_value $# "$1" "${2-}"; TASK="$2"; shift 2 ;;
    --out)     need_value $# "$1" "${2-}"; OUT="$2";  shift 2 ;;
    --expect)  need_value $# "$1" "${2-}"; EXPECT="$2"; EXPECT_SET=1; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) awk 'NR==1{next} /^#/{sub(/^# ?/,""); print; next} {exit}' "$0"; exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done

[ -n "$ROLE" ] || die "--role is required"
[ -n "$TASK" ] || die "--task is required"
[ -f "$TASK" ] || die "task file not found: $TASK"
[ -f "$REGISTRY" ] || die "registry not found: $REGISTRY"
command -v jq >/dev/null 2>&1 || die "jq is required"

[ "$EXPECT_SET" -eq 1 ] && [ -z "$EXPECT" ] \
  && die "--expect needs a non-empty regex; an empty one would silently disable the check"
if [ -n "$EXPECT" ]; then
  grep -qE -- "$EXPECT" </dev/null
  [ $? -eq 2 ] && die "--expect is not a valid extended regex: $EXPECT"
  grep -qE -- "$EXPECT" "$TASK" && die "--expect matches the task text; it would pass on an echoed prompt"
fi

# A role marked "dispatch": false (orchestrator) is a reference list for humans.
[ "$(jq -r --arg r "$ROLE" '.roles[$r].dispatch' "$REGISTRY")" = "false" ] \
  && die "role '$ROLE' is reference-only (dispatch: false) and cannot be run"
CANDIDATES=$(jq -r --arg r "$ROLE" '.roles[$r].models[]?' "$REGISTRY") || die "cannot read registry"
[ -n "$CANDIDATES" ] || die "role '$ROLE' has no models in $REGISTRY"

CTX_CHARS=$(wc -c < "$TASK" | tr -d ' ')
CTX_TOKENS=$(awk -v c="$CTX_CHARS" -v r="$CHARS_PER_TOKEN" 'BEGIN{printf "%d", c/r}')
PENALTY_SECONDS=$(jq -er '.policy.penalty_seconds // 3600 | select(type=="number" and .>0 and floor==.)' "$REGISTRY") \
  || die "penalty_seconds must be a positive integer"
PENALIZE_ON=$(jq -ce '.policy.penalize_on // ["unavailable"] | select(type=="array")' "$REGISTRY") \
  || die "penalize_on must be an array"
# Must be a JSON positive integer when present: false, "", "900" or 1.5 are
# rejected instead of silently falling back to the model timeout.
ROLE_TIMEOUT=$(jq -r --arg r "$ROLE" '.roles[$r] | if has("timeout_seconds")
  then (.timeout_seconds | if type == "number" and . == floor and . > 0 then tostring
        else "INVALID:\(tojson)" end)
  else empty end' "$REGISTRY")
[ -z "$ROLE_TIMEOUT" ] || [[ "$ROLE_TIMEOUT" =~ ^[1-9][0-9]*$ ]] \
  || die "roles.$ROLE.timeout_seconds must be a positive integer, got: ${ROLE_TIMEOUT#INVALID:}"
OUTPUTS="${MODEL_OUTPUTS:-$(dirname "$JOURNAL")/model-outputs}"
RETENTION_DAYS=$(jq -r '.policy.output_retention_days // 14' "$REGISTRY")
[[ "$RETENTION_DAYS" =~ ^[1-9][0-9]*$ ]] \
  || die "policy.output_retention_days must be a positive integer, got: '$RETENTION_DAYS'"

monotonic() { read -r uptime _ < /proc/uptime; printf '%s\n' "$uptime"; }
deadline() {
  local maximum="$ROLE_TIMEOUT"
  if [ -z "$maximum" ]; then
    maximum=$(jq -r --arg role "$ROLE" '[.roles[$role].models[] as $m |
        .models[$m].timeout_seconds // 300] | max' "$REGISTRY") || return
  fi
  [[ "$maximum" =~ ^[1-9][0-9]*$ ]] || return 1
  awk -v start="$(monotonic)" -v maximum="$maximum" 'BEGIN{printf "%.2f", start+maximum}'
}
END=$(deadline) || die "cannot determine the operation deadline"
remaining() { awk -v end="$END" -v start="$(monotonic)" 'BEGIN{printf "%.2f", end-start}'; }
has_budget() { awk -v left="$(remaining)" 'BEGIN{exit !(left>0)}'; }

# Kept outputs are machine-local evidence of non-ok attempts (NFR-3). Pruned
# here, on every real run, so the component that creates the state expires
# it — same ownership pattern as the penalty expiry below.
if [ "$DRY" -eq 0 ]; then
  # State is created only by a real run; a dry run reads it if present.
  mkdir -p "$(dirname "$JOURNAL")" "$(dirname "$PENALTIES")" || die "cannot create state directories"
  [ ! -L "$JOURNAL" ] && [ ! -L "$PENALTIES" ] && [ ! -L "$PENALTIES.lock" ] \
    || die "journal and penalty paths must not be symbolic links"
  # A local fault here must stop the run: otherwise every model would be
  # journalled as a failed attempt although none of them ran.
  mkdir -p "$OUTPUTS" 2>/dev/null && [ -d "$OUTPUTS" ] && [ -w "$OUTPUTS" ] \
    || die "outputs dir not usable: $OUTPUTS"
  find "$OUTPUTS" -maxdepth 1 -type f -name '*.out' -mmin "+$((RETENTION_DAYS * 1440))" -delete
fi

now() { date +%s; }

# A model is skipped while its penalty is unexpired.
penalty_active() {
  local m="$1" until
  until=$(jq -r --arg m "$m" '.[$m].until // 0' "$PENALTIES" 2>/dev/null) || until=0
  [ "$until" -gt "$(now)" ] 2>/dev/null
}

set_penalty() (
  local m="${1:-}" reason="${2:-}" until tmp
  exec 9>>"$PENALTIES.lock" && flock -w 2 9 || return 1
  if [ ! -e "$PENALTIES" ]; then
    tmp=$(mktemp -- "${PENALTIES}.XXXXXX") || return 1
    trap 'rm -f -- "$tmp"' EXIT
    printf '{}\n' > "$tmp" && mv -T -- "$tmp" "$PENALTIES" || return 1
    trap - EXIT
  fi
  if [ -z "$m" ]; then
    jq -e 'type == "object"' "$PENALTIES" >/dev/null
    return
  fi
  until=$(( $(now) + PENALTY_SECONDS ))
  tmp=$(mktemp -- "${PENALTIES}.XXXXXX") || return 1
  trap 'rm -f -- "$tmp"' EXIT
  jq --arg m "$m" --argjson u "$until" --arg r "$reason" \
     '.[$m] = {until: $u, reason: $r}' "$PENALTIES" > "$tmp" && mv -T -- "$tmp" "$PENALTIES"
)

[ "$DRY" -eq 1 ] || set_penalty || die "cannot initialize penalty state"

penalised_outcome() { jq -e --arg o "$1" 'index($o) != null' <<<"$PENALIZE_ON" >/dev/null; }

# Each line opens with n — a five-digit sequence number, the last line's n plus
# one, wrapping 99999 -> 00001. Read-increment-append runs under flock so that
# parallel runs never share a number.
journal() ( # model pool runner seconds outcome exit attempt out_path out_bytes review_verdict
  local last n
  exec {lock}>>"$JOURNAL" && flock -w 2 "$lock" || return 1
  last=$(tail -n 1 "$JOURNAL" | jq -r '.n // empty' 2>/dev/null)
  n=1
  [[ "$last" =~ ^[0-9]{5}$ ]] && n=$(( 10#$last % 99999 + 1 ))
  jq -nc --arg n "$(printf '%05d' "$n")" --arg ts "$(date -Is)" --arg role "$ROLE" --arg model "$1" --arg pool "$2" \
     --arg runner "$3" --argjson ctx_chars "$CTX_CHARS" --argjson ctx_tokens "$CTX_TOKENS" \
     --argjson seconds "$4" --arg outcome "$5" --argjson exit "$6" --argjson attempt "$7" \
     --arg out_path "${8:-}" --arg out_bytes "${9:-}" --arg verdict "${10:-}" \
     '{n:$n,ts:$ts,role:$role,model:$model,pool:$pool,runner:$runner,ctx_chars:$ctx_chars,
       ctx_tokens:$ctx_tokens,seconds:$seconds,outcome:$outcome,exit:$exit,
       attempt:$attempt,started:($exit!=0 or $outcome!="context_overflow"),
       model_finished:($exit==0 and $outcome!="context_overflow"),output_delivered:($outcome=="ok"),accepted:null,
       out_path:(if $out_path == "" then null else $out_path end),
       out_bytes:(if $out_bytes == "" then null else ($out_bytes | tonumber) end)}
       + (if $verdict == "" then {} else {review_verdict:$verdict} end)' >&"$lock"
)

# Classify an attempt from its exit code and captured output. Text patterns
# refine a non-zero exit; they never override a zero one (exit 0 -> ok).
classify() {
  local code="$1" out_file="$2" answer="$3" terminal
  if [ "$code" -eq 124 ] || [ "$code" -eq 137 ]; then
    echo timeout
    return
  fi
  if [ "$code" -ne 0 ]; then
    if grep -qiE 'prompt is too long|context (length|window) exceeded|too many tokens|maximum context' "$out_file" 2>/dev/null; then
      echo context_overflow; return
    fi
    if grep -qiE 'rate.?limit|quota|usage limit|429|50[0-9] (server|error)|overloaded|authentication|unauthorized|invalid api key|connection (refused|reset)|could not connect' "$out_file" 2>/dev/null; then
      echo unavailable; return
    fi
    echo error; return
  fi
  grep -q '[^[:space:]]' "$answer" || { echo check_failed; return; }
  if [ "$ROLE" = reviewer ]; then
    terminal=$(python3 -B "$SOURCE_DIR/../../scripts/operation_receipts.py" "$answer") \
      || { echo check_failed; return; }
  else
    terminal=$(awk 'NF{line=$0} END{print line}' "$answer")
  fi
  if [ -n "$EXPECT" ] && ! grep -qE -- "$EXPECT" <<<"$terminal"; then
    if [ "$ROLE" = reviewer ]; then
      printf 'verdict_rejected:%s\n' "$terminal"
    else
      echo check_failed
    fi
    return
  fi
  echo ok
}

# Stop the running model command (timeout forwards TERM to its process group),
# journal the attempt with its kept output, and exit 128+signal.
on_signal() {
  local exit_code="$1" secs bytes
  kill -TERM "$child" 2>/dev/null
  wait "$child" 2>/dev/null
  cat "$stdout_file" >> "$tmp_out"
  rm -f "$answer_file" "$stdout_file"
  secs=$(awk -v a="$t0" -v b="$(monotonic)" 'BEGIN{printf "%.2f", b-a}')
  bytes=$(wc -c < "$tmp_out" | tr -d ' ')
  journal "$MODEL" "$pool" "$runner" "$secs" interrupted "$exit_code" "$attempt" "$tmp_out" "$bytes" \
    || die "cannot record the interrupted attempt"
  printf 'model-run: %s interrupted (output kept: %s)\n' "$MODEL" "$tmp_out" >&2
  exit "$exit_code"
}

attempt=0
launched=0
for MODEL in $CANDIDATES; do
  attempt=$((attempt + 1))
  spec=$(jq -c --arg m "$MODEL" '.models[$m] // empty' "$REGISTRY")
  [ -n "$spec" ] || { printf 'model-run: %s missing from .models, skipped\n' "$MODEL" >&2; continue; }

  pool=$(jq -r '.pool // "unknown"' <<<"$spec")
  runner=$(jq -r '.runner // ""' <<<"$spec")
  model_arg=$(jq -r '.model_arg // ""' <<<"$spec")
  effort=$(jq -r '.effort // empty' <<<"$spec")
  window=$(jq -r '.context_tokens // 0' <<<"$spec")
  timeout_s=$(jq -r '.timeout_seconds // 300' <<<"$spec")
  [ -n "$ROLE_TIMEOUT" ] && timeout_s="$ROLE_TIMEOUT"
  cmd_template=$(jq -r '.cmd_template // empty' <<<"$spec")
  penalize_timeout=$(jq -r '.penalize_on_timeout // false' <<<"$spec")

  if penalty_active "$MODEL"; then
    printf 'model-run: %s penalised, skipped\n' "$MODEL" >&2
    continue
  fi

  # Pre-flight window check: cheaper than discovering the overflow by running.
  if [ "$window" -gt 0 ] && [ "$CTX_TOKENS" -gt "$window" ]; then
    [ "$DRY" -eq 1 ] || journal "$MODEL" "$pool" "$runner" 0 context_overflow 0 "$attempt" \
      || die "cannot record the preflight attempt"
    printf 'model-run: %s window %s < task %s tokens, skipped\n' "$MODEL" "$window" "$CTX_TOKENS" >&2
    continue
  fi

  # Registry bindings are data. Only the explicitly enabled fixture path accepts shell text.
  answer_arg='"$MODEL_RUN_ANSWER_FILE"'
  if [ -n "$cmd_template" ]; then
    [ "${MODEL_RUN_FIXTURE_TEMPLATES:-0}" = 1 ] \
      || die "shell templates require explicit fixture authorization"
    CMD=(bash -c "$cmd_template")
  else
    case "$runner" in
      claude)
        CMD=(claude -p --model "$model_arg")
        [ -z "$effort" ] || CMD+=(--effort "$effort") ;;
      claude-glm|claude-spark-qwen38)
        CMD=(bash -ic '"$@"' -- "$runner" -p --model "$model_arg")
        [ -z "$effort" ] || CMD+=(--effort "$effort") ;;
      codex)
        CMD=(codex exec -s read-only --skip-git-repo-check -m "$model_arg")
        [ -z "$effort" ] || CMD+=(-c "model_reasoning_effort=$effort") ;;
      *) printf 'model-run: unknown runner %s for %s, skipped\n' "$runner" "$MODEL" >&2; continue ;;
    esac
  fi

  if [ "$DRY" -eq 1 ]; then
    [ "$runner" != codex ] || CMD+=(-o "$answer_arg" -)
    printf '%s\t%s\ttimeout=%s\t%s\n' "$MODEL" "$pool" "$timeout_s" "${CMD[*]}"
    continue
  fi

  [ "$launched" -lt 3 ] && has_budget || break
  tmp_out=$(mktemp --suffix=.out "$OUTPUTS/$(date +%Y%m%dT%H%M%S)-${MODEL//[^A-Za-z0-9._-]/_}-XXXXXX") \
    || die "cannot create an output file in $OUTPUTS"
  answer_file="${tmp_out%.out}-answer.out"
  stdout_file="${tmp_out%.out}-stdout.out"
  : > "$answer_file" && : > "$stdout_file" || die "cannot create private answer files"
  [ "$runner" != codex ] || CMD+=(-o "$answer_file" -)
  t0=$(monotonic)
  allowed=$(awk -v left="$(remaining)" -v limit="$timeout_s" 'BEGIN{printf "%.2f", (left<limit ? left : limit)}')
  if ! awk -v seconds="$allowed" 'BEGIN{exit !(seconds>0)}'; then
    rm -f -- "$tmp_out" "$answer_file" "$stdout_file"
    break
  fi
  # Background + wait: bash runs a trap only after a FOREGROUND child exits,
  # which would delay an interrupt by up to the model timeout.
  launched=$((launched + 1))
  MODEL_RUN_ANSWER_FILE="$answer_file" timeout --kill-after=0.1 "$allowed" "${CMD[@]}" \
    < "$TASK" > "$stdout_file" 2> "$tmp_out" &
  child=$!
  trap 'on_signal 130' INT
  trap 'on_signal 143' TERM
  wait "$child"
  code=$?
  trap - INT TERM
  t1=$(monotonic)
  secs=$(awk -v a="$t0" -v b="$t1" 'BEGIN{printf "%.2f", b-a}')

  deliver="$answer_file"
  if [ ! -s "$answer_file" ] && [ "$runner" != codex ] && [ "$ROLE" != reviewer ]; then
    deliver="$stdout_file"
  elif [ ! -s "$answer_file" ] && [[ "$runner" = claude* ]]; then
    deliver="$stdout_file"
  fi
  [ "$code" -eq 0 ] || cat "$stdout_file" >> "$tmp_out"
  outcome=$(classify "$code" "$tmp_out" "$deliver")
  if [[ "$outcome" == verdict_rejected:* ]]; then
    verdict="${outcome#*:}"
    for path in "$tmp_out" "$stdout_file" "$answer_file"; do
      [ "$path" = "$deliver" ] || rm -f -- "$path"
    done
    bytes=$(wc -c < "$deliver" | tr -d ' ')
    journal "$MODEL" "$pool" "$runner" "$secs" verdict_rejected "$code" "$attempt" "$deliver" "$bytes" "$verdict" \
      || die "cannot record the rejected review"
    printf 'model-run: review verdict %s failed --expect (answer kept: %s)\n' "$verdict" "$deliver" >&2
    exit 1
  fi
  if [ "$outcome" = ok ]; then
    left=$(remaining)
    if awk -v seconds="$left" 'BEGIN{exit !(seconds>0)}' && {
      if [ -n "$OUT" ]; then
        timeout --signal=KILL "$left" mv -nT -- "$deliver" "$OUT" && [ ! -e "$deliver" ]
      else
        timeout --signal=KILL "$left" cat "$deliver"
      fi
    }; then
      journal "$MODEL" "$pool" "$runner" "$secs" ok "$code" "$attempt" || die "cannot record delivery"
      rm -f -- "$tmp_out" "$stdout_file" "$answer_file"
      printf 'model-run: %s answered in %ss\n' "$MODEL" "$secs" >&2
      exit 0
    fi
    for path in "$tmp_out" "$stdout_file" "$answer_file"; do
      [ "$path" = "$deliver" ] || rm -f -- "$path"
    done
    bytes=$(wc -c < "$deliver" | tr -d ' ')
    journal "$MODEL" "$pool" "$runner" "$secs" delivery_failed "$code" "$attempt" "$deliver" "$bytes" \
      || die "cannot record delivery failure"
    printf 'model-run: delivery failed; answer kept at %s\n' "$deliver" >&2
    exit 2
  fi
  if [ "$code" -eq 0 ]; then
    cat "$stdout_file" >> "$tmp_out"
  fi
  rm -f -- "$stdout_file" "$answer_file"
  bytes=$(wc -c < "$tmp_out" | tr -d ' ')
  journal "$MODEL" "$pool" "$runner" "$secs" "$outcome" "$code" "$attempt" "$tmp_out" "$bytes" \
    || die "cannot record the failed attempt"
  penalty_note=""
  if penalised_outcome "$outcome" || { [ "$outcome" = timeout ] && [ "$penalize_timeout" = "true" ]; }; then
    set_penalty "$MODEL" "$outcome" || die "cannot update penalty state"
    penalty_note=", penalised ${PENALTY_SECONDS}s"
  fi

  case "$outcome" in
    unavailable)
      printf 'model-run: %s unavailable%s (output kept: %s)\n' "$MODEL" "$penalty_note" "$tmp_out" >&2 ;;
    timeout)
      printf 'model-run: %s timed out after %ss%s (output kept: %s)\n' "$MODEL" "$timeout_s" "$penalty_note" "$tmp_out" >&2 ;;
    context_overflow)
      printf 'model-run: %s reported context overflow%s (output kept: %s)\n' "$MODEL" "$penalty_note" "$tmp_out" >&2 ;;
    check_failed)
      printf 'model-run: %s answer failed the check%s (output kept: %s)\n' "$MODEL" "$penalty_note" "$tmp_out" >&2 ;;
    *)
      printf 'model-run: %s failed (exit %s%s, output kept: %s)\n' "$MODEL" "$code" "$penalty_note" "$tmp_out" >&2 ;;
  esac
done

[ "$DRY" -eq 1 ] && exit 0
printf 'model-run: role %s exhausted, no model answered\n' "$ROLE" >&2
exit 1
