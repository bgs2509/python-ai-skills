#!/usr/bin/env bash
# Run required checks once and expose a receipt only after current evidence is recorded.
set -uo pipefail

fail() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 2
}

if (( $# < 5 )); then
  fail "usage: check_round.sh DIRECTORY ROUND PHASE PRE_COMMIT_REQUIRED COMMAND [ARG ...]"
fi
directory=$1
round=$2
phase=$3
pre_commit_required=$4
shift 4

[[ $round =~ ^[1-9][0-9]*$ && $phase =~ ^(baseline|close)$ ]] ||
  fail "invalid round or check phase"
[[ $pre_commit_required =~ ^[01]$ ]] || fail "invalid pre-commit requirement"
[[ -n $1 ]] && command -v -- "$1" > /dev/null ||
  fail "required project check unavailable: $1"

resolve_hook() {
  local output path state=inactive
  # The sentinel preserves Git's line terminator through command substitution.
  output=$(git --no-optional-locks rev-parse --path-format=absolute \
    --git-path hooks/pre-commit && printf '.') || fail "cannot read the Git pre-commit hook path"
  [[ $output == *$'\n.' ]] || fail "truncated Git pre-commit hook path"
  path=${output%$'\n.'}
  [[ $path == /* && $path == */pre-commit && $path != *$'\n'* && $path != *$'\r'* ]] ||
    fail "ambiguous Git pre-commit hook path"
  if [[ -f $path && -x $path ]]; then
    state=active
  fi
  printf '%s\t%s\n' "$state" "$path"
}

verify_hook() {
  local current
  current=$(resolve_hook) || exit 2
  [[ $current == "$hook" ]] || fail "Git pre-commit hook path or executability changed during checks"
}

hook=$(resolve_hook) || exit 2
framework_required=0
if [[ -f .pre-commit-config.yaml ]]; then
  command -v pre-commit > /dev/null || fail "required pre-commit tool unavailable"
  framework_required=1
elif [[ -e .pre-commit-config.yaml || -L .pre-commit-config.yaml ]]; then
  fail "invalid pre-commit configuration: .pre-commit-config.yaml must name a regular file"
elif [[ $hook != active$'\t'* && $pre_commit_required == 1 ]]; then
  fail "required pre-commit configuration or executable hook is missing"
fi

parser="$(dirname -- "${BASH_SOURCE[0]}")/codex_parse.py"
before=$(python3 "$parser" snapshot) || exit 2
revision=$(jq -er '.revision' <<<"$before") || exit 2
mkdir -p -- "$directory" || exit 2
receipt=$(mktemp -d "$directory/.round-$round-$phase-checks-XXXXXX") || exit 2
printf '%s\n' "$revision" > "$receipt/revision" || exit 2
git --no-optional-locks status --short > "$receipt/git-status.txt" || exit 2

run_check() {
  local name=$1
  shift
  local -a statuses
  printf '%s\n' "[$name]" >> "$receipt/checks.txt" ||
    fail "cannot record check output in $receipt"
  "$@" 2>&1 | tee -a "$receipt/checks.txt" > /dev/null
  statuses=("${PIPESTATUS[@]}")
  (( statuses[1] == 0 )) || fail "cannot record check output in $receipt"
  printf '%s\t%s\n' "$name" "${statuses[0]}" >> "$receipt/statuses.tsv" ||
    fail "cannot record check status in $receipt"
  (( statuses[0] == 0 )) || fail "required $name check exited ${statuses[0]} (see $receipt)"
}

project_check=("$@")
skip_duplicate_project_check() {
  (( $# == ${#project_check[@]} )) || return 0
  local index=0 argument
  for argument; do
    [[ $argument == "${project_check[index]}" ]] || return 0
    (( index += 1 ))
  done
  project_check=()
}

if (( framework_required )); then
  run_check pre-commit pre-commit run --all-files
  skip_duplicate_project_check pre-commit run --all-files
fi
verify_hook
if [[ $hook == active$'\t'* ]]; then
  run_check native-pre-commit git hook run pre-commit
  skip_duplicate_project_check git hook run pre-commit
fi
if (( ${#project_check[@]} > 0 )); then
  run_check project "${project_check[@]}"
fi
verify_hook
after=$(python3 "$parser" snapshot) || fail "the checked source changed (see $receipt)"
[[ $after == "$before" ]] || fail "the audited snapshot changed during checks (see $receipt)"
printf '%s\n' "$receipt"
