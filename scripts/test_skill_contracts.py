"""Read-only contract checks with disposable sources and linked installations."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

import test_skill_inventory
from skill_contracts import validate_contracts

safe_tmp_path = test_skill_inventory.safe_tmp_path


@pytest.fixture
def skill(safe_tmp_path):
    def create(name, *, role="worker", callers=("user",), dependencies=(), **overrides):
        path = safe_tmp_path / "Skills" / "sample" / name
        path.mkdir(parents=True)
        dependencies = list(dependencies)
        links = ["[Procedure contract](contract.json)"]
        for edge in dependencies:
            if edge["kind"] == "invoke" or edge.get("skill"):
                target = f"../{edge['target']}/SKILL.md"
            else:
                target = edge["target"]
            kind = edge["kind"]
            label = {
                "invoke": "Invoke procedure: sample",
                "inline": "Inline procedure: sample",
            }.get(kind, "Resource")
            links.append(f"[{label}]({target})")
        (path / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: >\n  Handle shared context for {name}.\n---\n\n"
            + "\n".join(links)
            + "\n"
        )
        (path / "contract.json").write_text(
            json.dumps(
                {
                    "role": role,
                    "operation": "analysis",
                    "inputs": {
                        "subject": ["text", "The specific subject to investigate."]
                    },
                    "evidence": {"result": ["text", "Findings and their evidence."]},
                    "effects": {"read": "Inspect only the authorized inputs."},
                    "callers": callers,
                    "on_failure": "Return a hold with the missing evidence.",
                    "dependencies": dependencies,
                    **overrides,
                }
            )
        )
        return path

    return create


def test_shared_trigger_words_do_not_create_transition(safe_tmp_path, skill):
    skill("one")
    skill("two")
    report = validate_contracts(safe_tmp_path)
    assert sorted(report["skills"]) == ["one", "two"]
    assert report["edges"] == []


def test_required_paths_follow_installed_skill_links(safe_tmp_path, skill):
    path = skill("one", dependencies=[{"kind": "data", "target": "sample.md"}])
    (path / "sample.md").touch()
    profile = safe_tmp_path / "profile" / "skills"
    profile.mkdir(parents=True)
    (profile / "one").symlink_to(path, target_is_directory=True)
    report = validate_contracts(profile.parent)
    assert report["edges"] == [{"source": "one", "kind": "data", "target": "sample.md"}]
    (path / "sample.md").unlink()
    with pytest.raises(ValueError, match="Missing data reference"):
        validate_contracts(profile.parent)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("missing", "Missing skill contract"),
        ("duplicate", "Duplicate skill names"),
        ("malformed", "Invalid JSON"),
        ("duplicate-key", "Duplicate JSON key"),
        ("metadata", "description"),
        ("wrong-name", "does not match"),
        ("unlinked", "Missing entry link"),
    ],
)
def test_entry_metadata_errors(safe_tmp_path, skill, change, message):
    path = skill("one")
    entry = path / "SKILL.md"
    contract = path / "contract.json"
    if change == "missing":
        contract.unlink()
    elif change == "duplicate":
        duplicate = safe_tmp_path / "Skills" / "different" / "one"
        duplicate.parent.mkdir()
        duplicate.mkdir()
        (duplicate / entry.name).touch()
    elif change == "malformed":
        contract.write_text("invalid JSON")
    elif change == "duplicate-key":
        contract.write_text('{"role":"worker","role":"utility"}')
    elif change == "metadata":
        entry.write_text(entry.read_text().replace("description:", "not-description:"))
    elif change == "wrong-name":
        entry.write_text(entry.read_text().replace("name: one", "name: two"))
    else:
        entry.write_text(
            entry.read_text().replace("(contract.json)", "(elsewhere.json)")
        )
    with pytest.raises(ValueError, match=message):
        validate_contracts(safe_tmp_path)


@pytest.mark.parametrize(
    ("first", "second", "message"),
    [
        ({"aliases": ["other"]}, {}, "Ambiguous alias"),
        ({"aliases": ["alias"]}, {"aliases": ["alias"]}, "Ambiguous alias"),
        ({"callers": ["user", "nonexistent"]}, {}, "Unregistered caller"),
        (
            {"dependencies": [{"kind": "invoke", "target": "other"}]},
            {},
            "cannot invoke",
        ),
        (
            {
                "role": "orchestrator",
                "dependencies": [{"kind": "invoke", "target": "other"}],
            },
            {},
            "not a permitted caller",
        ),
        (
            {"dependencies": [{"kind": "executable", "target": "./absent.py"}]},
            {},
            "Missing executable",
        ),
    ],
)
def test_bad_dependencies(safe_tmp_path, skill, first, second, message):
    skill("one", **first)
    skill("other", **second)
    with pytest.raises(ValueError, match=message):
        validate_contracts(safe_tmp_path)


def test_cycle_includes_both_invocation_and_inline_procedure(safe_tmp_path, skill):
    skill(
        "one",
        role="orchestrator",
        callers=("user", "two"),
        dependencies=[
            {"kind": "invoke", "target": "two"},
        ],
    )
    skill(
        "two",
        callers=("user", "one"),
        dependencies=[
            {"kind": "inline", "target": "../one/SKILL.md"},
        ],
    )
    with pytest.raises(ValueError, match=r"Procedure cycle: one -> two -> one"):
        validate_contracts(safe_tmp_path)


def test_one_way_invocation_and_nonprocedural_return_link(safe_tmp_path, skill):
    skill(
        "one", role="orchestrator", dependencies=[{"kind": "invoke", "target": "two"}]
    )
    skill(
        "two",
        callers=("user", "one"),
        dependencies=[
            {"kind": "example", "target": "../one/SKILL.md"},
        ],
    )
    report = validate_contracts(safe_tmp_path)
    assert [edge["kind"] for edge in report["edges"]] == ["invoke", "example"]


def test_repository_contracts_cover_inventory():
    root = Path(__file__).resolve().parents[1]
    report = validate_contracts(root)
    assert set(report["skills"]) == {
        path.parent.name for path in root.glob("Skills/*/*/SKILL.md")
    }
    assert {edge["kind"] for edge in report["edges"]} >= {
        "invoke",
        "inline",
        "policy",
        "data",
        "example",
        "executable",
    }


@pytest.mark.parametrize("value", ["invalid: mapping", "true", "[value]", "null"])
def test_native_description_must_be_text(safe_tmp_path, skill, value):
    entry = skill("one") / "SKILL.md"
    entry.write_text(
        entry.read_text().replace(
            "description: >\n  Handle shared context for one.", f"description: {value}"
        )
    )
    with pytest.raises(ValueError, match="frontmatter|description"):
        validate_contracts(safe_tmp_path)


def test_undeclared_inline_step_is_rejected(safe_tmp_path, skill):
    skill("one")
    entry = skill("two") / "SKILL.md"
    entry.write_text(entry.read_text() + "\n[Inline procedure: one](../one/SKILL.md)\n")
    with pytest.raises(ValueError, match="Unregistered inline procedure"):
        validate_contracts(safe_tmp_path)


def test_broken_ordinary_link_is_rejected(safe_tmp_path, skill):
    entry = skill("one") / "SKILL.md"
    entry.write_text(entry.read_text() + "\n[Read](missing.md)\n")
    with pytest.raises(ValueError, match="Missing entry link reference"):
        validate_contracts(safe_tmp_path)


def test_cycle_through_required_inline_resource(safe_tmp_path, skill):
    entry = skill(
        "one",
        callers=("user", "two"),
        dependencies=[
            {"kind": "inline", "target": "../two/procedure.md"},
        ],
    )
    path = skill("two") / "procedure.md"
    path.write_text("[Inline procedure: one](../one/SKILL.md)\n")
    with pytest.raises(ValueError, match="Procedure cycle"):
        validate_contracts(safe_tmp_path)
    assert (entry / "SKILL.md").is_file()


def test_inline_resource_preserves_original_caller_scope(safe_tmp_path, skill):
    skill("one")
    two = skill("two", dependencies=[{"kind": "inline", "target": "helper.md"}])
    (two / "helper.md").write_text("[Inline procedure: one](../one/SKILL.md)\n")
    with pytest.raises(ValueError, match="two is not a permitted caller of one"):
        validate_contracts(safe_tmp_path)


def test_inline_entry_requires_registered_contract(safe_tmp_path, skill):
    one = skill("one", dependencies=[{"kind": "inline", "target": "example/SKILL.md"}])
    example = one / "example"
    example.mkdir()
    (example / "SKILL.md").write_text("Unregistered entry.\n")
    with pytest.raises(ValueError, match="Unregistered inline skill entry"):
        validate_contracts(safe_tmp_path)


def test_validator_rejects_an_entry_missing_from_audited_inventory(
    safe_tmp_path, skill
):
    skill("one")
    manifest = safe_tmp_path / "scripts" / test_skill_inventory.MANIFEST.name
    manifest.parent.mkdir()
    manifest.write_text(
        test_skill_inventory.baseline_fixture(
            "one\tSkills/sample/one/SKILL.md\ntwo\tSkills/sample/two/SKILL.md\n"
        )
    )
    with pytest.raises(ValueError, match=r"Missing skills: .*two"):
        validate_contracts(safe_tmp_path)


def test_direct_user_caller_is_a_reserved_name(safe_tmp_path, skill):
    skill("user")
    with pytest.raises(ValueError, match="Reserved skill name"):
        validate_contracts(safe_tmp_path)


def test_cli_reports_graph_and_rejects_a_broken_path(safe_tmp_path, skill):
    path = skill("one", dependencies=[{"kind": "data", "target": "evidence.md"}])
    evidence = path / "evidence.md"
    evidence.write_text("Synthetic evidence.\n")
    cli = Path(__file__).with_name("skill_inventory.py")
    command = [sys.executable, str(cli), "--root", str(safe_tmp_path), "--report"]
    result = subprocess.run(
        command, capture_output=True, text=True, timeout=30, check=True
    )
    assert json.loads(result.stdout)["edges"] == [
        {"source": "one", "kind": "data", "target": "evidence.md"}
    ]
    repeat = subprocess.run(
        command, capture_output=True, text=True, timeout=30, check=True
    )
    assert repeat.stdout == result.stdout
    evidence.unlink()
    failure = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert failure.returncode == 1
    assert failure.stdout == ""
    assert "Missing data reference: evidence.md" in failure.stderr


def test_invocation_requires_an_active_step_link(safe_tmp_path, skill):
    one = skill(
        "one", role="orchestrator", dependencies=[{"kind": "invoke", "target": "two"}]
    )
    skill("two", callers=("user", "one"))
    entry = one / "SKILL.md"
    entry.write_text(
        entry.read_text().replace("Invoke procedure: sample", "Historical citation")
    )
    with pytest.raises(ValueError, match="Missing invocation step link"):
        validate_contracts(safe_tmp_path)


def test_inline_entry_cannot_hide_invocation(safe_tmp_path, skill):
    skill(
        "outer", dependencies=[{"kind": "inline", "target": "../coordinator/SKILL.md"}]
    )
    skill(
        "coordinator",
        role="orchestrator",
        callers=("user", "outer"),
        dependencies=[{"kind": "invoke", "target": "leaf"}],
    )
    skill("leaf", callers=("user", "coordinator"))
    with pytest.raises(ValueError, match="Inline procedure cannot invoke"):
        validate_contracts(safe_tmp_path)


def test_nested_inline_entries_preserve_original_caller(safe_tmp_path, skill):
    skill("outer", dependencies=[{"kind": "inline", "target": "../middle/SKILL.md"}])
    skill(
        "middle",
        callers=("user", "outer"),
        dependencies=[{"kind": "inline", "target": "../leaf/SKILL.md"}],
    )
    skill("leaf", callers=("user", "middle"))
    with pytest.raises(ValueError, match="outer is not a permitted caller of leaf"):
        validate_contracts(safe_tmp_path)


def test_explain_requires_its_reference(safe_tmp_path):
    root = Path(__file__).resolve().parents[1]
    relative = Path("Skills/decision-support/explain")
    skill = safe_tmp_path / relative
    skill.mkdir(parents=True)
    for name in ("SKILL.md", "contract.json"):
        (skill / name).write_bytes((root / relative / name).read_bytes())
    with pytest.raises(ValueError, match="Missing inline reference: reference.md"):
        validate_contracts(safe_tmp_path)


@pytest.mark.parametrize(
    ("name", "effect", "required_paths"),
    [
        ("v-transcribe", "write", ("raw/media/", "raw/")),
        ("v-fetch-description", "write", ("raw/", "§11.2")),
        ("v-prepare-interview", "write", ("§10", "manifest.yaml", "HTML")),
        ("v-prepare-behavioral", "write", ("§10", "manifest.yaml", "HTML")),
        ("v-validate-preparation", "subprocess", ("--check",)),
        ("v-rebuild-html", "subprocess", ("build_call_prep.py", "--check")),
        ("v-prepare-final", "write", ("§10", "HTML")),
        ("v-prepare-screening", "write", ("§10", "HTML")),
        ("v-prepare-technical", "write", ("§10", "HTML")),
        ("v-review-round", "subprocess", ("transcription",)),
    ],
)
def test_vacancy_contract_covers_scoped_artifacts(name, effect, required_paths):
    path = (
        Path(__file__).resolve().parents[1]
        / "Skills"
        / "business"
        / name
        / "contract.json"
    )
    contract = json.loads(path.read_text(encoding="utf-8"))
    scope = contract["effects"].get(effect, "")
    assert all(required in scope for required in required_paths)


def test_git_finish_is_a_utility():
    path = (
        Path(__file__).resolve().parents[1]
        / "Skills/git-and-sync/git-finish/contract.json"
    )
    contract = json.loads(path.read_text(encoding="utf-8"))
    assert contract["role"] == "utility"
    assert all(edge["kind"] != "invoke" for edge in contract["dependencies"])


def test_do_feature_has_standalone_procedures_and_offline_review_transition():
    root = Path(__file__).resolve().parents[1]
    report = validate_contracts(root)
    dependencies = {
        (edge["kind"], edge["target"])
        for edge in report["edges"]
        if edge["source"] == "do-feature"
    }
    assert (
        "inline",
        "../procedures/prepare-plan.md",
    ) in dependencies
    assert (
        "inline",
        "../../python-development/testing/verification.md",
    ) in dependencies
    assert {
        ("data", "../../../scripts/resolve_route.py"),
        ("data", "../../../scripts/run_operation.py"),
    } <= dependencies
    assert not any(kind == "executable" for kind, _ in dependencies)
    assert {target for kind, target in dependencies if kind == "invoke"} == {
        "best-research",
        "best-recommend",
        "best-questions",
    }
    assert not any(
        target in {"do-autopilot", "do-multiagent"} for _, target in dependencies
    )


def test_do_feature_reviewer_prompt_matches_text_receipt_consumer():
    from operation_receipts import text_review

    root = Path(__file__).resolve().parents[1]
    path = root / "Skills/development-workflows/do-feature/reviewer-prompt.md"
    prompt = path.read_text()
    _, start, example = prompt.partition("```markdown\n")
    assert start, "The review protocol must include a Markdown answer template"
    answer, end, _ = example.partition("```")
    assert end
    assert prompt.count("<verdict>") == answer.count("<verdict>") == 1
    assert answer.splitlines()[-1] == "<verdict>"
    _, start, finding = prompt.partition("```text\n")
    assert start
    finding, end, _ = finding.partition("```")
    assert end
    blocked = answer.replace("none", f"- {finding.strip()}", 1)

    ready = answer.replace("<verdict>", "READY")
    assert text_review(ready) == "READY"
    for verdict in ("READY WITH FIXES", "NOT READY"):
        assert text_review(blocked.replace("<verdict>", verdict)) == verdict

    with pytest.raises(ValueError, match="Invalid or conflicting terminal verdict"):
        text_review(answer)
    with pytest.raises(ValueError, match="READY contradicts"):
        text_review(blocked.replace("<verdict>", "READY"))
    with pytest.raises(ValueError, match="requires at least one finding"):
        text_review(answer.replace("<verdict>", "READY WITH FIXES"))
    conflicting = blocked.replace("<verdict>", "NOT READY").replace(
        "## Not proven by tests\nnone",
        "## Not proven by tests\nFinal verdict: READY — checks passed",
    )
    with pytest.raises(ValueError, match="Invalid or conflicting terminal verdict"):
        text_review(conflicting)


def test_completion_order_is_a_suffix_of_permitted_invocations(safe_tmp_path, skill):
    skill(
        "batch",
        role="orchestrator",
        completion_order=["derive", "audit"],
        dependencies=[
            {"kind": "invoke", "target": "update"},
            {"kind": "invoke", "target": "derive"},
            {"kind": "invoke", "target": "audit"},
        ],
    )
    for name in ("update", "derive", "audit"):
        skill(name, callers=("batch",))
    assert validate_contracts(safe_tmp_path)["skills"]["batch"]["completion_order"] == [
        "derive",
        "audit",
    ]
    path = safe_tmp_path / "Skills/sample/batch/contract.json"
    contract = json.loads(path.read_text())
    for bad in ([], ["audit", "derive"], ["update"], ["audit", "audit"], "audit"):
        path.write_text(json.dumps(contract | {"completion_order": bad}))
        with pytest.raises(ValueError, match="nonempty suffix"):
            validate_contracts(safe_tmp_path)


def test_interview_profiles_share_the_same_round_and_release_checks():
    root = Path(__file__).resolve().parents[1]
    report = validate_contracts(root)
    directory = root / "Skills/business"
    general = directory / "v-prepare-interview"
    common = general / "round.md"
    workflow = common.read_text()
    for profile in ("screening", "technical", "behavioral", "final"):
        name = f"v-prepare-{profile}"
        entry = directory / name / "SKILL.md"
        contract = json.loads(entry.with_name("contract.json").read_text())
        assert {"user", general.name} <= set(contract["callers"])
        assert f"../{name}/SKILL.md" in (general / "SKILL.md").read_text()
        assert "../v-prepare-interview/round.md" in entry.read_text()
        assert "30–60" not in entry.read_text()
    assert "stage: mixed" in (general / "SKILL.md").read_text()
    assert "§10 alone" in workflow and "read-only mode" in workflow
    assert "../v-rebuild-html/SKILL.md" in workflow
    rebuild = (directory / "v-rebuild-html/SKILL.md").read_text()
    assert rebuild.index("../v-validate-preparation/SKILL.md") < rebuild.index(
        "--correct"
    )
    validation = (directory / "v-validate-preparation/SKILL.md").read_text()
    assert "uv run" not in validation
    assert "python -B scripts/validate_call_prep.py" in validation
    assert (
        "python -B scripts/build_call_prep.py PATH/manifest.yaml --check" in validation
    )
    assert set(report["skills"]["v-validate-preparation"]["effects"]) == {
        "read",
        "subprocess",
    }
