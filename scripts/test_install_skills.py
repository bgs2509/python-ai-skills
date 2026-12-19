"""Portable skills installation in disposable client profiles."""

import json
import os
import py_compile
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import install_skills as installer
import test_skill_inventory
from skill_inventory import INSTRUCTIONS, Release, git
from test_skill_inventory import (
    LEGACY_INSTRUCTIONS,
    NEUTRAL_INSTRUCTIONS,
    commit_fixture,
    fixture_git,
    stale_cache,
)

REPO = Path(__file__).resolve().parents[1]
safe_tmp_path = test_skill_inventory.safe_tmp_path


@pytest.fixture
def install_checkout(safe_tmp_path):
    root = safe_tmp_path / "installer checkout"
    # Keep historical commit evidence while committing only the installer inputs
    # from the worktree under test, including staged source moves.
    fixture_git(
        safe_tmp_path,
        "clone",
        "--quiet",
        "--shared",
        "--no-checkout",
        "--template=",
        "--",
        str(REPO),
        str(root),
    )
    paths = [
        REPO / ".gitignore",
        REPO / "Makefile",
        REPO / "scripts/install_skills.py",
        REPO / "scripts/skill_inventory.py",
        REPO / NEUTRAL_INSTRUCTIONS,
        *REPO.glob("Skills/*/*/SKILL.md"),
    ]
    if (legacy := REPO / LEGACY_INSTRUCTIONS).is_file():
        paths.append(legacy)
    for path in paths:
        destination = root / path.relative_to(REPO)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination, follow_symlinks=False)
    commit_fixture(root)
    return root


