"""Check literal Git commands in PreToolUse events without running the tool command.

Codex Bash events provide the command and working directory but carry no trusted
user authorization. This hook rejects direct pushes and common verification
bypasses. It does not interpret expansions, aliases, functions, or script bodies.
"""

import json
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import NamedTuple

SEGMENT = re.compile(r"(^|[-/_+])branch($|[-/_+])")
TYPES = "feat, fix, docs, style, refactor, test, chore, perf, build, ci"
OVERRIDE_HEADING = "## Naming overrides"
OVERRIDE_OFF = re.compile(r"^\s*N-BRANCH:\s*off\s*$")

SHELL_TOKEN = re.compile(
    r"(?P<blank>(?:[ \t]|\\\n)+)|(?P<comment>\#[^\n]*)"
    r"|(?P<redirect>[0-9]*(?:&>>|&>|<<<|<<-|<<|<>|>>|>\||>&|<&|[<>]))"
    r"|(?P<separator>\n|&&|\|\||\|&|[;&|()])"
    r"""|(?P<word>(?:[^ \t\n\\'"<>&|;()]|\\[\s\S]|'[^']*'|"(?:\\[\s\S]|[^"\\])*")+)"""
)
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
COMMAND_PREFIXES = {"!", "{", "if", "then", "elif", "else", "while", "until", "do"}
WRAPPERS = {"command", "exec", "env", "nice", "time", "rtk", "timeout"}
GIT_OPTIONS_WITH_VALUE = {
    "-C",
    "-c",
    "--config-env",
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--super-prefix",
}
GIT_INFORMATION_OPTIONS = {
    "-h",
    "--help",
    "-v",
    "--version",
    "--html-path",
    "--man-path",
    "--info-path",
    "--exec-path",
}

BRANCH_NON_CREATING = {
    "-d",
    "-D",
    "--delete",
    "-l",
    "--list",
    "-a",
    "--all",
    "-r",
    "--remotes",
    "-v",
    "-vv",
    "--verbose",
    "--show-current",
    "-u",
    "--set-upstream-to",
    "--unset-upstream",
    "--edit-description",
    "--merged",
    "--no-merged",
    "--contains",
    "--no-contains",
    "--points-at",
    "--format",
    "--sort",
    "--column",
    "--color",
}
BRANCH_MOVE_COPY = {"-m", "-M", "--move", "-c", "-C", "--copy"}

VERIFY_COMMANDS = {"commit", "merge", "rebase", "cherry-pick"}
SKIP_VARIABLES = {"SKIP", "PRE_COMMIT_ALLOW_NO_CONFIG"}
COMMIT_SHORT_VALUES = {"m", "F", "C", "c", "t", "S", "u", "U"}
LONG_VALUES = {
    "--message",
    "--file",
    "--reuse-message",
    "--reedit-message",
    "--template",
    "--author",
    "--date",
    "--fixup",
    "--squash",
    "--trailer",
    "--pathspec-from-file",
    "--strategy",
    "--strategy-option",
    "--onto",
    "--exec",
    "--empty",
}


class Invocation(NamedTuple):
    program: str
    arguments: list[str]
    environment: dict[str, str]


class GitCommand(NamedTuple):
    subcommand: str
    arguments: list[str]
    directories: list[str]
    repository_options: tuple[str, ...]
    disables_hooks: bool


class Refusal(NamedTuple):
    hook: str
    kind: str
    reason: str


def splice_lines(command: str) -> str:
    """Remove Bash backslash-newline continuations outside single quotes."""
    parts, quote, index = [], "", 0
    while index < len(command):
        char = command[index]
        if char == "\\" and quote != "'":
            escaped = command[index : index + 2]
            if escaped != "\\\n":
                parts.append(escaped)
            index += 2
            continue
        if char == quote:
            quote = ""
        elif not quote and char in "'\"":
            quote = char
        parts.append(char)
        index += 1
    return "".join(parts)


def skip_heredocs(command: str, offset: int, heredocs: list[tuple[str, bool]]) -> int:
    """Find the end of here-document data before reading subsequent commands."""
    for delimiter, strip_tabs in heredocs:
        while offset < len(command):
            end = command.find("\n", offset)
            if end == -1:
                return len(command)
            line = command[offset:end]
            offset = end + 1
            if (line.lstrip("\t") if strip_tabs else line) == delimiter:
                break
    return offset


