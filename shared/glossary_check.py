#!/usr/bin/env python3
"""Check staged changes for terms forbidden by the project's glossary.

The glossary comes from AGENTS.md or the historical CLAUDE.md fallback. A
pointer can locate a separate glossary. This module needs only Python and Git.
Exit codes: 0 clean, 1 forbidden terms, 2 unreadable glossary or Git error.
"""

import datetime
import difflib
import functools
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

GLOSSARY_HEADING = "## Glossary"
INSTRUCTION_FILES = (
    "AGENTS.md",
    "CLAUDE.md",
)  # first that is a regular file at the project root
GIT_TIMEOUT_S = 5

ENTRY_RE = re.compile(
    r"^[-*] (?:(?P<forms>«[^»]+»(?:, «[^»]+»)*) → )?\*\*(?P<canonical>[^*]+)\*\*"
    r"(?: — (?P<definition>.*?))?(?: \((?P<kind>источник|English): (?P<source>[^)]+)\))?\s*$"
)
FORM_RE = re.compile(r"«([^»]+)»")
POINTER_RE = re.compile(r"^Glossary file: `([^`]+)`\s*$")
EXCEPTION_RE = re.compile(r"^[-*] Исключение: «([^»]+)» — источник: (\S.*)$")

CYRILLIC = re.compile(r"[а-яёА-ЯЁ]")


class GlossaryError(ValueError):
    """The glossary breaks the contract: a bullet matching no form, two headings, an unreadable pointer."""


@dataclass(frozen=True)
class Group:
    forms: tuple  # forbidden forms, verbatim; empty for a group kept for the memo only
    canonical: str
    line: str


@dataclass(frozen=True)
class Glossary:
    path: str
    groups: tuple
    exceptions: tuple  # phrases in which a forbidden form is legal
    lines: tuple  # the cut section, heading included
    pointed: bool  # the groups come from a separate file


def cut_section(text, label):
    """Lines of the `## Glossary` section, heading to the line before the next `#` line; None without the heading."""
    lines = text.split("\n")
    starts = [i for i, line in enumerate(lines) if line.rstrip() == GLOSSARY_HEADING]
    if not starts:
        return None
    if len(starts) > 1:
        raise GlossaryError(f"{label}: more than one '{GLOSSARY_HEADING}' heading")
    end = next(
        (i for i in range(starts[0] + 1, len(lines)) if lines[i].startswith("#")),
        len(lines),
    )
    section = lines[starts[0] : end]
    while not section[-1].strip():
        section.pop()
    return tuple(section)


def parse_section(lines, label):
    """(groups, exceptions, pointer) of a cut section.

    Fenced lines and prose are skipped; a bullet that is neither an entry nor an exception raises GlossaryError.
    The pointer is the whole body: one `Glossary file: ...` line and nothing else."""
    body, fenced = [], False
    for number, line in enumerate(lines[1:], 2):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif line.strip() and not fenced:
            body.append((number, line))
    pointer = POINTER_RE.match(body[0][1]) if len(body) == 1 else None
    if pointer:
        return (), (), pointer.group(1)
    groups, exceptions = [], []
    for number, line in body:
        if not line.startswith(("- ", "* ")):
            continue
        exception, entry = EXCEPTION_RE.match(line), ENTRY_RE.match(line)
        if exception:
            exceptions.append(exception.group(1))
        elif entry:
            groups.append(
                Group(
                    tuple(FORM_RE.findall(entry.group("forms") or "")),
                    entry.group("canonical"),
                    line,
                )
            )
        else:
            raise GlossaryError(
                f"{label}: section line {number}: bullet matches no glossary form: {line}"
            )
    return tuple(groups), tuple(exceptions), None


def git(root, *args):
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, timeout=GIT_TIMEOUT_S
    )


def first_line(stderr):
    return (stderr.decode("utf-8", "replace").splitlines() or [""])[0]


def project_root(cwd):
    """The git work tree of cwd, else cwd itself (a worktree resolves to its own root)."""
    try:
        result = git(cwd or ".", "rev-parse", "--show-toplevel")
        if result.returncode == 0 and result.stdout:
            return Path(os.fsdecode(result.stdout.removesuffix(b"\n")))
    except (OSError, subprocess.SubprocessError):
        pass
    return Path(cwd or ".")