def run_cli(
    checkout: Path, home: Path, *args: str | Path
) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            str(checkout / "scripts/install_skills.py"),
            *(str(arg) for arg in args),
        ],
        cwd=checkout,
        env={"PATH": os.defpath, "HOME": str(home)},
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_normal_install_preserves_user_instructions(safe_tmp_path, install_checkout):
    home = safe_tmp_path / "home with spaces"
    codex = home / ".codex"
    codex.mkdir(parents=True)
    instructions = codex / "AGENTS.md"
    instructions.write_bytes(b"User-owned instructions\n")
    instructions.chmod(0o600)
    before = instructions.lstat()

    result = subprocess.run(
        ["make", "install-symlinks"],
        cwd=install_checkout,
        env={
            "PATH": os.defpath,
            "HOME": str(home),
            "CODEX_HOME": str(codex),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert not instructions.is_symlink(), result.stdout + result.stderr
    assert instructions.read_bytes() == b"User-owned instructions\n"
    after = instructions.lstat()
    assert (after.st_ino, after.st_mode, after.st_mtime_ns) == (
        before.st_ino,
        before.st_mode,
        before.st_mtime_ns,
    )
    assert result.returncode != 0
    assert str(instructions) in result.stderr
    assert set(home.iterdir()) == {codex}
    assert set(codex.iterdir()) == {instructions}


def test_existing_previous_root_must_be_a_verified_checkout(
    safe_tmp_path, install_checkout
):
    root = safe_tmp_path / "unrelated checkout"
    foreign = root / "Skills/python-development/testing"
    foreign.mkdir(parents=True)
    marker = foreign / "SKILL.md"
    marker.write_bytes(b"Unrelated user skill\n")
    home = safe_tmp_path / "home"
    skills = home / ".codex/skills"
    skills.mkdir(parents=True)
    link = skills / "testing"
    link.symlink_to(foreign, target_is_directory=True)
    revision = fixture_git(install_checkout, "rev-parse", "HEAD")

    result = run_cli(
        install_checkout,
        home,
        "apply",
        "--previous-root",
        root,
        "--previous-revision",
        revision,
    )

    assert link.readlink() == foreign, result.stdout + result.stderr
    assert marker.read_bytes() == b"Unrelated user skill\n"
    assert result.returncode != 0
    assert str(root) in result.stderr
    assert set((home / ".codex").iterdir()) == {skills}


def links(profile: Path) -> dict[str, str]:
    candidates = [profile / "AGENTS.md", *(profile / "skills").glob("*")]
    return {
        str(path.relative_to(profile)): os.readlink(path)
        for path in candidates
        if path.is_symlink()
    }


def expected_links(source: Release) -> dict[str, str]:
    return {name: source.target(name) for name in source.entries}


def snapshot(root: Path) -> dict[str, tuple]:
    result = {}
    for path in root.rglob("*"):
        info = path.lstat()
        data = os.readlink(path) if path.is_symlink() else None
        if stat.S_ISREG(info.st_mode):
            data = path.read_bytes()
        result[str(path.relative_to(root))] = (
            info.st_ino,
            info.st_mode,
            info.st_mtime_ns,
            data,
        )
    return result


def public_catalog(checkout: Path) -> dict[str, str]:
    result = {"AGENTS.md": str(checkout / NEUTRAL_INSTRUCTIONS)}
    for name, path in test_skill_inventory.audited_inventory():
        result[f"skills/{name}"] = str((checkout / path).parent)
    return result


def test_clean_codex_preview_apply_and_repeat(safe_tmp_path, install_checkout):
    home = safe_tmp_path / "home with spaces"
    home.mkdir()
    codex = home / ".codex"
    expected = public_catalog(install_checkout)
    preview = run_cli(install_checkout, home, "preview")
    assert preview.returncode == 0, preview.stderr
    plan = json.loads(preview.stdout)
    assert not list(home.iterdir())
    assert plan["source"]["revision"] == fixture_git(
        install_checkout, "rev-parse", "HEAD"
    )
    assert plan["profiles"] == [str(codex)]
    assert {
        op["relative"]: op["desired_target"]
        for op in plan["operations"]
        if op["action"] == "create"
    } == expected

    installed = run_cli(install_checkout, home, "apply")
    assert installed.returncode == 0, installed.stderr
    assert links(codex) == expected
    assert set(home.iterdir()) == {codex}
    before = snapshot(home)
    repeated = run_cli(install_checkout, home, "apply")
    assert repeated.returncode == 0, repeated.stderr
    assert "Applied 0 destination changes" in repeated.stdout
    assert snapshot(home) == before
    assert not list(install_checkout.rglob("*.pyc"))


def imported_fixture_version(directory: Path, home: Path) -> str:
    imported = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            "import fixture_version; print(fixture_version.VALUE)",
        ],
        cwd=directory,
        env={"PATH": os.defpath, "HOME": str(home)},
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    return imported.stdout.strip()


@pytest.mark.parametrize("cached", [False, True])
def test_upgrade_requires_source_without_stale_skill_bytecode(
    safe_tmp_path, install_checkout, cached
):
    home = safe_tmp_path / "home"
    old = safe_tmp_path / "previous checkout"
    fixture_git(
        safe_tmp_path,
        "clone",
        "--quiet",
        "--template=",
        str(install_checkout),
        str(old),
    )
    installed = run_cli(old, home, "apply")
    assert installed.returncode == 0, installed.stderr
    before = snapshot(home)
    version = install_checkout / "Skills/python-development/testing/fixture_version.py"
    version.write_bytes(b"VALUE = 'v2'\n")
    commit_fixture(install_checkout)
    if not cached:
        assert run_cli(install_checkout, home, "preview").returncode == 0
        installed = run_cli(install_checkout, home, "apply")
        assert installed.returncode == 0, installed.stderr
        skill = home / ".codex/skills/testing"
        assert skill.readlink() == version.parent
        assert imported_fixture_version(skill, home) == "v2"
        return

    cache = stale_cache(version, b"VALUE = 'v1'\n")
    cache_relative = str(cache.relative_to(install_checkout))
    assert (
        fixture_git(install_checkout, "check-ignore", "--", cache_relative)
        == cache_relative
    )
    assert imported_fixture_version(version.parent, home) == "v1"
    unchanged = snapshot(version.parent)

    for action in ("preview", "apply"):
        result = run_cli(install_checkout, home, action)
        assert result.returncode == 1, result.stderr
        assert str(cache) in result.stderr
        assert snapshot(home) == before
    assert snapshot(version.parent) == unchanged


@pytest.mark.parametrize("kind", ["cache", "package", "package-bytecode"])
def test_installer_bootstraps_from_inventory_source(
    safe_tmp_path, install_checkout, kind
):
    home = safe_tmp_path / "home"
    installed = run_cli(install_checkout, home, "apply")
    assert installed.returncode == 0, installed.stderr
    before = snapshot(home)
    module = install_checkout / "scripts/skill_inventory.py"
    obsolete = b"raise RuntimeError('obsolete fixture inventory ran')\n"
    if kind == "cache":
        conflicting_file = stale_cache(module, obsolete.ljust(module.stat().st_size))
    else:
        conflicting_file = module.with_suffix("") / "__init__.py"
        conflicting_file.parent.mkdir()
        conflicting_file.write_bytes(obsolete)
        if kind == "package-bytecode":
            bytecode = conflicting_file.with_suffix(".pyc")
            py_compile.compile(str(conflicting_file), str(bytecode), doraise=True)
            conflicting_file.unlink()
            conflicting_file = bytecode

    result = run_cli(install_checkout, home, "preview")
    assert result.returncode == 1, result.stderr
    assert str(conflicting_file) in result.stderr
    assert "obsolete fixture inventory ran" not in result.stderr
    assert snapshot(home) == before
    result = run_cli(install_checkout, home, "recover")
    assert result.returncode == 0, result.stderr
    assert snapshot(home) == before
    result = run_cli(install_checkout, home, "rollback")
    assert result.returncode == 0, result.stderr
    assert links(home / ".codex") == {}
    assert conflicting_file.is_file()


def test_dirty_release_blocks_preview_and_apply_but_allows_rollback(
    safe_tmp_path, install_checkout
):
    home = safe_tmp_path / "home"
    home.mkdir()
    resource = install_checkout / "Skills/python-development/testing/reference.md"
    resource.write_text("Fixture release resource\n")
    commit_fixture(install_checkout)
    installed = run_cli(install_checkout, home, "apply")
    assert installed.returncode == 0, installed.stderr
    before = snapshot(home)
    resource.unlink()

    for command in ("preview", "apply"):
        result = run_cli(install_checkout, home, command)
        assert result.returncode == 1, result.stderr
        assert str(resource) in result.stderr
        assert snapshot(home) == before

    result = run_cli(install_checkout, home, "recover")
    assert result.returncode == 0, result.stderr
    assert snapshot(home) == before
    result = run_cli(install_checkout, home, "rollback")
    assert result.returncode == 0, result.stderr
    assert links(home / ".codex") == {}


def test_pi_is_explicit_and_unselected_profiles_are_untouched(
    safe_tmp_path, install_checkout
):
    home = safe_tmp_path / "home"
    codex = home / ".codex"
    pi = home / ".pi/agent"
    for folder in (home / ".claude", home / ".git-template", home / ".config", pi):
        folder.mkdir(parents=True)
        (folder / "user-file").write_bytes(b"fixture user data\n")
    before = snapshot(home)
    result = run_cli(install_checkout, home, "apply")
    assert result.returncode == 0, result.stderr
    assert {
        name: value
        for name, value in snapshot(home).items()
        if not name.startswith(".codex")
    } == before

    result = run_cli(install_checkout, home, "apply", "--pi-home", pi)
    assert result.returncode == 0, result.stderr
    assert links(codex) == links(pi) == public_catalog(install_checkout)
    result = run_cli(install_checkout, home, "rollback", "--pi-home", pi)
    assert result.returncode == 0, result.stderr
    assert links(codex) == public_catalog(install_checkout)
    assert links(pi) == {}
    assert (pi / "user-file").read_bytes() == b"fixture user data\n"


def test_preflight_reports_both_foreign_file_and_directory(
    safe_tmp_path, install_checkout
):
    home = safe_tmp_path / "home"
    codex = home / ".codex"
    third_party = codex / "skills/testing"
    third_party.mkdir(parents=True)
    (third_party / "user-file").write_bytes(b"directory owner data")
    instructions = codex / "AGENTS.md"
    instructions.write_bytes(b"local instructions")
    instructions.chmod(0o640)
    before = snapshot(home)
    result = run_cli(install_checkout, home, "apply")
    assert result.returncode != 0
    assert str(instructions) in result.stderr
    assert str(third_party) in result.stderr
    assert snapshot(home) == before


@pytest.mark.parametrize(
    "kind", ["dangling-parent", "shared-skills", "same", "nested", "external-parent"]
)
def test_aliased_or_unresolved_profile_paths_cause_no_writes(
    safe_tmp_path, install_checkout, kind
):
    home = safe_tmp_path / "home"
    codex = home / ".codex"
    pi = home / "pi"
    outside = safe_tmp_path / "outside"
    codex.mkdir(parents=True)
    outside.mkdir()
    if kind == "same":
        pi = codex
    elif kind == "nested":
        pi = codex / "nested"
    elif kind == "shared-skills":
        (codex / "skills").mkdir()
        pi.mkdir()
        (pi / "skills").symlink_to(codex / "skills", target_is_directory=True)
    elif kind == "external-parent":
        (codex / "skills").symlink_to(outside, target_is_directory=True)
    else:
        (codex / "skills").symlink_to(outside / "missing", target_is_directory=True)
    before = snapshot(safe_tmp_path)
    result = run_cli(install_checkout, home, "apply", "--pi-home", pi)
    assert result.returncode != 0
    assert str(codex) in result.stderr or str(pi) in result.stderr
    assert snapshot(safe_tmp_path) == before


def test_verified_legacy_root_migrates_and_restores_exact_links(
    safe_tmp_path, install_checkout
):
    home = safe_tmp_path / "home"
    roots = (home / ".codex", home / "pi")
    old_target = install_checkout / "_testing"
    for root in roots:
        (root / "skills").mkdir(parents=True)
        (root / "skills/_testing").symlink_to(old_target, target_is_directory=True)
        (root / "AGENTS.md").symlink_to(install_checkout / LEGACY_INSTRUCTIONS)
    before = [links(root) for root in roots]
    revision = git(REPO, "rev-parse", "9618b21").strip()
    selected = ("--pi-home", roots[1])
    legacy = ("--previous-root", install_checkout, "--previous-revision", revision)

    result = run_cli(install_checkout, home, "apply", *selected, *legacy)
    assert result.returncode == 0, result.stderr
    assert [links(root) for root in roots] == [public_catalog(install_checkout)] * 2
    before_repeat = snapshot(home)
    repeated = run_cli(install_checkout, home, "apply", *selected)
    assert repeated.returncode == 0, repeated.stderr
    assert snapshot(home) == before_repeat

    result = run_cli(install_checkout, home, "rollback", *selected)
    assert result.returncode == 0, result.stderr
    assert [links(root) for root in roots] == before


@pytest.mark.parametrize("with_proof", [False, True])
def test_legacy_instruction_requires_matching_release(
    safe_tmp_path, install_checkout, with_proof
):
    home = safe_tmp_path / "home"
    pi = home / "pi"
    pi.mkdir(parents=True)
    instructions = pi / "AGENTS.md"
    instructions.symlink_to(install_checkout / LEGACY_INSTRUCTIONS)
    options = ["--pi-home", pi]
    if with_proof:
        revision = fixture_git(install_checkout, "rev-parse", "HEAD")
        options.extend(
            ["--previous-root", install_checkout, "--previous-revision", revision]
        )
    before = snapshot(home)

    result = run_cli(install_checkout, home, "apply", *options)
    assert result.returncode == 1
    assert "Unmanaged or ambiguous destinations" in result.stderr
    assert str(instructions) in result.stderr
    assert snapshot(home) == before


def test_missing_previous_root_proves_only_its_exact_dangling_link(
    safe_tmp_path, install_checkout
):
    home = safe_tmp_path / "home"
    codex = home / ".codex"
    (codex / "skills").mkdir(parents=True)
    missing = safe_tmp_path / "missing previous root"
    managed = codex / "skills/_testing"
    managed.symlink_to(missing / "_testing", target_is_directory=True)
    instructions = codex / "AGENTS.md"
    instructions.symlink_to(missing / LEGACY_INSTRUCTIONS)
    foreign = codex / "skills/testing"
    foreign.symlink_to(
        safe_tmp_path / "another checkout" / "testing", target_is_directory=True
    )
    revision = git(REPO, "rev-parse", "9618b21").strip()
    options = ("--previous-root", missing, "--previous-revision", revision)

    result = run_cli(install_checkout, home, "preview", *options)
    assert result.returncode != 0
    operations = {op["relative"]: op for op in json.loads(result.stdout)["operations"]}
    assert operations["skills/_testing"]["action"] == "retire"
    assert (
        operations["skills/_testing"]["ownership"]["type"]
        == "verified-previous-release"
    )
    assert operations["AGENTS.md"]["action"] == "replace"
    assert operations["AGENTS.md"]["ownership"]["managed_source"] == LEGACY_INSTRUCTIONS
    assert operations["skills/testing"]["action"] == "conflict"
    assert str(foreign) in result.stderr
    before = snapshot(home)
    assert run_cli(install_checkout, home, "apply", *options).returncode != 0
    assert snapshot(home) == before

    foreign.unlink()
    result = run_cli(install_checkout, home, "apply", *options)
    assert result.returncode == 0, result.stderr
    assert not managed.is_symlink()
    result = run_cli(install_checkout, home, "rollback")
    assert result.returncode == 0, result.stderr
    assert managed.readlink() == missing / "_testing"
    assert not managed.exists()
    assert instructions.readlink() == missing / LEGACY_INSTRUCTIONS
    assert not instructions.exists()


@pytest.mark.parametrize(
    "kind", ["valid", "dangling", "directory", "foreign", "relocated"]
)
def test_retired_destinations(safe_tmp_path, install_checkout, kind):
    revision = "1b8226b4c49163da1f75f3a7145771d3af66919e"
    previous = safe_tmp_path / "previous checkout"
    home = safe_tmp_path / "home"
    profiles = (home / ".codex", home / "pi")
    selected = ("--pi-home", profiles[1])
    old = installer.release(install_checkout, previous, revision, historical=True)
    retired = {
        key
        for key, path in old.entries.items()
        if path.startswith("Skills/grace/") or key == "skills/docworkflow"
    }
    assert len(retired) == 15
    expected = public_catalog(install_checkout)
    added = {
        "skills/session-mode",
        "skills/v-prepare-interview",
        "skills/v-prepare-behavioral",
        "skills/v-validate-preparation",
    }
    assert set(expected) == (old.entries.keys() - retired) | added
    assert len(expected) == 61  # Includes AGENTS.md.

    def populate(path):
        fixture_git(
            safe_tmp_path,
            "clone",
            "--shared",
            "--no-checkout",
            "--template=",
            "--",
            str(REPO),
            str(path),
        )
        fixture_git(
            path,
            "restore",
            "--source",
            revision,
            "--worktree",
            "--",
            LEGACY_INSTRUCTIONS,
            *(
                f"{v}/SKILL.md"
                for k, v in old.entries.items()
                if k.startswith("skills/")
            ),
        )

    if kind != "dangling":
        populate(previous)
    other = safe_tmp_path / "other checkout"
    if kind == "foreign":
        populate(other)
    for profile in profiles:
        (profile / "skills").mkdir(parents=True)
        for key, relative in old.entries.items():
            path = profile / key
            if key in retired and kind == "directory":
                path.mkdir()
                (path / "local.md").write_text("Owned by user")
            else:
                root = other if key in retired and kind == "foreign" else previous
                path.symlink_to(root / relative)
                assert path.exists() == (kind != "dangling")
    if kind == "relocated":
        previous.rename(other)
    before = [links(p) for p in profiles]
    original = snapshot(home)
    proof = ("--previous-root", previous, "--previous-revision", revision)
    options = (*selected, *proof)
    preview = run_cli(install_checkout, home, "preview", *options)
    ops = [
        op
        for op in json.loads(preview.stdout)["operations"]
        if op["relative"] in retired
    ]
    assert snapshot(home) == original
    assert {op["destination"] for op in ops} == {
        str(p / k) for p in profiles for k in retired
    }
    if kind in {"directory", "foreign"}:
        assert preview.returncode != 0
        assert all(op["action"] == "conflict" for op in ops)
        assert run_cli(install_checkout, home, "apply", *options).returncode != 0
        assert snapshot(home) == original
        return
    assert preview.returncode == 0, preview.stderr
    assert all(
        op["action"] == "retire"
        and op["ownership"]["release_revision"] == revision
        and op["ownership"]["managed_source"] == old.entries[op["relative"]]
        for op in ops
    )
    result = run_cli(install_checkout, home, "apply", *options)
    assert result.returncode == 0, result.stderr
    for p in profiles:
        assert links(p) == expected
        assert all((p / key).exists() for key in expected)
        assert all(not os.path.lexists(p / key) for key in retired)
    installed = snapshot(home)
    assert run_cli(install_checkout, home, "apply", *selected).returncode == 0
    assert snapshot(home) == installed
    result = run_cli(install_checkout, home, "rollback", *selected)
    assert result.returncode == 0, result.stderr
    assert [links(p) for p in profiles] == before
    if kind == "relocated":
        other.rename(previous)
    assert all(
        (p / key).exists() == (kind != "dangling")
        for p in profiles
        for key in old.entries
    )


def make_release(
    root: Path, revision: str, *names: str, instructions_path: str = INSTRUCTIONS
) -> Release:
    entries = {"AGENTS.md": instructions_path}
    instructions = root / instructions_path
    instructions.parent.mkdir(parents=True, exist_ok=True)
    instructions.write_text("Fixture instructions\n")
    for name in names:
        dest, relative = f"skills/{name}", f"Skills/topic/{name}"
        entries[dest] = relative
        path = root / relative / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"---\nname: {name}\ndescription: Fixture skill.\n---\n")
    return Release(root, revision * 40, entries)


