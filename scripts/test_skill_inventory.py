"""W00 discovery controls and the optional Makefile collection comparison."""

import json
import os
import py_compile
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import pytest

from skill_inventory import (
    AUDITED_MANIFEST,
    REMOVED,
    audited_inventory as baseline_inventory,
)
from skill_inventory import current_release, inventory, release, require_inventory

REPO = Path(__file__).resolve().parents[1]
MANIFEST = REPO / AUDITED_MANIFEST
RESOURCE = Path("Skills/python-development/testing/reference.md")
NEUTRAL_INSTRUCTIONS = "shared/AGENTS.md"
LEGACY_INSTRUCTIONS = "claude-home/CLAUDE.md"


def audited_inventory() -> set[tuple[str, str]]:
    return baseline_inventory(MANIFEST)


def baseline_fixture(entries: str) -> str:
    """Supply historical removals so the audited delta yields the synthetic entries."""
    return entries + "".join(f"{n}\t{path}\n" for n, path in sorted(REMOVED))


def test_tracked_inventory_matches_audited_release():
    expected = audited_inventory()
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "Skills"], cwd=REPO, text=True, timeout=30
    )
    require_inventory(inventory(tracked.split("\0")), expected)
    on_disk = inventory(
        [
            path.relative_to(REPO).as_posix()
            for path in REPO.glob("Skills/*/*/SKILL.md")
            if path.is_file()
        ]
    )
    try:
        require_inventory(on_disk, expected)
    except ValueError as error:
        raise ValueError(f"Working tree skill inventory: {error}") from error


def test_same_count_skill_substitution_is_rejected():
    expected = {("sample", "Skills/topic/sample/SKILL.md")}
    replacement = inventory(["Skills/topic/substitute/SKILL.md"])
    assert len(replacement) == len(expected)
    with pytest.raises(
        ValueError, match=r"Missing skills: .*sample.*extra skills: .*substitute"
    ):
        require_inventory(replacement, expected)


def test_nested_skill_fixture_is_excluded_from_release_inventory():
    public = "Skills/topic/sample/SKILL.md"
    fixture = "Skills/topic/sample/tests/fixture/SKILL.md"
    assert inventory([public, fixture]) == [("sample", public)]
    assert inventory([public, fixture], historical=True) == [("sample", public)]


def fixture_git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args],
        env={
            "PATH": os.defpath,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_NO_LAZY_FETCH": "1",
        },
        text=True,
        timeout=30,
    ).strip()


def commit_fixture(root: Path) -> str:
    fixture_git(root, "add", "--all")
    fixture_git(
        root,
        "-c",
        "user.name=Installer fixture",
        "-c",
        "user.email=installer@example.invalid",
        "commit",
        "-qm",
        "Record fixture release",
    )
    return fixture_git(root, "rev-parse", "HEAD")


def stale_cache(source: Path, previous: bytes) -> Path:
    current = source.read_bytes()
    assert len(previous) == len(current)
    before = source.stat()
    cache = (
        source.parent
        / "__pycache__"
        / f"{source.stem}.{sys.implementation.cache_tag}.pyc"
    )
    source.write_bytes(previous)
    os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
    py_compile.compile(
        str(source),
        str(cache),
        doraise=True,
        invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP,
    )
    source.write_bytes(current)
    os.utime(source, ns=(before.st_atime_ns, before.st_mtime_ns))
    return cache