def read_source(root, name, staged):
    """Read project files from the index in staged mode and external glossary files from disk."""
    path = Path(root) / name
    if staged:
        try:
            index_path = Path(os.path.abspath(path)).relative_to(root)
        except ValueError:
            pass  # Shared glossary outside this Git repository.
        else:
            result = git(root, "show", f":{index_path}")
            return (
                result.stdout.decode("utf-8", "replace")
                if result.returncode == 0
                else None
            )
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def load_glossary(root, staged=False):
    """The glossary of the project at root; None when it has none; GlossaryError when it is unreadable."""
    for name in INSTRUCTION_FILES:
        text = read_source(root, name, staged)
        if text is not None:
            break
    else:
        return None
    label = str(Path(root) / name)
    section = cut_section(text, label)
    if section is None:
        return None
    groups, exceptions, pointer = parse_section(section, label)
    if pointer is None:
        return Glossary(label, groups, exceptions, section, False)
    target = str(Path(root) / pointer)
    pointed_text = read_source(root, pointer, staged)
    if pointed_text is None:
        raise GlossaryError(f"{label}: pointed file {target} is unreadable")
    return parse_pointed_glossary(pointed_text, target)


def parse_pointed_glossary(text: str, target: str) -> Glossary:
    """Validate text that the project instructions reference as a separate glossary."""
    section = cut_section(text, target)
    if section is None:
        raise GlossaryError(f"{target}: no '{GLOSSARY_HEADING}' heading")
    groups, exceptions, again = parse_section(section, target)
    if again:
        raise GlossaryError(f"{target}: a pointed glossary must not point further")
    return Glossary(target, groups, exceptions, section, True)


ENDINGS = r"(?:а|я|у|ю|е|ы|и|о|ом|ем|ём|ой|ей|ов|ев|ам|ям|ами|ями|ах|ях|ью|ь|й)?"
BOUNDARY_L = r"(?<![а-яёА-ЯЁA-Za-z0-9_-])"
BOUNDARY_R = r"(?![а-яёА-ЯЁA-Za-z0-9_-])"
IDENT_RE = re.compile(
    r"[A-Za-z0-9_./-]*(?:[_/]|[0-9]|\.[A-Za-z])[A-Za-z0-9_./-]*"  # _ / digit inner dot: scale_pos_weight, docs/plan.md, H0
    r"|(?=[A-Za-z-]*[a-z])[A-Za-z][A-Za-z-]*[A-Z][A-Za-z-]*"  # a capital after the first letter and a lowercase one: camelCase
)
OPEN_FENCE_RE = re.compile(
    r"\s*(`{3,}(?=[^`]*$)|~{3,})"
)  # CommonMark: a backtick fence has no backtick in its info string
TOKEN_EDGES = ".,;:!?()[]{}\"'«»*—–"


def word_regex(word):
    """A Cyrillic word: stem plus case endings; a Latin word: literal."""
    if CYRILLIC.search(word):
        stem = word[:-1] if word[-1] in "аяоеиыуюэёьй" else word
        return re.escape(stem) + ENDINGS
    return re.escape(word)


@functools.lru_cache(maxsize=None)
def form_regex(form):
    """One form: words joined by any blanks; Cyrillic forms ignore case, Latin forms are literal."""
    body = r"\s+".join(word_regex(w) for w in form.split())
    return re.compile(
        BOUNDARY_L + body + BOUNDARY_R, re.IGNORECASE if CYRILLIC.search(form) else 0
    )


def blank(match):
    return re.sub(r"[^\n]", " ", match.group())


def blank_ident(match):
    core = match.group().strip(TOKEN_EDGES)
    return blank(match) if core and IDENT_RE.fullmatch(core) else match.group()


def governed_lines(text):
    """The lines of text with every exempt span replaced by spaces (offsets and line numbers survive)."""
    out, fence = (
        [],
        None,
    )  # fence: the opening run of the fenced block the line is in; an unclosed one runs to the end
    for line in text.split("\n"):
        if fence is None:
            opening = OPEN_FENCE_RE.match(line)
            fence = opening.group(1) if opening else None
            out.append(" " * len(line) if opening else line)
        else:
            run = line.strip()
            if set(run) == {fence[0]} and len(run) >= len(fence):
                fence = None
            out.append(" " * len(line))
    text = "\n".join(out)
    for exempt in (
        r"(?<!`)(`+)(?!`)[^\n]*?(?<!`)\1(?!`)",
        r"«[^»\n]*»",
        r"\[[^\]\n]*\]\([^)\n]*\)",
        r"https?://\S+",
    ):
        text = re.sub(exempt, blank, text)
    return re.sub(r"\S+", blank_ident, text).split("\n")


@dataclass(frozen=True)
class Finding:
    line_no: int
    form: str
    canonical: str


