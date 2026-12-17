#!/usr/bin/env python3
"""Execute an explicitly authorized W04 route with one durable operation budget."""

import argparse
import fcntl
import json
import math
import os
import re
import signal
import stat
import subprocess
import sys
import time
from collections.abc import Callable
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

import operation_io as io
from operation_receipts import (
    FORMAT,
    REVISIONS,
    decode,
    usage_counters,
    validate_answer,
    validate_identity,
    validate_review,
    verified_checks,
    verify_execution,
    identifier,
)
from resolve_route import (
    DEFAULT_REGISTRY,
    Policy,
    names,
    preview,
    read_object,
    record,
    require,
    sequence,
    text,
    validate_policy,
)

MAX_ATTEMPTS = 3
UNAVAILABLE_EXIT = 75
PENDING_PENALTY_PREFIX = ".pending-"
MAX_PAYLOAD = 16 * 1024 * 1024
COORDINATES = ("provider", "runner", "profile", "model", "effort")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
ROOT = Path(__file__).resolve().parents[1]
RETRYABLE = {"unavailable", "timeout", "check_failed"}
FINALIZED = {"accepted", "rejected"}


def digest(value, label) -> str:
    require(
        isinstance(value, str) and SHA256.fullmatch(value), f"Invalid {label} digest"
    )
    return value


def positive(value, label, maximum=math.inf):
    require(
        type(value) in (float, int) and 0 < value <= maximum and math.isfinite(value),
        f"Invalid {label}",
    )
    return value


def integer(value, label, maximum):
    require(type(value) is int, f"Invalid {label}")
    return positive(value, label, maximum)


def unique_names(value, label):
    result = names(value, label)
    require(len(set(result)) == len(result), f"Duplicate {label}")
    return result


def entries(authority: dict, key: str) -> list[dict]:
    items = sequence(authority.get(key, []), key)
    for item in items:
        record(item, key)
        io.relative(text(item.get("path"), key))
        digest(item.get("sha256"), key)
        if key == "actions":
            identifier(item.get("id"), "action id")
    if key == "actions":
        unique_names([item["id"] for item in items], "action ids")
    return items


def coverage(authority: dict, decision: dict) -> list[str]:
    if decision["operation"] != "review":
        require(
            "review" not in authority, "Review authority requires a review operation"
        )
        return []
    review = record(authority.get("review"), "review authority")
    paths = unique_names(review.get("paths"), "review paths")
    require(paths, "A review needs the full change path list")
    for path in paths:
        io.relative(path)
    if decision["review"].get("rechecks"):
        # An adverse verdict invalidates partial coverage, including fresh phase receipts.
        return paths
    evidence = record(review.get("phase_evidence", {}), "phase evidence")
    fully_proven = True
    for path in paths:
        phase = record(evidence.get(path, {}), "phase receipt")
        if not (
            phase.get("verified") is True
            and all(
                phase.get(key) == authority[key]
                for key in ("base_revision", "plan_revision", "change_revision")
            )
            and isinstance(phase.get("reference"), str)
            and phase["reference"].strip()
        ):
            fully_proven = False
    return [] if fully_proven else paths


def validate_review_authority(authority: dict, review: dict) -> None:
    require(authority["effect"] == "read-only", "Independent review must be read-only")
    require(
        authority["operation_ref"] not in review.get("rejected_operations", []),
        "Re-review requires a distinct operation",
    )
    require(
        set(review.get("rechecks", {})) <= set(authority["required_checks"]),
        "Re-review omitted required checks",
    )
    revisions = record(authority["route_request"].get("review"), "review revisions")
    plan_only = review["material"] == "plan"
    keys = REVISIONS[1:-1] if plan_only else REVISIONS[1:]
    require(
        all(revisions.get(key) == authority[key] for key in keys),
        "Review route revisions differ from operation authority",
    )
    require(
        not plan_only or authority["change_revision"] == authority["plan_revision"],
        "Plan-only review must bind its result to the plan revision",
    )


