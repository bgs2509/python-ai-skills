#!/bin/bash
# git-finish-state.sh — the read-only state probe of /git-finish, in one call.
#
# /git-finish runs at the end of a session, when the session context is at its
# largest; every separate tool call re-reads that context (measured 2026-10-13:
# 12 requests per run, median ~400k tokens each). This script answers Phase 2 and
# most of Phase 1.1 in one call.
#
#   git-finish-state.sh [<repo-dir>] [--base <branch-or-ref>]
#       [--without-issues] [--no-push] [--keep-branch]
#       [--expected-tip <commit> --remote-tip <observed-commit> --expected-origin <digest>]
#
# It runs INSIDE the Bash sandbox on purpose (external review 2026-10-13): a
# sandbox exclusion would point at a file anyone can edit, and git executes
# commands from a repository's own config (core.fsmonitor, core.sshCommand). So
# it never contacts a Git remote — the remote state comes from local
# remote-tracking refs, i.e. as of the last fetch — and it does not print
# `git status`, which lists the sandbox's mount points as untracked files when
# sandboxed. Run plain `git status --porcelain` as a separate call for that.
#
# Output: key=value lines (always the same keys), then `--- log` and
# `--- bd in_progress`. A failing git command is reported as `error=...`, never
# turned into a plausible empty value. Never writes anything; exit 0 always.

DIR="."
BASE_ARG=""
EXPECTED=""; OBSERVED=""; EXPECTED_ORIGIN=""
PUBLICATION=unobserved; ISSUES=yes
NO_PUSH=no; KEEP_BRANCH=no
ERRORS=()
while [ $# -gt 0 ]; do
    case "$1" in
        --base)
            case "${2:-}" in
                ""|-*) ERRORS+=("--base needs a branch name"); shift ;;
                *) BASE_ARG="$2"; shift 2 ;;
            esac ;;
        --without-issues) ISSUES=no; shift ;;
        --no-push) NO_PUSH=yes; shift ;;
        --keep-branch) KEEP_BRANCH=yes; shift ;;
        --expected-tip|--remote-tip|--expected-origin)
            PUBLICATION=hold
            if [[ "${2:-}" =~ ^([0-9a-f]{40}|[0-9a-f]{64})$ ]]; then
                case "$1" in
                    --expected-tip) EXPECTED=$2 ;;
                    --remote-tip) OBSERVED=$2 ;;
                    --expected-origin) EXPECTED_ORIGIN=$2 ;;
                esac
                shift 2
            else
                ERRORS+=("$1 needs a full hexadecimal identifier")
                shift
            fi ;;
        --*) shift ;;              # unknown long option: ignored, never a directory
        -*) DIR="./$1"; shift ;;   # bash `cd -- -` still means $OLDPWD
        *) DIR="$1"; shift ;;
    esac
done

MODE=""; BRANCH=""; BASE=""; MAIN_ROOT=""; WORKTREE=""; REMOTE=""; ON_REMOTE=""; AHEAD=""
TOP=""; COMMON_DIR=""; BRANCH_TIP=""; BASE_TIP=""; TRACKING_TIP=""; FINGERPRINT=""
IN_DIR=yes; IDENTITY_HOLD=no
LOG=""

