"""Tests for source_dirs.derive and the run.sh wiring."""

import json
from pathlib import Path

import pytest

from source_dirs import derive, main, mypy_selection, vulture_args

RUN_SH = Path(__file__).resolve().parent.parent / "lib" / "run.sh"


def make(root: Path, dirs=(), pyproject: str | None = None, pkgs=()):
    for d in dirs:
        (root / d).mkdir(parents=True, exist_ok=True)
    for d in pkgs:
        (root / d).mkdir(parents=True, exist_ok=True)
        (root / d / "__init__.py").write_text("")
    if pyproject is not None:
        (root / "pyproject.toml").write_text(pyproject)
    return root


def test_src_wins_over_config(tmp_path):
    make(tmp_path, ["src", "backend"], '[tool.mypy]\nfiles = ["backend"]\n')
    assert derive(tmp_path) == ["src"]


def test_mypy_files_taro_shape(tmp_path):
    dirs = ["backend", "telegram_bot", "scheduler", "shared"]
    make(
        tmp_path,
        dirs,
        '[tool.mypy]\nfiles = ["backend", "telegram_bot", "scheduler", "shared"]\n',
    )
    assert derive(tmp_path) == dirs


def test_coverage_run_source(tmp_path):
    make(tmp_path, ["app"], '[tool.coverage.run]\nsource = ["app"]\n')
    assert derive(tmp_path) == ["app"]


def test_interrogate_paths(tmp_path):
    make(tmp_path, ["pkg"], '[tool.interrogate]\npaths = ["pkg"]\n')
    assert derive(tmp_path) == ["pkg"]


def test_vulture_paths(tmp_path):
    make(tmp_path, ["pkg"], '[tool.vulture]\npaths = ["pkg"]\n')
    assert derive(tmp_path) == ["pkg"]


def test_missing_declared_dir_is_dropped(tmp_path):
    make(tmp_path, ["a"], '[tool.mypy]\nfiles = ["a", "gone"]\n')
    assert derive(tmp_path) == ["a"]


def test_all_declared_missing_tries_next_key(tmp_path):
    make(
        tmp_path,
        ["app"],
        '[tool.mypy]\nfiles = ["gone"]\n[tool.coverage.run]\nsource = ["app"]\n',
    )
    assert derive(tmp_path) == ["app"]


def test_declared_file_is_dropped(tmp_path):
    make(tmp_path, ["pkg"], '[tool.mypy]\nfiles = ["pkg/mod.py", "pkg"]\n')
    (tmp_path / "pkg" / "mod.py").write_text("")
    assert derive(tmp_path) == ["pkg"]


def test_mypy_files_comma_separated_string(tmp_path):
    make(tmp_path, ["backend", "shared"], '[tool.mypy]\nfiles = "backend, shared"\n')
    assert derive(tmp_path) == ["backend", "shared"]


def declare_mypy_files(root, paths):
    (root / "pyproject.toml").write_text(f"[tool.mypy]\nfiles = {json.dumps(paths)}\n")


def test_mypy_targets_resolve_recursive_mixed_globs(tmp_path):
    root = make(tmp_path, ["src/nested", "pkg"])
    for name in ("src/main.py", "src/nested/worker.py", "src/stubs.pyi", "pkg/mod.py"):
        (root / name).touch()
    declare_mypy_files(
        root,
        [
            "src/**/*.py",
            " src/*.pyi ",
            "./src/main.py",
            "src/*/*.py",
            "pkg",
            "pkg/*.py",
            "gone/*.py",
        ],
    )

    targets, problems = mypy_selection(root, ["src"], False)
    assert set(targets) == {
        "pkg",
        "src/main.py",
        "src/nested/worker.py",
        "src/stubs.pyi",
    }
    assert len(targets) == 4
    assert problems == []


def test_mypy_targets_keep_only_owned_arguments(tmp_path):
    root = make(tmp_path / "project", ["src/real"])
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "outside.py").touch()
    (root / "src/link").symlink_to(outside, target_is_directory=True)
    (root / "src/link.py").symlink_to(outside / "outside.py")
    for name in (
        "src/owned.py",
        "src/real/nested.py",
        "--option.py",
        "@args.py",
        "src/bad\nname.py",
    ):
        (root / name).touch()
    declare_mypy_files(
        root,
        [
            str(outside / "*.py"),
            "../outside/*.py",
            "--option.py",
            "@args.py",
            "*.py",
            "src/**/*.py",
            "src/*/*.py",
            "src/link/*.py",
            "src/link.py",
            str(root / "src/owned.py"),
        ],
    )

    targets, problems = mypy_selection(root, ["src"], False)
    assert targets == ["src/owned.py", "src/real/nested.py"]
    assert any("unsafe or out-of-project target" in issue for issue in problems)
    assert any("bad\\nname.py" in issue for issue in problems)


