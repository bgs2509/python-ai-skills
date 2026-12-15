"""W00 discovery controls and the optional Makefile collection comparison."""

import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MANIFEST = Path(__file__).with_name("skill_inventory_a47f2cb.txt")
ENTRY_PATH = re.compile(r"Skills/[^/]+/([^/]+)/SKILL\.md")
# Paths are part of the public inventory. A move requires one removal and one addition.
ADDED: set[tuple[str, str]] = set()
REMOVED: set[tuple[str, str]] = set()
RESOURCE = Path("Skills/python-development/testing/reference.md")


def inventory(paths: list[str]) -> list[tuple[str, str]]:
    return [(match[1], path) for path in paths if (match := ENTRY_PATH.fullmatch(path))]


def assert_inventory(
    actual: list[tuple[str, str]], expected: set[tuple[str, str]]
) -> None:
    names = Counter(name for name, _ in actual)
    duplicates = sorted(name for name, count in names.items() if count > 1)
    assert not duplicates, f"Duplicate skill names: {duplicates}"
    missing, extra = expected - set(actual), set(actual) - expected
    assert not (missing or extra), (
        f"Missing skills: {sorted(missing)}; extra skills: {sorted(extra)}"
    )


def test_tracked_inventory_matches_audited_release():
    baseline = {
        tuple(line.split("\t"))
        for line in MANIFEST.read_text().splitlines()
        if not line.startswith("#")
    }
    assert REMOVED <= baseline
    assert not ADDED & baseline
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "Skills"], cwd=REPO, text=True, timeout=30
    )
    expected = (baseline - REMOVED) | ADDED
    assert_inventory(inventory(tracked.split("\0")), expected)
    on_disk = inventory(
        [
            path.relative_to(REPO).as_posix()
            for path in REPO.glob("Skills/*/*/SKILL.md")
            if path.is_file()
        ]
    )
    try:
        assert_inventory(on_disk, expected)
    except AssertionError as error:
        raise AssertionError(f"Working tree skill inventory: {error}") from error


def test_same_count_skill_substitution_is_rejected():
    expected = {("sample", "Skills/topic/sample/SKILL.md")}
    replacement = inventory(["Skills/topic/substitute/SKILL.md"])
    assert len(replacement) == len(expected)
    with pytest.raises(
        AssertionError, match=r"Missing skills: .*sample.*extra skills: .*substitute"
    ):
        assert_inventory(replacement, expected)


@pytest.mark.parametrize(
    "change",
    [None, "Skills/topic/extra/SKILL.md", "Skills/moved/sample/SKILL.md"],
    ids=["missing", "extra", "renamed"],
)
def test_disk_inventory_rejects_changes_with_unchanged_index(
    safe_tmp_path, monkeypatch, change
):
    original = "Skills/topic/sample/SKILL.md"
    manifest = safe_tmp_path / "manifest.txt"
    manifest.write_text(f"sample\t{original}\n")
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
    with pytest.raises(AssertionError, match="Working tree skill inventory"):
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
        "CLAUDE_HOME": "home/.claude",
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
    assert_inventory(read_discovery(result), {("sample", path)})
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
    ("command", "exit_code"), [("git status", 0), ("git commit -n", 2)]
)
def test_hook_events_in_disposable_profile(safe_tmp_path, profiles, command, exit_code):
    hook = REPO / "claude-home/hooks/block-no-verify.sh"
    result = subprocess.run(
        ["bash", str(hook)],
        input=json.dumps({"tool_input": {"command": command}}),
        cwd=safe_tmp_path,
        env=profiles,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == exit_code, result.stderr
    journal = Path(profiles["CLAUDE_HOME"]) / "hook-stats/blocks.jsonl"
    if exit_code:
        assert "Refusing to bypass commit hooks" in result.stderr
        assert json.loads(journal.read_text())["command"] == command
    else:
        assert result.stderr == ""
        assert not journal.exists()


def test_legacy_installer_baseline_replaces_unmanaged_codex_instructions(
    safe_tmp_path, profiles
):
    # Characterize A01 until W01 changes the ownership policy.
    repo = fixture_path(safe_tmp_path, safe_tmp_path / "installer-source")
    installer = repo / "scripts/install-claude-symlinks.sh"
    installer.parent.mkdir(parents=True)
    shutil.copyfile(REPO / "scripts" / installer.name, installer)
    (repo / "claude-home").symlink_to(REPO / "claude-home", target_is_directory=True)
    sample = repo / "Skills/topic/sample/SKILL.md"
    sample.parent.mkdir(parents=True)
    sample.write_text("---\nname: sample\ndescription: Fixture skill.\n---\n")
    instructions = fixture_path(
        safe_tmp_path, Path(profiles["CODEX_HOME"]) / "AGENTS.md"
    )
    user_bytes = b"Unmanaged Codex instructions\n"
    instructions.write_bytes(user_bytes)
    instructions.chmod(0o600)
    assert not instructions.is_symlink()
    assert (instructions.read_bytes(), stat.S_IMODE(instructions.stat().st_mode)) == (
        user_bytes,
        0o600,
    )

    result = subprocess.run(
        ["bash", str(installer)],
        cwd=repo,
        env=profiles,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert instructions.readlink() == repo / "claude-home/CLAUDE.md"
    assert instructions.resolve(strict=True) == REPO / "claude-home/CLAUDE.md"
    assert instructions.read_bytes() != user_bytes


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
