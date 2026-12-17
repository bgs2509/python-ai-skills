"""Exercise historical literal Git cases through the portable guard."""

import pytest

from shared.git_guard import evaluate


def refusal_for(command, cwd):
    return evaluate(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "cwd": str(cwd),
            "tool_input": {"command": command},
        }
    )


@pytest.mark.parametrize(
    "command",
    [
        "git branch -m old lazy-fox 2>&1",
        "git checkout -b feat/gigaam",
        "git checkout -B hotfix",
        "git checkout --orphan=docs-site",
        "git checkout --orphan docs-site",
        "git checkout -b x -- file",
        "git switch -c lazy-fox",
        "git switch --create=x",
        "git switch -cx",
        "git -C /tmp/r switch -c x",
        "git add -A && git checkout -b x",
        "cd /tmp; git switch -c x",
        "VAR=1 git checkout -b x",
        "command git checkout -b x",
        "/usr/bin/git checkout -b x",
        "rtk proxy git switch -c x",
        "git branch new-thing",
        "git branch -f new-thing main",
        "git branch -m old new-thing",
        "git branch -m renamed",
        "git branch --copy a b",
        "git worktree add -b feat/x ../wt",
        "git worktree add ../lazy-fox",
        "git worktree add --orphan ../lazy-fox",
        "git worktree add --reason r ../lazy-fox",
        "cd /tmp/r\ngit checkout -b x",
        "git status\ngit switch -c lazy-fox",
        "git checkout \\\n  -b x",
        "git status&&git checkout -b bad",
        "git status;git checkout -b bad",
        "true|git checkout -b bad",
        "printf foo <<< bar && git switch -c bad",
        "git switch -qc bad",
        "git switch -qcbad",
        "git checkout -qb bad",
        "git checkout -fB bad",
        "git branch -fm feat/branch-old bad",
    ],
)
def test_unnamed_branch_is_refused(command, tmp_path):
    refusal = refusal_for(command, tmp_path)
    assert refusal is not None
    assert "N-BRANCH" in refusal


@pytest.mark.parametrize(
    "command",
    [
        "git commit --no-verify -m x",
        "git commit -n -m x",
        "git commit --no-gpg-sign -m x",
        "git merge --no-verify feature",
        "git rebase --no-verify main",
        "git cherry-pick --no-verify abc123",
        "git -C /tmp/repo commit --no-verify -m x",
        "git -c user.name=x commit --no-verify -m x",
        "git add -A && git commit --no-verify -m x",
        "git status && git commit --no-verify -m x",
        "cd /tmp && git add . && git commit --no-verify -m x",
        "git add -A; git commit --no-verify -m x",
        "cd /tmp; git commit --no-verify -m x",
        "git add -A || git commit -n -m x",
        "git commit -m 'msg' --no-verify",
        "SKIP=ruff git commit -m x",
        "PRE_COMMIT_ALLOW_NO_CONFIG=1 git commit -m x",
    ],
)
def test_verification_bypass_is_refused(command, tmp_path):
    refusal = refusal_for(command, tmp_path)
    assert refusal is not None
    assert "Refusing to bypass" in refusal


@pytest.mark.parametrize(
    "command",
    [
        "git checkout -b feat/branch-x",
        "git switch -c fix/branch-y",
        "git branch -m old feat/branch-new 2>&1",
        "git branch -c old feat/branch-new > /dev/null",
        "git checkout main",
        "git checkout -- file",
        "git checkout --track origin/lazy-fox",
        "git switch lazy-fox",
        "git status",
        'git commit -m "use git checkout -b x"',
        "echo 'git checkout -b x'",
        'grep -rn "checkout -b" docs/',
        "ls",
        "",
        "git checkout -b 'unbalanced",
        "git checkout -b",
        "git branch docs/branch-z",
        "git branch -m old feat/branch-new",
        "git worktree add ../feat-branch-x",
        "git worktree add -b feat/branch-x ../wt",
        "git branch -d lazy-fox",
        "git branch -D x",
        "git branch --list",
        "git branch",
        "git branch -u origin/main",
        "git branch --show-current",
        "git worktree remove ../wt",
        "git worktree add --detach ../wt",
        "git worktree add ../wt lazy-fox",
        "git worktree list",
        'git commit -m "first line\ngit checkout -b x"',
        "cat <<EOF\ngit checkout -b x\nEOF",
        "echo hi\ngit status",
        "git status&&git log",
        "echo a|grep a",
        "git branch -d old",
        "git branch -D old",
        "git worktree add --detach x",
        'cat <<< "git checkout -b x"',
        "git branch -df old",
        "git branch -Dr x",
        "git switch -qc feat/branch-x",
        "git checkout -qb feat/branch-x",
        "git switch -qf main",
        "git checkout -fq main",
        "git commit -m 'ok'",
        "git add -A && git commit -m 'ok'",
        "git add -A && git commit -m 'ok' && git status",
        "git log --oneline -5",
        "git merge -n feature",
        "git cherry-pick -n abc123",
        "git commit -m 'fix --no-verify bypass in hook'",
        "git commit --message='block --no-verify properly'",
        "echo 'git commit --no-verify'",
        "grep -rn 'no-verify' docs/",
        "printf '%s' git commit --no-verify",
        "git commit -m 'unbalanced quote",
    ],
)
def test_ordinary_git_and_shell_commands_are_allowed(command, tmp_path):
    assert refusal_for(command, tmp_path) is None


def test_branch_refusal_lists_each_name_and_the_required_form(tmp_path):
    refusal = refusal_for("git checkout -b first && git switch -c second", tmp_path)
    assert refusal is not None
    assert "'first, second'" in refusal
    assert "<type>/branch-<slug>" in refusal
    assert "feat, fix, docs, style, refactor, test, chore, perf, build, ci" in refusal
    assert "N-BRANCH: off" in refusal
    assert "machine-readable" not in refusal


@pytest.mark.parametrize(
    ("written_override", "explain_ignored_override"),
    [("N-BRANCH: <type>-branch-<slug>", True), ("N-DOCS: custom", False)],
)
def test_only_the_machine_readable_override_is_active(
    written_override, explain_ignored_override, tmp_path
):
    (tmp_path / "AGENTS.md").write_text(
        f"## Naming overrides\n{written_override}\n\n## Other\nN-BRANCH: off\n"
    )
    refusal = refusal_for("git checkout -b unnamed", tmp_path)
    assert refusal is not None
    assert (
        "only `N-BRANCH: off` is machine-readable" in refusal
    ) is explain_ignored_override