def scan_text(text, glossary, only_lines=None):
    """Forbidden forms of the glossary in text, outside the exempt spans, on Cyrillic lines only.

    only_lines: 1-based line numbers to report (None: all). A form inside a longer form's match,
    or overlapping an exception phrase, is not reported."""
    pairs = [
        (form, group.canonical) for group in glossary.groups for form in group.forms
    ]
    entry_lines = {group.line for group in glossary.groups}
    findings = []
    for line_no, (line, original) in enumerate(
        zip(governed_lines(text), text.split("\n")), 1
    ):
        if (
            (only_lines is not None and line_no not in only_lines)
            or not CYRILLIC.search(line)
            or original in entry_lines
        ):
            continue
        excused = [
            m.span()
            for phrase in glossary.exceptions
            for m in form_regex(phrase).finditer(line)
        ]
        found = [
            (m.start(), m.end(), form, canonical)
            for form, canonical in pairs
            for m in form_regex(form).finditer(line)
            if not any(m.start() < end and start < m.end() for start, end in excused)
        ]
        kept = []
        for start, end, form, canonical in sorted(
            found, key=lambda f: f[0] - f[1]
        ):  # longest first, stable
            if not any(k[0] <= start and end <= k[1] for k in kept):
                kept.append((start, end, form, canonical))
        findings += [
            Finding(line_no, form, canonical) for _, _, form, canonical in sorted(kept)
        ]
    return findings


def changed_lines(head_text, new_text):
    """1-based numbers of the lines of new_text that differ from head_text; head_text None: every line is new."""
    new_lines = new_text.split("\n")
    if head_text is None:
        return set(range(1, len(new_lines) + 1))
    matcher = difflib.SequenceMatcher(
        None, head_text.split("\n"), new_lines, autojunk=False
    )
    changed = set()
    for tag, _, _, j1, j2 in matcher.get_opcodes():
        if tag in ("replace", "insert"):
            changed.update(range(j1 + 1, j2 + 1))
    return changed


def forbidden_latin_forms(cwd):
    """Forbidden forms without a Cyrillic letter, verbatim; empty when the project has no glossary."""
    found = load_glossary(project_root(cwd))
    return (
        {
            form
            for group in found.groups
            for form in group.forms
            if not CYRILLIC.search(form)
        }
        if found
        else set()
    )


def log_record(detail: dict[str, object]) -> None:
    """Append a finding to the machine-local state journal without changing the check result."""
    state_home = Path(os.environ.get("XDG_STATE_HOME", ""))
    if not state_home.is_absolute():
        state_home = Path.home() / ".local" / "state"
    journal = state_home / "python-ai-skills" / "glossary.jsonl"
    try:
        journal.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec="seconds"
        )
        record = {"ts": stamp, "hook": "glossary", "cwd": os.getcwd(), **detail}
        fd = os.open(
            journal, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600
        )
        with os.fdopen(fd, "a", encoding="utf-8", errors="backslashreplace") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(
            f"glossary: cannot write journal {journal}: {exc.strerror}", file=sys.stderr
        )


def _scan_index() -> int:
    """pre-commit: forbidden forms in the changed lines of the staged files; exit 0 clean, 1 findings, 2 glossary unreadable or git failed."""
    root = project_root(os.getcwd())
    listing = git(
        root, "diff", "--cached", "--name-status", "-M", "-z", "--diff-filter=AMR"
    )
    if listing.returncode != 0:
        print(f"glossary: git diff failed: {first_line(listing.stderr)}")
        return 2
    try:
        glossary = load_glossary(root, staged=True)
    except GlossaryError as exc:
        print(f"glossary: {exc}")
        return 2
    if glossary is None or not glossary.groups:
        return 0
    records = iter(filter(None, os.fsdecode(listing.stdout).split("\0")))
    found = []
    for status in records:  # `A\0path`, `M\0path`, `R<score>\0old\0new`
        old_name = next(records)
        name = next(records) if status[0] == "R" else old_name
        staged = git(root, "show", f":{name}")
        if staged.returncode != 0:
            print(f"glossary: git show :{name} failed: {first_line(staged.stderr)}")
            return 2
        if b"\0" in staged.stdout:
            continue
        try:
            new_text = staged.stdout.decode("utf-8")
        except UnicodeDecodeError:
            continue
        head = git(root, "show", f"HEAD:{old_name}")
        old_text = (
            head.stdout.decode("utf-8", "replace") if head.returncode == 0 else None
        )
        for f in scan_text(new_text, glossary, changed_lines(old_text, new_text)):
            found.append((name, f))
            print(f"{name}:{f.line_no}: «{f.form}» → «{f.canonical}»")
    if found:
        log_record(
            {
                "mode": "staged",
                "glossary": glossary.path,
                "findings": [[n, f.line_no, f.form, f.canonical] for n, f in found],
            }
        )
    return 1 if found else 0


def run_staged() -> int:
    try:
        return _scan_index()
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"glossary: Git invocation failed: {type(exc).__name__}", file=sys.stderr)
        return 2


def main(argv: list[str]) -> int:
    if argv[1:] != ["--staged"]:
        print("usage: glossary_check.py --staged", file=sys.stderr)
        return 2
    return run_staged()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