@pytest.fixture
def upgrade(safe_tmp_path):
    old = make_release(
        safe_tmp_path / "old checkout",
        "a",
        "common",
        "retired",
        instructions_path=LEGACY_INSTRUCTIONS,
    )
    new = make_release(safe_tmp_path / "new checkout", "b", "common", "added")
    roots = (safe_tmp_path / "codex home", safe_tmp_path / "pi home")
    installer.install(roots, old, None)
    return roots, old, new


def assert_release(roots: tuple[Path, ...], source: Release) -> None:
    for root in roots:
        assert links(root) == expected_links(source)


@pytest.mark.parametrize(
    ("relative", "edit"),
    [
        ("skills/common", "same-target"),
        ("skills/retired", "same-target"),
        ("skills/added", "unreceipted"),
        ("skills/common", "missing"),
    ],
)
def test_previous_release_cannot_override_a_private_receipt(upgrade, relative, edit):
    roots, old, new = upgrade
    previous = make_release(
        old.root,
        "c",
        "common",
        "retired",
        "added",
        instructions_path=LEGACY_INSTRUCTIONS,
    )
    destination = roots[0] / relative
    if edit == "same-target":
        original = destination.lstat().st_ino
        destination.rename(roots[0] / "displaced-user-link")
    if edit != "missing":
        destination.symlink_to(previous.target(relative))
    else:
        destination.unlink()
    if edit == "same-target":
        assert destination.lstat().st_ino != original
    before = [snapshot(root) for root in roots]

    with pytest.raises(ValueError, match=str(destination)):
        installer.install(roots, new, previous)
    assert [snapshot(root) for root in roots] == before


