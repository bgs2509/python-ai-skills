"""Resolve a pinned policy into an offline preview from trusted caller metadata.

The policy and one metadata request are the only inputs. This module has no
launcher, provider client, project-file reader, approvals writer or retry loop.
"""

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

Json = dict[str, Any]
DEFAULT_REGISTRY = Path(__file__).resolve().parents[1] / "shared/model-registry.json"
ROLE_OPTIONS = {"planning": "planner", "implementation": "coder", "review": "reviewer"}
WORKFLOW_MODES = {"default", "fast", "balanced", "local", "glm"}
REVIEW_ROLES = {"planner", "coordinator", "author"}
REVIEW_REVISIONS = ("base_revision", "plan_revision", "change_revision")
PREVIEW_OPERATIONS = {
    "comprehension",
    "planning",
    "implementation",
    "diagnosis",
    "retrieval",
    "analysis",
}
VACANCY_OPERATIONS = {"extraction", "retrieval", "analysis"}
RETRIEVAL_GAPS = {"stale-result", "contradictory-sources", "throttled-index"}
DATA_CLASSES = {"public-query", "synthetic", "private"}
DEFAULT_PENALTY_SECONDS = 3600
# Keep room for the wall clock in a float expiry with whole-second precision.
MAX_PENALTY_SECONDS = 2 ** (sys.float_info.mant_dig - 1)