def shell_segments(command: str) -> Iterator[list[str]]:
    """Yield literal shell commands, keeping quoted words distinct from operators."""
    words: list[str] = []
    heredocs: list[tuple[str, bool]] = []
    redirect = ""
    offset = 0
    while offset < len(command):
        match = SHELL_TOKEN.match(command, offset)
        if match is None:
            return
        offset = match.end()
        token = match.group()
        if match.lastgroup == "word":
            split = shlex.split(splice_lines(token))
            if redirect in {"<<", "<<-"}:
                heredocs.append((split[0], redirect == "<<-"))
            elif not redirect:
                words.extend(split)
            redirect = ""
        elif match.lastgroup == "redirect":
            redirect = token.lstrip("0123456789")
        elif match.lastgroup == "separator":
            if words:
                yield words
                words = []
            redirect = ""
            if token == "\n" and heredocs:
                offset = skip_heredocs(command, offset, heredocs)
                heredocs.clear()
    if words:
        yield words


def wrapper_arguments(wrapper: str, args: list[str]) -> list[str]:
    """Drop the literal arguments of supported command wrappers."""
    if wrapper == "rtk":
        return args[1:] if args[:1] == ["proxy"] else args
    while args and args[0].startswith("-"):
        flag = args[0]
        if flag == "--":
            args = args[1:]
            break
        if (wrapper, flag) in {
            ("command", "-v"),
            ("command", "-V"),
            ("env", "-S"),
            ("env", "--split-string"),
        }:
            return []
        takes_value = (wrapper, flag) in {
            ("env", "-u"),
            ("env", "--unset"),
            ("env", "-C"),
            ("env", "--chdir"),
            ("exec", "-a"),
            ("nice", "-n"),
            ("nice", "--adjustment"),
            ("timeout", "-k"),
            ("timeout", "--kill-after"),
            ("timeout", "-s"),
            ("timeout", "--signal"),
        }
        args = args[2 if takes_value else 1 :]
    return args[1:] if wrapper == "timeout" else args


def invocation(words: list[str]) -> Invocation | None:
    environment: dict[str, str] = {}
    while words:
        word, *rest = words
        executable = os.path.basename(word)
        if ASSIGNMENT.match(word):
            name, value = word.split("=", 1)
            environment[name] = value
        elif word in COMMAND_PREFIXES:
            pass
        elif executable in WRAPPERS:
            rest = wrapper_arguments(executable, rest)
        else:
            return Invocation(executable, rest, environment)
        words = rest
    return None


def git_subcommand(args: list[str]) -> GitCommand | None:
    """Read the Git subcommand, global directory changes, and hook-disabling settings."""
    directories, location_options, disables_hooks, index = [], [], False, 0
    while index < len(args):
        token = args[index]
        if token in GIT_INFORMATION_OPTIONS:
            return None
        if not token.startswith("-"):
            return GitCommand(
                token,
                args[index + 1 :],
                directories,
                tuple(location_options),
                disables_hooks,
            )
        option, _, value = token.partition("=")
        if token in GIT_OPTIONS_WITH_VALUE and index + 1 < len(args):
            index += 1
            value = args[index]
        elif token.startswith(("-C", "-c")):
            option, value = token[:2], token[2:]
        if option == "-C" and value:
            directories.append(value)
        if option in {"--git-dir", "--work-tree"} and value:
            location_options.append(f"{option}={value}")
        if (
            option in {"-c", "--config-env"}
            and value.partition("=")[0].casefold() == "core.hookspath"
        ):
            disables_hooks = True
        index += 1
    return None


def bypass_flag(subcommand: str, args: list[str]) -> bool:
    """Ignore payloads of value-taking options when looking for bypass flags."""
    words = iter(args)
    for word in words:
        if word == "--":
            return False
        if word in {"--no-verify", "--no-gpg-sign"}:
            return True
        if word in LONG_VALUES:
            next(words, None)
        elif not word.startswith("--") and word.startswith("-"):
            flags = word[1:]
            for index, flag in enumerate(flags):
                if subcommand == "commit" and flag == "n":
                    return True
                if flag in COMMIT_SHORT_VALUES:
                    if index == len(flags) - 1 and flag not in {"S", "u", "U"}:
                        next(words, None)
                    break
    return False