def test_previous_release_applies_only_to_the_profile_without_receipt(safe_tmp_path):
    old = make_release(safe_tmp_path / "previous checkout", "a", "common", "retired")
    new = make_release(safe_tmp_path / "current checkout", "b", "common", "added")
    codex = safe_tmp_path / "codex"
    pi = safe_tmp_path / "pi"
    installer.install((codex,), old, None)
    (pi / "skills").mkdir(parents=True)
    for relative, link in expected_links(old).items():
        (pi / relative).symlink_to(link)

    with installer.profiles((codex, pi), new.root) as selected:
        plan, _ = installer.change_set(selected, new, old)
    assert {
        op["profile"]: op["ownership"]["type"]
        for op in plan["operations"]
        if op["relative"] == "skills/retired"
    } == {str(codex): "private-receipt", str(pi): "verified-previous-release"}
    assert installer.install((codex, pi), new, old) == 8
    assert_release((codex, pi), new)


def test_previous_receipt_round_trip_changes_only_instructions(safe_tmp_path):
    root = safe_tmp_path / "checkout"
    legacy = make_release(root, "a", "sample", instructions_path=LEGACY_INSTRUCTIONS)
    current = make_release(root, "b", "sample", instructions_path=NEUTRAL_INSTRUCTIONS)
    roots = (safe_tmp_path / "codex home", safe_tmp_path / "pi home")
    assert installer.install(roots, legacy, None) == 4
    assert_release(roots, legacy)
    prior_inodes = [(profile / "AGENTS.md").lstat().st_ino for profile in roots]

    assert installer.install(roots, current, None) == 2
    assert_release(roots, current)
    assert installer.install(roots, current, None) == 0
    assert installer.rollback(roots, root) == 2
    assert_release(roots, legacy)
    assert [(profile / "AGENTS.md").lstat().st_ino for profile in roots] == prior_inodes
    assert installer.install(roots, current, None) == 2
    assert_release(roots, current)