@pytest.mark.parametrize("cached", [False, True])
def test_make_check_skills_uses_source_without_writing_bytecode(safe_tmp_path, cached):
    root = safe_tmp_path / "checkout"
    # Export the staged catalog and its procedures together, including new skills.
    fixture_git(REPO, "checkout-index", "--all", f"--prefix={root}/")
    for relative in ("Makefile", "scripts/skill_inventory.py"):
        shutil.copyfile(REPO / relative, root / relative)
    scripts = root / "scripts"
    caches = set()
    if cached:
        module = scripts / "skill_contracts.py"
        previous = b"raise RuntimeError('obsolete fixture contracts ran')\n"
        caches.add(stale_cache(module, previous.ljust(module.stat().st_size)))

    result = subprocess.run(
        ["make", "check-skills"],
        cwd=root,
        env={
            "PATH": os.pathsep.join((str(Path(sys.executable).parent), os.defpath)),
            "HOME": str(safe_tmp_path),
        },
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "skill contracts and" in result.stdout
    assert set(scripts.rglob("*.pyc")) == caches


@pytest.fixture
def legacy_checkout(safe_tmp_path):
    root = safe_tmp_path / "checkout "
    root.mkdir()
    fixture_git(root, "init", "--quiet", "--template=")
    instructions = root / LEGACY_INSTRUCTIONS
    instructions.parent.mkdir()
    instructions.write_text("Legacy instructions\n")
    entry = root / "Skills/topic/sample/SKILL.md"
    entry.parent.mkdir(parents=True)
    entry.write_text("---\nname: sample\ndescription: Fixture skill.\n---\n")
    return root, commit_fixture(root)


def test_current_release_requires_committed_neutral_instructions(legacy_checkout):
    root, previous = legacy_checkout
    neutral = root / NEUTRAL_INSTRUCTIONS
    neutral.parent.mkdir()
    (root / LEGACY_INSTRUCTIONS).rename(neutral)
    fixture_git(root, "add", "--all")

    with pytest.raises(ValueError, match=NEUTRAL_INSTRUCTIONS):
        current_release(root)
    assert release(root, root, previous, historical=True).entries == {
        "AGENTS.md": LEGACY_INSTRUCTIONS,
        "skills/sample": "Skills/topic/sample",
    }

    revision = commit_fixture(root)
    active = current_release(root)
    assert active.revision == revision
    assert active.entries == {
        "AGENTS.md": NEUTRAL_INSTRUCTIONS,
        "skills/sample": "Skills/topic/sample",
    }
    assert release(root, root, revision, historical=True) == active
    neutral.unlink()
    neutral.symlink_to(root / "Skills/topic/sample/SKILL.md")
    with pytest.raises(ValueError, match="Linked or escaped release source"):
        current_release(root)


@pytest.fixture
def active_checkout(legacy_checkout):
    root, _ = legacy_checkout
    files = {
        NEUTRAL_INSTRUCTIONS: "Neutral instructions\n",
        "Skills/topic/sample/reference notes.md": "Fixture reference\n",
        "Skills/topic/sample/whitespace \t\r\n.md": "Fixture reference\n",
        "shared/model-registry.json": "{}\n",
        "shared/scripts/action.py": "pass\n",
        ".beads/config.yaml": "fixture: true\n",
        ".beads/hooks/pre-commit": "#!/bin/sh\nexit 0\n",
        ".pre-commit-config.yaml": "repos: []\n",
        ".gitignore": "*.py\n!shared/scripts/action.py\n.pytest_cache/\n__pycache__/\n*.py[cod]\n",
    }
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    (root / ".beads/hooks/pre-commit").chmod(0o755)
    return root, commit_fixture(root)


@pytest.mark.parametrize(
    ("relative", "change"),
    [
        ("Skills/topic/sample/SKILL.md", "edit"),
        ("Skills/topic/sample/reference notes.md", "delete"),
        ("Skills/topic/sample/reference notes.md", "assume-unchanged"),
        ("Skills/topic/sample/reference notes.md", "skip-worktree"),
        ("Skills/topic/sample/reference notes.md", "staged-only"),
        ("Skills/topic/sample/reference notes.md", "staged-delete"),
        ("Skills/topic/sample/whitespace \t\r\n.md", "edit"),
        ("shared/AGENTS.md", "edit"),
        ("shared/model-registry.json", "edit"),
        ("shared/scripts", "link-ancestor"),
        (".beads/config.yaml", "edit"),
        (".beads/hooks/pre-commit", "mode"),
        (".pre-commit-config.yaml", "edit"),
        ("Skills/topic/sample/extra.py", "ignored-addition"),
        ("Skills/topic/sample/.pytest_cache/SKILL.md", "ignored-addition"),
        ("Skills/topic/sample/__pycache__/action.cpython-312.pyc", "ignored-addition"),
        ("Skills/topic/sample/.pytest_cache/nested/action.pyc", "ignored-addition"),
        ("shared/extra.md", "staged-addition"),
    ],
)
def test_current_release_rejects_changed_inputs(
    active_checkout, monkeypatch, relative, change
):
    root, _ = active_checkout
    path = root / relative
    index = root / ".git/index"
    if change == "delete":
        path.unlink()
    elif change == "staged-delete":
        fixture_git(root, "rm", "--cached", "--", relative)
    elif change == "link-ancestor":
        moved = root / "moved scripts"
        path.rename(moved)
        path.symlink_to(moved, target_is_directory=True)
    elif change == "mode":
        fixture_git(root, "config", "core.filemode", "false")
        path.chmod(0o644)
    elif change.endswith("addition"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Fixture addition\n")
        if change == "staged-addition":
            fixture_git(root, "add", "--", relative)
    else:
        before = path.read_bytes()
        if change in {"assume-unchanged", "skip-worktree"}:
            fixture_git(root, "update-index", f"--{change}", "--", relative)
        path.write_bytes(before + b" \n")
        if change == "staged-only":
            alternative = root / "alternate index"
            shutil.copyfile(index, alternative)
            monkeypatch.setenv("GIT_INDEX_FILE", str(alternative))
            fixture_git(root, "add", "--", relative)
            path.write_bytes(before)
    before_index = index.read_bytes(), index.stat().st_mtime_ns

    with pytest.raises(ValueError) as error:
        current_release(root)
    assert str(path) in str(error.value)
    assert (index.read_bytes(), index.stat().st_mtime_ns) == before_index


def test_current_release_accepts_caches_and_unrelated_paths(active_checkout):
    root, revision = active_checkout
    for relative in (
        ".pytest_cache/v/cache/nodeids",
        ".ruff_cache/cache-entry",
        "docs/unrelated.md",
    ):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    index = root / ".git/index"
    before_index = index.read_bytes(), index.stat().st_mtime_ns

    assert current_release(root).revision == revision
    assert (index.read_bytes(), index.stat().st_mtime_ns) == before_index


def test_current_release_rejects_committed_bytecode(active_checkout):
    root, _ = active_checkout
    path = root / "Skills/topic/sample/action.pyc"
    path.write_bytes(b"Fixture compiled artifact\n")
    fixture_git(root, "add", "-f", "--", str(path.relative_to(root)))
    commit_fixture(root)

    with pytest.raises(ValueError) as error:
        current_release(root)
    assert str(path) in str(error.value)


def test_current_release_reports_missing_and_extra_names_for_a_substitution(
    active_checkout,
):
    root, _ = active_checkout
    original = root / "Skills/topic/sample"
    original.rename(original.with_name("substitute"))

    with pytest.raises(
        ValueError, match=r"Missing skills: .*sample.*extra skills: .*substitute"
    ):
        current_release(root)


def test_mixed_historical_release_prefers_neutral_instructions(legacy_checkout):
    root, _ = legacy_checkout
    neutral = root / NEUTRAL_INSTRUCTIONS
    neutral.parent.mkdir()
    neutral.write_text("Neutral instructions\n")
    revision = commit_fixture(root)

    assert release(root, root, revision, historical=True).entries == {
        "AGENTS.md": NEUTRAL_INSTRUCTIONS,
        "skills/sample": "Skills/topic/sample",
    }


@pytest.mark.parametrize("kind", ["symlink", "directory"])
def test_historical_release_rejects_nonregular_neutral_instructions(
    legacy_checkout, kind
):
    root, _ = legacy_checkout
    neutral = root / NEUTRAL_INSTRUCTIONS
    neutral.parent.mkdir()
    if kind == "symlink":
        neutral.symlink_to(root / LEGACY_INSTRUCTIONS)
    else:
        neutral.mkdir()
        (neutral / "document.md").write_text("Not an instructions file\n")
    revision = commit_fixture(root)

    with pytest.raises(ValueError, match=NEUTRAL_INSTRUCTIONS):
        release(root, root, revision, historical=True)


@pytest.mark.parametrize(
    "change",
    [None, "Skills/topic/extra/SKILL.md", "Skills/moved/sample/SKILL.md"],
    ids=["missing", "extra", "renamed"],
)
def test_disk_inventory_rejects_changes_with_unchanged_index(
    safe_tmp_path, monkeypatch, change
):
    # This synthetic index has one entry and no release additions.
    monkeypatch.setattr("skill_inventory.ADDED", set())
    original = "Skills/topic/sample/SKILL.md"
    manifest = safe_tmp_path / "manifest.txt"
    manifest.write_text(baseline_fixture(f"sample\t{original}\n"))
    monkeypatch.setattr(sys.modules[__name__], "REPO", safe_tmp_path)
    monkeypatch.setattr(sys.modules[__name__], "MANIFEST", manifest)
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kwargs: original + "\0"
    )
    for path in (original, change) if change and "/extra/" in change else (change,):
        if path is not None:
            skill = safe_tmp_path / path
            skill.parent.mkdir(parents=True)
            skill.touch()
    with pytest.raises(ValueError, match="Working tree skill inventory"):
        test_tracked_inventory_matches_audited_release()


def require_resource(root: Path, resource: Path) -> None:
    assert (root / resource).is_file(), f"Missing required resource: {resource}"


def test_missing_documented_resource_is_rejected(safe_tmp_path):
    source = REPO / RESOURCE
    entry = source.with_name("SKILL.md")
    assert f"]({source.name})" in entry.read_text()
    require_resource(REPO, RESOURCE)
    fixture = safe_tmp_path / RESOURCE
    fixture.parent.mkdir(parents=True)
    shutil.copyfile(source, fixture)
    require_resource(safe_tmp_path, RESOURCE)
    fixture.unlink()
    with pytest.raises(AssertionError, match="Missing required resource"):
        require_resource(safe_tmp_path, RESOURCE)


def check_fixture_root(root: Path, *, allow_ancestor: bool = False) -> Path:
    root = root.resolve()
    protected = [Path.home() / name for name in (".claude", ".codex", ".pi", ".config")]
    protected.extend(
        Path(value).expanduser()
        for name in (
            "CLAUDE_HOME",
            "CODEX_HOME",
            "PI_HOME",
            "PI_CODING_AGENT_DIR",
            "XDG_CONFIG_HOME",
        )
        if (value := os.environ.get(name)) and Path(value).expanduser().is_absolute()
    )
    for home in protected:
        home = home.resolve()
        assert not (
            root.is_relative_to(home)
            or (not allow_ancestor and home.is_relative_to(root))
        ), f"Fixture root overlaps a protected client home: {root}"
    return root


@pytest.fixture
def safe_tmp_path(request):
    basetemp = request.config.getoption("basetemp")
    if basetemp is not None:
        check_fixture_root(Path(basetemp))
        yield check_fixture_root(request.getfixturevalue("tmp_path"))
        return

    # Supplying an explicit parent avoids tempfile's write probes and pytest's
    # shared, predictable temporary directories before containment is checked.
    parent = next(
        (
            Path(value)
            for name in ("PYTEST_DEBUG_TEMPROOT", "TMPDIR", "TEMP", "TMP")
            if (value := os.environ.get(name))
        ),
        Path("/tmp"),
    )
    parent = check_fixture_root(parent, allow_ancestor=True)
    with tempfile.TemporaryDirectory(prefix="skill-inventory-", dir=parent) as path:
        yield check_fixture_root(Path(path))


def fixture_path(root: Path, path: Path) -> Path:
    root = check_fixture_root(root)
    resolved = path.resolve()
    assert resolved.is_relative_to(root) and resolved != root, (
        f"Path escapes the fixture: {path}"
    )
    return resolved


def test_fixture_path_rejects_external_alias(safe_tmp_path):
    root = safe_tmp_path / "fixture"
    root.mkdir()
    outside = safe_tmp_path / "outside"
    outside.mkdir()
    alias = root / "alias"
    alias.symlink_to(outside, target_is_directory=True)
    marker = outside / "unchanged"
    marker.write_bytes(b"untouched")
    for path in (outside, alias, alias / "new-profile", root):
        with pytest.raises(AssertionError, match="Path escapes the fixture"):
            fixture_path(root, path)
    assert list(outside.iterdir()) == [marker]
    assert marker.read_bytes() == b"untouched"


def test_fixture_root_rejects_protected_client_home(safe_tmp_path, monkeypatch):
    protected = safe_tmp_path / "existing-profile"
    protected.mkdir()
    alias = safe_tmp_path / "profile-alias"
    alias.symlink_to(protected, target_is_directory=True)
    monkeypatch.setenv("CODEX_HOME", str(alias))
    for root in (safe_tmp_path, protected, alias, alias / "new-fixture"):
        with pytest.raises(
            AssertionError, match="Fixture root overlaps a protected client home"
        ):
            fixture_path(root, root / "new-profile")
    assert list(protected.iterdir()) == []


@pytest.mark.parametrize(
    ("temp_option", "use_alias"),
    [
        ("--basetemp", False),
        ("TMPDIR", False),
        ("TMPDIR", True),
        ("PYTEST_DEBUG_TEMPROOT", False),
        ("PYTEST_DEBUG_TEMPROOT", True),
    ],
)
def test_pytest_temp_root_is_checked_before_creation(
    safe_tmp_path, temp_option, use_alias
):
    protected = safe_tmp_path / "new-protected-home"
    temp_root = protected
    env = {**os.environ, "CODEX_HOME": str(protected)}
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_DEBUG_TEMPROOT", None)
    args = []
    if temp_option == "--basetemp":
        args = [temp_option, str(protected)]
    else:
        protected.mkdir()
        if use_alias:
            temp_root = safe_tmp_path / "profile-alias"
            temp_root.symlink_to(protected, target_is_directory=True)
        env[temp_option] = str(temp_root)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            *args,
            f"{__file__}::test_missing_documented_resource_is_rejected",
            "-q",
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "Fixture root overlaps a protected client home" in result.stdout
    if temp_option == "--basetemp":
        assert not protected.exists()
    else:
        assert list(protected.iterdir()) == []


@pytest.fixture
def profiles(safe_tmp_path):
    env = {"PATH": os.defpath}
    for name, path in {
        "HOME": "home",
        "CODEX_HOME": "home/.codex",
        "PI_HOME": "home/.pi/agent",
        "XDG_CONFIG_HOME": "home/.config",
    }.items():
        home = fixture_path(safe_tmp_path, safe_tmp_path / path)
        home.mkdir(parents=True, exist_ok=True)
        env[name] = str(home)
    return env


def read_discovery(result: subprocess.CompletedProcess[str]) -> list[tuple[str, str]]:
    assert result.returncode == 0, result.stderr
    receipt = json.loads(result.stdout)
    assert isinstance(receipt, dict) and isinstance(receipt.get("skills"), list), (
        "Missing skills in discovery result"
    )
    return [(skill["name"], skill["path"]) for skill in receipt["skills"]]


@pytest.mark.parametrize("project_file", [None, "README.md", "AGENTS.override.md"])
def test_fake_discovery_from_disposable_projects(safe_tmp_path, profiles, project_file):
    project = fixture_path(safe_tmp_path, safe_tmp_path / "project")
    project.mkdir()
    expected_project = {} if project_file is None else {project_file: b"project data"}
    for name, content in expected_project.items():
        (project / name).write_bytes(content)
    path = "Skills/topic/sample/SKILL.md"
    skill = Path(profiles["CODEX_HOME"]) / path
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: sample\ndescription: Fixture skill.\n---\n")
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import json, os; from pathlib import Path\n"
            "home = Path(os.environ['CODEX_HOME'])\n"
            "print(json.dumps({'skills': [{'name': p.parent.name, "
            "'path': str(p.relative_to(home))} for p in home.glob('Skills/*/*/SKILL.md')]}))",
        ],
        cwd=project,
        env=profiles,
        capture_output=True,
        text=True,
        timeout=30,
    )
    require_inventory(read_discovery(result), {("sample", path)})
    assert {p.name: p.read_bytes() for p in project.iterdir()} == expected_project