emit() {
    local cleanup=pending base_push=pending remote_delete=approval-required
    if [ "$IDENTITY_HOLD" = yes ]; then cleanup=hold; base_push=hold; remote_delete=hold; fi
    if [ "$KEEP_BRANCH" = yes ]; then cleanup=skip; remote_delete=skip; fi
    if [ "$NO_PUSH" = yes ] || [ "$REMOTE" = no ]; then base_push=skip; remote_delete=skip; fi
    if [ "$NO_PUSH" = yes ]; then PUBLICATION=skipped; fi
    echo "mode=$MODE"
    echo "branch=$BRANCH"
    echo "base=$BASE"
    printf 'main_root=%s\nworktree=%s\n' "$MAIN_ROOT" "$WORKTREE"
    echo "remote=$REMOTE"
    echo "branch_on_remote=$ON_REMOTE"
    echo "ahead_of_origin=$AHEAD"
    printf 'repo_root=%s\ncommon_dir=%s\n' "$TOP" "$COMMON_DIR"
    echo "branch_tip=$BRANCH_TIP"
    echo "base_tip=$BASE_TIP"
    echo "tracking_tip=$TRACKING_TIP"
    echo "origin_fingerprint=$FINGERPRINT"
    echo "publication=$PUBLICATION"
    echo "local_cleanup=$cleanup"
    echo "base_push=$base_push"
    echo "remote_delete=$remote_delete"
    for e in "${ERRORS[@]}"; do printf 'error=%s\n' "$e"; done
    echo "--- log"
    [ -n "$LOG" ] && echo "$LOG"
    echo "--- bd in_progress"
    if [ "$ISSUES" = no ] || [ -n "$EXPECTED$OBSERVED$EXPECTED_ORIGIN" ]; then
        echo "bd: skipped, Git-only probe"
    elif [ "$IN_DIR" != yes ]; then
        echo "bd: skipped, directory not entered"
    elif [ "$IDENTITY_HOLD" = yes ]; then
        echo "bd: skipped, Git repository identity unavailable"
    elif command -v bd >/dev/null 2>&1; then
        if [ "$MODE" = no-git ]; then
            echo "bd: skipped, no Git checkout"
        else
            bd --readonly --sandbox list --status=in_progress --limit 0 --no-pager 2>&1
        fi
    else
        echo "bd: not on PATH"
    fi
    exit 0
}

g() { git --no-optional-locks --no-replace-objects "$@"; }
tip() {
    local oid
    oid=$(g show-ref --verify --hash -- "$1" 2>/dev/null) || return 1
    [ "$(g cat-file -t "$oid" 2>/dev/null)" = commit ] || return 1
    printf '%s\n' "$oid"
}

is_direct_ref() {
    g symbolic-ref --quiet --no-recurse "$1" >/dev/null 2>&1
    [ "$?" -eq 1 ]
}

read_git_value() {
    local target=$1 value
    shift
    # Preserve trailing newlines in the value and remove only Git's terminator.
    value=$(g "$@" 2>/dev/null && printf '.') && [[ "$value" = *$'\n.' ]] || return 1
    printf -v "$target" '%s' "${value%$'\n.'}"
}