def test_relocated_checkout_requires_previous_root_evidence(safe_tmp_path):
    prior = make_release(safe_tmp_path / "original checkout", "a", "sample")
    target = safe_tmp_path / "renamed checkout"
    prior.root.rename(target)
    current = Release(target, prior.revision, prior.entries)
    roots = (safe_tmp_path / "codex",)
    (roots[0] / "skills").mkdir(parents=True)
    for relative, link in expected_links(prior).items():
        (roots[0] / relative).symlink_to(link)
    before = snapshot(roots[0])

    with pytest.raises(ValueError, match="Unmanaged or ambiguous"):
        installer.install(roots, current, None)
    assert snapshot(roots[0]) == before
    assert installer.install(roots, current, prior) == len(current.entries)
    assert_release(roots, current)


def test_no_change_legacy_adoption_records_a_private_receipt(safe_tmp_path):
    old = make_release(safe_tmp_path / "old checkout", "a", "sample")
    roots = (safe_tmp_path / "codex",)
    (roots[0] / "skills").mkdir(parents=True)
    for relative, link in expected_links(old).items():
        (roots[0] / relative).symlink_to(link)
    assert installer.install(roots, old, old) == 0
    state = roots[0] / installer.STATE
    assert stat.S_IMODE(state.stat().st_mode) == 0o700
    records = list(state.rglob("*.json"))
    assert records
    assert all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in records)
    before = snapshot(roots[0])
    assert installer.install(roots, old, None) == 0
    assert snapshot(roots[0]) == before
    new = make_release(safe_tmp_path / "new checkout", "b", "sample")
    assert installer.install(roots, new, None) == len(new.entries)
    assert_release(roots, new)