def test_mypy_unsafe_directory_uses_local_sources_and_retains_safe_subdirectory(
    tmp_path,
):
    root = make(tmp_path / "project", ["src/clean", "src/other"])
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "outside.py").touch()
    (root / "src/link").symlink_to(outside, target_is_directory=True)
    (root / "src/clean/mod.py").touch()
    (root / "src/other/mod.py").touch()
    (root / "src/unlisted.py").touch()
    declare_mypy_files(root, ["src", "src/clean", "src/other/*.py"])

    assert mypy_selection(root, ["src"], False) == (
        ["src/clean", "src/other/mod.py", "src/unlisted.py"],
        [],
    )


def test_explicit_mypy_file_remains_selected_with_configured_excludes(tmp_path):
    root = make(tmp_path, ["src"])
    (root / "src/excluded.py").touch()
    (root / "src/included.py").touch()
    (root / "pyproject.toml").write_text(
        '[tool.mypy]\nfiles = ["src", "src/excluded.py"]\nexclude = "excluded"\n'
    )

    assert mypy_selection(root, ["src"], False) == (["src", "src/excluded.py"], [])


@pytest.mark.parametrize("configured", [[], "", ["src/missing*.py"]])
def test_explicit_mypy_files_without_matches_do_not_use_fallback(tmp_path, configured):
    root = make(tmp_path, ["src"])
    (root / "src/main.py").touch()
    declare_mypy_files(root, configured)

    assert mypy_selection(root, ["src"], False) == ([], [])


def test_probe_skips_excluded_dirs(tmp_path):
    make(tmp_path, ["docs", "data"], pkgs=["bot", "tests", ".venv", "scripts"])
    assert derive(tmp_path) == ["bot"]


def test_probe_ignores_dirs_without_init(tmp_path):
    make(tmp_path, ["plain"], pkgs=["bot"])
    assert derive(tmp_path) == ["bot"]


def test_probe_ignores_unsafe_argument_names(tmp_path):
    make(tmp_path, pkgs=["--flag", "@argfile", "bad\nname", "bot"])
    assert derive(tmp_path) == ["bot"]


def test_nothing_returns_empty(tmp_path):
    assert derive(tmp_path) == []


def test_unparsable_pyproject_falls_through_to_probe(tmp_path):
    make(tmp_path, pyproject="[tool.mypy\nfiles = ", pkgs=["bot"])
    assert derive(tmp_path) == ["bot"]


def test_main_prints_nothing_when_empty(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main() == 0
    assert capsys.readouterr().out == ""


def test_main_prints_one_dir_per_line(tmp_path, monkeypatch, capsys):
    make(tmp_path, pkgs=["a", "b"])
    monkeypatch.chdir(tmp_path)
    assert main() == 0
    assert capsys.readouterr().out == "a\nb\n"


def test_vulture_args_without_config_keep_cli_threshold(tmp_path):
    assert vulture_args(tmp_path, ["src"]) == ["src", "--min-confidence", "80"]


def test_vulture_args_config_with_paths_reads_config_only(tmp_path):
    make(
        tmp_path,
        ["src"],
        '[tool.vulture]\npaths = ["src", "tests"]\nmin_confidence = 60\n',
    )
    assert vulture_args(tmp_path, ["src"]) == []


def test_vulture_args_config_without_paths_passes_dirs_no_threshold(tmp_path):
    make(tmp_path, ["src"], "[tool.vulture]\nmin_confidence = 60\n")
    assert vulture_args(tmp_path, ["src"]) == ["src"]


def test_main_vulture_mode_prints_args(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["--vulture", "a", "b"]) == 0
    assert capsys.readouterr().out == "a\nb\n--min-confidence\n80\n"


def test_run_sh_takes_vulture_args_from_helper():
    text = RUN_SH.read_text(encoding="utf-8")
    assert 'source_dirs.py" --vulture' in text
    assert "--min-confidence 80" not in text


@pytest.mark.parametrize(
    "literal",
    ["--cov=src", "radon cc src", "radon mi src", "vulture src", "interrogate src"],
)
def test_run_sh_has_no_hardcoded_src(literal):
    assert literal not in RUN_SH.read_text(encoding="utf-8")


def test_run_sh_calls_helper():
    assert "source_dirs.py" in RUN_SH.read_text(encoding="utf-8")


def test_run_sh_drops_nested_tests_paths():
    assert '"${d%%/*}" == tests' in RUN_SH.read_text(encoding="utf-8")


def test_run_sh_reports_helper_failure():
    assert "source_dirs.py failed" in RUN_SH.read_text(encoding="utf-8")
