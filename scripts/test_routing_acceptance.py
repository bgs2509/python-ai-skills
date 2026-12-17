"""Offline W04 route decisions and registry-only pre-commit selection."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import test_skill_inventory
from skill_contracts import (
    frontmatter,
    markdown_links,
    validate_contracts,
    validate_edges,
)

safe_tmp_path = test_skill_inventory.safe_tmp_path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "resolve_route.py"
READY = ROOT / "scripts" / "select_ready_work.py"
SCHEDULERS = [("do-autopilot", 1), ("do-multiagent", 3)]
REGISTRY = Path("shared/model-registry.json")
CONFIG = ROOT / ".pre-commit-config.yaml"
LEGACY_ENTRIES = (
    "git-branch",
    "git-commit",
    "git-finish",
    "v-audit",
    "v-check-sources",
    "v-draft-reply",
    "v-fetch-description",
    "v-find-targets",
    "v-handle-assessment",
    "v-intake",
    "v-prepare-behavioral",
    "v-prepare-final",
    "v-prepare-interview",
    "v-prepare-materials",
    "v-prepare-screening",
    "v-prepare-technical",
    "v-prioritize",
    "v-rebuild-html",
    "v-record-sent",
    "v-refresh-analytics",
    "v-research",
    "v-review-questions",
    "v-review-round",
    "v-set-status",
    "v-transcribe",
    "v-update",
    "v-update-all",
    "v-validate-preparation",
)
SOL = "gpt-6.2-sol"
LUNA = "gpt-6-luna"
LEAD = "gpt-6.3-astra"
REVIEWER = "gpt-6.2-astra"
CATALOG = "synthetic-catalog-revision"


@pytest.fixture
def registry_file(safe_tmp_path):
    path = safe_tmp_path / "policy.json"
    shutil.copyfile(ROOT / REGISTRY, path)
    return path


def mutate(path, change):
    registry = json.loads(path.read_bytes())
    change(registry)
    path.write_text(json.dumps(registry), encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def observed(model, effort, *, provider="openai", profile=None, family=None, **extra):
    result = {
        "provider": provider,
        "model": model,
        "effort": effort,
        "catalog_revision": CATALOG,
        "source": "fixture/observation",
        "available": True,
        **extra,
    }
    if profile:
        result["profile"] = profile
    if family:
        result["identity"] = {
            "family": family,
            "kind": "served-model",
            "source": "fixture/served-model",
            "catalog_revision": result["catalog_revision"],
        }
    return result


def local_catalog(*extra):
    return {
        "spark-qwen": {
            "revision": CATALOG,
            "source": "fixture/catalog",
            "entries": [
                {
                    "slug": f"synthetic-qwen-{effort}",
                    "default_reasoning_level": effort,
                    "supported_reasoning_levels": [{"effort": effort}],
                }
                for effort in ("low", "medium", "high")
            ]
            + list(extra),
        }
    }


def executor_observations():
    return [
        observed(LEAD, "high", family=LEAD),
        observed(LEAD, "xhigh", family=LEAD),
        observed(SOL, "low", family=SOL),
        observed(SOL, "medium", family=SOL),
        observed(SOL, "high", family=SOL),
        observed(LUNA, "low", family=LUNA),
        observed(LUNA, "medium", family=LUNA),
        observed(REVIEWER, "high", family=REVIEWER),
        observed(REVIEWER, "xhigh", family=REVIEWER),
        observed("glm-5.3-flash", "high", provider="ZAI", profile="glm-flash"),
        observed("glm-5.3", "high", provider="ZAI", profile="glm", family="glm-5.3"),
        observed(
            "synthetic-qwen-low", "low", provider="spark-qwen", profile="spark-qwen"
        ),
        observed(
            "synthetic-qwen-medium",
            "medium",
            provider="spark-qwen",
            profile="spark-qwen",
        ),
    ]


def request(registry, *, entrypoint="do-feature", operation=None, **options):
    if operation is None:
        legacy = json.loads(registry.read_bytes())["routing_preview"][
            "legacy_entrypoints"
        ]
        operation = legacy.get(entrypoint, ["planning"])[0]
    return {
        "policy_digest": digest(registry),
        "entrypoint": entrypoint,
        "operation": operation,
        "session": {
            **observed(SOL, "high", family=SOL),
            "origin": "cloud",
            "locality": "cloud",
            "contained": False,
        },
        "scope": {
            "operations": [operation],
            "providers": ["openai", "spark-qwen", "ZAI"],
            "tools": ["read-files", "web-search"],
            "destinations": ["openai", "local", "ZAI", "exa"],
            "data": ["public-query", "synthetic", "private"],
        },
        "observations": executor_observations(),
        "catalogs": local_catalog(),
        "catalog_revisions": {
            provider: {"revision": CATALOG, "source": "fixture/active-catalog"}
            for provider in ("openai", "ZAI", "spark-qwen")
        },
        **options,
    }


def cli(registry, *args, data=None, executable=SCRIPT):
    return subprocess.run(
        [sys.executable, "-B", str(executable), "--registry", str(registry), *args],
        input=json.dumps(data) if data is not None else None,
        capture_output=True,
        text=True,
        timeout=15,
        cwd=ROOT,
    )


def preview(registry, **options):
    result = cli(registry, "preview", "-", data=request(registry, **options))
    assert result.returncode == 0, result.stderr + result.stdout
    report = json.loads(result.stdout)
    assert report["launch_allowed"] is False
    return report


def selection(report):
    assert report["status"] == "preview", report
    return report["selection"]


@pytest.mark.parametrize("entrypoint", LEGACY_ENTRIES)
def test_r01_legacy_default(registry_file, entrypoint):
    actual_entries = {
        path.parent.name: json.loads(path.read_bytes())["operation"]
        for path in (ROOT / "Skills").glob("*/*/contract.json")
        if path.parent.name.startswith(("v-", "git-"))
    }
    assert actual_entries.keys() == set(LEGACY_ENTRIES)
    assert (
        request(registry_file, entrypoint=entrypoint)["operation"]
        == actual_entries[entrypoint]
    )
    inherited = preview(registry_file, entrypoint=entrypoint)
    explicit = preview(
        registry_file, entrypoint=entrypoint, arguments=["--mode=default"]
    )
    assert inherited == explicit
    assert (selection(inherited)["model"], selection(inherited)["effort"]) == (
        SOL,
        "high",
    )
    assert inherited["execution"] == "inline"


@pytest.mark.parametrize("arguments", [["--report"], ["--report", "--mode=default"]])
def test_r01_unavailable_inherited_session_cannot_delegate(registry_file, arguments):
    options = request(registry_file, entrypoint="git-branch", operation="branch-report")
    options["session"]["available"] = False
    report = preview(registry_file, **(options | {"arguments": arguments}))
    assert report["status"] == "hold"
    assert report["selection"] is None
    assert report["execution"] is None
    assert "session" in report["reason"] and "unavailable" in report["reason"]


@pytest.mark.parametrize(
    ("mode", "provider", "profile", "model", "effort"),
    [
        ("fast", "openai", None, LUNA, "low"),
        ("balanced", "openai", None, SOL, "medium"),
        ("local", "spark-qwen", "spark-qwen", "synthetic-qwen-medium", "medium"),
        ("glm", "ZAI", "glm-flash", "glm-5.3-flash", "high"),
    ],
)
def test_r02_explicit_modes(registry_file, mode, provider, profile, model, effort):
    report = preview(registry_file, entrypoint="v-intake", arguments=[f"--mode={mode}"])
    assert {
        k: selection(report)[k] for k in ("provider", "profile", "model", "effort")
    } == {
        "provider": provider,
        "profile": profile,
        "model": model,
        "effort": effort,
    }
    assert report["execution"] == "delegate"


def test_inherited_session_validates_effective_effort(registry_file):
    options = {"entrypoint": "git-branch", "operation": "branch-report"}
    caller = request(registry_file)["session"]
    invalid = preview(registry_file, **options, session=dict(caller, effort="invalid"))
    assert invalid["status"] == "hold"
    assert "observed effort" in invalid["reason"]
    custom = dict(
        caller,
        model="synthetic-custom",
        effort="medium",
        supported_efforts=["low", "medium"],
    )
    assert (
        selection(preview(registry_file, **options, session=custom))["effort"]
        == "medium"
    )
    unknown = preview(
        registry_file, **options, session=dict(custom, supported_efforts=[])
    )
    assert unknown["status"] == "hold"
    assert "catalog" in unknown["reason"]


def test_r03_effort_override_is_one_invocation(registry_file):
    old = registry_file.read_bytes()
    options = {"entrypoint": "git-branch"}
    local = preview(
        registry_file, **options, arguments=["--mode=local", "--effort=low"]
    )
    assert selection(local)["model"] == "synthetic-qwen-low"
    fast_override = preview(
        registry_file, **options, arguments=["--mode=fast", "--effort=medium"]
    )
    assert selection(fast_override)["effort"] == "medium"
    balanced = ["--mode=balanced"]
    match = preview(registry_file, **options, arguments=[*balanced, "--effort=high"])
    assert match["execution"] == "inline"
    assert (
        selection(preview(registry_file, **options, arguments=balanced))["effort"]
        == "medium"
    )
    assert registry_file.read_bytes() == old


@pytest.mark.parametrize(
    "args",
    [
        ["--mode"],
        ["--mode="],
        ["--mode=fast", "--mode=fast"],
        ["--mode=bogus"],
        ["--effort="],
        ["--effort=high"],
        ["--mode=default", "--effort=high"],
        ["--mode=glm", "--effort=medium"],
        ["--mode=auto"],
        ["--planner=complex"],
    ],
)
def test_r04_invalid_options_hold(registry_file, args):
    report = preview(registry_file, entrypoint="v-intake", arguments=args)
    assert report["status"] == "hold"
    assert report["selection"] is None
    assert report["reason"]


def test_r05_retired_option_diagnostic(registry_file):
    report = preview(registry_file, entrypoint="git-finish", arguments=["--spark-main"])
    assert report["status"] == "hold"
    assert report["reason"] == "Use --mode=local instead of --spark-main."
    assert report["report_entrypoint"] == "git-finish"


def test_r06_only_parse_invocation_arguments(registry_file):
    forwarded = [
        "--report",
        "vacancy excerpt '--mode=unknown'",
        "https://example.test/--mode=broken",
        "--no-push",
        "--keep-branch",
        "--",
        "--mode=embedded",
        "--spark-main",
    ]
    report = preview(
        registry_file, entrypoint="git-finish", arguments=["--mode=fast", *forwarded]
    )
    assert selection(report)["model"] == LUNA
    assert report["forwarded_arguments"] == forwarded


@pytest.mark.parametrize(
    ("entrypoint", "operation", "flags"),
    [
        (
            "git-branch",
            "branch-report",
            ["--stale-days", "45", "--report", "--include-remote"],
        ),
        ("git-commit", "maintenance", ["--all"]),
        ("git-finish", "maintenance", ["--base", "main", "--no-push", "--keep-branch"]),
    ],
)
@pytest.mark.parametrize(
    ("mode", "model", "effort"),
    [
        (None, SOL, "high"),
        ("default", SOL, "high"),
        ("fast", LUNA, "low"),
        ("balanced", SOL, "medium"),
        ("local", "synthetic-qwen-medium", "medium"),
        ("glm", "glm-5.3-flash", "high"),
    ],
)
def test_git_entry_modes_keep_argument_order_and_operation(
    registry_file, entrypoint, operation, flags, mode, model, effort
):
    arguments = [*flags[:1], f"--mode={mode}", *flags[1:]] if mode else flags
    report = preview(
        registry_file, entrypoint=entrypoint, operation=operation, arguments=arguments
    )
    assert (selection(report)["model"], selection(report)["effort"]) == (model, effort)
    assert report["operation"] == operation and report["forwarded_arguments"] == flags
    assert report["launch_allowed"] is False


@pytest.mark.parametrize("entrypoint", ["git-branch", "git-commit", "git-finish"])
def test_git_legacy_arguments_cannot_relax_inherited_locality(
    registry_file, entrypoint
):
    route = request(registry_file, entrypoint=entrypoint)
    decision = preview(
        registry_file,
        entrypoint=entrypoint,
        arguments=["--mode=local"],
        scope={**route["scope"], "local_only": True},
    )
    assert decision["status"] == "hold"
    assert decision["selection"] is None and not decision["launch_allowed"]
    assert "locally initiated" in decision["reason"]


def test_git_finish_routes_each_approved_effect_through_the_checked_helper():
    # The transport tests check the exact ref, expected tip and deletion lease.
    skill = ROOT / "Skills/git-and-sync/git-finish"
    procedure = (skill / "SKILL.md").read_text()
    contract = json.loads((skill / "contract.json").read_bytes())
    cleanup = procedure.split("## Phase 4", 1)[1].split("## Phase 5", 1)[0]
    publication = procedure.split("## Phase 5", 1)[1].split("## Phase 6", 1)[0]
    assert {"kind": "data", "target": "lib/remote.py"} in contract["dependencies"]
    assert (skill / "lib/remote.py").is_file()
    assert 'python3 -B "$finish_remote" delete-branch "$deletion_scope"' in cleanup
    assert (
        'python3 -B "$finish_remote" publish-base "$publication_scope"' in publication
    )
    assert "separate approval" in cleanup and "deletion_authority" in publication
    assert "git push " not in cleanup + publication


def test_git_commit_draft_uses_only_the_approved_offline_evidence(
    safe_tmp_path, registry_file
):
    from test_run_operation import Operation

    skill = ROOT / "Skills/git-and-sync/git-commit/SKILL.md"
    workspace_input = "approved.txt"
    text = "fix(git): verify the approved staged group\n\nFixture draft."
    unapproved = safe_tmp_path / "other.txt"
    unapproved.write_text("unapproved evidence")
    data = b"permitted"
    bounded = json.loads(registry_file.read_bytes())["routing_preview"]["bindings"][
        "bounded"
    ]
    tools = {
        "read-files": {"status": "working", "source": "fixture", "locality": "local"}
    }
    op = Operation(
        safe_tmp_path,
        registry_file,
        task={"mode": "isolation", "host": str(unapproved), "answer": text},
        choices={
            "entrypoint": "git-commit",
            "operation": "maintenance",
            "arguments": [
                f"--mode={bounded['mode_ref']}",
                f"--effort={bounded['effort']}",
                "--all",
            ],
            "input_data": ["synthetic"],
            "required_tools": ["read-files"],
            "observations": [row | {"tools": tools} for row in executor_observations()],
            "scope": {
                "operations": ["maintenance"],
                "providers": ["openai"],
                "tools": ["read-files"],
                "destinations": ["openai"],
                "data": ["synthetic"],
                "paths": [workspace_input, "answer.json"],
            },
        },
        skill="git-commit",
        skill_revision=digest(skill),
        inputs=[{"path": workspace_input, "sha256": hashlib.sha256(data).hexdigest()}],
    )
    (op.workspace / workspace_input).write_bytes(data)
    delivered = op.run()
    assert delivered.returncode == 0, delivered.stdout + delivered.stderr
    assert json.loads(delivered.stdout)["status"] == "delivered"
    assert set(p.name for p in op.workspace.iterdir()) == {
        workspace_input,
        "answer.json",
    }
    assert (op.workspace / workspace_input).read_bytes() == data
    assert json.loads((op.workspace / "answer.json").read_text())["answer"] == text
    assert not op.state().get("accepted")
    assert op.verification().returncode == 0
    assert op.state()["accepted"]


@pytest.mark.parametrize(
    ("entrypoint", "operation"),
    [
        ("v-intake", "discovery"),
        ("v-intake", "reply-draft"),
        ("git-branch", "branch-report"),
    ],
)
def test_r07_natural_intent_bounds_authority(registry_file, entrypoint, operation):
    report = preview(
        registry_file,
        entrypoint=entrypoint,
        operation=operation,
        intent={"operation": operation, "mode": "fast"},
        project={"mode": "glm"},
    )
    assert selection(report)["model"] == LUNA
    assert report["scope"]["operations"] == [operation]
    conflict = preview(
        registry_file,
        entrypoint=entrypoint,
        operation=operation,
        intent={"mode": "fast"},
        arguments=["--mode=glm"],
    )
    assert conflict["status"] == "hold"
    assert "conflict" in conflict["reason"].lower()


def test_r07_report_switch_is_an_explicit_operation(registry_file):
    report = preview(
        registry_file,
        entrypoint="git-branch",
        arguments=["--report"],
        scope={**request(registry_file)["scope"], "operations": ["branch-report"]},
    )
    assert report["status"] == "preview"
    assert report["operation"] == "branch-report"
    assert report["forwarded_arguments"] == ["--report"]
    conflicting = preview(
        registry_file,
        entrypoint="git-branch",
        arguments=["--report"],
        intent={"operation": "maintenance"},
    )
    assert conflicting["status"] == "hold"
    assert "conflict" in conflicting["reason"].lower()
    invalid = preview(registry_file, entrypoint="git-branch", operation="invalid-op")
    assert invalid["status"] == "hold"
    assert "operation" in invalid["reason"].lower()


def test_r08_defaults_and_escalation_stay_operation_scoped(registry_file):
    expected = [
        ("comprehension", SOL, "high"),
        ("planning", LEAD, "high"),
        ("implementation", SOL, "low"),
        ("diagnosis", LEAD, "xhigh"),
    ]
    for operation, model, effort in expected:
        report = preview(registry_file, operation=operation)
        assert (selection(report)["model"], selection(report)["effort"]) == (
            model,
            effort,
        )
        assert report["reason"] and report["policy_digest"] == digest(registry_file)
    options = {"operation": "implementation", "signals": ["failed-check"]}
    blocked = preview(registry_file, **options)
    assert blocked["status"] == "hold"
    assert "diagnosis" in blocked["reason"]
    scope = request(registry_file, **options)["scope"]
    scope["operations"].append("diagnosis")
    escalation = preview(registry_file, **options, scope=scope)
    assert escalation["operation"] == "diagnosis"
    assert selection(escalation)["effort"] == "xhigh"


def review_context(*, contributors=None, attempts=(), **history):
    revisions = {
        "base_revision": "base-1",
        "plan_revision": "plan-2",
        "change_revision": "change-3",
    }
    if contributors is None:
        contributors = [
            {"role": "planner", **observed(SOL, "high", family=SOL)},
            {"role": "coordinator", **observed(LEAD, "high", family=LEAD)},
            {"role": "author", **observed(SOL, "low", family=SOL)},
        ]
    return {
        **revisions,
        "history": {
            **revisions,
            "complete": True,
            "contributors": contributors,
            **history,
        },
        "attempts": list(attempts),
    }


def test_r09_equal_natural_control_and_typed_review_effort(registry_file):
    options = {"operation": "review", "review": review_context()}
    typed = preview(registry_file, **options, arguments=["--reviewer-effort=xhigh"])
    natural = preview(registry_file, **options, intent={"reviewer_effort": "xhigh"})
    assert typed == natural
    assert selection(typed)["effort"] == "xhigh"
    report = preview(
        registry_file, operation="planning", arguments=["--reviewer-effort=xhigh"]
    )
    assert selection(report)["effort"] == "high"


def test_r10_no_substitution_for_pinned_executor(registry_file):
    report = preview(
        registry_file,
        operation="retrieval",
        arguments=["--mode=fast"],
        required_tools=["web-search"],
    )
    assert report["status"] == "hold"
    assert [item["binding"] for item in report["rejections"]] == ["fast"]
    assert "web-search" in report["rejections"][0]["reason"]


def test_r11_validate_bindings_efforts_catalog_and_launcher(registry_file):
    duplicate = local_catalog()["spark-qwen"]["entries"][1]
    report = preview(
        registry_file,
        entrypoint="git-branch",
        arguments=["--mode=local"],
        catalogs=local_catalog({**duplicate, "slug": "duplicate-medium"}),
    )
    assert report["status"] == "hold"
    assert "ambiguous" in report["rejections"][0]["reason"]
    unavailable = preview(
        registry_file,
        entrypoint="git-branch",
        arguments=["--mode=glm"],
        observations=[],
    )
    assert unavailable["status"] == "hold"
    assert "availability" in unavailable["rejections"][0]["reason"]
    mutate(
        registry_file,
        lambda registry: registry["skill_execution_modes"]["glm"].update(
            effort="bogus"
        ),
    )
    invalid = cli(registry_file, "validate")
    assert invalid.returncode != 0
    assert "glm" in invalid.stderr and "effort" in invalid.stderr


@pytest.mark.parametrize("late_role", ["planner", "author"])
def test_r12_material_planner_and_late_authorship_exclusions(registry_file, late_role):
    options = {"operation": "review", "review": review_context()}
    aliased = preview(registry_file, **options, arguments=["--reviewer=complex"])
    assert aliased["status"] == "review_pending"
    assert aliased["rejections"][0]["reason"] == "contributor identity"
    late = options["review"]["history"]["contributors"]
    late.append(
        {
            "role": late_role,
            **observed(REVIEWER, "xhigh", profile="late-edit", family=REVIEWER),
        }
    )
    result = preview(registry_file, **options)
    assert selection(result)["model"] == "glm-5.3"
    assert result["review"]["plan_revision"] == "plan-2"
    assert REVIEWER in result["review"]["excluded_families"]

    for mode in ("default", "balanced"):
        report = preview(
            registry_file,
            operation="review",
            review=review_context(),
            arguments=[f"--mode={mode}"],
        )
        assert report["status"] == "review_pending"
        assert report["rejections"][0]["reason"] == "contributor identity"


def test_r12_legacy_provider_alias_is_same_identity_when_attested(registry_file):
    review = review_context()
    review["history"]["contributors"].append(
        {
            "role": "planner",
            **observed(
                "fable", "high", provider="ZAI", runner="claude-glm", family="glm-5.3"
            ),
        }
    )
    result = preview(
        registry_file,
        operation="review",
        review=review,
        arguments=["--reviewer=external"],
    )
    assert result["status"] == "review_pending"
    assert result["rejections"][0]["reason"] == "contributor identity"
    review["history"]["contributors"][-1]["identity"]["kind"] = "configuration-alias"
    result = preview(
        registry_file,
        operation="review",
        review=review,
        arguments=["--reviewer=external"],
    )
    assert result["status"] == "review_pending"
    assert "Contributor identity is unverified" in result["reason"]


def test_r13_retry_exhausted_stale_unknown_or_negative_review(registry_file):
    failed = {"outcome": "unavailable", **observed(REVIEWER, "high", family=REVIEWER)}
    review = review_context(attempts=[failed])
    review["history"]["contributors"].append(
        {
            "role": "planner",
            **observed(
                "fable", "high", provider="ZAI", runner="claude-glm", family="glm-5.3"
            ),
        }
    )
    result = preview(registry_file, operation="review", review=review)
    assert result["status"] == "review_pending"
    assert [(row["binding"], row["reason"]) for row in result["rejections"]] == [
        ("independent", "attempted identity"),
        ("complex", "contributor identity"),
        ("external", "contributor identity"),
    ]
    for field in ("base_revision", "plan_revision", "change_revision"):
        stale = preview(
            registry_file, operation="review", review=review_context(**{field: "stale"})
        )
        assert stale["status"] == "review_pending"
        assert "revision" in stale["reason"]
    unknown = review_context()
    del unknown["history"]["contributors"][0]["identity"]
    assert (
        preview(registry_file, operation="review", review=unknown)["status"]
        == "review_pending"
    )
    negative = review_context(attempts=[{**failed, "outcome": "negative"}])
    assert (
        "negative"
        in preview(registry_file, operation="review", review=negative)["reason"]
    )


def test_r13_catalog_refresh_requires_new_identity_evidence(registry_file):
    options = request(registry_file, operation="review", review=review_context())
    options["catalog_revisions"]["openai"]["revision"] = "refreshed-catalog"
    options["scope"]["providers"] = ["openai"]
    result = preview(registry_file, **options)
    assert result["status"] == "review_pending"
    assert "catalog revision" in result["rejections"][0]["reason"]
    refreshed = [row for row in options["observations"] if row["model"] == REVIEWER]
    for row in refreshed:
        row["catalog_revision"] = "refreshed-catalog"
        row["identity"]["catalog_revision"] = CATALOG
    stale_identity = preview(registry_file, **options)
    assert stale_identity["status"] == "review_pending"
    assert "identity" in stale_identity["rejections"][0]["reason"].lower()

    for row in refreshed:
        row["identity"]["catalog_revision"] = "refreshed-catalog"
    report = preview(registry_file, **options)
    assert selection(report)["model"] == REVIEWER
    assert selection(report)["identity"]["catalog_revision"] == "refreshed-catalog"
    assert SOL in report["review"]["excluded_families"]


def test_r13_unknown_review_material_cannot_bypass_author_history(registry_file):
    review = review_context()
    review["history"]["contributors"].pop()
    review["reviewed_material"] = "unknown"
    result = preview(registry_file, operation="review", review=review)
    assert result["status"] == "review_pending"
    assert "review material" in result["reason"]

    review["reviewed_material"] = "plan"
    mixed = preview(registry_file, operation="review", review=review)
    assert mixed["status"] == "review_pending"
    assert "change revision" in mixed["reason"]
    del review["change_revision"]
    del review["history"]["change_revision"]
    assert (
        selection(preview(registry_file, operation="review", review=review))["model"]
        == REVIEWER
    )


def local_session():
    return {
        **observed(
            "synthetic-qwen-medium",
            "medium",
            provider="spark-qwen",
            profile="spark-qwen",
        ),
        "origin": "local",
        "locality": "local",
        "contained": True,
    }


def test_r14_strict_local_holds_cloud_ingress_external_tools_and_missing_executor(
    registry_file,
):
    mode = {"arguments": ["--mode=local-only"]}
    cloud = preview(registry_file, **mode)
    assert cloud["status"] == "hold"
    assert "locally initiated" in cloud["reason"]
    local = preview(registry_file, **mode, session=local_session())
    assert selection(local)["provider"] == "spark-qwen"
    assert local["execution"] == "inline"
    assert local["external_telemetry"] is False
    assert local["remote_verification"] is False
    assert local["permitted_tools"] == []
    assert local["scope"]["providers"] == ["spark-qwen"]
    assert local["scope"]["destinations"] == ["local"]
    for options in (
        {"required_tools": ["web-search"]},
        {"arguments": ["--mode=local-only", "--planner=lead"]},
    ):
        blocked = preview(registry_file, session=local_session(), **(mode | options))
        assert blocked["status"] == "hold"
    malformed_scope = dict(request(registry_file)["scope"], local_only="true")
    malformed = preview(registry_file, scope=malformed_scope)
    assert malformed["status"] == "hold"
    assert "boolean" in malformed["reason"]
    other_session = dict(local_session(), model="different-model")
    unavailable = preview(registry_file, **mode, session=other_session, observations=[])
    assert unavailable["status"] == "hold"
    candidate = observed(
        "synthetic-qwen-medium", "medium", provider="spark-qwen", profile="spark-qwen"
    )
    uncontained = preview(
        registry_file, **mode, session=other_session, observations=[candidate]
    )
    assert "containment" in uncontained["reason"]
    contained = preview(
        registry_file,
        **mode,
        session=other_session,
        observations=[dict(candidate, contained=True, locality="local")],
    )
    assert selection(contained)["provider"] == "spark-qwen"
    assert contained["execution"] == "delegate"


def search_evidence(status):
    return {
        "web-search": {
            "status": status,
            "source": "fixture/tool-observation",
            "locality": "external",
            "destination": "exa",
        }
    }


def test_r15_public_lookup_reports_only_authorized_public_data(registry_file):
    report = preview(
        registry_file,
        operation="retrieval",
        required_tools=["web-search"],
        input_data=["public-query"],
        observations=[observed(LUNA, "low", tools=search_evidence("working"))],
    )
    assert selection(report)["model"] == LUNA
    assert report["data"] == ["public-query"]
    assert report["permitted_tools"] == ["web-search"]
    assert report["tool_evidence"]["web-search"]["destination"] == "exa"
    held = preview(
        registry_file,
        operation="retrieval",
        required_tools=["web-search"],
        input_data=["public-query", "private"],
        observations=[observed(LUNA, "low", tools=search_evidence("working"))],
    )
    assert held["status"] == "hold"


@pytest.mark.parametrize("reported_destination", ["exa", "unknown-search", None])
def test_r15_external_tool_destination_requires_explicit_permission(
    registry_file, reported_destination
):
    options = request(
        registry_file,
        operation="retrieval",
        arguments=["--mode=local"],
        session=local_session(),
        required_tools=["web-search"],
        input_data=["public-query"],
    )
    tools = search_evidence("working")
    tools["web-search"]["destination"] = reported_destination
    options["session"]["tools"] = tools
    scope = options["scope"]
    scope["providers"] = ["spark-qwen"]
    scope["destinations"] = ["local"]
    blocked = preview(registry_file, **options)
    assert blocked["status"] == "hold"
    assert "destination" in blocked["rejections"][0]["reason"].lower()
    assert blocked["permitted_tools"] == []

    scope["destinations"].append(reported_destination or "exa")
    permitted = preview(registry_file, **options)
    if reported_destination == "exa":
        assert selection(permitted)["provider"] == "spark-qwen"
        assert permitted["data_destination"] == "local"
        assert permitted["tool_evidence"]["web-search"]["destination"] == "exa"
    else:
        assert permitted["status"] == "hold"


def test_r16_advertised_search_is_insufficient(registry_file):
    observations = [
        observed(LUNA, "low", tools=search_evidence("advertised")),
        observed(SOL, "low", tools=search_evidence("working")),
    ]
    report = preview(
        registry_file,
        operation="retrieval",
        required_tools=["web-search"],
        observations=observations,
    )
    assert selection(report)["model"] == SOL
    assert report["tool_evidence"]["web-search"]["source"] == "fixture/tool-observation"
    assert report["retrieval_verified"] is False
    incomplete = preview(
        registry_file,
        operation="retrieval",
        required_tools=["web-search"],
        observations=observations[:1],
    )
    assert incomplete["status"] == "hold"
    assert incomplete["retrieval_verified"] is False


def test_r17_contradiction_broadens_retrieval_escalates_analysis(registry_file):
    options = {"signals": ["stale-result", "contradictory-sources", "throttled-index"]}
    collect = preview(
        registry_file,
        operation="retrieval",
        required_tools=["web-search"],
        observations=[observed(LUNA, "low", tools=search_evidence("working"))],
        **options,
    )
    assert collect["follow_up"] == [
        "alternate-queries",
        "alternate-index",
        "open-primary-sources",
        "analysis",
    ]
    assert collect["gaps"] == options["signals"]
    synthesize = preview(registry_file, operation="analysis", **options)
    assert selection(synthesize)["effort"] == "xhigh"


def test_project_mode_operation_preference_and_explicit_priority(registry_file):
    project = {"mode": "economy", "operations": {"planning": {"binding": "complex"}}}
    preferred = preview(registry_file, project=project, arguments=["--mode=quality"])
    assert selection(preferred)["model"] == SOL
    controlled = preview(
        registry_file,
        project=project,
        arguments=["--mode=quality", "--planner=lead"],
    )
    assert selection(controlled)["model"] == LEAD
    auto_impl = preview(
        registry_file, operation="implementation", arguments=["--mode=economy"]
    )
    quality_impl = preview(
        registry_file, operation="implementation", arguments=["--mode=quality"]
    )
    assert selection(auto_impl)["effort"] == "low"
    assert selection(quality_impl)["effort"] == "high"


@pytest.mark.parametrize(
    ("arguments", "status"),
    [
        ([], "preview"),
        (["--mode=local-only"], "hold"),
        (["--mode"], "hold"),
    ],
)
def test_preview_is_offline_and_uses_only_declared_metadata(
    registry_file,
    safe_tmp_path,
    monkeypatch,
    capsys,
    arguments,
    status,
):
    import socket

    import resolve_route

    request_path = safe_tmp_path / "request.json"
    request_path.write_text(
        json.dumps(request(registry_file, arguments=arguments)), encoding="utf-8"
    )
    read_bytes = Path.read_bytes
    observed_reads = []

    def audited_read(path):
        observed_reads.append(path)
        assert path in {registry_file, request_path}
        return read_bytes(path)

    def unexpected_effect(*args, **kwargs):
        pytest.fail(
            "The preview attempted to start a subprocess, open a socket or write a file"
        )

    monkeypatch.setattr(Path, "read_bytes", audited_read)
    monkeypatch.setattr(Path, "write_text", unexpected_effect)
    monkeypatch.setattr(subprocess, "Popen", unexpected_effect)
    monkeypatch.setattr(socket, "socket", unexpected_effect)
    monkeypatch.setattr(
        sys,
        "argv",
        [str(SCRIPT), "--registry", str(registry_file), "preview", str(request_path)],
    )
    assert resolve_route.main() == 0
    assert observed_reads == [registry_file, request_path]
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == status
    assert report["launch_allowed"] is False


def test_product_preview_does_not_consume_temporary_migration_assignments(
    registry_file,
):
    baseline = selection(preview(registry_file))
    mutate(
        registry_file,
        lambda registry: registry["_migration_plan"]["bindings"].update(
            lead={"mode_ref": "fast"}
        ),
    )
    assert selection(preview(registry_file)) == baseline
    mutate(
        registry_file,
        lambda registry: registry["_migration_plan"]["bindings"].update(
            lead={"mode_ref": "bad-migration-ref"}
        ),
    )
    validation = cli(registry_file, "validate")
    assert validation.returncode == 2
    assert "bad-migration-ref" in validation.stderr
    assert selection(preview(registry_file)) == baseline


def test_stale_policy_pin_holds_without_launch(registry_file):
    stale = digest(registry_file)
    mutate(registry_file, lambda registry: registry.update(updated="synthetic-update"))
    report = preview(registry_file, policy_digest=stale)
    assert report["status"] == "hold"
    assert report["policy_digest"] == digest(registry_file)
    assert "policy" in report["reason"]


@pytest.mark.parametrize("entrypoint", ["do-feature", "do-autopilot", "do-multiagent"])
@pytest.mark.parametrize(
    ("args", "risk", "evidence"),
    [
        ([], "low", "strong"),
        (["--ask"], "low", "strong"),
        (["--auto-approve"], "high", "strong"),
        (["--auto-approve"], "medium", "weak"),
    ],
)
def test_r29_approval_parity(registry_file, entrypoint, args, risk, evidence):
    approval = {
        "gate": "plan",
        "risk": risk,
        "evidence": evidence,
        "evidence_ref": "fixture:1",
        "revision": "plan-2",
        "opt_in": {"kind": "memory", "source": "fixture:opt-in"}
        if args == ["--ask"]
        else None,
    }
    report = preview(
        registry_file, entrypoint=entrypoint, arguments=args, approval=approval
    )
    assert report["status"] == "hold"
    assert report["approval"]["decision"] == "interactive"
    assert report["selection"] is None


@pytest.mark.parametrize("entrypoint", ["do-feature", "do-autopilot", "do-multiagent"])
def test_r29_unsupported_approval_holds_even_with_scoped_opt_in(
    registry_file, entrypoint
):
    report = preview(
        registry_file,
        entrypoint=entrypoint,
        intent={"approval": "unsupported-approval"},
        approval={
            "gate": "plan",
            "revision": "current",
            "risk": "low",
            "evidence": "strong",
            "evidence_ref": "fixture:approval",
            "opt_in": {
                "kind": "memory",
                "source": "fixture:scoped-opt-in",
                "scope": {"gate": "plan", "revision": "current"},
            },
        },
    )
    assert report["status"] == "hold"
    assert report["selection"] is None
    assert "Unknown approval instruction" in report["reason"]


@pytest.mark.parametrize("entrypoint", ["do-feature", "do-autopilot", "do-multiagent"])
def test_r30_approval_applies_only_to_evaluated_gate(registry_file, entrypoint):
    approval = {
        "gate": "plan",
        "risk": "medium",
        "evidence": "strong",
        "evidence_ref": "fixture:1",
        "revision": "plan-2",
        "pending": ["deviation", "destructive"],
    }
    options = {"entrypoint": entrypoint, "arguments": ["--auto-approve"]}
    result = preview(registry_file, approval=approval, **options)
    assert result["approval"] == {
        "decision": "auto-approve",
        "gate": "plan",
        "risk": "medium",
        "evidence": "strong",
        "evidence_ref": "fixture:1",
        "revision": "plan-2",
        "source": "--auto-approve",
        "pending": ["deviation", "destructive"],
    }
    weak_low = preview(
        registry_file, approval=dict(approval, risk="low", evidence="weak"), **options
    )
    assert weak_low["approval"]["record_open_questions"] is True
    deviation = dict(approval, gate="deviation", revision="plan-3", evidence="weak")
    destructive = dict(approval, gate="destructive", revision="change-4")
    for gate in (deviation, destructive):
        result = preview(registry_file, approval=gate, **options)
        assert result["status"] == "hold"
        assert result["approval"]["decision"] == "interactive"
        assert result["approval"]["revision"] == gate["revision"]


def ready_snapshot(limit):
    return {
        "plan": ["failed", "sibling", "successor"],
        "dependencies": {
            "failed": [],
            "sibling": [],
            "successor": ["failed", "sibling"],
        },
        "beads_ready": ["successor", "sibling", "failed"],
        "verified_closed": [],
        "reserved": [],
        "held": ["failed"],
        "write_sets": {
            "failed": ["Skills/failed/SKILL.md"],
            "sibling": ["Skills/sibling/SKILL.md"],
            "successor": ["Skills/successor/SKILL.md"],
        },
        "limit": limit,
    }


def select_ready(snapshot, *, entrypoint):
    skill = ROOT / "Skills/development-workflows" / entrypoint
    contract = json.loads((skill / "contract.json").read_bytes())
    assert {
        "kind": "data",
        "target": "../../../scripts/select_ready_work.py",
    } in contract["dependencies"]
    assert "../../../scripts/select_ready_work.py" in (skill / "SKILL.md").read_text()
    return subprocess.run(
        [sys.executable, "-B", str(READY)],
        input=json.dumps(snapshot),
        capture_output=True,
        text=True,
        timeout=15,
    )


@pytest.mark.parametrize(("entrypoint", "limit"), SCHEDULERS)
def test_w07_halted_dependency_allows_only_independent_sibling(entrypoint, limit):
    snapshot = ready_snapshot(limit)
    first = select_ready(snapshot, entrypoint=entrypoint)
    assert first.returncode == 0, first.stderr
    assert json.loads(first.stdout)["dispatch"] == ["sibling"]
    snapshot["reserved"] = ["sibling"]
    interrupted = select_ready(snapshot, entrypoint=entrypoint)
    assert interrupted.returncode == 0, interrupted.stderr
    assert json.loads(interrupted.stdout)["dispatch"] == []
    snapshot.update(reserved=[], verified_closed=["sibling"], beads_ready=["successor"])
    resumed = select_ready(snapshot, entrypoint=entrypoint)
    assert resumed.returncode == 0, resumed.stderr
    assert json.loads(resumed.stdout) == {
        "dispatch": [],
        "blocked": {"failed": "held", "successor": "predecessor not verified"},
    }
    snapshot.update(held=[], verified_closed=["sibling", "failed"])
    recovered = select_ready(snapshot, entrypoint=entrypoint)
    assert recovered.returncode == 0, recovered.stderr
    assert json.loads(recovered.stdout)["dispatch"] == ["successor"]


@pytest.mark.parametrize(("entrypoint", "limit"), SCHEDULERS)
def test_w07_same_skill_collision_uses_plan_order_and_explicit_writes(
    entrypoint, limit
):
    snapshot = ready_snapshot(limit)
    snapshot.update(held=[], dependencies=dict.fromkeys(snapshot["plan"], []))
    snapshot["write_sets"]["sibling"].append(snapshot["write_sets"]["failed"][0])
    additional = ["successor"] if limit > 1 else []
    first = select_ready(snapshot, entrypoint=entrypoint)
    assert first.returncode == 0, first.stderr
    assert json.loads(first.stdout)["dispatch"] == ["failed", *additional]
    snapshot["reserved"] = ["failed"]
    resumed = select_ready(snapshot, entrypoint=entrypoint)
    assert resumed.returncode == 0, resumed.stderr
    assert json.loads(resumed.stdout)["dispatch"] == ["successor"]
    assert json.loads(resumed.stdout)["blocked"]["sibling"] == "overlapping writes"
    snapshot["write_sets"].pop("failed")
    unknown = select_ready(snapshot, entrypoint=entrypoint)
    assert unknown.returncode != 0
    assert "reservation" in unknown.stderr
    snapshot.update(
        reserved=[], verified_closed=["failed"], beads_ready=["successor", "sibling"]
    )
    after_release = select_ready(snapshot, entrypoint=entrypoint)
    assert after_release.returncode == 0, after_release.stderr
    assert json.loads(after_release.stdout)["dispatch"] == ["sibling", *additional]


@pytest.mark.parametrize(("entrypoint", "limit"), SCHEDULERS)
def test_w07_dependency_back_edge_is_rejected(entrypoint, limit):
    snapshot = ready_snapshot(limit)
    snapshot["dependencies"]["failed"] = ["successor"]
    result = select_ready(snapshot, entrypoint=entrypoint)
    assert result.returncode != 0
    assert result.stdout == ""
    assert "cycle" in result.stderr.lower()


@pytest.mark.parametrize("entrypoint", ["do-autopilot", "do-multiagent"])
def test_w07_a21_skill_invocation_back_edge_is_rejected(entrypoint):
    contracts = validate_contracts(ROOT)["skills"]
    entries = {name: ROOT / contract["entry"] for name, contract in contracts.items()}
    links = {
        name: markdown_links(frontmatter(path)[2]) for name, path in entries.items()
    }
    assert {"kind": "invoke", "target": "do-feature"} in contracts[entrypoint][
        "dependencies"
    ]
    contracts[entrypoint]["callers"].append("do-feature")
    contracts["do-feature"]["dependencies"].append(
        {"kind": "invoke", "target": entrypoint}
    )
    links["do-feature"].append(
        ("Invoke procedure: fixture back edge", f"../{entrypoint}/SKILL.md")
    )
    with pytest.raises(ValueError, match="Procedure cycle:"):
        validate_edges(entries, contracts, links)


@pytest.mark.parametrize(("entrypoint", "limit"), SCHEDULERS)
def test_w07_reopened_issue_cannot_release_a_successor(entrypoint, limit):
    snapshot = ready_snapshot(limit)
    snapshot.update(held=[], verified_closed=["failed"])
    result = select_ready(snapshot, entrypoint=entrypoint)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "dispatch": ["sibling"],
        "blocked": {
            "failed": "inconsistent closure evidence",
            "successor": "predecessor not verified",
        },
    }


@pytest.mark.parametrize(("entrypoint", "limit"), SCHEDULERS)
def test_w07_reopened_issue_invalidates_dependent_closures(entrypoint, limit):
    snapshot = ready_snapshot(limit)
    snapshot["plan"].insert(1, "previously-accepted")
    snapshot["dependencies"].update(
        {"previously-accepted": ["failed"], "successor": ["previously-accepted"]}
    )
    snapshot.update(
        verified_closed=["failed", "previously-accepted"],
        beads_ready=["sibling", "successor"],
    )
    result = select_ready(snapshot, entrypoint=entrypoint)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "dispatch": ["sibling"],
        "blocked": {
            "failed": "inconsistent closure evidence",
            "previously-accepted": "inconsistent closure evidence",
            "successor": "predecessor not verified",
        },
    }


@pytest.mark.parametrize(("entrypoint", "limit"), SCHEDULERS)
def test_w07_competing_reservations_cannot_dispatch(entrypoint, limit):
    snapshot = ready_snapshot(limit)
    snapshot["reserved"] = ["failed", "sibling"]
    snapshot["write_sets"]["sibling"] = snapshot["write_sets"]["failed"]
    result = select_ready(snapshot, entrypoint=entrypoint)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "Competing reservations" in result.stderr


def test_w07_duplicate_snapshot_keys_cannot_override_a_hold():
    snapshot = json.dumps(ready_snapshot(1)).replace(
        '"held":', '"held": [], "held":', 1
    )
    result = subprocess.run(
        [sys.executable, "-B", str(READY)],
        input=snapshot,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 1
    assert result.stdout == ""
    assert "Duplicate JSON key: held" in result.stderr


@pytest.mark.parametrize("kind", ["memory", "orchestrator"])
@pytest.mark.parametrize("entrypoint", ["do-feature", "do-autopilot", "do-multiagent"])
def test_r30_standing_opt_in_requires_exact_gate_and_revision(
    registry_file, kind, entrypoint
):
    approval = {
        "gate": "plan",
        "revision": "current",
        "risk": "low",
        "evidence": "strong",
        "evidence_ref": "fixture",
    }
    for scope in (
        {"gate": "design", "revision": "current"},
        {"gate": "plan", "revision": "previous"},
        {"gate": "design", "revision": "previous"},
        {},
    ):
        opt_in = {"kind": kind, "source": "fixture/opt-in", "scope": scope}
        candidate = dict(approval, opt_in=opt_in)
        blocked = preview(registry_file, entrypoint=entrypoint, approval=candidate)
        assert blocked["status"] == "hold"
        assert blocked["approval"]["decision"] == "interactive"
        explicit = preview(
            registry_file,
            entrypoint=entrypoint,
            approval=candidate,
            arguments=["--auto-approve"],
        )
        assert explicit["status"] == "preview"
        assert explicit["approval"]["decision"] == "auto-approve"
        assert explicit["approval"]["source"] == "--auto-approve"

    exact = {
        "kind": kind,
        "source": "fixture/opt-in",
        "scope": {"gate": "plan", "revision": "current"},
    }
    allowed = preview(
        registry_file, entrypoint=entrypoint, approval=dict(approval, opt_in=exact)
    )
    assert allowed["approval"]["decision"] == "auto-approve"
    assert allowed["approval"]["source"] == "fixture/opt-in"
    ask = preview(
        registry_file,
        entrypoint=entrypoint,
        approval=dict(approval, opt_in=exact),
        arguments=["--ask"],
    )
    assert ask["status"] == "hold"
    assert ask["approval"]["decision"] == "interactive"
    conflict = preview(
        registry_file,
        entrypoint=entrypoint,
        approval=dict(approval, opt_in=exact),
        arguments=["--auto-approve", "--ask"],
    )
    assert conflict["status"] == "hold"
    assert "Conflicting explicit approval options" in conflict["reason"]
    unknown = preview(
        registry_file,
        entrypoint=entrypoint,
        approval=dict(approval, opt_in=exact | {"kind": "unknown"}),
    )
    assert unknown["status"] == "hold"


@pytest.fixture
def staged_registry(safe_tmp_path):
    root = safe_tmp_path / "staged"
    root.mkdir()
    home = safe_tmp_path / "home"
    home.mkdir()
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "PRE_COMMIT_HOME": str(safe_tmp_path / "pre-commit-cache"),
    }

    def run(*command):
        return subprocess.run(
            command, cwd=root, env=env, text=True, capture_output=True, timeout=45
        )

    assert run("git", "init", "--quiet", "--template=").returncode == 0
    for target in (
        REGISTRY,
        Path("scripts/resolve_route.py"),
        Path(".pre-commit-config.yaml"),
    ):
        (root / target).parent.mkdir(parents=True, exist_ok=True)
        if (ROOT / target).is_file():
            shutil.copyfile(ROOT / target, root / target)
    assert run("git", "add", ".").returncode == 0
    initial = run(
        "git",
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.test",
        "commit",
        "--quiet",
        "-m",
        "fixture baseline",
    )
    assert initial.returncode == 0, initial.stderr
    return root, run


@pytest.mark.parametrize(
    ("change", "route", "risk", "gates", "required_evidence"),
    [
        ("Bounded shipped edit", "Lite", "low", ("lite-plan",), "sensitive"),
        ("Reproducible low-risk bug", "Bug fix", "low", (), "failing assertion"),
        (
            "New module",
            "Full",
            "medium",
            ("discovery", "design", "plan"),
            "interfaces",
        ),
        (
            "Breaking contract",
            "Full",
            "high",
            ("discovery", "design", "plan"),
            "compatibility",
        ),
        ("Document-only change", "Document edit", None, (), "consumer"),
    ],
)
def test_w06_entry_routes_and_required_holds(
    registry_file, change, route, risk, gates, required_evidence
):
    skill = ROOT / "Skills/development-workflows/do-feature/SKILL.md"
    lines = skill.read_text().splitlines()
    matches = [line for line in lines if line.startswith(f"| {change} |")]
    assert len(matches) == 1, f"Missing or ambiguous route for {change}"
    _, selected, gate_names, evidence = (
        cell.strip() for cell in matches[0].strip("|").split("|")
    )
    assert selected == route
    expected_gates = gate_names.replace("`", "").split(", ") if gates else []
    assert expected_gates == list(gates)
    if not gates:
        assert gate_names == "—"
    assert required_evidence in evidence

    for gate in gates:
        approval = {
            "gate": gate,
            "revision": f"fixture-{gate}",
            "risk": risk,
            "evidence": "weak",
            "evidence_ref": f"fixture/{route}/{gate}",
        }
        operation = {
            "discovery": "comprehension",
            "design": "planning",
            "plan": "planning",
            "lite-plan": "planning",
        }[gate]
        strict = preview(
            registry_file, operation=operation, arguments=["--ask"], approval=approval
        )
        assert strict["status"] == "hold"
        assert strict["approval"]["decision"] == "interactive"
        opted_in = preview(
            registry_file,
            operation=operation,
            arguments=["--auto-approve"],
            approval=approval,
        )
        if route == "Lite":
            assert opted_in["approval"]["decision"] == "auto-approve"
            assert opted_in["approval"]["record_open_questions"] is True
        else:
            assert opted_in["status"] == "hold"
            assert opted_in["approval"]["decision"] == "interactive"


def test_w06_escalation_cannot_reuse_lite_plan_opt_in(registry_file):
    approval = {
        "gate": "lite-plan",
        "revision": "bounded-edit",
        "risk": "low",
        "evidence": "strong",
        "evidence_ref": "fixture/approved-lite-plan",
        "opt_in": {
            "kind": "memory",
            "source": "fixture/scoped-feedback",
            "scope": {"gate": "lite-plan", "revision": "bounded-edit"},
        },
    }
    assert preview(registry_file, approval=approval)["status"] == "preview"
    for gate in ("design", "plan"):
        expanded = approval | {
            "gate": gate,
            "revision": "breaking-interface",
            "risk": "high",
            "evidence_ref": "fixture/contract-expansion",
        }
        result = preview(registry_file, approval=expanded)
        assert result["status"] == "hold"
        assert result["approval"]["decision"] == "interactive"
        assert result["approval"]["source"] is None


@pytest.mark.parametrize("old_flag", ["--auto-approve", "-y"])
@pytest.mark.parametrize("entrypoint", ["do-feature", "do-autopilot", "do-multiagent"])
def test_w06_escalation_requires_fresh_authority_for_all_full_gates(
    registry_file, old_flag, entrypoint
):
    previous = {
        "gate": "lite-plan",
        "revision": "bounded-edit",
        "risk": "low",
        "evidence": "strong",
        "evidence_ref": "fixture/approved-lite-plan",
    }
    original = ["--lite", old_flag]
    assert (
        preview(
            registry_file, entrypoint=entrypoint, arguments=original, approval=previous
        )["approval"]["decision"]
        == "auto-approve"
    )
    for gate, operation in (
        ("discovery", "comprehension"),
        ("design", "planning"),
        ("plan", "planning"),
    ):
        expanded = previous | {
            "gate": gate,
            "revision": f"new-module-{gate}",
            "risk": "medium",
            "evidence_ref": "fixture/expanded-scope",
        }
        inputs = {
            "entrypoint": entrypoint,
            "operation": operation,
            "approval": expanded,
        }
        # A stale explicit flag would still authorize the gate in the resolver.
        stale = preview(registry_file, arguments=original, **inputs)
        assert stale["approval"]["decision"] == "auto-approve"
        default = preview(registry_file, **inputs)
        assert default["status"] == "hold"
        assert default["approval"]["decision"] == "interactive"
        assert default["approval"]["source"] is None
        forced = preview(registry_file, arguments=["--ask"], **inputs)
        assert forced["status"] == "hold"
        assert forced["approval"]["source"] == "--ask"
        fresh = preview(registry_file, arguments=[old_flag], **inputs)
        assert fresh["status"] == "preview"
        assert fresh["approval"]["decision"] == "auto-approve"

    reference = ROOT / "Skills/development-workflows/do-feature/reference.md"
    instructions = " ".join(reference.read_text().split())
    assert "Close the prior invocation" in instructions
    assert "retired approval flags, standing opt-in or manual approvals" in instructions
    assert "Preserve restrictions and an active `--ask`" in instructions
    assert (
        "hold until the user supplies fresh authority for the expanded scope"
        in instructions
    )


def test_w06_medium_with_two_viable_approaches_is_weak_evidence(registry_file):
    approval = {
        "gate": "design",
        "revision": "two-viable-options",
        "risk": "medium",
        "evidence": "weak",
        "evidence_ref": "fixture/two-viable-approaches",
    }
    result = preview(registry_file, arguments=["--auto-approve"], approval=approval)
    assert result["status"] == "hold"
    assert result["approval"]["decision"] == "interactive"

    skill = ROOT / "Skills/development-workflows/do-feature/SKILL.md"
    instructions = " ".join(skill.read_text().split())
    assert "exactly one justified dominant approach" in instructions
    assert "every material alternative" in instructions
    assert "Two viable approaches count as **weak** evidence" in instructions


@pytest.mark.parametrize(
    ("case", "diagnostic"),
    [
        ("valid", None),
        ("missing-reference", "missing-binding"),
        ("legacy-role-reference", "missing-legacy-model"),
        ("planner-alias", "no independent reviewer"),
    ],
)
def test_registry_only_pre_commit_selects_real_gate(staged_registry, case, diagnostic):
    pre_commit = shutil.which("pre-commit")
    if pre_commit is None:
        pytest.skip(
            "pre-commit is required to exercise the staged registry path filter"
        )
    root, run = staged_registry

    def change(registry):
        if case == "missing-reference":
            registry["routing_preview"]["bindings"]["complex"]["mode_ref"] = (
                "missing-binding"
            )
        elif case == "legacy-role-reference":
            registry["roles"]["reviewer"]["models"] = ["missing-legacy-model"]
        elif case == "planner-alias":
            registry["routing_preview"]["bindings"]["independent"] = {
                "mode_ref": "balanced",
                "effort": "high",
            }
            registry["routing_preview"]["bindings"]["external"] = {
                "mode_ref": "balanced",
                "effort": "low",
            }
        else:
            registry["updated"] = "synthetic-registry-only-update"

    mutate(root / REGISTRY, change)
    assert run("git", "add", str(REGISTRY)).returncode == 0
    assert run("git", "status", "--porcelain=v1").stdout.splitlines() == [
        f"M  {REGISTRY}"
    ]
    gate = run(pre_commit, "run", "routing-registry")
    assert gate.returncode == int(diagnostic is not None), gate.stdout + gate.stderr
    assert (diagnostic or "Passed") in gate.stdout


def vacancy_preview(
    registry, *, entrypoint="v-update", operation="extraction", **options
):
    source = request(registry, entrypoint=entrypoint, operation=operation)
    return preview(registry, **(source | {"vacancy_operation_routing": True} | options))


def test_w09_operation_routing_requires_separate_opt_in(registry_file):
    held = vacancy_preview(registry_file, vacancy_operation_routing=False)
    assert held["status"] == "hold"
    report = vacancy_preview(registry_file, input_data=["synthetic"])
    assert selection(report)["binding"] == "extract"
    assert report["data_destination"] == "local"
    assert report["effect_scope"] == "read-only"
    assert not report["fallback"]["reserves"]
    for entrypoint in ("customer-tz", "git-finish", "do-feature"):
        assert (
            vacancy_preview(
                registry_file, entrypoint=entrypoint, input_data=["synthetic"]
            )["status"]
            == "hold"
        )


@pytest.mark.parametrize("mode", ["fast", "balanced", "glm", "default"])
def test_w09_extraction_cannot_override_a_pinned_cloud_route(registry_file, mode):
    held = vacancy_preview(
        registry_file, arguments=[f"--mode={mode}"], input_data=["synthetic"]
    )
    assert held["status"] == "hold"
    assert held["selection"] is None
    local = vacancy_preview(
        registry_file, arguments=["--mode=local"], input_data=["synthetic"]
    )
    assert selection(local)["binding"] == "local"
    assert local["effect_scope"] == "read-only"


def test_w09_nested_local_restrictions_and_tools_are_inherited(registry_file):
    data = request(registry_file, entrypoint="v-review-round", operation="extraction")
    scope = dict(data["scope"], local_only=True)
    cloud = vacancy_preview(
        registry_file,
        entrypoint="v-review-round",
        scope=scope,
        input_data=["synthetic"],
    )
    assert cloud["status"] == "hold"
    assert "locally initiated" in cloud["reason"]
    unavailable = vacancy_preview(
        registry_file,
        entrypoint="v-review-round",
        scope=scope,
        input_data=["synthetic"],
        session=dict(local_session(), model="unavailable"),
        observations=[],
    )
    assert unavailable["status"] == "hold"
    assert not unavailable["fallback"]["reserves"]
    denied_tool = vacancy_preview(
        registry_file, input_data=["synthetic"], required_tools=["web-search"]
    )
    assert denied_tool["status"] == "hold"
    assert denied_tool["permitted_tools"] == []
    assert vacancy_preview(registry_file, input_data=["private"])["status"] == "hold"


def test_w09_public_retrieval_needs_a_working_authorized_tool(registry_file):
    options = {
        "entrypoint": "v-research",
        "operation": "retrieval",
        "required_tools": ["web-search"],
        "input_data": ["public-query"],
        "observations": [
            observed(LUNA, "low", tools=search_evidence("advertised")),
            observed(SOL, "low", tools=search_evidence("working")),
        ],
        "signals": ["stale-result", "contradictory-sources", "throttled-index"],
    }
    collection = vacancy_preview(registry_file, **options)
    assert selection(collection)["model"] == SOL
    assert collection["retrieval_verified"] is False
    assert collection["follow_up"] == [
        "alternate-queries",
        "alternate-index",
        "open-primary-sources",
        "analysis",
    ]
    for override in (
        {"observations": options["observations"][:1]},
        {"input_data": ["private", "public-query"]},
        {"required_tools": []},
        {"entrypoint": "v-draft-reply"},
    ):
        held = vacancy_preview(registry_file, **(options | override))
        assert held["status"] == "hold"
        assert not held["retrieval_verified"]
    synthesize = vacancy_preview(
        registry_file,
        entrypoint="v-research",
        operation="analysis",
        input_data=["public-query"],
        signals=options["signals"],
    )
    assert selection(synthesize)["effort"] == "xhigh"
    assert synthesize["gaps"] == options["signals"]
    assert synthesize["effect_scope"] == "read-only"


@pytest.fixture
def vacancy_public_context():
    return {
        "public_queries": {
            "original": "Example Orbit careers remote policy",
            "alternate": "Example Orbit engineering workplace policy official",
        },
        "correspondence": "FIXTURE_PRIVATE_CORRESPONDENCE",
        "attachments": ["FIXTURE_PRIVATE_ATTACHMENT.bin"],
        "history": "FIXTURE_PRIVATE_HISTORY",
    }


class FixtureVacancySearch:
    """Two offline indexes with tool-observed queries and independently opened pages."""

    stale = "https://archive.example.test/example-orbit-2025"
    policy = "https://example-orbit.test/company/workplace"
    posting = "https://example-orbit.test/careers/engineering"

    def __init__(self):
        self.events = []
        self.documents = {
            self.stale: ("2025-01-02", "The archive lists a mixed schedule."),
            self.policy: (
                "2031-03-01",
                "Engineering roles can work remotely worldwide.",
            ),
            self.posting: (
                "2031-03-05",
                "The engineering role requires office attendance.",
            ),
        }

    def search(self, index, packet):
        assert packet.keys() == {"query"}
        query = packet["query"]
        if index == "exa" and "official" in query:
            self.events.append(("search", index, query, "throttled", ()))
            return ()
        hits = (self.stale,) if index == "exa" else (self.policy, self.posting)
        self.events.append(("search", index, query, "success", hits))
        return hits

    def open(self, url):
        assert any(event[0] == "search" and url in event[4] for event in self.events)
        page = self.documents.get(url)
        self.events.append(("open", url, page))
        return page


def fixture_lookup(route, tool, authorized_queries, query_name):
    if route["status"] != "preview" or query_name not in authorized_queries:
        return ()
    assert route["operation"] == "retrieval"
    assert route["data"] == ["public-query"]
    assert route["permitted_tools"] == ["web-search"]
    index = route["tool_evidence"]["web-search"]["destination"]
    assert index in route["scope"]["destinations"]
    query = authorized_queries[query_name]
    before = len(tool.events)
    results = tool.search(index, {"query": query})
    success = ("search", index, query, "success", results)
    return results if success in tool.events[before:] else ()


def vacancy_lookup_route(registry, observations, *, allow_parallel=False, **options):
    source = request(registry, entrypoint="v-research", operation="retrieval")
    if allow_parallel:
        source["scope"]["destinations"].append("parallel")
    return vacancy_preview(
        registry,
        **(
            source
            | {
                "required_tools": ["web-search"],
                "input_data": ["public-query"],
                "observations": observations,
            }
            | options
        ),
    )


def test_w09_r15_query_capture_excludes_private_context(
    registry_file, vacancy_public_context
):
    tool = FixtureVacancySearch()
    observations = [observed(LUNA, "low", tools=search_evidence("working"))]
    approved = vacancy_public_context["public_queries"]
    held = vacancy_lookup_route(
        registry_file, observations, input_data=["public-query", "private"]
    )
    assert fixture_lookup(held, tool, approved, "original") == ()
    route = vacancy_lookup_route(registry_file, observations)
    assert fixture_lookup(route, tool, approved, "correspondence") == ()
    assert tool.events == []
    assert fixture_lookup(route, tool, approved, "original") == (tool.stale,)
    assert tool.events == [
        ("search", "exa", approved["original"], "success", (tool.stale,))
    ]
    assert "FIXTURE_PRIVATE_" not in json.dumps(tool.events)


def test_w09_r16_requires_actual_success_from_authorized_alternative(
    registry_file, vacancy_public_context, monkeypatch
):
    tool = FixtureVacancySearch()
    advertised = observed(LUNA, "low", tools=search_evidence("advertised"))
    working = observed(SOL, "low", tools=search_evidence("working"))
    approved = vacancy_public_context["public_queries"]
    unavailable = vacancy_lookup_route(registry_file, [advertised])
    assert fixture_lookup(unavailable, tool, approved, "original") == ()
    assert tool.events == []
    route = vacancy_lookup_route(registry_file, [advertised, working])
    assert selection(route)["model"] == SOL
    assert route["retrieval_verified"] is False
    with monkeypatch.context() as patch:
        patch.setattr(tool, "search", lambda *_: (tool.stale,))
        assert fixture_lookup(route, tool, approved, "original") == ()
        assert tool.events == []
    assert fixture_lookup(route, tool, approved, "original") == (tool.stale,)
    assert tool.events == [
        ("search", "exa", approved["original"], "success", (tool.stale,))
    ]


def test_w09_r17_alternate_queries_open_conflicting_dated_sources(
    registry_file, vacancy_public_context
):
    tool = FixtureVacancySearch()
    approved = vacancy_public_context["public_queries"]
    exa = [observed(LUNA, "low", tools=search_evidence("working"))]
    original = vacancy_lookup_route(registry_file, exa)
    (stale,) = fixture_lookup(original, tool, approved, "original")
    assert tool.open(stale)[0] < "2031-03-01"
    broaden = vacancy_lookup_route(registry_file, exa, signals=["stale-result"])
    assert broaden["follow_up"] == [
        "alternate-queries",
        "alternate-index",
        "open-primary-sources",
        "analysis",
    ]
    assert fixture_lookup(broaden, tool, approved, "alternate") == ()
    assert tool.events[-1] == ("search", "exa", approved["alternate"], "throttled", ())
    gaps = ["stale-result", "throttled-index"]
    alternate_tool = search_evidence("working")
    alternate_tool["web-search"]["destination"] = "parallel"
    parallel = [observed(SOL, "low", tools=alternate_tool)]
    unauthorized = vacancy_lookup_route(registry_file, parallel, signals=gaps)
    assert unauthorized["status"] == "hold"
    assert fixture_lookup(unauthorized, tool, approved, "alternate") == ()
    assert len(tool.events) == 3
    alternative = vacancy_lookup_route(
        registry_file, parallel, allow_parallel=True, signals=gaps
    )
    hits = fixture_lookup(alternative, tool, approved, "alternate")
    assert tool.events[-1] == (
        "search",
        "parallel",
        approved["alternate"],
        "success",
        hits,
    )
    passages = {url: tool.open(url) for url in hits}
    assert passages == {
        "https://example-orbit.test/company/workplace": (
            "2031-03-01",
            "Engineering roles can work remotely worldwide.",
        ),
        "https://example-orbit.test/careers/engineering": (
            "2031-03-05",
            "The engineering role requires office attendance.",
        ),
    }
    assert tool.events[-2:] == [("open", url, page) for url, page in passages.items()]
    gaps.append("contradictory-sources")
    analysis = vacancy_preview(
        registry_file,
        entrypoint="v-research",
        operation="analysis",
        input_data=["public-query"],
        signals=gaps,
    )
    assert selection(analysis)["effort"] == "xhigh"
    assert analysis["gaps"] == gaps
    assert "FIXTURE_PRIVATE_" not in json.dumps(tool.events)


def provisional_request(registry):
    options = request(registry, operation="review", review=review_context())
    options["review"]["provisional"] = True
    options["scope"]["providers"] = ["openai"]
    for row in options["observations"]:
        if row["model"] == REVIEWER:
            del row["identity"]
    return options


def test_provisional_review_never_claims_attestation(registry_file):
    options = provisional_request(registry_file)
    result = preview(registry_file, **options)
    assert result["status"] == "preview"
    candidate = result["selection"]
    assert candidate["identity"] is None
    assert candidate["provisional"] is True
    assert candidate["prospective_family"] == REVIEWER
    assert candidate["catalog_revision"] == CATALOG
    assert result["launch_allowed"] is False
    del options["review"]["provisional"]
    assert preview(registry_file, **options)["status"] == "review_pending"


@pytest.mark.parametrize(
    "problem",
    [
        "author",
        "prior",
        "missing-catalog",
        "stale",
        "malformed",
        "family",
        "alias",
        "provider",
        "unavailable",
        "wrong-type",
        "null",
        "disabled",
    ],
)
def test_provisional_review_keeps_exclusions(registry_file, problem):
    options = provisional_request(registry_file)
    review = options["review"]
    row = next(item for item in options["observations"] if item["model"] == REVIEWER)
    authors = review["history"]["contributors"]
    if problem == "author":
        del authors[0]["identity"]
    elif problem == "prior":
        review["attempts"] = [
            dict(observed(REVIEWER, "high", family=REVIEWER), outcome="timeout-stopped")
        ]
    elif problem == "missing-catalog":
        del options["catalog_revisions"]["openai"]
    elif problem == "stale":
        row["catalog_revision"] = "old"
    elif problem == "malformed":
        row["identity"] = {}
    elif problem == "family":
        row["identity"] = observed(REVIEWER, "high", family=SOL)["identity"]
    elif problem == "alias":
        authors.append(
            dict(observed(REVIEWER, "xhigh", family=REVIEWER), role="planner")
        )
    elif problem == "provider":
        options["arguments"] = ["--reviewer=external"]
    elif problem == "unavailable":
        row["available"] = False
    elif problem == "wrong-type":
        review["provisional"] = 1
    elif problem == "null":
        row["identity"] = None
    else:
        review["provisional"] = False
    assert preview(registry_file, **options)["status"] == "review_pending"


def test_provisional_requires_review_operation(registry_file):
    result = preview(registry_file, operation="planning", review={"provisional": True})
    assert result["status"] == "hold"


def test_provisional_legacy_family_exclusion(registry_file):
    options = provisional_request(registry_file)
    options["scope"]["providers"] = ["ZAI"]
    options["arguments"] = ["--reviewer=external"]
    for row in options["observations"]:
        if row["provider"] == "ZAI":
            row.pop("identity", None)
    assert (
        preview(registry_file, **options)["selection"]["prospective_family"]
        == "glm-5.3"
    )
    alias = observed(
        "fable", "high", provider="ZAI", runner="claude-glm", family="glm-5.3"
    )
    options["review"]["history"]["contributors"].append(dict(alias, role="planner"))
    result = preview(registry_file, **options)
    assert result["status"] == "review_pending"
    assert result["rejections"][0]["reason"] == "contributor identity"


def repaired_attempt(model=REVIEWER, ref="old-review", issue="startup"):
    digest = hashlib.sha256(ref.encode()).hexdigest()
    return {
        **observed(model, "high", family=model),
        "outcome": "negative",
        "rejection": {
            "operation_ref": ref,
            "answer_sha256": digest,
            "family": model,
            "verdict": "READY WITH FIXES",
            "base_revision": "base-1",
            "plan_revision": "plan-2",
            "change_revision": "rejected-1",
            "findings": [issue],
            "unproven": [],
        },
        "reconciliation": {
            "answer_sha256": digest,
            "change_revision": "change-3",
            "resolutions": {
                issue: {
                    "investigation": "reproduction",
                    "fix": "patch",
                    "check": "recheck-" + issue,
                    "status": "passed",
                    "evidence": "pass-" + issue,
                }
            },
        },
    }


def test_repaired_review_requires_fresh_family_and_checks(registry_file):
    context = review_context(attempts=[repaired_attempt()])
    result = preview(registry_file, operation="review", review=context)
    assert result["status"] == "preview", result["reason"]
    assert result["review"]["attempted_families"] == [REVIEWER]
    assert result["review"]["rechecks"] == {"recheck-startup": "pass-startup"}
    assert result["review"]["rejected_operations"] == ["old-review"]
    assert selection(result)["model"] == "glm-5.3"
    assert result["launch_allowed"] is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("rejection.verdict", "READY"),
        ("rejection.base_revision", "other"),
        ("rejection.plan_revision", "other"),
        ("rejection.change_revision", "change-3"),
        ("rejection.change_revision", "change-3 "),
        ("rejection.change_revision", "CHANGE-3"),
        ("rejection.family", SOL),
        ("rejection.operation_ref", ""),
        ("rejection.answer_sha256", "a" * 64),
        ("rejection.findings", []),
        ("rejection.findings", ["startup", "startup"]),
        ("rejection.unproven", ["startup"]),
        ("rejection.unproven", ["missing"]),
        ("reconciliation.answer_sha256", "incomplete"),
        ("reconciliation.change_revision", "rejected-1"),
        ("reconciliation.resolutions", {}),
        ("resolution.investigation", " "),
        ("resolution.fix", ""),
        ("resolution.status", "failed"),
        ("resolution.evidence", None),
        ("resolution.check", ""),
        ("outcome", "fixed"),
        ("outcome", "unavailable"),
        ("identity", {}),
    ],
)
def test_repaired_review_rejects_bad_evidence(registry_file, field, value):
    attempt = repaired_attempt()
    parent, _, key = field.rpartition(".")
    target = attempt[parent] if parent in attempt else attempt
    if parent == "resolution":
        target = attempt["reconciliation"]["resolutions"]["startup"]
    target[key] = value
    context = review_context(attempts=[attempt])
    assert (
        preview(registry_file, operation="review", review=context)["status"]
        == "review_pending"
    )


def test_repaired_review_is_not_plan_approval(registry_file):
    context = review_context(attempts=[repaired_attempt()])
    context["reviewed_material"] = "plan"
    del context["change_revision"], context["history"]["change_revision"]
    assert (
        preview(registry_file, operation="review", review=context)["status"]
        == "review_pending"
    )


def test_repaired_review_tracks_every_rejection(registry_file):
    first = repaired_attempt()
    second = repaired_attempt(LUNA, "second-review", "coverage")
    old = second["rejection"]
    old.update(
        verdict="NOT READY",
        change_revision="rejected-2",
        findings=[],
        unproven=["coverage"],
    )
    context = review_context(attempts=[first, second])
    result = preview(registry_file, operation="review", review=context)
    assert result["status"] == "preview"
    assert result["review"]["rechecks"] == {
        "recheck-startup": "pass-startup",
        "recheck-coverage": "pass-coverage",
    }
    assert set(result["review"]["attempted_families"]) == {REVIEWER, LUNA}
    first["reconciliation"]["change_revision"] = "rejected-2"
    assert (
        preview(registry_file, operation="review", review=context)["status"]
        == "review_pending"
    )


@pytest.mark.parametrize("duplicate", ["answer", "operation", "check", "evidence"])
def test_repaired_review_rejects_duplicates(registry_file, duplicate):
    first = repaired_attempt()
    second = repaired_attempt(LUNA, "second-review", "coverage")
    if duplicate == "answer":
        for key in ("rejection", "reconciliation"):
            second[key]["answer_sha256"] = first[key]["answer_sha256"]
    elif duplicate == "operation":
        second["rejection"]["operation_ref"] = "old-review"
    else:
        second["reconciliation"]["resolutions"]["coverage"][duplicate] = first[
            "reconciliation"
        ]["resolutions"]["startup"][duplicate]
    context = review_context(attempts=[first, second])
    assert (
        preview(registry_file, operation="review", review=context)["status"]
        == "review_pending"
    )


def test_repaired_review_keeps_alias_and_scope_exclusions(registry_file):
    attempt = repaired_attempt()
    context = review_context(attempts=[attempt])
    options = request(registry_file, operation="review", review=context)
    options["scope"]["providers"] = ["openai"]
    result = preview(registry_file, **options)
    assert result["status"] == "review_pending"
    assert result["rejections"][0]["reason"] == "attempted identity"
    context["history"]["contributors"].append(
        dict(
            observed(
                "fable", "high", provider="ZAI", runner="claude-glm", family="glm-5.3"
            ),
            role="planner",
        )
    )
    assert (
        preview(registry_file, operation="review", review=context)["status"]
        == "review_pending"
    )


def worklog_review(registry, *, repaired=False):
    contributors = [
        dict(observed(LEAD, "medium", family=LEAD), role=role)
        for role in ("coordinator", "planner", "author")
    ]
    review = review_context(contributors=contributors)
    if repaired:
        attempt = repaired_attempt(issue="extra-cr")
        attempt["rejection"]["findings"].append("bare-quote")
        attempt["reconciliation"]["resolutions"]["bare-quote"] = {
            "investigation": "quote-reproduction",
            "fix": "quote-validation",
            "check": "recheck-quote",
            "status": "passed",
            "evidence": "pass-quote",
        }
        review["attempts"].append(attempt)
    options = request(registry, operation="review", review=review)
    options["session"].update(observed(LEAD, "medium", family=LEAD))
    options["scope"].update(providers=["openai"], destinations=["openai"])
    return options


def test_worklog_same_provider_after_two_repairs(registry_file):
    initial = preview(registry_file, **worklog_review(registry_file))
    assert selection(initial)["model"] == REVIEWER
    assert selection(initial)["effort"] == "high"
    options = worklog_review(registry_file, repaired=True)
    revised = preview(registry_file, **options)
    assert revised["status"] == "preview", revised["reason"]
    assert selection(revised)["provider"] == "openai"
    assert selection(revised)["model"] == SOL
    assert selection(revised)["effort"] == "high"
    assert revised["review"]["rechecks"] == {
        "recheck-extra-cr": "pass-extra-cr",
        "recheck-quote": "pass-quote",
    }
    assert [r["selection"] for r in initial["fallback"]["reserves"]] == [
        selection(revised)
    ]
    assert not revised["fallback"]["reserves"]


@pytest.mark.parametrize(
    "reason", ["author", "unknown-author", "unavailable", "prior", "missing-proof"]
)
def test_worklog_exhaustion_stays_in_scope(registry_file, reason):
    options = worklog_review(registry_file, repaired=True)
    history = options["review"]["history"]
    if reason == "author":
        history["contributors"].append(
            dict(observed(SOL, "low", family=SOL), role="author")
        )
    elif reason == "unknown-author":
        del history["contributors"][-1]["identity"]
        options["review"]["provisional"] = True
    elif reason == "prior":
        options["review"]["attempts"].append(
            dict(observed(SOL, "medium", family=SOL), outcome="unavailable")
        )
    else:
        for item in options["observations"]:
            if item["model"] == SOL:
                if reason == "unavailable":
                    item["available"] = False
                else:
                    del item["identity"]
    result = preview(registry_file, **options)
    assert result["status"] == "review_pending"
    assert result["selection"] is None
    assert not result["fallback"]["reserves"]
    if reason == "missing-proof":
        options["review"]["provisional"] = True
        provisional = selection(preview(registry_file, **options))
        assert provisional["prospective_family"] == SOL
        assert provisional["identity"] is None