class InterruptedInstall(BaseException):
    """Stop at a filesystem mutation while leaving durable state in place."""


def interrupt_after(monkeypatch, function: str, position: int) -> None:
    original = getattr(installer, function)
    remaining = position

    def interrupt(*args, **kwargs):
        nonlocal remaining
        result = original(*args, **kwargs)
        remaining -= 1
        if remaining == 0:
            raise InterruptedInstall
        return result

    monkeypatch.setattr(installer, function, interrupt)


@pytest.mark.parametrize("cut", range(1, 13))
def test_restart_after_each_apply_move(upgrade, monkeypatch, cut):
    roots, old, new = upgrade
    with monkeypatch.context() as fault:
        interrupt_after(fault, "move", cut)
        with pytest.raises(InterruptedInstall):
            installer.install(roots, new, None)

    with pytest.raises(ValueError, match="Pending installation"):
        installer.install(roots, new, None)
    with pytest.raises(ValueError, match="run recover"):
        installer.rollback(roots, new.root)
    assert installer.rollback(roots, new.root, pending_only=True) == 8
    assert_release(roots, old)
    assert installer.install(roots, new, None) == 8
    assert_release(roots, new)
    assert installer.install(roots, new, None) == 0


@pytest.mark.parametrize("cut", range(1, 7))
def test_restart_after_each_prepared_link(upgrade, monkeypatch, cut):
    roots, old, new = upgrade
    before = [links(root) for root in roots]
    with monkeypatch.context() as fault:
        interrupt_after(fault, "prepare", cut)
        with pytest.raises(InterruptedInstall):
            installer.install(roots, new, None)

    assert [links(root) for root in roots] == before
    assert installer.rollback(roots, new.root, pending_only=True) == 0
    assert_release(roots, old)
    assert installer.install(roots, new, None) == 8
    assert_release(roots, new)