read_git_path() {
    read_git_value "$@" && [[ "${!1}" = /* ]]
}

line_is_safe() {
    local LC_ALL=C
    # Match ASCII and UTF-8 line separators used by readers of the key=value output.
    case "$1" in
        *[$'\n\r\v\f\x1c\x1d\x1e']*|*$'\xc2\x85'*|*$'\xe2\x80\xa8'*|*$'\xe2\x80\xa9'*) return 1 ;;
    esac
}

checkout_independent_origin() {
    case "$1" in
        /*|file://*/*|http://[!/]*|https://[!/]*|ssh://[!/]*|git://[!/]*|ftp://[!/]*|ftps://[!/]*|git+ssh://[!/]*|ssh+git://[!/]*)
            return 0 ;;
        *://*) return 1 ;;
    esac
    # Git scp syntax has no slash before the host's delimiter, and helper syntax uses ::.
    [[ "$1" =~ ^([^/:[:space:]@]+@)?(\[[^]/[:space:]]+\]|[^/:[:space:]@]+):[^:] ]]
}

hold_identity() {
    MODE=error; PUBLICATION=hold; IDENTITY_HOLD=yes
    BRANCH=""; BASE=""; TOP=""; COMMON_DIR=""; MAIN_ROOT=""; WORKTREE=""
    BRANCH_TIP=""; BASE_TIP=""; TRACKING_TIP=""; REMOTE=""; ON_REMOTE=""; AHEAD=""; FINGERPRINT=""
    ERRORS+=("$1")
    emit
}

if ! CDPATH= cd -P -- "$DIR" >/dev/null 2>&1; then
    IN_DIR=no
    line_is_safe "$DIR" || hold_identity "cannot enter directory whose path contains a line separator"
    MODE=no-git; ERRORS+=("cannot enter $DIR"); emit
fi
if ! LOCAL_NAMES=$(git rev-parse --local-env-vars 2>/dev/null); then
    MODE=error; IN_DIR=no; ERRORS+=("cannot determine Git repository environment"); emit
fi
while IFS= read -r name; do unset "$name"; done <<< "$LOCAL_NAMES"
if [ "$(g rev-parse --is-inside-work-tree 2>/dev/null)" != "true" ]; then
    MODE=no-git; emit
fi

BRANCH=$(g branch --show-current 2>/dev/null) || { ERRORS+=("git branch --show-current failed"); MODE=error; emit; }
line_is_safe "$BRANCH" || hold_identity "Git branch name contains a line separator"
if [ -n "$BRANCH" ]; then
    HEAD_REF=$(g symbolic-ref --quiet --no-recurse HEAD 2>/dev/null) ||
        hold_identity "cannot verify the current Git branch"
    [[ "$HEAD_REF" = "refs/heads/$BRANCH" ]] ||
        hold_identity "Git current branch is a symbolic ref"
fi
# Require an exact repository identity before collecting tips or transport facts.
read_git_path TOP rev-parse --show-toplevel || hold_identity "git rev-parse --show-toplevel failed"
read_git_path GIT_DIR_ABS rev-parse --path-format=absolute --git-dir || hold_identity "git rev-parse --git-dir failed"
read_git_path COMMON_DIR rev-parse --path-format=absolute --git-common-dir || hold_identity "git rev-parse --git-common-dir failed"
LINKED=no
if [ "$GIT_DIR_ABS" != "$COMMON_DIR" ]; then
    LINKED=yes
    if IFS= read -r -d '' first < <(g worktree list --porcelain -z 2>/dev/null) && [[ "$first" = 'worktree '/* ]]; then
        MAIN_ROOT=${first#worktree }
    else
        hold_identity "git worktree list failed"
    fi
else
    MAIN_ROOT="$TOP"
fi
for path in "$TOP" "$GIT_DIR_ABS" "$COMMON_DIR" "$MAIN_ROOT"; do
    line_is_safe "$path" || hold_identity "Git repository path contains a line separator"
done
if [ "$LINKED" = yes ]; then
    # With a separate Git directory, the first entry can name the metadata directory.
    if ! read_git_path main_top -C "$MAIN_ROOT" rev-parse --show-toplevel ||
        ! read_git_path main_git -C "$MAIN_ROOT" rev-parse --absolute-git-dir ||
        [[ "$main_top" != "$MAIN_ROOT" || "$main_git" != "$COMMON_DIR" ]]; then
        hold_identity "cannot verify the primary Git worktree root"
    fi
fi

BRANCH_TIP=$(tip HEAD) || ERRORS+=("HEAD does not resolve to a commit")

# Base branch: explicit argument, then origin/HEAD, then main/master. Never trust
# `git rev-parse --abbrev-ref origin/HEAD` — it prints the literal "origin/HEAD"
# when the ref is not configured.
if [ -n "$BASE_ARG" ]; then
    BASE=${BASE_ARG#refs/heads/}
    line_is_safe "$BASE" || hold_identity "Git branch name contains a line separator"
    if ! g check-ref-format "refs/heads/$BASE" || ! BASE_TIP=$(tip "refs/heads/$BASE"); then
        ERRORS+=("requested base does not resolve to a local branch")
        BASE=""
    fi
else
    ORIGIN_HEAD=$(g symbolic-ref --quiet refs/remotes/origin/HEAD 2>/dev/null)
    if [[ "$ORIGIN_HEAD" = refs/remotes/origin/* ]]; then
        candidate=${ORIGIN_HEAD#refs/remotes/origin/}
        if BASE_TIP=$(tip "refs/heads/$candidate"); then BASE=$candidate; fi
    fi
    if [ -z "$BASE" ]; then
        for b in main master; do
            if BASE_TIP=$(tip "refs/heads/$b"); then BASE=$b; break; fi
        done
    fi
fi

if [ -n "$BASE" ]; then
    line_is_safe "$BASE" || hold_identity "Git branch name contains a line separator"
    g check-ref-format --branch "$BASE" >/dev/null 2>&1 ||
        hold_identity "Git base branch name cannot be safely selected"
    is_direct_ref "refs/heads/$BASE" || hold_identity "Git base branch is a symbolic ref"
fi

if [ -z "$BRANCH" ]; then
    MODE=detached
elif [ -z "$BASE" ]; then
    MODE=unknown-base          # ask the user, or pass --base
elif [ "$BRANCH" = "$BASE" ]; then
    MODE=base
else
    MODE=branch
fi

# Only a linked worktree is removable; the main working tree never is.
if [ -n "$BRANCH" ] && [ "$LINKED" = yes ]; then
    WORKTREE="$TOP"
fi

if ! REMOTES=$(g remote 2>/dev/null); then
    ERRORS+=("git remote failed")
elif [[ $'\n'"$REMOTES"$'\n' = *$'\norigin\n'* ]]; then
    REMOTE=yes
    # With one endpoint per direction, extra output lines cannot be transport evidence.
    if ! read_git_value FETCH_URL remote get-url --all origin ||
        ! read_git_value PUSH_URL remote get-url --all --push origin ||
        [ -z "$FETCH_URL" ] || [ -z "$PUSH_URL" ] ||
        ! line_is_safe "$FETCH_URL" || ! line_is_safe "$PUSH_URL"; then
        hold_identity "Expected one line-safe origin URL for each direction"
    fi
    if ! checkout_independent_origin "$FETCH_URL" || ! checkout_independent_origin "$PUSH_URL"; then
        hold_identity "Origin transport URL depends on the checkout"
    fi
    FINGERPRINT=$(printf '%s\0%s' "$FETCH_URL" "$PUSH_URL" | sha256sum) ||
        hold_identity "cannot fingerprint origin transport URLs"
    FINGERPRINT=${FINGERPRINT%% *}
    if [ -n "$BRANCH" ] && is_direct_ref "refs/remotes/origin/$BRANCH" &&
        g show-ref --verify --quiet "refs/remotes/origin/$BRANCH"; then
        ON_REMOTE=yes
    else
        ON_REMOTE=no
    fi
    if [ -n "$BASE" ] && is_direct_ref "refs/remotes/origin/$BASE" &&
        TRACKING_TIP=$(tip "refs/remotes/origin/$BASE"); then
        AHEAD=$(g rev-list --count "$TRACKING_TIP..$BASE_TIP" 2>/dev/null) || { AHEAD=unknown; ERRORS+=("git rev-list failed"); }
    else
        AHEAD=unknown
    fi
else
    REMOTE=no; ON_REMOTE=no; AHEAD=unknown
fi

if [ "$PUBLICATION" = hold ]; then
    if [ "$REMOTE" = yes ] && [ -n "$FINGERPRINT" ] && [ "$FINGERPRINT" = "$EXPECTED_ORIGIN" ] && [ -n "$EXPECTED" ] &&
        [ "$EXPECTED" = "$BASE_TIP" ] && [ "$EXPECTED" = "$OBSERVED" ] && [ ${#ERRORS[@]} -eq 0 ]; then
        PUBLICATION=remote-matches
        if [ "$EXPECTED" = "$TRACKING_TIP" ]; then PUBLICATION=verified; fi
    fi
fi

if ! LOG=$(g log --oneline -20 2>&1); then
    ERRORS+=("git log failed: ${LOG%%$'\n'*}"); LOG=""
fi
emit