def require(condition: object, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def record(value: Any, label: str) -> Json:
    require(isinstance(value, dict), f"{label} must be an object")
    return value


def sequence(value: Any, label: str) -> list:
    require(isinstance(value, list), f"{label} must be an array")
    return value


def text(value: Any, label: str) -> str:
    require(
        isinstance(value, str) and value.strip(), f"{label} must be a nonempty string"
    )
    return value


def names(value: Any, label: str) -> list[str]:
    return [text(item, label) for item in sequence(value, label)]


def boolean(value: Any, label: str) -> bool:
    require(type(value) is bool, f"{label} must be a boolean")
    return value


def no_duplicate_keys(pairs: list[tuple[str, Any]]) -> Json:
    obj: Json = {}
    for key, value in pairs:
        require(key not in obj, f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj


def read_object(data: str | bytes, label: str) -> Json:
    return record(json.loads(data, object_pairs_hook=no_duplicate_keys), label)


@dataclass(frozen=True)
class Binding:
    runner: str
    provider: str
    profile: str | None
    model: str | None
    effort: str | None
    variant: str | None = None

    def coordinates(self) -> tuple:
        return self.runner, self.provider, self.profile, self.model, self.effort

    def selection(self) -> Json:
        return {
            "runner": self.runner,
            "provider": self.provider,
            "profile": self.profile,
            "model": self.model,
            "effort": self.effort,
        }


@dataclass(frozen=True)
class Policy:
    registry: Json
    digest: str

    @property
    def rules(self) -> Json:
        return record(self.registry.get("routing_preview"), "routing_preview")

    @property
    def penalty_seconds(self) -> int:
        rules = record(
            self.registry.get(
                "offline_operation", {"penalty_seconds": DEFAULT_PENALTY_SECONDS}
            ),
            "offline operation policy",
        )
        seconds = rules.get("penalty_seconds")
        if type(seconds) is not int or not 0 < seconds <= MAX_PENALTY_SECONDS:
            raise ValueError(
                "Offline operation penalty_seconds must be a positive integer in range"
            )
        return seconds

    @property
    def migration(self) -> Json:
        return record(self.registry.get("_migration_plan"), "_migration_plan")

    def provider(self, name: str) -> Json:
        providers = record(self.rules.get("providers"), "providers")
        require(name in providers, f"Unknown provider: {name}")
        return record(providers[name], f"provider {name}")

    def model(self, binding: Binding) -> Json:
        group = self.rules["model_variants"].get(binding.provider, {})
        variant = binding.variant or binding.model
        for name, target in self.rules.get("legacy_variant_refs", {}).items():
            legacy = self.registry["models"][name]
            provider = self.rules["legacy_providers"].get(legacy["pool"])
            if (binding.runner, binding.provider, binding.model) == (
                legacy["runner"],
                provider,
                legacy["model_arg"],
            ):
                variant = target
        return record(group.get(variant, {}), "model variant")

    def binding(self, name: str, effort: str | None = None) -> Binding:
        modes = self.registry["skill_execution_modes"]
        preview = self.rules["bindings"]
        if name in self.registry["models"]:
            return self.legacy_binding(name, effort)
        require(
            name != "default" and (name in modes or name in preview),
            f"Unknown binding: {name}",
        )
        return self.binding_record(name, (modes | preview)[name], effort)

    def binding_record(
        self, name: str, value: Any, effort: str | None = None
    ) -> Binding:
        modes = self.registry["skill_execution_modes"]
        raw = record(value, f"binding {name}")
        if "mode_ref" in raw:
            mode = raw["mode_ref"]
            require(
                mode in modes and mode != "default",
                f"Invalid mode_ref {mode!r} in binding {name}",
            )
            bounds = record(modes[mode], f"mode {mode}")
            raw = bounds | raw
        binding = Binding(
            raw.get("executor", "codex"),
            raw.get("model_provider", "openai"),
            raw.get("profile"),
            raw.get("model_arg"),
            effort or raw.get("effort"),
        )
        self.validate_binding(name, binding)
        return binding

    def legacy_binding(self, name: str, effort: str | None) -> Binding:
        raw = self.registry["models"][name]
        providers = self.rules["legacy_providers"]
        provider = providers.get(raw.get("pool"))
        variant = self.rules.get("legacy_variant_refs", {}).get(name)
        binding = Binding(
            raw["runner"],
            provider,
            None,
            raw["model_arg"],
            effort or raw["effort"],
            variant,
        )
        self.validate_binding(name, binding, legacy_effort=raw["effort"], legacy=True)
        return binding

    def validate_binding(
        self,
        name: str,
        binding: Binding,
        *,
        legacy_effort: str | None = None,
        legacy: bool = False,
    ) -> None:
        text(binding.provider, f"provider of {name}")
        provider = self.provider(binding.provider)
        require(
            binding.runner in provider["runners"],
            f"Unsupported runner in binding {name}",
        )
        if binding.profile is not None:
            text(binding.profile, f"profile of {name}")
        model = self.model(binding)
        if binding.model is None:
            require(
                provider["locality"] == "local" and binding.profile,
                f"Missing model in binding {name}",
            )
            text(binding.effort, f"catalog effort of {name}")
        else:
            text(binding.model, f"model of {name}")
            supported = model.get("efforts", [legacy_effort] if legacy else [])
            require(
                binding.effort in supported,
                f"Unsupported effort for binding {name}: {binding.effort}; use {supported}",
            )

    def references(self, name: str) -> list[str]:
        if not name.startswith("role:"):
            self.binding(name)
            return [name]
        role = name.removeprefix("role:")
        roles = self.registry["roles"]
        require(
            role in roles and roles[role].get("dispatch", True) is True,
            f"Unavailable role: {role}",
        )
        return names(roles[role].get("models"), f"role {role}")

    def review_order(self, profile: str = "standard") -> list[str]:
        order = self.rules["review_order"]
        require(profile in order, f"Unknown review ordering: {profile}")
        return names(order[profile], "review order")


def validate_providers(policy: Policy) -> None:
    providers = record(policy.rules.get("providers"), "providers")
    for name, value in providers.items():
        config = record(value, f"provider {name}")
        require(
            config.get("locality") in {"local", "cloud"},
            f"Invalid provider locality: {name}",
        )
        text(config.get("destination"), f"destination of {name}")
        names(config.get("runners"), f"runners of {name}")
    variants = record(policy.rules.get("model_variants"), "model_variants")
    for provider, entries in variants.items():
        policy.provider(provider)
        for model, value in record(entries, f"variants of {provider}").items():
            variant = record(value, f"variant {model}")
            require(
                names(variant.get("efforts"), f"efforts of {model}"),
                f"Missing efforts for {model}",
            )
            text(variant.get("source"), f"source of {model}")
            if "family" in variant:
                text(variant["family"], f"family of {model}")
    pools = record(policy.rules.get("legacy_providers"), "legacy providers")
    for provider in pools.values():
        policy.provider(text(provider, "legacy provider"))
    aliases = record(
        policy.rules.get("legacy_variant_refs", {}), "legacy variant references"
    )
    for name, target in aliases.items():
        spec = record(policy.registry["models"].get(name), f"legacy alias {name}")
        alias_provider = pools.get(text(spec.get("pool"), "legacy pool"))
        require(
            alias_provider is not None and target in variants.get(alias_provider, {}),
            f"Unknown identity target for legacy alias {name}: {target}",
        )


def validate_references(policy: Policy) -> None:
    registry = policy.registry
    modes = record(registry.get("skill_execution_modes"), "skill_execution_modes")
    preview = record(policy.rules.get("bindings"), "preview bindings")
    models = record(registry.get("models"), "legacy models")
    require(WORKFLOW_MODES <= modes.keys(), "Missing legacy invocation mode")
    require(
        modes["default"] == {"executor": "session"},
        "Default must inherit the calling session",
    )
    for name in modes.keys() - {"default"}:
        mode = record(modes[name], f"mode {name}")
        text(mode.get("executor"), f"executor of {name}")
        text(mode.get("model_provider"), f"provider of {name}")
    require(
        not (
            modes.keys() & preview.keys()
            or models.keys() & (modes.keys() | preview.keys())
        ),
        "Binding names collide across registry sections",
    )
    for ref in (modes.keys() | preview.keys() | models.keys()) - {"default"}:
        policy.binding(ref)
    for name, role in record(registry.get("roles"), "roles").items():
        for ref in names(
            record(role, f"role {name}").get("models"), f"models of role {name}"
        ):
            require(ref in models, f"Unknown legacy model {ref!r} in role {name}")


def validate_migration_proposal(policy: Policy) -> None:
    if "_migration_plan" not in policy.registry:
        return
    require(
        policy.migration.get("dispatch") is False,
        "The migration proposal must be inactive for dispatch",
    )
    migration = record(policy.migration.get("bindings"), "migration bindings")
    for name, spec in migration.items():
        policy.binding_record(name, spec)
    for order in record(
        policy.migration.get("review_order"), "migration review order"
    ).values():
        for ref in names(order, "migration reviewer"):
            require(ref in migration, f"Unknown migration reviewer: {ref}")


def validate_operations(policy: Policy) -> None:
    rules = policy.rules
    operations = record(rules.get("operations"), "operations")
    require(
        operations.keys() == PREVIEW_OPERATIONS | VACANCY_OPERATIONS,
        "Expected every preview operation",
    )
    vacancy = record(rules.get("vacancy_operations"), "vacancy operations")
    require(vacancy.keys() == VACANCY_OPERATIONS, "Expected every vacancy operation")
    for operation, entries in vacancy.items():
        skills = names(entries, f"vacancy skills for {operation}")
        require(
            skills
            and len(skills) == len(set(skills))
            and all(
                name.startswith("v-") and name in rules["legacy_entrypoints"]
                for name in skills
            ),
            f"Invalid vacancy skills for {operation}",
        )
    mode_names = record(rules.get("modes"), "preview modes")
    require(
        set(mode_names) == {"auto", "economy", "quality", "local-only"},
        "Invalid preview modes",
    )
    require(
        mode_names["local-only"].get("restrict_local") is True,
        "local-only must restrict locality",
    )
    for routes in (operations, *mode_names.values()):
        for operation, refs in routes.items():
            if operation == "restrict_local":
                continue
            require(
                operation
                in PREVIEW_OPERATIONS | VACANCY_OPERATIONS | {"default", "review"},
                f"Unknown operation: {operation}",
            )
            require(
                names(refs, f"routes for {operation}"),
                f"Missing candidates for {operation}",
            )
            for ref in refs:
                require(policy.references(ref), f"Empty candidate list: {ref}")
    for tool, value in record(rules.get("tools"), "tools").items():
        tool_rules = record(value, f"tool {tool}")
        if boolean(tool_rules.get("external"), f"tool locality of {tool}"):
            destinations = names(
                tool_rules.get("destinations"), f"destinations of {tool}"
            )
            require(
                destinations and "local" not in destinations,
                f"Invalid external destinations for {tool}",
            )


def validate_review_order(policy: Policy) -> None:
    planners = {
        ref
        for routes in [policy.rules["operations"], *policy.rules["modes"].values()]
        for candidate in routes.get("planning", [])
        for ref in policy.references(candidate)
    }
    planning_families = {
        policy.model(policy.binding(ref)).get("family") for ref in planners
    }
    review_orders = record(policy.rules.get("review_order"), "review order")
    require("standard" in review_orders, "Missing standard review order")
    for ordering in review_orders:
        families = {
            policy.model(policy.binding(ref)).get("family")
            for ref in policy.review_order(ordering)
        }
        require(
            families - planning_families - {None},
            f"Review order {ordering}: no independent reviewer",
        )


def session_route(
    policy: Policy,
    operation: str,
    risk: str,
    signal: str | None,
    *,
    local: bool = False,
) -> Json:
    """Recommend one session operation. Execution authority stays with its caller."""
    rules = policy.registry["session_delegation"]
    require(risk in {"low", "medium", "high"}, "Unknown risk")
    require(signal is None or signal in rules["escalate"], "Unknown signal")
    if operation in rules["inline"]:
        return {"action": "inline", "reason": "coordinator owns the effect"}
    if operation == "review":
        return {"action": "independent", "reason": "apply reviewer eligibility policy"}
    judgment = operation in rules["judgment"]
    require(judgment or operation in rules["draft"], "Unknown session operation")
    if signal or (risk == "high" and judgment):
        expert = "diagnose" if operation == "diagnosis" else "lead"
        ref = rules["escalate"][signal] if signal else expert
        return {
            "action": "escalate",
            "reason": signal or "high risk judgment",
            "selection": policy.binding(ref).selection(),
        }
    return {
        "action": "delegate",
        "selection": policy.binding("local" if local else rules["primary"]).selection(),
        "control": "review"
        if risk == "high" or (judgment and risk == "medium")
        else "verify",
    }


def work_eligible(skill: str, operation: str, decision: Json) -> bool:
    if decision["action"] != "delegate":
        return False
    phases = {"implementation", "testing", "fix", "documentation"}
    return (skill == "prompt" and operation in phases | {"analysis"}) or (
        skill == "do-feature" and operation in phases
    )


def validate_session_policy(policy: Policy) -> None:
    rules = record(policy.registry.get("session_delegation"), "session policy")
    require(rules.get("primary") == "glm", "Unexpected session mode")
    require(
        set(names(rules["auto_local"], "automatic local operations"))
        <= set(rules["draft"]),
        "Invalid automatic local operation",
    )
    binding = policy.binding("local")
    require(
        binding.provider == binding.profile == "spark-qwen"
        and binding.effort == "medium"
        and binding.runner == "codex"
        and re.fullmatch(
            r"https://[a-z0-9.-]+", text(rules.get("local_origin"), "local origin")
        ),
        "Invalid local session binding",
    )
    groups = [names(rules.get(key), key) for key in ("inline", "draft", "judgment")]
    operations = ["review", *sum(groups, [])]
    require(len(operations) == len(set(operations)), "Repeated session operation")
    for ref in record(rules.get("escalate"), "escalation").values():
        policy.binding(ref)
    ceilings = {
        "timeout_seconds": 180,
        "max_parallel": 3,
        "max_attempts": 2,
        "max_turns": 12,
    }
    for key, limit in ceilings.items():
        require(
            type(rules.get(key)) is int and 0 < rules[key] <= limit, f"Invalid {key}"
        )


def validate_policy(policy: Policy) -> None:
    require(
        policy.rules.get("dispatch") is False,
        "The preview policy must be inactive for dispatch",
    )
    _ = policy.penalty_seconds
    names(policy.rules.get("entrypoints"), "preview entrypoints")
    legacy = record(policy.rules.get("legacy_entrypoints"), "legacy entrypoints")
    for entrypoint, operations in legacy.items():
        require(
            names(operations, f"operations of {entrypoint}"),
            f"Missing legacy operations: {entrypoint}",
        )
    validate_providers(policy)
    validate_references(policy)
    validate_operations(policy)
    validate_review_order(policy)
    validate_session_policy(policy)


def routing_options(entrypoint: str, arguments: list[str], consumed: Json) -> list[str]:
    forwarded: list[str] = []
    seen: set[str] = set()
    options = {"operation", "mode", "effort", *ROLE_OPTIONS.values()}
    options.update(f"{name}-effort" for name in ROLE_OPTIONS.values())
    for index, token in enumerate(arguments):
        if token == "--":
            return forwarded + arguments[index:]
        key, equals, value = token.partition("=")
        key = key.removeprefix("--") if key.startswith("--") else ""
        if entrypoint == "git-branch" and token == "--report":
            require(
                consumed.get("operation", "branch-report") == "branch-report",
                "Conflicting explicit operations",
            )
            consumed["operation"] = "branch-report"
            forwarded.append(token)
        elif key == "spark-main":
            raise ValueError("Use --mode=local instead of --spark-main.")
        elif key in options:
            require(equals and value, f"Use --{key}=<value>")
            require(key not in seen, f"Repeated routing option: --{key}")
            seen.add(key)
            normalized = key.replace("-", "_")
            if normalized == "operation":
                require(
                    consumed.get("operation", value) == value,
                    "Conflicting explicit operations",
                )
            consumed[normalized] = value
        elif token in {"--ask", "--auto-approve", "-y"}:
            approval = "--ask" if token == "--ask" else "--auto-approve"
            require(
                consumed.get("approval", approval) == approval,
                "Conflicting explicit approval options",
            )
            consumed["approval"] = approval
            forwarded.append(token)
        else:
            forwarded.append(token)
    return forwarded


def invocation(request: Json, report: Json) -> Json:
    typed: Json = {}
    report["forwarded_arguments"] = routing_options(
        text(request.get("entrypoint"), "entrypoint"),
        names(request.get("arguments", []), "argument"),
        typed,
    )
    intent = record(request.get("intent", {}), "intent")
    valid = {"operation", "mode", "effort", "approval", *ROLE_OPTIONS.values()}
    valid.update(f"{name}_effort" for name in ROLE_OPTIONS.values())
    for key, value in intent.items():
        require(key in valid, f"Unknown intent field: {key}")
        text(value, f"intent {key}")
        require(
            typed.get(key, value) == value,
            f"Conflicting explicit instructions for {key}",
        )
    options = intent | typed
    require(
        options.get("approval") in {None, "--ask", "--auto-approve"},
        "Unknown approval instruction",
    )
    return options


def session_binding(session: Json) -> Binding:
    effort, profile = session.get("effort"), session.get("profile")
    if effort is not None:
        text(effort, "session effort")
    if profile is not None:
        text(profile, "session profile")
    return Binding(
        text(session.get("runner", "codex"), "session runner"),
        text(session.get("provider"), "session provider"),
        profile,
        text(session.get("model"), "session model"),
        effort,
    )


def binding_from_observation(observation: Json) -> Binding:
    return Binding(
        observation.get("runner", "codex"),
        observation.get("provider", ""),
        observation.get("profile"),
        observation.get("model"),
        observation.get("effort"),
    )


def has_observation_source(observation: Json) -> bool:
    return all(
        isinstance(observation.get(key), str) and observation[key].strip()
        for key in ("source", "catalog_revision")
    )


def evidence(policy: Policy, participant: Json) -> Json | None:
    identity = record(participant.get("identity", {}), "identity")
    expected = policy.model(binding_from_observation(participant)).get("family")
    source = identity.get("source")
    if (
        expected
        and identity.get("family") == expected
        and has_observation_source(participant)
        and identity.get("catalog_revision") == participant["catalog_revision"]
        and identity.get("kind") in {"served-model", "weights"}
        and isinstance(source, str)
        and source.strip()
    ):
        return {
            "family": expected,
            "source": source,
            "kind": identity["kind"],
            "catalog_revision": identity["catalog_revision"],
        }
    return None


def local_catalog(request: Json, binding: Binding) -> tuple[Binding, str]:
    catalogs = record(request.get("catalogs", {}), "catalogs")
    if binding.profile is None:
        raise ValueError("Missing local profile")
    catalog = record(catalogs.get(binding.profile, {}), f"catalog {binding.profile}")
    require(catalog, f"Missing catalog for {binding.profile}")
    revision = text(catalog.get("revision"), "catalog revision")
    text(catalog.get("source"), "catalog source")
    matches = set()
    for value in sequence(catalog.get("entries"), "catalog entries"):
        entry = record(value, "catalog entry")
        slug = text(entry.get("slug"), "catalog model slug")
        levels = sequence(
            entry.get("supported_reasoning_levels"), "supported reasoning levels"
        )
        supported = {
            text(record(level, "reasoning level").get("effort"), "effort")
            for level in levels
        }
        if (
            entry.get("default_reasoning_level") == binding.effort
            and binding.effort in supported
        ):
            require(
                slug not in matches,
                f"Catalog matches are ambiguous for effort {binding.effort}",
            )
            matches.add(slug)
    require(
        len(matches) == 1,
        f"Catalog match is missing or ambiguous for effort {binding.effort}",
    )
    candidate = Binding(
        binding.runner, binding.provider, binding.profile, matches.pop(), binding.effort
    )
    return candidate, revision


def find_observation(
    request: Json, candidate: Binding, session: Binding, revision: str | None
) -> Json:
    observations = []
    inline = request["session"]
    if (
        candidate.coordinates() == session.coordinates()
        and inline.get("available") is True
    ):
        observations.append(inline)
    else:
        for value in sequence(request.get("observations", []), "observations"):
            observed = record(value, "observation")
            if (
                binding_from_observation(observed).coordinates()
                == candidate.coordinates()
            ):
                observations.append(observed)
    if revision is not None:
        observations = [
            item for item in observations if item.get("catalog_revision") == revision
        ]
    require(
        len(observations) == 1
        and has_observation_source(observations[0])
        and observations[0].get("available") is True,
        "Scoped executor availability is unverified or unavailable",
    )
    return observations[0]


def approval_source(explicit: str | None, opt_in: Any, decision: Json) -> str | None:
    if explicit is not None or opt_in is None:
        return explicit
    if not isinstance(opt_in, dict) or opt_in.get("kind") not in (
        "memory",
        "orchestrator",
    ):
        return None
    scope = {key: decision[key] for key in ("gate", "revision")}
    source = opt_in.get("source")
    if (
        opt_in.get("scope") != scope
        or not isinstance(source, str)
        or not source.strip()
    ):
        return None
    return source


def approval_decision(request: Json, options: Json) -> Json | None:
    if "approval" not in request:
        return None
    gate = record(request["approval"], "approval")
    decision: Json = {
        key: text(gate.get(key), f"approval {key}")
        for key in ("gate", "risk", "evidence", "revision")
    }
    decision["evidence_ref"] = gate.get("evidence_ref")
    decision["pending"] = names(gate.get("pending", []), "remaining approval")
    source = approval_source(options.get("approval"), gate.get("opt_in"), decision)
    eligible = decision["gate"] in {
        "discovery",
        "design",
        "plan",
        "lite-plan",
        "deviation",
    }
    enough = decision["evidence"] in {"strong", "weak"} and isinstance(
        decision["evidence_ref"], str
    )
    risk_passes = decision["risk"] == "low" or (
        decision["risk"] == "medium" and decision["evidence"] == "strong"
    )
    auto = (
        source
        and source != "--ask"
        and eligible
        and enough
        and decision["evidence_ref"].strip()
        and risk_passes
    )
    if auto and decision["evidence"] == "weak":
        decision["record_open_questions"] = True
    return decision | {
        "decision": "auto-approve" if auto else "interactive",
        "source": source,
    }


def review_history(
    policy: Policy, request: Json, report: Json
) -> tuple[set[str], set[str]]:
    review = record(request.get("review", {}), "review")
    material = review.get("reviewed_material", "changes")
    require(material in {"plan", "changes"}, "Unknown review material")
    fields = REVIEW_REVISIONS if material == "changes" else REVIEW_REVISIONS[:2]
    revisions = {field: text(review.get(field), f"review {field}") for field in fields}
    history = record(review.get("history", {}), "review history")
    if material == "plan":
        require(
            not review.get("change_revision") and not history.get("change_revision"),
            "Plan-only review cannot cover a change revision",
        )
    require(
        all(history.get(field) == value for field, value in revisions.items()),
        "Review history revision mismatch",
    )
    require(history.get("complete") is True, "Contributor history is incomplete")
    excluded, roles = set(), set()
    for value in sequence(history.get("contributors"), "contributors"):
        contributor = record(value, "contributor")
        role = contributor.get("role")
        require(role in REVIEW_ROLES, "Unknown contributor role")
        roles.add(role)
        proof = evidence(policy, contributor)
        if not proof:
            raise ValueError("Contributor identity is unverified")
        excluded.add(proof["family"])
    required = REVIEW_ROLES if material == "changes" else {"planner", "coordinator"}
    require(required <= roles, "Contributor history omitted a material role")
    attempted, operations, rechecks = prior_reviewers(policy, review)
    report["review"] = revisions | {
        "material": material,
        "excluded_families": sorted(excluded),
        "attempted_families": sorted(attempted),
    }
    if operations:
        report["review"].update(
            rejected_operations=sorted(operations), rechecks=rechecks
        )
    return excluded, attempted


def review_ref(value: Any) -> str:
    require(
        isinstance(value, str)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", value),
        "Expected a scoped review evidence reference",
    )
    return value


def validate_rejection(review: Json, old: Json, family: str) -> set[str]:
    require(
        set(old)
        == {
            "operation_ref",
            "answer_sha256",
            "family",
            "verdict",
            *REVIEW_REVISIONS,
            "findings",
            "unproven",
        },
        "Incomplete negative review record",
    )
    require(
        review.get("reviewed_material", "changes") == "changes"
        and old["base_revision"] == review["base_revision"]
        and old["plan_revision"] == review["plan_revision"]
        and review_ref(old["change_revision"]).lower()
        != review_ref(review["change_revision"]).lower(),
        "Re-review requires a different candidate under the same base and plan",
    )
    require(old["family"] == family, "Rejected reviewer family mismatch")
    require(
        re.fullmatch(r"[0-9a-f]{64}", text(old["answer_sha256"], "answer digest")),
        "Invalid rejected answer digest",
    )
    findings = names(old["findings"], "findings")
    issues = findings + names(old["unproven"], "unproven requirements")
    require(
        old["verdict"] == "NOT READY"
        or (old["verdict"] == "READY WITH FIXES" and findings),
        "Expected a supported adverse verdict",
    )
    refs = {review_ref(issue) for issue in issues}
    require(refs and len(refs) == len(issues), "Missing or duplicate review issues")
    return refs


def collect_rechecks(
    review: Json, old: Json, repair: Json, issues: set[str], checks: dict[str, str]
) -> None:
    require(
        set(repair) == {"answer_sha256", "change_revision", "resolutions"}
        and repair["answer_sha256"] == old["answer_sha256"]
        and repair["change_revision"] == review["change_revision"],
        "Reconciliation must bind the rejected answer and current revision",
    )
    resolutions = record(repair["resolutions"], "issue resolutions")
    require(
        set(resolutions) == issues, "Resolve every finding and unproven requirement"
    )
    for value in resolutions.values():
        item = record(value, "issue resolution")
        require(
            set(item) == {"investigation", "fix", "check", "status", "evidence"}
            and item["status"] == "passed",
            "Every fix requires a passing check",
        )
        review_ref(item["investigation"])
        review_ref(item["fix"])
        check, evidence_ref = review_ref(item["check"]), review_ref(item["evidence"])
        require(
            check not in checks and evidence_ref not in checks.values(),
            "Duplicate recheck or evidence",
        )
        checks[check] = evidence_ref


def prior_reviewers(
    policy: Policy, review: Json
) -> tuple[set[str], set[str], dict[str, str]]:
    attempted, operations, answers = set(), set(), set()
    checks: dict[str, str] = {}
    for value in sequence(review.get("attempts"), "review attempts"):
        attempt = record(value, "review attempt")
        proof = evidence(policy, attempt)
        if not proof:
            raise ValueError("Prior reviewer identity is unverified")
        family = proof["family"]
        attempted.add(family)
        if attempt.get("outcome") != "negative":
            require(
                attempt.get("outcome")
                in ("unavailable", "invalid-output", "timeout-stopped")
                and "reconciliation" not in attempt
                and "rejection" not in attempt,
                "Review attempt requires reconciliation",
            )
            continue
        old = record(attempt.get("rejection"), "negative review")
        issues = validate_rejection(review, old, family)
        operation = review_ref(old["operation_ref"])
        require(
            operation not in operations and old["answer_sha256"] not in answers,
            "Duplicate rejected operation or answer",
        )
        operations.add(operation)
        answers.add(old["answer_sha256"])
        repair = record(attempt.get("reconciliation"), "negative review reconciliation")
        collect_rechecks(review, old, repair, issues, checks)
    return attempted, operations, checks


def authorized_scope(
    policy: Policy, request: Json, operation: str, strict: bool, report: Json
) -> Json:
    scope = record(request.get("scope"), "scope")
    allowed = {
        key: names(scope.get(key), f"scope {key}")
        for key in ("operations", "providers", "tools", "destinations", "data")
    }
    require(
        operation in allowed["operations"],
        f"Operation {operation} is outside the authorized scope",
    )
    tools, external = authorized_tools(policy, request, allowed, strict)
    data = names(request.get("input_data", []), "input data classes")
    require(
        set(data) <= DATA_CLASSES and set(data) <= set(allowed["data"]),
        "Input data is outside authorized scope",
    )
    require(
        not external or set(data) <= {"public-query"},
        "External tools may receive only authorized public queries",
    )
    if strict:
        providers = [
            provider
            for provider in allowed["providers"]
            if policy.provider(provider)["locality"] == "local"
        ]
        destinations = {
            policy.provider(provider)["destination"] for provider in providers
        }
        allowed["providers"] = providers
        allowed["destinations"] = [
            destination
            for destination in allowed["destinations"]
            if destination in destinations
        ]
    allowed["operations"] = [operation]
    allowed["tools"] = tools
    allowed["data"] = data
    allowed["paths"] = names(scope.get("paths", []), "authorized paths")
    report.update(scope=allowed, data=data)
    return allowed


def authorized_tools(
    policy: Policy, request: Json, scope: Json, strict: bool
) -> tuple[list[str], bool]:
    tools = names(request.get("required_tools", []), "required tools")
    require(
        set(tools) <= set(scope["tools"]),
        "A required tool is outside the authorized scope",
    )
    tool_policy = policy.rules["tools"]
    require(
        set(tools) <= tool_policy.keys(),
        "A required tool has no verified locality policy",
    )
    external = any(tool_policy[tool]["external"] for tool in tools)
    require(not strict or not external, "Strict local work cannot use external tools")
    return tools, external


def requested_route(
    policy: Policy, request: Json, options: Json, operation: str, legacy: bool
) -> Json:
    project = record(request.get("project", {}), "project preferences")
    authority = record(request.get("scope", {}), "scope")
    mode = options.get("mode", "default" if legacy else "auto")
    valid_modes = WORKFLOW_MODES | (
        policy.rules["modes"].keys() if not legacy else set()
    )
    require(
        mode in valid_modes,
        f"Unknown mode {mode!r}; use {', '.join(sorted(valid_modes))}",
    )
    project_mode = project.get("mode")
    require(project_mode is None or project_mode in valid_modes, "Unknown project mode")
    require(
        "effort" not in options or mode != "default",
        "Use the session reasoning controls to change effort with --mode=default.",
    )
    role_options = {
        key
        for key in options
        if key in ROLE_OPTIONS.values() or key.endswith("_effort")
    }
    require(
        not legacy or not role_options,
        "Operation-specific controls are available on development entrypoints",
    )
    role = ROLE_OPTIONS.get(operation)
    binding = options.get(role) if role is not None else None
    scoped_effort = options.get(f"{role}_effort")
    global_effort = options.get("effort")
    require(
        not (scoped_effort and global_effort and scoped_effort != global_effort),
        f"Conflicting explicit reasoning efforts for {operation}",
    )
    inherited_local = boolean(authority.get("local_only", False), "scope local_only")
    return {
        "mode": mode,
        "binding": binding,
        "effort": scoped_effort or global_effort,
        "strict_local": mode == "local-only"
        or project_mode == "local-only"
        or inherited_local,
    }


def candidate_routes(
    policy: Policy, request: Json, options: Json, report: Json, legacy: bool
) -> list:
    route = report["requested_selection"]
    mode, effort = route["mode"], route["effort"]
    pinned = {}
    for option in ROLE_OPTIONS.values():
        if option in options:
            refs = policy.references(options[option])
            require(len(refs) == 1, f"Pin one model binding for {option}")
            pinned[option] = refs[0]
    operation = report["operation"]
    role = ROLE_OPTIONS.get(operation)
    binding = pinned.get(role) if role is not None else None
    explicit_mode = mode in WORKFLOW_MODES and "mode" in options
    if binding and explicit_mode:
        require(
            binding == mode
            or (
                mode != "default"
                and policy.binding(binding, effort) == policy.binding(mode, effort)
            ),
            f"Conflicting explicit model selections for {operation}",
        )
    if binding or explicit_mode or legacy:
        ref = binding or mode
        return [
            (
                ref,
                effort,
                "calling session" if ref == "default" else "explicit invocation",
            )
        ]
    if operation == "extraction":
        return default_routes(
            policy, request, operation, effort, report["signals"], route["strict_local"]
        )
    project = record(request.get("project", {}), "project preferences")
    return ranked_routes(
        policy,
        request,
        project,
        operation,
        mode,
        effort,
        report["signals"],
        route["strict_local"],
    )


def ranked_routes(
    policy: Policy,
    request: Json,
    project: Json,
    operation: str,
    mode: str,
    effort: str | None,
    signals: list[str],
    strict: bool,
) -> list:
    preferences = record(project.get("operations", {}), "project operation preferences")
    preferred = record(
        preferences.get(operation, {}), f"project preference for {operation}"
    )
    routes: list[tuple[str, str | None, str]] = []
    if "binding" in preferred:
        routes.extend(
            (ref, effort or preferred.get("effort"), "project operation preference")
            for ref in policy.references(text(preferred["binding"], "project binding"))
        )
    project_mode = project.get("mode")
    if project_mode and mode != "local-only":
        routes.extend(
            mode_routes(policy, project_mode, operation, effort, "project mode")
        )
    routes.extend(mode_routes(policy, mode, operation, effort, "selected mode"))
    routes.extend(default_routes(policy, request, operation, effort, signals, strict))
    ordered: dict[tuple[str, str | None], str] = {}
    for ref, requested_effort, reason in routes:
        for expanded in policy.references(ref) if ref != "default" else [ref]:
            ordered.setdefault((expanded, requested_effort), reason)
    return [
        (ref, requested_effort, reason)
        for (ref, requested_effort), reason in ordered.items()
    ]


def default_routes(
    policy: Policy,
    request: Json,
    operation: str,
    effort: str | None,
    signals: list[str],
    strict: bool,
) -> list:
    if strict:
        return mode_routes(
            policy, "local-only", operation, effort, "strict local route"
        )
    if operation == "review":
        order = record(request.get("review", {}), "review").get("ordering", "standard")
        return [
            (ref, effort, "independent review order")
            for ref in policy.review_order(order)
        ]
    defaults = policy.rules["operations"]
    policy_operation = (
        "diagnosis"
        if operation == "analysis" and RETRIEVAL_GAPS.intersection(signals)
        else operation
    )
    return [(ref, effort, "operation policy") for ref in defaults[policy_operation]]


def mode_routes(
    policy: Policy, mode: str, operation: str, effort: str | None, reason: str
) -> list:
    preview_modes = policy.rules["modes"]
    if mode in preview_modes:
        config = preview_modes[mode]
        refs = config.get(operation, config.get("default", []))
    else:
        refs = [mode]
    return [(ref, effort, reason) for ref in refs]


def check_destination(
    policy: Policy,
    request: Json,
    candidate: Binding,
    scope: Json,
    strict: bool,
) -> str:
    provider = policy.provider(candidate.provider)
    destination = provider["destination"]
    require(
        candidate.provider in scope["providers"],
        "Provider is outside the authorized scope",
    )
    require(
        destination in scope["destinations"],
        "Data destination is outside the authorized scope",
    )
    require(
        not strict or provider["locality"] == "local",
        "Strict local work excludes cloud providers",
    )
    if provider["locality"] == "cloud" and "private" in scope["data"]:
        by_destination = record(
            request["scope"].get("data_by_destination", {}),
            "destination data permissions",
        )
        permitted = names(
            by_destination.get(destination, []), f"data permission for {destination}"
        )
        require(
            set(scope["data"]) <= set(permitted),
            "Private data requires explicit permission for this destination",
        )
    return destination


def required_capabilities(policy: Policy, observation: Json, scope: Json) -> Json:
    observed = record(observation.get("tools", {}), "observed tools")
    proof = {}
    for tool in scope["tools"]:
        entry = record(observed.get(tool, {}), f"observed tool {tool}")
        source = entry.get("source")
        require(
            entry.get("status") == "working"
            and isinstance(source, str)
            and source.strip(),
            f"Working capability for {tool} is unverified or unavailable",
        )
        rules = policy.rules["tools"][tool]
        locality = "external" if rules["external"] else "local"
        require(
            entry.get("locality") == locality,
            f"Observed locality for {tool} differs from policy",
        )
        proof[tool] = {"status": "working", "source": source, "locality": locality}
        if rules["external"]:
            destination = text(
                entry.get("destination"), f"observed destination of {tool}"
            )
            require(
                destination in rules["destinations"],
                f"Unknown destination {destination} for {tool}",
            )
            require(
                destination in scope["destinations"],
                f"Destination {destination} for {tool} is outside the authorized scope",
            )
            proof[tool]["destination"] = destination
    return proof


def inherited_binding(
    policy: Policy, metadata: Json, session: Binding, effort: str | None
) -> Binding:
    require(
        effort is None, "Use the session reasoning controls to change inherited effort."
    )
    require(metadata.get("available") is True, "The calling session is unavailable")
    require(
        session.effort is not None or metadata.get("effort_state") == "not-applicable",
        "The calling session's effective effort is unavailable",
    )
    variant = policy.model(session)
    if variant:
        require(
            session.effort in variant["efforts"],
            "The calling session's observed effort conflicts with policy",
        )
    elif session.effort is not None:
        supported = names(
            metadata.get("supported_efforts", []), "session catalog efforts"
        )
        require(
            session.effort in supported,
            "The calling session's effort is unverified in its catalog",
        )
    return session


def candidate_identity(
    policy: Policy,
    request: Json,
    provider: str,
    observation: Json,
    exclusions: tuple | None,
) -> Json:
    revisions = record(
        request.get("catalog_revisions", {}), "current catalog revisions"
    )
    current = record(revisions.get(provider, {}), "current catalog")
    if current:
        text(current.get("source"), "current catalog source")
        require(
            current.get("revision") == observation["catalog_revision"],
            "Executor evidence does not match the current catalog revision",
        )
    identity = evidence(policy, observation) if current else None
    if exclusions is None:
        return {"identity": identity}
    require(current, "Current reviewer catalog revision is unverified")
    result: Json = {"identity": identity}
    if request["review"].get("provisional") is True and "identity" not in observation:
        family = text(
            policy.model(binding_from_observation(observation)).get("family"),
            "prospective reviewer family",
        )
        result.update(
            provisional=True,
            prospective_family=family,
            catalog_revision=observation["catalog_revision"],
        )
    else:
        if not identity:
            raise ValueError("Reviewer identity is unverified")
        family = identity["family"]
    require(family not in exclusions[0], "contributor identity")
    require(family not in exclusions[1], "attempted identity")
    return result


def candidate_preview(
    policy: Policy,
    request: Json,
    route: tuple,
    scope: Json,
    strict: bool,
    exclusions: tuple | None,
) -> Json:
    ref, effort, reason = route
    session = session_binding(request["session"])
    candidate = (
        inherited_binding(policy, request["session"], session, effort)
        if ref == "default"
        else policy.binding(ref, effort)
    )
    destination = check_destination(policy, request, candidate, scope, strict)
    revision = None
    if candidate.model is None:
        candidate, revision = local_catalog(request, candidate)
    observation = find_observation(request, candidate, session, revision)
    require(
        not strict
        or (
            observation.get("locality") == "local"
            and observation.get("contained") is True
        ),
        "Executor containment is unverified for strict local work",
    )
    tools = required_capabilities(policy, observation, scope)
    identity = candidate_identity(
        policy, request, candidate.provider, observation, exclusions
    )
    return {
        "selection": candidate.selection() | {"binding": ref} | identity,
        "data_destination": destination,
        "reason": reason,
        "tool_evidence": tools,
        "execution": "inline" if observation is request["session"] else "delegate",
        "executor_evidence": {
            "source": observation["source"],
            "catalog_revision": observation["catalog_revision"],
        },
    }


def select_route(
    policy: Policy,
    request: Json,
    report: Json,
    routes: list,
    strict: bool,
    scope: Json,
    review: bool,
) -> None:
    review_options = request.get("review")
    if isinstance(review_options, dict) and "provisional" in review_options:
        require(review, "Provisional selection applies only to review")
        boolean(review_options["provisional"], "review.provisional")
    exclusions = review_history(policy, request, report) if review else None
    eligible = []
    for route in routes:
        try:
            eligible.append(
                candidate_preview(policy, request, route, scope, strict, exclusions)
            )
        except ValueError as exc:
            report["rejections"].append({"binding": route[0], "reason": str(exc)})
    if not eligible:
        if len(report["rejections"]) == 1:
            raise ValueError(report["rejections"][0]["reason"])
        raise ValueError(
            "No eligible independent reviewer" if review else "No eligible route"
        )
    selection, *reserves = eligible
    report.update(selection, status="preview", permitted_tools=scope["tools"])
    report["fallback"]["reserves"] = [
        {
            "selection": reserve["selection"],
            "data_destination": reserve["data_destination"],
            "tool_evidence": reserve["tool_evidence"],
        }
        for reserve in reserves
    ]


def prepare_operation(
    policy: Policy, request: Json, report: Json, options: Json, vacancy: bool
) -> bool:
    entrypoint = report["report_entrypoint"]
    legacy_entries = policy.rules["legacy_entrypoints"]
    legacy = entrypoint in legacy_entries
    require(
        legacy or entrypoint in policy.rules["entrypoints"],
        "Unknown preview entrypoint",
    )
    operation = text(options.get("operation", request.get("operation")), "operation")
    operations = (
        {
            name
            for name, skills in policy.rules["vacancy_operations"].items()
            if entrypoint in skills
        }
        if vacancy
        else legacy_entries[entrypoint]
        if legacy
        else PREVIEW_OPERATIONS | {"review"}
    )
    require(
        operation in operations,
        f"Operation {operation} is unavailable for {entrypoint}",
    )
    signals = names(request.get("signals", []), "operation signals")
    if (
        not legacy
        and operation == "implementation"
        and {"failed-check", "broken-assumption"}.intersection(signals)
    ):
        require(
            "operation" not in options,
            "Explicit operation is held pending authorization for diagnosis",
        )
        report["requested_operation"] = operation
        operation = "diagnosis"
    report.update(operation=operation, signals=signals)
    gaps = [signal for signal in signals if signal in RETRIEVAL_GAPS]
    if operation == "retrieval" and gaps:
        report.update(
            gaps=gaps,
            follow_up=[
                "alternate-queries",
                "alternate-index",
                "open-primary-sources",
                "analysis",
            ],
        )
    if operation == "analysis" and gaps:
        report["gaps"] = gaps
    return legacy and not vacancy


def validate_calling_path(policy: Policy, session: Json, strict: bool) -> None:
    calling = session_binding(session)
    require(session.get("origin") in {"local", "cloud"}, "Session origin is unverified")
    boolean(session.get("contained"), "session containment")
    boolean(session.get("available"), "session availability")
    provider = policy.provider(calling.provider)
    require(
        calling.runner in provider["runners"],
        "Calling session runner conflicts with its provider",
    )
    require(
        session.get("locality") == provider["locality"],
        "Calling session locality conflicts with its provider",
    )
    require(
        not strict
        or (
            session.get("origin") == "local"
            and session.get("locality") == "local"
            and session.get("contained") is True
            and has_observation_source(session)
        ),
        "Strict local work requires a locally initiated and locally contained session",
    )


def narrow_vacancy_scope(policy: Policy, scope: Json, operation: str) -> None:
    data = set(scope["data"])
    tools = set(scope["tools"])
    if operation == "extraction":
        require(data == {"synthetic"}, "Vacancy extraction requires synthetic data")
        require(tools <= {"read-files"}, "Vacancy extraction only permits local reads")
        scope["providers"] = [
            provider
            for provider in scope["providers"]
            if policy.provider(provider)["locality"] == "local"
        ]
        scope["destinations"] = [
            destination
            for destination in scope["destinations"]
            if destination == "local"
        ]
    elif operation == "retrieval":
        require(
            data == {"public-query"} and tools == {"web-search"},
            "Vacancy retrieval requires an authorized public query and working search",
        )
    else:
        require(
            data and data <= {"public-query", "synthetic"} and tools <= {"read-files"},
            "Vacancy analysis can read only public or synthetic evidence",
        )


def resolve_request(policy: Policy, request: Json, report: Json) -> None:
    require(
        request.get("policy_digest") == policy.digest,
        "Pinned policy digest differs from the loaded policy",
    )
    options = invocation(request, report)
    vacancy = boolean(request.get("vacancy_operation_routing", False), "vacancy opt-in")
    legacy = prepare_operation(policy, request, report, options, vacancy)
    operation = report["operation"]
    decision = requested_route(policy, request, options, operation, legacy)
    report["requested_selection"] = decision
    strict = decision["strict_local"]
    validate_calling_path(policy, record(request.get("session"), "session"), strict)
    scope = authorized_scope(policy, request, operation, strict, report)
    entrypoint = report["report_entrypoint"]
    if vacancy:
        narrow_vacancy_scope(policy, scope, operation)
        report["effect_scope"] = "read-only"
    elif entrypoint == "v-draft-reply" or operation == "reply-draft":
        report["effect_scope"] = "draft-only"
    elif (entrypoint.startswith("v-") and operation == "discovery") or entrypoint in {
        "v-find-targets",
        "v-research",
    }:
        report["effect_scope"] = "read-only"
    approval = approval_decision(request, options)
    if approval is not None:
        report["approval"] = approval
        require(
            not (legacy or vacancy) and approval["decision"] == "auto-approve",
            "Interactive approval is required",
        )
    review = operation == "review"
    routes = candidate_routes(policy, request, options, report, legacy)
    if review:
        report["status"] = "review_pending"
    select_route(policy, request, report, routes, strict, scope, review)


def preview(policy: Policy, request: Json) -> Json:
    report: Json = {
        "policy_digest": policy.digest,
        "status": "hold",
        "launch_allowed": False,
        "selection": None,
        "execution": None,
        "report_entrypoint": request.get("entrypoint"),
        "forwarded_arguments": [],
        "permitted_tools": [],
        "data": [],
        "data_destination": None,
        "rejections": [],
        "retrieval_verified": False,
        "reason": "",
        "external_telemetry": False,
        "remote_verification": False,
        "fallback": {
            "conditions": ["revalidate policy and scope", "reconcile prior execution"],
            "reserves": [],
        },
    }
    try:
        resolve_request(policy, request, report)
    except ValueError as exc:
        report["reason"] = str(exc)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate", help="check the routing policy and its references")
    view = commands.add_parser(
        "preview", help="preview a pinned policy using one metadata request"
    )
    view.add_argument("request", help="JSON file or - for stdin")
    args = parser.parse_args()
    try:
        contents = args.registry.read_bytes()
        policy = Policy(
            read_object(contents, "registry"), hashlib.sha256(contents).hexdigest()
        )
        validate_policy(policy)
        if args.command == "validate":
            validate_migration_proposal(policy)
            result = {
                "status": "valid",
                "policy_digest": policy.digest,
                "launch_allowed": False,
            }
        else:
            data = (
                sys.stdin.read()
                if args.request == "-"
                else Path(args.request).read_bytes()
            )
            result = preview(policy, read_object(data, "request"))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Routing validation failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