def test_interrupted_enrollment_has_no_destination_writes(upgrade, monkeypatch):
    roots, old, new = upgrade
    with monkeypatch.context() as fault:
        interrupt_after(fault, "publish_head", 1)
        with pytest.raises(InterruptedInstall):
            installer.install(roots, new, None)

    assert_release(roots, old)
    assert installer.rollback(roots, new.root, pending_only=True) == 0
    assert installer.install(roots, new, None) == 8
    assert_release(roots, new)


def test_recover_before_first_head_preserves_previous_release(
    upgrade, monkeypatch, install_checkout
):
    roots, old, new = upgrade
    with monkeypatch.context() as fault:
        interrupt_after(fault, "update_phase", 1)
        with pytest.raises(InterruptedInstall):
            installer.install(roots, new, None)

    assert_release(roots, old)
    result = run_cli(
        install_checkout,
        roots[0].parent,
        "recover",
        "--codex-home",
        roots[0],
        "--pi-home",
        roots[1],
    )
    assert result.returncode == 0, result.stderr
    assert_release(roots, old)
    assert installer.install(roots, new, None) == 8
    assert_release(roots, new)


@pytest.mark.parametrize("cut", range(1, 13))
def test_restart_after_each_rollback_move(upgrade, monkeypatch, cut):
    roots, old, new = upgrade
    assert installer.install(roots, new, None) == 8
    with monkeypatch.context() as fault:
        interrupt_after(fault, "move", cut)
        with pytest.raises(InterruptedInstall):
            installer.rollback(roots, new.root)

    assert installer.rollback(roots, new.root, pending_only=True) == 8
    assert_release(roots, old)
    assert installer.rollback(roots, new.root) == 0
    assert installer.install(roots, new, None) == 8
    assert_release(roots, new)


def test_destination_created_after_preflight_survives(safe_tmp_path, monkeypatch):
    source = make_release(safe_tmp_path / "source", "a", "sample")
    roots = (safe_tmp_path / "codex",)
    destination = roots[0] / "AGENTS.md"
    lock_roots = installer.lock_roots

    def create_after_lock(directories):
        lock_roots(directories)
        destination.write_bytes(b"intervening user content")

    monkeypatch.setattr(installer, "lock_roots", create_after_lock)
    with pytest.raises(ValueError, match=str(destination)):
        installer.install(roots, source, None)
    assert destination.read_bytes() == b"intervening user content"
    assert not (roots[0] / installer.STATE).exists()
    assert list((roots[0] / "skills").iterdir()) == []


def test_idempotent_apply_rechecks_under_its_profile_lock(safe_tmp_path, monkeypatch):
    source = make_release(safe_tmp_path / "source", "a", "sample")
    roots = (safe_tmp_path / "codex",)
    installer.install(roots, source, None)
    destination = roots[0] / "AGENTS.md"
    lock_roots = installer.lock_roots

    def edit_after_lock(directories):
        lock_roots(directories)
        destination.unlink()
        destination.write_bytes(b"edited after preflight")

    monkeypatch.setattr(installer, "lock_roots", edit_after_lock)
    with pytest.raises(ValueError, match=str(destination)):
        installer.install(roots, source, None)
    assert destination.read_bytes() == b"edited after preflight"


def test_destination_created_just_before_publication_survives(
    safe_tmp_path, monkeypatch
):
    source = make_release(safe_tmp_path / "source", "a", "sample")
    roots = (safe_tmp_path / "codex",)
    dest = roots[0] / "AGENTS.md"
    move = installer.move

    def create_before_publish(source_fd, source_name, dest_fd, dest_name):
        if dest_name == "AGENTS.md":
            dest.write_bytes(b"written after replacement preparation")
        move(source_fd, source_name, dest_fd, dest_name)

    with monkeypatch.context() as race:
        race.setattr(installer, "move", create_before_publish)
        with pytest.raises(ValueError, match=str(dest)):
            installer.install(roots, source, None)
    assert dest.read_bytes() == b"written after replacement preparation"
    with pytest.raises(ValueError, match="Rollback pending"):
        installer.rollback(roots, source.root, pending_only=True)
    assert dest.read_bytes() == b"written after replacement preparation"