def test_successful_process_with_invalid_discovery_is_rejected():
    result = subprocess.run(
        [sys.executable, "-c", """print('{"status": "ok"}')"""],
        env={},
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    with pytest.raises(AssertionError, match="Missing skills in discovery result"):
        read_discovery(result)


@pytest.mark.parametrize(
    ("command", "exit_code"),
    [
        ("git status", 0),
        ("git commit -n", 2),
        ("git checkout -b sample", 2),
        ("git push", 2),
    ],
)
def test_hook_events_in_disposable_profile(safe_tmp_path, profiles, command, exit_code):
    guard = REPO / "shared/git_guard.py"
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "cwd": str(safe_tmp_path),
        "tool_input": {"command": command},
    }
    result = subprocess.run(
        [sys.executable, "-I", str(guard)],
        input=json.dumps(payload),
        cwd=safe_tmp_path,
        env=profiles,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == exit_code, result.stderr
    assert bool(result.stderr) == bool(exit_code)
    assert not result.stdout
    assert not (Path(profiles["HOME"]) / ".claude").exists()
    assert not list(Path(profiles["CODEX_HOME"]).iterdir())


def collect(directory: Path, args: list[str]) -> Counter[str]:
    args = [arg for arg in args if arg != "-q"]
    output = subprocess.check_output(
        [
            sys.executable,
            "-m",
            "pytest",
            *args,
            "--collect-only",
            "--keep-duplicates",
            "-o",
            "addopts=",
            "-p",
            "no:cacheprovider",
            "-q",
        ],
        cwd=directory,
        text=True,
        timeout=120,
    )
    identities: Counter[str] = Counter()
    for line in output.splitlines():
        path, sep, node = line.partition("::")
        if sep and path.endswith(".py"):
            identities[f"{(directory / path).relative_to(REPO)}::{node}"] += 1
    assert identities, f"No tests collected from {directory}: {args}"
    return identities


def make_collection() -> Counter[str]:
    # The comparison may itself run under make, with inherited options or wrappers.
    make_env = {
        name: value
        for name, value in os.environ.items()
        if name
        not in {
            "MAKEFLAGS",
            "MFLAGS",
            "GNUMAKEFLAGS",
            "MAKEOVERRIDES",
            "MAKELEVEL",
            "MAKEFILES",
        }
    }
    recipe = subprocess.check_output(
        ["make", "--just-print", "--no-print-directory", "test"],
        cwd=REPO,
        env=make_env,
        text=True,
        timeout=30,
    )
    identities: Counter[str] = Counter()
    for line in recipe.replace("\\\n", "").splitlines():
        args = shlex.split(line)
        directory = REPO
        if args[:1] == ["cd"]:
            assert args[2] == "&&", line
            directory = (REPO / args[1]).resolve()
            assert directory.is_relative_to(REPO), line
            args = args[3:]
        assert args[:3] == ["python3", "-m", "pytest"], line
        identities.update(collect(directory, args[3:]))
    return identities


def independent_collection() -> Counter[str]:
    groups: dict[Path, list[str]] = {}
    fixture = REPO / "Skills/audit-and-progress/audit-loop/test/fixture"
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=REPO,
        text=True,
        timeout=30,
    )
    for path in sorted(
        REPO / p
        for p in paths.split("\0")
        if Path(p).match("test_*.py") or Path(p).match("*_test.py")
    ):
        if path.is_relative_to(fixture):
            continue
        directory = next(
            (p for p in path.parents if (p / "pytest.ini").is_file()), REPO
        )
        groups.setdefault(directory, []).append(str(path.relative_to(directory)))
    ignored = subprocess.check_output(
        [
            "git",
            "ls-files",
            "-z",
            "--others",
            "--ignored",
            "--exclude-standard",
            "--directory",
        ],
        cwd=REPO,
        text=True,
        timeout=30,
    )
    excluded = {fixture, *groups, *(REPO / p for p in ignored.split("\0") if p)}
    identities: Counter[str] = Counter()
    for directory, args in groups.items():
        if (directory / "pytest.ini").is_file():
            # Directory discovery applies python_files and testpaths to the suite.
            args = [
                f"--ignore={path.relative_to(directory)}"
                for path in sorted(excluded)
                if path != directory and path.is_relative_to(directory)
            ]
        identities.update(collect(directory, args))
    return identities