def option_value(args, short, long):
    """Value of the first option taking one: a letter of `short` (`-b x`, `-bx`, in a group `-qbx`)
    or a name of `long` (`--orphan x`, `--orphan=x`); else None."""
    for i, tok in enumerate(args):
        if tok == "--":
            return None
        if tok.startswith("--"):
            for flag in long:
                if tok == flag:
                    return args[i + 1] if i + 1 < len(args) else ""
                if tok.startswith(flag + "="):
                    return tok[len(flag) + 1 :]
        elif tok.startswith("-"):
            for j, letter in enumerate(
                tok[1:], 1
            ):  # a group of single-letter flags (git's getopt rule)
                if letter in short:
                    return tok[j + 1 :] or (args[i + 1] if i + 1 < len(args) else "")
    return None


def expand_flags(args):
    """Flags as separate items: `-fm` -> `-f`, `-m`; a long flag loses its `=value`."""
    flags = []
    for tok in args:
        if tok.startswith("--"):
            flags.append(tok.split("=", 1)[0])
        elif tok.startswith("-"):
            flags.extend("-" + letter for letter in tok[1:])
    return flags


def branch_name(args):
    """New name from `git branch` arguments: create, move or copy; None when it only lists or edits."""
    end = args.index("--") if "--" in args else len(args)
    flags = expand_flags(args[:end])
    if any(f in BRANCH_NON_CREATING for f in flags):
        return None
    positional = [a for a in args[:end] if not a.startswith("-")] + args[end + 1 :]
    if not positional:
        return None
    return (
        positional[-1] if any(f in BRANCH_MOVE_COPY for f in flags) else positional[0]
    )


def worktree_name(args):
    """Branch name `git worktree add` creates: -b/-B value, else the path basename; None otherwise."""
    if not args or args[0] != "add":
        return None
    rest = args[1:]
    value = option_value(rest, "bB", ())
    if value is not None:
        return value
    if "--detach" in rest or "-d" in rest:
        return None
    positional, i = [], 0
    while i < len(rest):
        if rest[i] == "--reason":
            i += 2
            continue
        if not rest[i].startswith("-"):
            positional.append(rest[i])
        i += 1
    if len(positional) == 1:  # `<path> <commit-ish>` checks out an existing branch
        return os.path.basename(positional[0].rstrip("/"))
    return None


def new_branch_name(sub, args):
    if sub == "checkout":
        return option_value(args, "bB", ("--orphan",))
    if sub == "switch":
        return option_value(args, "cC", ("--create", "--force-create", "--orphan"))
    if sub == "branch":
        return branch_name(args)
    if sub == "worktree":
        return worktree_name(args)
    return None