def admissions(registry: Path, authority: dict) -> tuple[dict, list[dict], int]:
    contents = io.read_file(registry)
    policy = Policy(read_object(contents, "registry"), io.sha256(contents))
    require(
        authority.get("policy_digest") == policy.digest,
        "Pinned policy differs from the loaded policy",
    )
    validate_policy(policy)
    route = record(authority.get("route_request"), "route request")
    require(
        route.get("entrypoint") == authority["skill"], "Route and approved skill differ"
    )
    decision = preview(policy, route)
    require(
        decision["status"] == "preview", decision["reason"] or "Route is unavailable"
    )
    require(
        decision["selection"] == authority.get("selection"),
        "Pinned selection differs from the current route",
    )
    require(decision["data"], "Task data classification must be declared")
    require(
        set(decision["permitted_tools"]) <= {"read-files"},
        "Required tools cannot be isolated by this adapter",
    )
    if decision["operation"] == "review":
        validate_review_authority(authority, decision["review"])
    candidates = [decision, *decision["fallback"]["reserves"]]
    if authority["effect"] == "consequential":
        candidates = candidates[:1]
    adapters = record(authority.get("adapters"), "approved adapters")
    require(
        decision["selection"]["binding"] in adapters,
        "The pinned selection has no approved adapter",
    )
    approved = [
        candidate
        for candidate in candidates
        if candidate["selection"]["binding"] in adapters
    ]
    return decision, approved, policy.penalty_seconds


def vacancy_effect_scope(skill_source: Path, route: dict) -> str | None:
    if skill_source.parent.parent != ROOT / "Skills/business":
        return None
    if "effect_scope" in route:
        return route["effect_scope"]
    contract = read_object(
        io.read_file(skill_source.with_name("contract.json")), "vacancy contract"
    )
    if "write" not in record(contract.get("effects"), "vacancy effects"):
        return "read-only"
    return None