@pytest.mark.parametrize("layout", ["default", "python_files", "testpaths"])
def test_independent_collection_respects_pytest_configuration(
    safe_tmp_path, monkeypatch, layout
):
    suite = safe_tmp_path
    test_directory = suite
    if layout == "testpaths":
        suite = safe_tmp_path / "nested"
        test_directory = suite / "tests"
        test_directory.mkdir(parents=True)
        (suite / "test_excluded.py").write_text("def test_case():\n    pass\n")
    if layout != "default":
        settings = "[pytest]\npython_files = test_*.py\n"
        if layout == "testpaths":
            settings += "testpaths = tests\n"
        (suite / "pytest.ini").write_text(settings)
    filenames = ("test_present.py", "regression_test.py")
    for filename in filenames:
        (test_directory / filename).write_text("def test_case():\n    pass\n")
    paths = sorted(
        str(path.relative_to(safe_tmp_path)) for path in safe_tmp_path.rglob("*.py")
    )
    ignored = test_directory / "test_ignored.py"
    ignored.write_text("raise AssertionError('Do not collect ignored files')\n")
    monkeypatch.setattr(sys.modules[__name__], "REPO", safe_tmp_path)
    original_check_output = subprocess.check_output

    def check_output(command, **kwargs):
        if command[0] == "git":
            if "--ignored" in command:
                return str(ignored.relative_to(safe_tmp_path)) + "\0"
            return "\0".join(paths) + "\0"
        return original_check_output(command, **kwargs)

    monkeypatch.setattr(subprocess, "check_output", check_output)
    expected_names = filenames if layout == "default" else ("test_present.py",)
    assert independent_collection() == Counter(
        f"{(test_directory / name).relative_to(safe_tmp_path)}::test_case"
        for name in expected_names
    )


if __name__ == "__main__":
    expected = independent_collection()
    actual = make_collection()
    missing = sorted((expected - actual).elements())
    extra = sorted((actual - expected).elements())
    assert not (missing or extra), (
        f"Missing test identities: {missing}\nExtra test identities: {extra}"
    )
    print(
        f"Makefile and independent discovery collect the same {actual.total()} test identities."
    )