def project_override(cwd: str, repository_options: tuple[str, ...]):
    """(git toplevel of cwd, override is `off`, section mentions N-BRANCH) from AGENTS.md."""
    toplevel = cwd
    try:
        run = subprocess.run(
            ["git", "-C", cwd, *repository_options, "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if run.returncode == 0:
            toplevel = run.stdout.rstrip("\n")
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        lines = Path(toplevel, "AGENTS.md").read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return toplevel, False, False
    section, inside = [], False
    for line in lines:
        if line.startswith("## "):
            inside = line.rstrip() == OVERRIDE_HEADING
        elif inside:
            section.append(line)
    return (
        toplevel,
        any(OVERRIDE_OFF.match(line) for line in section),
        any("N-BRANCH" in line for line in section),
    )


def worktree_branch(tool_input: dict) -> str | None:
    name = tool_input.get("name")
    if not name:
        return None if tool_input.get("path") else "<generated>"
    return name if isinstance(name, str) else None


def branch_refusal(
    branches: list[tuple[str, str, tuple[str, ...]]], enter_worktree: bool
) -> Refusal | None:
    refused, files, ignored, checked = [], set(), set(), {}
    for name, cwd, repository_options in branches:
        location = (cwd, repository_options)
        if location not in checked:
            checked[location] = project_override(*location)
        root, off, mentioned = checked[location]
        if off:
            continue
        refused.append(name)
        instructions = str(Path(root, "AGENTS.md"))
        files.add(instructions)
        if mentioned:
            ignored.add(instructions)
    if not refused:
        return None
    message = (
        f"[git-guard] Refusing to create branch '{', '.join(refused)}': no `branch` segment.\n"
        f"N-BRANCH requires <type>/branch-<slug>. Allowed types: {TYPES}.\n"
        f"Project override: `N-BRANCH: off` under `## Naming overrides` in {', '.join(sorted(files))}.\n"
    )
    if enter_worktree:
        message += "Use that form as the EnterWorktree name.\n"
    if ignored:
        message += f"The override is ignored in {', '.join(sorted(ignored))}: only `N-BRANCH: off` is machine-readable.\n"
    return Refusal(
        "branch-name-check", "enter-worktree" if enter_worktree else "bash-git", message
    )


def verification_refusal(git: GitCommand | None, call: Invocation) -> Refusal | None:
    checks_hooks = git is not None and git.subcommand in VERIFY_COMMANDS
    variables = sorted(name for name in SKIP_VARIABLES if call.environment.get(name))
    if variables and (checks_hooks or call.program == "pre-commit"):
        return Refusal(
            "block-no-verify",
            "env-bypass",
            (
                f"[git-guard] Refusing to bypass verification via {', '.join(variables)}. "
                "Fix the failing check before retrying.\n"
            ),
        )
    if checks_hooks and (
        git.disables_hooks or bypass_flag(git.subcommand, git.arguments)
    ):
        return Refusal(
            "block-no-verify",
            "bypass-flag",
            (
                "[git-guard] Refusing to bypass commit hooks. Fix the failing check before retrying.\n"
            ),
        )
    return None


def bash_refusal(command: str, cwd: str, legacy: str | None) -> Refusal | None:
    branches = []
    for segment in shell_segments(command):
        call = invocation(segment)
        if call is None:
            continue
        git = git_subcommand(call.arguments) if call.program == "git" else None
        if (
            legacy is None
            and git
            and git.subcommand == "push"
            and git.arguments != ["-h"]
        ):
            return Refusal(
                "git-guard",
                "push-authority",
                (
                    "[git-guard] Direct Git push requires explicit user authorization, "
                    "which this Bash event cannot verify. Use the authorized git-finish "
                    "delivery procedure or project-sync with its verified diagnostic report.\n"
                ),
            )
        if legacy != "branch" and (refusal := verification_refusal(git, call)):
            return refusal
        if legacy != "verify" and git:
            name = new_branch_name(git.subcommand, git.arguments)
            if name and not SEGMENT.search(name):
                branches.append(
                    (name, os.path.join(cwd, *git.directories), git.repository_options)
                )
    return branch_refusal(branches, enter_worktree=False)


def evaluate(data: dict, legacy: str | None) -> Refusal | None:
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    cwd = data.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        cwd = os.getcwd()
    if legacy == "branch" and data.get("tool_name") == "EnterWorktree":
        name = worktree_branch(tool_input)
        if name and not SEGMENT.search(name):
            return branch_refusal([(name, cwd, ())], enter_worktree=True)
        return None
    if legacy is None and data.get("hook_event_name") != "PreToolUse":
        return None
    tool = data.get("tool_name", "Bash" if legacy == "verify" else None)
    command = tool_input.get("command")
    if tool == "Bash" and isinstance(command, str):
        return bash_refusal(command, cwd, legacy)
    return None


def main(
    legacy: str | None = None, record_block: Callable[[str, str], None] | None = None
) -> int:
    try:
        data = json.load(sys.stdin)
    except (ValueError, RecursionError):
        return 0
    if not isinstance(data, dict):
        return 0
    refusal = evaluate(data, legacy)
    if refusal is None:
        return 0
    if record_block:
        record_block(refusal.hook, refusal.kind)
    sys.stderr.write(refusal.reason)
    return 2


if __name__ == "__main__":
    sys.exit(main())