def test_replacement_race_restores_an_intervening_file(upgrade, monkeypatch):
    roots, old, new = upgrade
    dest = roots[0] / "AGENTS.md"
    displaced = roots[0] / "operator-moved-instructions"
    move = installer.move
    intervening_inode = None

    def change_before_capture(source_fd, source_name, dest_fd, dest_name):
        nonlocal intervening_inode
        if source_name == "AGENTS.md" and intervening_inode is None:
            dest.rename(displaced)
            dest.write_bytes(b"intervening instructions")
            intervening_inode = dest.stat().st_ino
        move(source_fd, source_name, dest_fd, dest_name)

    with monkeypatch.context() as race:
        race.setattr(installer, "move", change_before_capture)
        with pytest.raises(ValueError, match="Intervening entry restored"):
            installer.install(roots, new, None)
    assert dest.stat().st_ino == intervening_inode
    assert dest.read_bytes() == b"intervening instructions"
    assert displaced.readlink() == Path(old.target("AGENTS.md"))
    with pytest.raises(ValueError, match="Rollback pending"):
        installer.rollback(roots, new.root, pending_only=True)
    assert dest.stat().st_ino == intervening_inode


@pytest.mark.parametrize("edit", ["file", "missing", "same-target"])
def test_rollback_preserves_operator_edit(upgrade, edit):
    roots, old, new = upgrade
    assert installer.install(roots, new, None) == 8
    dest = roots[0] / "skills/common"
    dest.unlink()
    if edit == "file":
        dest.write_bytes(b"operator changed this destination")
    elif edit == "same-target":
        dest.symlink_to(new.target("skills/common"))
    before = snapshot(dest.parent).get(dest.name)

    with pytest.raises(ValueError, match=str(dest)):
        installer.rollback(roots, new.root)
    assert snapshot(dest.parent).get(dest.name) == before
    assert links(roots[1]) == expected_links(old)
    assert links(roots[0]) == {
        **{
            relative: target
            for relative, target in expected_links(old).items()
            if relative != "skills/common"
        },
        **(
            {"skills/common": new.target("skills/common")}
            if edit == "same-target"
            else {}
        ),
    }


@pytest.mark.parametrize("interrupted", [False, True])
def test_reversal_preserves_published_link_mtime_change(
    upgrade, monkeypatch, interrupted
):
    roots, _, new = upgrade
    if interrupted:
        with monkeypatch.context() as fault:
            interrupt_after(fault, "publish", 1)
            with pytest.raises(InterruptedInstall):
                installer.install(roots, new, None)
    else:
        assert installer.install(roots, new, None) == 8
    dest = roots[0] / "AGENTS.md"
    edited = 123123123
    os.utime(dest, ns=(edited, edited), follow_symlinks=False)
    assert dest.lstat().st_mtime_ns == edited

    with pytest.raises(ValueError, match=str(dest)):
        installer.rollback(roots, new.root, pending_only=interrupted)
    assert dest.lstat().st_atime_ns == edited
    assert dest.readlink() == Path(new.target("AGENTS.md"))
    assert dest.lstat().st_mtime_ns == edited


def test_rollback_publish_race_leaves_intervening_file(upgrade, monkeypatch):
    roots, _, new = upgrade
    assert installer.install(roots, new, None) == 8
    dest = roots[0] / "skills/common"
    move = installer.move

    def create_before_restore(source_fd, source_name, dest_fd, dest_name):
        if (
            dest_name == "common"
            and source_name.startswith("old-")
            and (os.fstat(dest_fd).st_ino == dest.parent.stat().st_ino)
        ):
            dest.write_bytes(b"written while restoring")
        move(source_fd, source_name, dest_fd, dest_name)

    with monkeypatch.context() as race:
        race.setattr(installer, "move", create_before_restore)
        with pytest.raises(ValueError, match=str(dest)):
            installer.rollback(roots, new.root)
    assert dest.read_bytes() == b"written while restoring"
    with pytest.raises(ValueError, match="Rollback pending"):
        installer.rollback(roots, new.root, pending_only=True)
    assert dest.read_bytes() == b"written while restoring"


def test_corrupt_record_cannot_add_a_rollback_destination(upgrade):
    roots, old, _ = upgrade
    root = roots[0]
    state = root / installer.STATE
    pointer = json.loads((state / installer.HEAD).read_text())
    journal = state / pointer["run"] / installer.JOURNAL
    record = json.loads(journal.read_text())
    record["changes"][0]["relative"] = "settings.json"
    record["changes"][0]["destination"] = str(root / "settings.json")
    journal.write_text(json.dumps(record))
    before = snapshot(root)

    with pytest.raises(ValueError, match="Invalid managed rollback destination"):
        installer.rollback(roots, old.root)
    assert snapshot(root) == before
    assert_release(roots, old)