def private_vacancy_directory(path: Path) -> None:
    require(path.anchor == "/", "Expected a canonical vacancy directory")
    with io.directory(path) as fd:
        metadata = os.fstat(fd)
        require(
            metadata.st_uid == os.geteuid()
            and stat.S_IMODE(metadata.st_mode) & 0o077 == 0,
            "Vacancy delivery and state require private directories owned by the caller",
        )
        current = os.dup(fd)
        try:
            while True:
                try:
                    os.stat(".git", dir_fd=current, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    raise ValueError(
                        "Vacancy delivery and state must be outside Git checkouts"
                    )
                parent = os.open("..", io.DIRECTORY, dir_fd=current)
                at_root = os.path.samestat(os.fstat(current), os.fstat(parent))
                os.close(current)
                current = parent
                if at_root:
                    break
        finally:
            os.close(current)


def penalty_expiry(path: Path, identity: dict) -> float:
    try:
        io.private_directory(path.parent.parent)
        io.private_directory(path.parent)
        receipt = read_object(io.read_file(path), "model penalty")
    except FileNotFoundError:
        return 0
    require(
        all(
            type(receipt.get(key)) is type(value) and receipt[key] == value
            for key, value in identity.items()
        ),
        "Invalid model penalty identity",
    )
    return positive(receipt.get("until"), "model penalty expiry", sys.maxsize)


def active_penalty_expiry(
    path: Path, identity: dict, check_budget: Callable[[], None]
) -> float:
    expiry = 0.0
    directory = path.parent
    try:
        io.private_directory(directory.parent)
        io.private_directory(directory)
        with io.directory(directory) as parent, os.scandir(parent) as entries:
            for entry in entries:
                check_budget()
                if entry.name.startswith(PENDING_PENALTY_PREFIX):
                    expiry = max(
                        expiry, penalty_expiry(directory / entry.name, identity)
                    )
    except FileNotFoundError:
        pass
    # A pending record can move to the published name during the scan.
    return max(expiry, penalty_expiry(path, identity))


def prepare_penalty_directory(directory: Path) -> None:
    for folder in (directory.parent, directory):
        folder.mkdir(mode=0o700, exist_ok=True)
        io.private_directory(folder)


def sync_penalty_parents(directory: Path) -> None:
    for folder in (directory.parent, directory.parent.parent):
        with io.directory(folder) as fd:
            os.fsync(fd)


def stage_penalty(path: Path, identity: dict, expiry: float) -> None:
    prepare_penalty_directory(path.parent)
    require(not penalty_expiry(path, identity), "Pending model penalty already exists")
    io.save_state(path, identity | {"until": expiry})
    sync_penalty_parents(path.parent)


def save_penalty(path: Path, pending: Path, identity: dict, expiry: float) -> None:
    directory = path.parent
    prepare_penalty_directory(directory)
    with io.directory(directory) as lock:
        lock_writer(lock)
        staged = penalty_expiry(pending, identity)
        require(not staged or staged == expiry, "Pending model penalty expiry changed")
        if expiry > max(penalty_expiry(path, identity), time.time()):
            if staged:
                os.replace(pending, path)
            else:
                io.save_state(path, identity | {"until": expiry})
        elif staged:
            pending.unlink()
        os.fsync(lock)
    sync_penalty_parents(directory)


class Operation:
    def __init__(self, authority: dict, registry: Path, state_root: Path):
        self.authority = authority
        require(
            type(authority.get("format")) is int and authority["format"] == FORMAT,
            "Unknown authority format",
        )
        self.ref = identifier(authority.get("operation_ref"), "operation reference")
        self.skill = identifier(authority.get("skill"), "skill")
        source = list((ROOT / "Skills").glob(f"*/{self.skill}/SKILL.md"))
        require(len(source) == 1, "Managed skill source is unavailable")
        require(
            io.sha256(io.read_file(source[0])) == authority.get("skill_revision"),
            "Managed skill revision changed",
        )
        digest(authority.get("input_revision"), "input revision")
        for key in REVISIONS[1:]:
            identifier(authority.get(key), key)
        self.effect = authority.get("effect")
        require(
            self.effect in ("read-only", "repeatable", "consequential"),
            "Unknown effect requires a hold",
        )
        self.limit = integer(
            authority.get("output_limit"), "output byte budget", MAX_PAYLOAD
        )
        self.input_limit = integer(
            authority.get("input_limit"), "input byte budget", MAX_PAYLOAD
        )
        self.attempt_limit = integer(
            authority.get("attempt_limit"), "attempt budget", MAX_ATTEMPTS
        )
        self.expiry = positive(authority.get("deadline"), "operation deadline")
        self.inputs = entries(authority, "inputs")
        self.actions = entries(authority, "actions")
        require(
            bool(self.actions) == (self.effect != "read-only"),
            "The effect needs explicit local file actions",
        )
        self.workspace = io.absolute(text(authority.get("workspace"), "workspace"))
        self.destination = str(
            io.relative(text(authority.get("destination"), "destination"))
        )
        self.outputs = [item["path"] for item in self.actions] + [self.destination]
        paths = unique_names(
            [item["path"] for item in self.inputs] + self.outputs, "authorized paths"
        )
        require(
            all(
                not (self.workspace / path).is_relative_to(state_root) for path in paths
            ),
            "Operation data paths cannot include execution state",
        )
        self.checks = unique_names(
            authority.get("required_checks"), "verification checks"
        )
        require(self.checks, "Independent checks must be declared")
        self.route, self.candidates, self.penalty_seconds = admissions(
            registry, authority
        )
        self.simulation = authority.get("simulation", False)
        require(type(self.simulation) is bool, "Invalid simulation authorization")
        if self.simulation and self.route["operation"] == "review":
            require(
                self.route["data"] == ["synthetic"], "Simulation needs synthetic data"
            )
        self.penalty_root = state_root / ".model-penalties"
        effect_scope = vacancy_effect_scope(source[0], self.route)
        self.private_delivery = False
        if effect_scope == "read-only" or effect_scope == "draft-only":
            self.private_delivery = True
            self.check_vacancy_delivery(effect_scope, state_root)
        require(
            set(self.route["scope"]["paths"]) == set(paths),
            "Local files differ from routing scope",
        )
        require(
            not self.inputs or "read-files" in self.route["permitted_tools"],
            "Input files need authorized read-files capability",
        )
        self.review_paths = coverage(authority, self.route)
        self.folder = state_root / self.ref
        self.state_path = self.folder / "state.json"
        self.interrupted: list[int] = []

    def check_vacancy_delivery(self, effect_scope: str, state_root: Path) -> None:
        delegate = (
            "Vacancy draft-only delegate"
            if effect_scope == "draft-only"
            else "Vacancy delegate"
        )
        require(self.effect == "read-only", f"{delegate} must be read-only")
        require(
            self.destination == "answer.json",
            f"{delegate} requires a dedicated answer.json destination",
        )
        private_vacancy_directory(self.workspace)
        private_vacancy_directory(state_root)
        require(
            not self.workspace.is_relative_to(state_root)
            and not state_root.is_relative_to(self.workspace),
            "Vacancy delivery and execution state need separate directories",
        )

    def save(self):
        io.save_state(self.state_path, self.state)

    def open(self, stack: ExitStack) -> None:
        self.folder.mkdir(mode=0o700, exist_ok=True)
        io.private_directory(self.folder)
        lock = os.open(self.folder / "lock", os.O_CREAT | os.O_RDWR | io.REGULAR, 0o600)
        stack.callback(os.close, lock)
        lock_writer(lock)
        self.lock = lock
        fingerprint = io.sha256(io.encode(self.authority))
        instant = time.monotonic()
        anchor = time.time() - instant
        monotonic_deadline = self.expiry - anchor
        try:
            self.state = read_object(io.read_file(self.state_path), "operation state")
        except FileNotFoundError:
            require(
                instant < monotonic_deadline, "Operation deadline expired before launch"
            )
            self.state = {
                "format": FORMAT,
                "operation_ref": self.ref,
                "skill": self.skill,
                "operation": self.route["operation"],
                "authority_sha256": fingerprint,
                "policy_digest": self.authority["policy_digest"],
                "clock_anchor": anchor,
                "monotonic_deadline": monotonic_deadline,
                "attempts": [],
            }
            self.save()
        else:
            require(
                self.state["authority_sha256"] == fingerprint,
                "Operation authority or revision changed",
            )
            require(
                abs(anchor - self.state["clock_anchor"]) <= 2,
                "Operation clock origin changed",
            )
            monotonic_deadline = min(
                monotonic_deadline, self.state["monotonic_deadline"]
            )
        self.deadline = monotonic_deadline
        self.targets = lock_targets(stack, self.workspace, self.outputs)

    def budget(self):
        require(not self.interrupted, "Operation interrupted")
        require(time.monotonic() < self.deadline, "Operation deadline expired")

    def delivery_budget(self):
        self.budget()
        if self.private_delivery:
            private_vacancy_directory(self.workspace)
        self.snapshot_inputs()
        self.budget()

    def snapshot_inputs(self) -> list[bytes]:
        sources = []
        remaining = self.input_limit
        for item in self.inputs:
            path = io.relative(item["path"])
            with io.directory(self.workspace, path.parts[:-1]) as parent:
                data = io.read_at(parent, path.name, remaining)
            require(
                io.sha256(data) == item["sha256"], "Authorized input revision changed"
            )
            remaining -= len(data)
            sources.append(data)
        return sources

    def adapter(self, candidate: dict) -> tuple[bytes, float]:
        selection = candidate["selection"]
        approval = record(
            self.authority["adapters"][selection["binding"]], "adapter approval"
        )
        require(
            approval.get("selection") == selection,
            "Adapter selection lacks matching caller authority",
        )
        destination = candidate["data_destination"]
        require(
            approval.get("destination") == destination,
            "Adapter destination lacks caller authority",
        )
        require(
            destination == "local"
            or self.simulation
            and self.route["data"] == ["synthetic"],
            "Remote provider capability is unavailable in the offline adapter",
        )
        require(Path(io.BWRAP).is_file(), "Bubblewrap isolation is unavailable")
        path = io.absolute(text(approval.get("executable"), "adapter executable"))
        data = io.read_file(path)
        require(
            io.sha256(data) == digest(approval.get("sha256"), "adapter"),
            "Adapter revision changed",
        )
        return data, positive(approval.get("timeout_seconds"), "adapter timeout")

    def probe(self, path: str) -> str | None:
        parent, name = self.targets[path]
        with io.directory(self.workspace, io.relative(path).parts[:-1]) as current:
            old_stat, new_stat = os.fstat(parent), os.fstat(current)
            require(
                os.path.samestat(old_stat, new_stat),
                "Authorized destination directory changed",
            )
        return io.probe(parent, name, self.limit)

    def report(self, status: str, reason: str = "") -> dict:
        if status == "rejected":
            reason = "The review verdict blocks acceptance"
        return {
            "status": status,
            "reason": reason,
            "operation_ref": self.ref,
            "attempts": self.state["attempts"],
            **(
                {"simulation": self.simulation}
                if self.route["operation"] == "review"
                else {}
            ),
            "remaining_attempts": max(
                0, self.attempt_limit - len(self.state["attempts"])
            ),
            "last_checkpoint": self.state.get("checkpoint", "authorized"),
            "verification": self.state.get("verification"),
            "outstanding_approvals": self.route.get("approval", {}).get("pending", []),
            "answer_sha256": self.state.get("answer_sha256"),
            "recoverable_attempt": self.state.get("prepared"),
            "revisions": {key: self.authority[key] for key in REVISIONS},
        }

    def penalty_identity(self, selection: dict) -> dict:
        return {
            "provider": selection["provider"],
            "model": selection["model"],
            "simulation": self.simulation,
        }

    def penalty_path(self, identity: dict) -> Path:
        return self.penalty_root / io.sha256(io.encode(identity)) / "until.json"

    def pending_penalty_path(self, path: Path, number: int) -> Path:
        return path.with_name(f"{PENDING_PENALTY_PREFIX}{self.ref}-{number}.json")

    def record_pending_penalty(self, attempt: dict) -> None:
        if "pending_penalty_until" in attempt:
            identity = self.penalty_identity(attempt["requested"])
            expiry = positive(
                attempt["pending_penalty_until"], "pending penalty expiry", sys.maxsize
            )
            path = self.penalty_path(identity)
            pending = self.pending_penalty_path(path, attempt["attempt"])
            save_penalty(path, pending, identity, expiry)
            del attempt["pending_penalty_until"]
            self.save()

    def run(self, task_path: Path) -> dict:
        task = io.read_file(task_path, self.input_limit)
        require(
            io.sha256(task) == self.authority["input_revision"],
            "Task input revision changed",
        )
        if (
            self.route["operation"] == "review"
            and self.state.get("checkpoint") == "accepted"
        ):
            return self.report("hold", "Reverify accepted review with its pinned proof")
        if self.state.get("checkpoint") in {"prepared", "delivered", *FINALIZED}:
            return self.reconcile()
        if self.state["attempts"]:
            last = self.state["attempts"][-1]
            self.record_pending_penalty(last)
            require(
                last["outcome"] not in {"launching", "started", "effect_unknown"},
                "Previous executor or effect is uncertain",
            )
            require(
                self.effect != "consequential" and last["outcome"] in RETRYABLE,
                "Previous outcome requires a new authorized decision",
            )
        self.budget()
        inputs = self.snapshot_inputs()
        require(
            len(task) + sum(map(len, inputs)) <= self.input_limit,
            "Inputs exceed the operation byte budget",
        )
        for path in self.outputs:
            require(self.probe(path) is None, "Authorized output already exists")
        require(
            self.candidates, "No approved offline adapter for the eligible selection"
        )
        attempted = {item["binding"] for item in self.state["attempts"]}
        reviewer_families = {
            item["reviewer_family"]
            for item in self.state["attempts"]
            if "reviewer_family" in item
        }
        cooldown_skipped = False
        for candidate in self.candidates:
            selection = candidate["selection"]
            family = reviewer_family(self.route["operation"], selection)
            if selection["binding"] in attempted or family in reviewer_families:
                continue
            if (
                len(self.state["attempts"]) >= self.attempt_limit
                or time.monotonic() >= self.deadline
            ):
                break
            self.budget()
            identity = self.penalty_identity(selection)
            expiry = active_penalty_expiry(
                self.penalty_path(identity), identity, self.budget
            )
            if expiry > time.time():
                cooldown_skipped = True
                continue
            self.attempt(task.decode(), inputs, candidate, cooldown_skipped)
            cooldown_skipped = False
            if family is not None:
                reviewer_families.add(family)
            if self.state.get("checkpoint") == "prepared":
                return self.reconcile()
            if (
                self.effect == "consequential"
                or self.state["attempts"][-1]["outcome"] not in RETRYABLE
            ):
                break
        reason = "No valid result within the authorized attempts and deadline"
        if cooldown_skipped:
            reason += ". An authorized model was skipped during its cooldown"
        return self.report("hold", reason)

    def attempt(
        self, task: str, inputs: list[bytes], candidate: dict, cooldown_skipped: bool
    ):
        selection = candidate["selection"]
        number = len(self.state["attempts"]) + 1
        attempt = {
            "attempt": number,
            "binding": selection["binding"],
            "ts": datetime.now(timezone.utc).isoformat(),
            "requested": {key: selection[key] for key in COORDINATES},
            "destination": candidate["data_destination"],
            "executed_destination": "local",
            "simulation": self.simulation,
            "outcome": "starting",
        }
        family = reviewer_family(self.route["operation"], selection)
        if family is not None:
            attempt["reviewer_family"] = family
            attempt["catalog_revision"] = (selection["identity"] or selection)[
                "catalog_revision"
            ]
        if cooldown_skipped:
            attempt["switch_reason"] = "cooldown"
        elif self.state["attempts"]:
            attempt["switch_reason"] = self.state["attempts"][-1]["outcome"]
        self.state["attempts"].append(attempt)
        self.save()
        start = time.monotonic()
        folder = self.folder / f"attempt-{number}"
        try:
            provider, timeout = self.adapter(candidate)
            folder.mkdir(mode=0o700)
            packet = self.packet(task, selection, number)
            self.budget()
        except (OSError, ValueError) as error:
            attempt.update(
                outcome="launch_failed",
                started=False,
                reason=error.strerror if isinstance(error, OSError) else str(error),
            )
            self.save()
            return
        attempt["outcome"] = "launching"
        self.save()

        def mark_started():
            attempt.update(outcome="started", started=True)
            self.save()

        try:
            code = io.execute(
                folder,
                self.lock,
                provider,
                inputs,
                io.encode(packet),
                min(self.deadline, start + timeout),
                self.limit,
                self.interrupted,
                mark_started,
            )
        except io.LaunchFailed as error:
            attempt.update(outcome="launch_failed", started=False, reason=str(error))
            self.save()
            return
        seconds = round(time.monotonic() - start, 3)
        if code == UNAVAILABLE_EXIT:
            identity = self.penalty_identity(selection)
            pending = self.pending_penalty_path(self.penalty_path(identity), number)
            expiry = time.time() + self.penalty_seconds
            stage_penalty(pending, identity, expiry)
            attempt["pending_penalty_until"] = expiry
        attempt.update(
            seconds=seconds,
            model_finished=code == 0,
            executor_stopped=True,
        )
        self.receipt(folder, attempt, packet, code)
        self.save()
        self.record_pending_penalty(attempt)

    def packet(self, task: str, selection: dict, number: int) -> dict:
        return {
            "task": task,
            "operation_ref": self.ref,
            "attempt": number,
            "selection": selection,
            "operation": self.route["operation"],
            "arguments": self.route["forwarded_arguments"],
            **{key: self.authority[key] for key in REVISIONS},
            "inputs": [
                {**item, "sandbox_path": f"/inputs/{i}"}
                for i, item in enumerate(self.inputs)
            ],
            "actions": self.actions,
            "review_paths": self.review_paths,
        }

    def receipt(self, folder: Path, attempt: dict, packet: dict, code: str | int):
        usage = {}
        try:
            answer = read_object(
                io.read_file(folder / "answer.json", self.limit), "provider answer"
            )
        except (OSError, ValueError):
            answer = {}
        else:
            try:
                validate_identity(answer, packet)
            except ValueError:
                pass
            else:
                usage = usage_counters(answer.get("usage"))
        attempt["usage"] = usage
        if code != 0:
            attempt["outcome"] = (
                code
                if isinstance(code, str)
                else ("unavailable" if code == UNAVAILABLE_EXIT else "error")
            )
            return
        attempt["outcome"] = "check_failed"
        try:
            self.budget()
            proposals = validate_answer(answer, packet)
            validate_review(answer, packet)
        except (ValueError, KeyError, TypeError) as error:
            attempt["reason"] = (
                str(error)
                if isinstance(error, ValueError)
                else "Malformed answer fields"
            )
            return
        receipt_path = folder / "result.json"
        delivered = {
            key: value
            for key, value in answer.items()
            if key not in {"actions", "usage"}
        }
        delivered.update(
            usage=usage,
            changed_files={item["path"]: item["sha256"] for item in self.actions},
        )
        result = io.encode(delivered) + b"\n"
        if len(result) > self.limit:
            return
        try:
            self.snapshot_inputs()
        except (OSError, ValueError) as error:
            reason = error.strerror if isinstance(error, OSError) else str(error)
            attempt.update(outcome="input_changed", reason=reason)
            return
        io.save_state(folder / "proposals.json", proposals)
        write_private(receipt_path, result)
        attempt.update(
            outcome="model_finished",
            observed={key: answer["observed"][key] for key in COORDINATES},
            identity_evidence="adapter-reported",
        )
        self.state.update(
            checkpoint="prepared",
            answer_sha256=io.sha256(result),
            prepared=attempt["attempt"],
        )

    def reconcile(self) -> dict:
        self.snapshot_inputs()
        paths = [(item["path"], item["sha256"]) for item in self.actions] + [
            (self.destination, self.state["answer_sha256"]),
        ]
        attempt = self.state["attempts"][self.state["prepared"] - 1]
        try:
            observed = {path: self.probe(path) for path, _ in paths}
            require(
                all(observed[path] in (None, expected) for path, expected in paths),
                "An authorized effect is unknown",
            )
            confirmed = set(self.state.get("confirmed_outputs", []))
            require(
                all(observed[paths[index][0]] is not None for index in confirmed),
                "A confirmed effect is missing",
            )
            pending = self.state.get("pending_output")
            if (
                self.effect == "consequential"
                and pending is not None
                and pending < len(self.actions)
            ):
                require(
                    observed[paths[pending][0]] is not None,
                    "A consequential effect is uncertain",
                )
        except (OSError, ValueError):
            attempt["effect_unknown"] = True
            self.save()
            return self.report("hold", "An authorized effect is unknown")
        if self.state["checkpoint"] in {"delivered", *FINALIZED}:
            require(
                all(observed[path] == expected for path, expected in paths),
                "A confirmed effect is missing",
            )
            return self.report(self.state["checkpoint"])
        folder = self.folder / f"attempt-{attempt['attempt']}"
        if any(value is None for value in observed.values()):
            try:
                self.deliver(folder, paths, observed)
            except (OSError, ValueError) as error:
                reason = error.strerror if isinstance(error, OSError) else str(error)
                attempt.update(outcome="delivery_failed", output_delivered=False)
                attempt["delivery_failures"] = attempt.get("delivery_failures", 0) + 1
                self.save()
                return self.report("hold", f"Delivery pending: {reason}")
        attempt.update(outcome="delivered", output_delivered=True)
        self.state.pop("pending_output", None)
        self.state["confirmed_outputs"] = list(range(len(paths)))
        self.state["checkpoint"] = "delivered"
        self.save()
        return self.report("delivered")

    def deliver(self, folder: Path, paths, observed):
        proposals = read_object(
            io.read_file(folder / "proposals.json", self.limit), "saved proposals"
        )
        result = io.read_file(folder / "result.json", self.limit)
        outputs = {item["path"]: decode(proposals[item["id"]]) for item in self.actions}
        outputs[self.destination] = result
        for index, (path, expected) in enumerate(paths):
            require(
                io.sha256(outputs[path]) == expected,
                "Recoverable result revision changed",
            )
            if observed[path] is None:
                parent, name = self.targets[path]
                self.delivery_budget()
                require(
                    self.probe(path) is None, "A destination changed before delivery"
                )
                self.state["pending_output"] = index
                self.save()
                io.create(parent, name, outputs[path], self.delivery_budget)
            require(
                self.probe(path) == expected, "Delivery postcondition is unverified"
            )
            self.state["confirmed_outputs"] = list(range(index + 1))
            self.state.pop("pending_output", None)
            self.save()
        require(
            all(self.probe(path) == expected for path, expected in paths),
            "Delivery postcondition is unverified",
        )
        self.delivery_budget()

    def review_execution(self, delivered: dict) -> dict:
        number = integer(
            self.state["prepared"], "prepared attempt", len(self.state["attempts"])
        )
        attempt = self.state["attempts"][number - 1]
        selection = next(
            (
                item["selection"]
                for item in self.candidates
                if item["selection"]["binding"] == attempt["binding"]
            ),
            None,
        )
        if selection is None:
            raise ValueError("Unauthorized reviewer binding")
        packet = self.packet("", selection, number)
        validate_identity(delivered, packet)
        validate_review(delivered, packet)
        family = reviewer_family("review", selection)
        catalog = (selection["identity"] or selection)["catalog_revision"]
        review = self.route["review"]
        coordinates = {key: selection[key] for key in COORDINATES}
        require(
            family not in review["excluded_families"] + review["attempted_families"]
            and attempt["reviewer_family"] == family
            and attempt["catalog_revision"] == catalog
            and attempt["attempt"] == number
            and attempt["simulation"] is self.simulation
            and attempt["observed"] == attempt["requested"] == coordinates,
            "Prepared reviewer differs from authorized route",
        )
        return {
            "attempt": number,
            "policy_digest": self.authority["policy_digest"],
            "input_revision": self.authority["input_revision"],
            "binding": selection["binding"],
            "coordinates": coordinates,
            "family": family,
            "catalog_revision": catalog,
        }

    def verification(self, path: Path, pin: str | None) -> tuple[dict, str | None]:
        require(
            not path.is_relative_to(self.workspace)
            and not path.is_relative_to(self.folder.parent),
            "Verification must come from outside worker and operation state paths",
        )
        data = io.read_file(path)
        proof = read_object(data, "independent verification")
        checks = verified_checks(
            proof, self.authority, self.state["answer_sha256"], self.checks
        )
        verification: dict[str, object] = {"checks": checks}
        if self.route["operation"] != "review":
            return verification, None
        require(
            self.route["review"].get("rechecks", {}).items() <= checks.items(),
            "Recheck evidence differs from the authorized repair",
        )
        parent, name = self.targets[self.destination]
        answer = io.read_at(parent, name, self.limit)
        require(
            io.sha256(answer) == self.state["answer_sha256"],
            "Delivered review revision changed during verification",
        )
        delivered = read_object(answer, "delivered review")
        verdict = delivered["review"]["verdict"]
        if verdict == "READY":
            require(
                pin == io.sha256(data),
                "Missing or mismatched review verification digest",
            )
            verify_execution(proof, self.review_execution(delivered), self.simulation)
            verification["execution_sha256"] = pin
        return verification, verdict

    def verify(self, path: Path, pin: str | None = None) -> dict:
        require(
            self.state.get("checkpoint") in {"delivered", *FINALIZED},
            "No delivered result to verify",
        )
        result = self.reconcile()
        require(result["status"] in {"delivered", *FINALIZED}, result["reason"])
        verification, verdict = self.verification(path, pin)
        if result["status"] in FINALIZED:
            if self.route["operation"] == "review":
                require(
                    (result["status"] == "accepted") == (verdict == "READY"),
                    "Finalized review contradicts its verdict",
                )
            require(
                self.state["verification"] == verification,
                "Verification already has different evidence",
            )
            return result
        current = self.reconcile()
        require(current["status"] == "delivered", current["reason"])
        self.delivery_budget()
        rejected = verdict is not None and verdict != "READY"
        status = "rejected" if rejected else "accepted"
        self.state.update(
            checkpoint=status, accepted=not rejected, verification=verification
        )
        attempt = self.state["attempts"][self.state["prepared"] - 1]
        attempt.update(verified=True, accepted=not rejected, rejected=rejected)
        if verdict is not None:
            attempt["review_verdict"] = verdict
        if rejected:
            attempt["outcome"] = "rejected"
        self.save()
        return self.report(status)


def reviewer_family(operation: str, selection: dict) -> str | None:
    if operation == "review":
        if selection.get("provisional") is True:
            return selection["prospective_family"]
        return selection["identity"]["family"]
    return None


def lock_writer(fd: int):
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        raise ValueError("An authorized writer is active") from exc


def lock_targets(stack: ExitStack, workspace: Path, paths: list[str]) -> dict:
    parents = {}
    locked = set()
    targets = {}
    for value in sorted(paths):
        path = io.relative(value)
        location = path.parts[:-1]
        if location not in parents:
            fd = stack.enter_context(io.directory(workspace, location))
            metadata = os.fstat(fd)
            identity = (metadata.st_dev, metadata.st_ino)
            if identity not in locked:
                lock_writer(fd)
                locked.add(identity)
            parents[location] = fd
        targets[value] = (parents[location], path.name)
    return targets


def write_private(path: Path, data: bytes):
    with path.open("xb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    with io.directory(path.parent) as parent:
        os.fsync(parent)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--state-dir", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("run", "verify"):
        command = commands.add_parser(name)
        command.add_argument("authority", type=Path)
        command.add_argument("material", type=Path)
        if name == "verify":
            command.add_argument("--verification-sha256")
    args = parser.parse_args(argv)
    os.umask(0o077)
    operation = None
    status = 0
    handlers = {}
    try:
        root = io.absolute(str(args.state_dir.absolute()))
        io.private_directory(root)
        authority = read_object(
            io.read_file(args.authority.absolute()), "caller authority"
        )
        operation = Operation(authority, args.registry.absolute(), root)
        for sig in io.STOP_SIGNALS:
            handlers[sig] = signal.signal(
                sig, lambda caught, _: operation.interrupted.append(caught)
            )
        with ExitStack() as stack:
            operation.open(stack)
            material = args.material.absolute()
            result = (
                operation.run(material)
                if args.command == "run"
                else operation.verify(material, args.verification_sha256)
            )
        status = {"hold": 1, "rejected": 2}.get(result["status"], 0)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as exc:
        status = 2
        if isinstance(exc, OSError):
            reason = exc.strerror or "Local execution failed"
        elif isinstance(exc, ValueError):
            reason = str(exc)
        else:
            reason = "Execution or receipt did not satisfy the operation contract"
        result = {"status": "hold", "reason": reason}
        if operation is not None and hasattr(operation, "state"):
            result = operation.report("hold", reason)
    finally:
        for sig, previous in handlers.items():
            signal.signal(sig, previous)
    print(json.dumps(result, sort_keys=True))
    return status


if __name__ == "__main__":
    sys.exit(main())
