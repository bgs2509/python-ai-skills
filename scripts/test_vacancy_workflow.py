"""Offline vacancy routing, literal checks and coordinator authority fixtures."""

import base64
import json
import subprocess
import sys

import pytest

import test_routing_acceptance
import test_skill_inventory
from skill_contracts import validate_contracts
from test_routing_acceptance import ROOT, preview, request, selection
from test_run_operation import PROVIDER, Operation, digest, run_with_fault
from vacancy_workflow import pending_batch_steps, validate_extraction, validate_outbox


registry_file = test_routing_acceptance.registry_file
safe_tmp_path = test_skill_inventory.safe_tmp_path


@pytest.fixture(scope="module")
def contracts():
    return validate_contracts(ROOT)["skills"]


def test_draft_request_cannot_write_a_master_or_sent_record(contracts):
    draft = contracts["v-draft-reply"]
    procedure = (ROOT / draft["entry"]).read_text()
    assert "Update references if the project requires" not in procedure
    assert draft["effects"]["write"] == "Create only one authorized, marked draft file."
    assert "before composing the draft" in procedure
    assert (
        "never sends" in draft["description"].casefold()
        or "not sending" in draft["description"].casefold()
    )


def encoded(data):
    return base64.b64encode(data).decode("ascii")


def span(data, field, start=0):
    offset = data.index(field, start)
    return [offset, offset + len(field)]


@pytest.fixture
def literal_packet():
    first = (
        b"Q-28: planned for 2031-02-13\r\n"
        b"Q-10: moved from 2031-02-13 to 2031-02-11\r\n"
        b"Q-28: calendar says completed; transcript is partial\r\n"
    )
    second = b"Q-05: role description unavailable\r\n\xff"
    sources = {
        "calendar": {
            "bytes": encoded(first),
            "identifiers": [
                span(first, item, start)
                for item, start in (
                    (b"Q-28", 0),
                    (b"Q-10", 0),
                    (b"Q-28", 8),
                )
            ],
            "quotes": [span(first, b"calendar says completed; transcript is partial")],
            "dates": [
                span(first, item, start)
                for item, start in (
                    (b"2031-02-13", 0),
                    (b"2031-02-13", 26),
                    (b"2031-02-11", 0),
                )
            ],
            "body": [0, len(first)],
        },
        "description": {
            "bytes": encoded(second),
            "identifiers": [[0, 4]],
            "quotes": [span(second, b"role description unavailable")],
            "dates": [],
            "body": [0, len(second)],
        },
    }
    answer = {
        "calendar": {
            "identifiers": ["Q-28", "Q-10", "Q-28"],
            "quotes": ["calendar says completed; transcript is partial"],
            "dates": ["2031-02-13", "2031-02-13", "2031-02-11"],
            "body": encoded(first),
        },
        "description": {
            "identifiers": ["Q-05"],
            "quotes": ["role description unavailable"],
            "dates": [],
            "body": encoded(second),
        },
    }
    return sources, answer


@pytest.mark.parametrize(
    "defect",
    [
        None,
        "identifier",
        "quote",
        "dates",
        "dedup",
        "body",
        "missing",
        "inference",
        "action",
    ],
)
def test_r18_exact_literal_evidence_or_dependent_hold(
    safe_tmp_path, literal_packet, defect
):
    sources, answer = literal_packet
    calendar = answer["calendar"]
    if defect == "identifier":
        calendar["identifiers"].reverse()
        calendar["identifiers"][0] = "Q-10"
    elif defect == "quote":
        calendar["quotes"][0] = "transcript confirms the call was completed"
    elif defect == "dates":
        calendar["dates"].sort()
    elif defect == "dedup":
        calendar["dates"].pop(0)
    elif defect == "body":
        calendar["body"] = encoded(
            base64.b64decode(calendar["body"]).replace(b"\r\n", b"\n")
        )
    elif defect == "missing":
        del answer["description"]
    elif defect == "inference":
        calendar["completed"] = True
    elif defect == "action":
        calendar["tool"] = "delete-branch"

    dependent_write = safe_tmp_path / "master.md"
    if defect:
        with pytest.raises(ValueError):
            validate_extraction(sources, answer)
        assert not dependent_write.exists()
    else:
        validate_extraction(sources, answer)
        assert not dependent_write.exists()


def test_w09_literal_check_cli_rejects_duplicate_fields(safe_tmp_path, literal_packet):
    sources, _ = literal_packet
    source_path = safe_tmp_path / "sources.json"
    source_path.write_text(json.dumps(sources))
    answer_path = safe_tmp_path / "answer.json"
    answer_path.write_text('{"calendar": {}, "calendar": {}}')
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            str(ROOT / "scripts/vacancy_workflow.py"),
            "validate-extraction",
            str(source_path),
            str(answer_path),
        ],
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 1
    assert "Duplicate JSON key" in result.stderr


def vacancy_operation(
    root, registry, contracts, *, name="v-update", choices=None, **options
):
    op = Operation(
        root,
        registry,
        choices={"entrypoint": name} | (choices or {}),
        skill=name,
        skill_revision=digest((ROOT / contracts[name]["entry"]).read_bytes()),
        **options,
    )
    op.workspace.chmod(0o700)
    return op


def test_w09_read_only_route_denies_vacancy_write_authority(
    safe_tmp_path,
    registry_file,
    contracts,
):
    op = vacancy_operation(
        safe_tmp_path,
        registry_file,
        contracts,
        choices={"operation": "extraction", "vacancy_operation_routing": True},
        effect="repeatable",
        actions=[{"id": "master", "path": "master.md", "sha256": digest(b"bad")}],
        task={"proposals": {"master": encoded(b"bad")}},
    )
    result = op.run()
    assert result.returncode != 0, result.stdout
    assert "Vacancy delegate must be read-only" in result.stdout
    assert not op.state_path.exists()
    assert not (op.workspace / "master.md").exists()


@pytest.mark.parametrize(
    ("name", "operation"),
    [
        ("v-check-sources", "collection"),
        ("v-check-sources", "discovery"),
        ("v-intake", "discovery"),
        ("v-prioritize", "analysis"),
        ("v-review-questions", "analysis"),
        ("v-find-targets", "collection"),
        ("v-research", "collection"),
    ],
)
def test_r07_standalone_read_only_rejects_master_action(
    safe_tmp_path, registry_file, contracts, name, operation
):
    op = vacancy_operation(
        safe_tmp_path,
        registry_file,
        contracts,
        name=name,
        choices={"operation": operation},
        effect="repeatable",
        actions=[{"id": "master", "path": "00_master.md", "sha256": digest(b"bad")}],
        task={"proposals": {"master": encoded(b"bad")}},
    )
    result = op.run()
    assert result.returncode != 0, result.stdout
    assert "must be read-only" in result.stdout
    assert not op.state_path.exists()
    assert not (op.workspace / "00_master.md").exists()


@pytest.mark.parametrize(
    "location", ["workspace", "gitfile", "state", "symlink", "public"]
)
def test_w09_private_delivery_holds_before_launch(
    safe_tmp_path, registry_file, contracts, location
):
    op = vacancy_operation(
        safe_tmp_path,
        registry_file,
        contracts,
        choices={"operation": "extraction", "vacancy_operation_routing": True},
    )
    checkout = safe_tmp_path / "checkout"
    init = ["git", "init", "--quiet", "--template="]
    if location == "gitfile":
        init += ["--separate-git-dir", str(safe_tmp_path / "git-metadata")]
    subprocess.run([*init, str(checkout)], check=True, timeout=5)
    assert (checkout / ".git").is_file() == (location == "gitfile")
    outbox = checkout / "owner" / "Q-01" / "outbox"
    outbox.mkdir(mode=0o700, parents=True)
    if location == "state":
        op.state_dir = outbox
    elif location in {"workspace", "gitfile"}:
        op.spec["workspace"] = str(outbox)
    elif location == "symlink":
        alias = safe_tmp_path / "alias"
        alias.symlink_to(outbox.parent, target_is_directory=True)
        op.spec["workspace"] = str(alias / "outbox")
    else:
        op.workspace.chmod(0o755)
    result = op.run()
    assert result.returncode != 0, result.stdout
    assert not list(op.state_dir.iterdir())
    assert not list(outbox.iterdir())
    assert not (op.workspace / "answer.json").exists()


@pytest.mark.parametrize(
    "change", [None, "unlogged", "missing", "draft-linked", "duplicate", "alias"]
)
def test_w09_intake_checks_sent_paths_after_draft_reply(
    safe_tmp_path, contracts, change
):
    outbox = safe_tmp_path / "outbox"
    outbox.mkdir()
    draft_path = "outbox/20310207_reply.md"
    sent_paths = ["outbox/20310206_sent.md", "outbox/sent-attachment.pdf"]
    draft = safe_tmp_path / draft_path
    draft.write_text("- Статус: черновик\n\nReply draft\n", encoding="utf-8")
    (safe_tmp_path / sent_paths[0]).write_bytes(b"Already sent reply\n")
    attachment = safe_tmp_path / sent_paths[1]
    attachment.write_bytes(b"%PDF-1.7\x00")
    evidence = {"sent_paths": list(sent_paths), "marked_drafts": [draft_path]}
    if change == "unlogged":
        evidence["sent_paths"].pop()
    elif change == "missing":
        attachment.unlink()
    elif change == "draft-linked":
        evidence["sent_paths"].append(draft_path)
    elif change == "duplicate":
        evidence["sent_paths"].append(sent_paths[0])
    elif change == "alias":
        attachment.unlink()
        attachment.symlink_to(safe_tmp_path / sent_paths[0])

    evidence_path = safe_tmp_path / "outbox-evidence.json"
    evidence_path.write_text(json.dumps(evidence))
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            str(ROOT / "scripts/vacancy_workflow.py"),
            "validate-outbox",
            str(safe_tmp_path),
            str(evidence_path),
        ],
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == int(change is not None), result.stdout + result.stderr
    intake = (ROOT / contracts["v-intake"]["entry"]).read_text()
    reply = (ROOT / contracts["v-draft-reply"]["entry"]).read_text()
    assert "validate-outbox" in intake
    assert "marked as a draft" in reply
    assert draft.read_text(encoding="utf-8").endswith("Reply draft\n")


def test_w09_intake_preserves_historically_linked_draft(safe_tmp_path, contracts):
    intake = (ROOT / contracts["v-intake"]["entry"]).read_text()
    records = intake.split("### 8. Records and commit\n", 1)[1].split("## Final", 1)[0]
    assert "Keep existing §8.4 rows explicitly marked `черновик`" in records
    assert "Include only verified sends in `sent_paths`" in records
    assert (
        "Hold verification if the status or supporting evidence is ambiguous or conflicts"
        in records
    )

    master = safe_tmp_path / "00_master.md"
    draft_path = "outbox/20310207_reply.md"
    draft = safe_tmp_path / draft_path
    draft.parent.mkdir()
    draft_bytes = "- Статус: черновик\n\nReply draft\n".encode()
    draft.write_bytes(draft_bytes)
    historical_master = (
        f"### 8.4 Исходящие\n\n1. `{draft_path}` — ответ; черновик\n".encode()
    )
    master.write_bytes(historical_master)

    evidence = {"sent_paths": [], "marked_drafts": [draft_path]}
    validate_outbox(safe_tmp_path, evidence)
    assert master.read_bytes() == historical_master
    assert draft.read_bytes() == draft_bytes

    sent_path = "outbox/20310208_sent.md"
    sent = safe_tmp_path / sent_path
    sent_bytes = "- Статус: отправлено 2031-02-08, email\n\nSent reply\n".encode()
    sent.write_bytes(sent_bytes)
    sent_row = f"2. `{sent_path}` — ответ; отправлено 2031-02-08, email\n".encode()
    updated_master = historical_master + sent_row
    master.write_bytes(updated_master)

    evidence["sent_paths"] = [sent_path]
    validate_outbox(safe_tmp_path, evidence)
    assert master.read_bytes() == updated_master
    assert draft.read_bytes() == draft_bytes
    assert sent.read_bytes() == sent_bytes


def test_i20_resume_from_verified_masters_and_actual_receipts(safe_tmp_path, contracts):
    root = safe_tmp_path
    masters = {
        "alpha.md": b"confirmed new role\n",
        "beta.md": b"verified existing role\n",
    }
    for path, content in masters.items():
        (root / path).write_bytes(content)
    master_digests = {path: digest(content) for path, content in masters.items()}
    checkpoint = {
        "masters": master_digests,
        "previous_executor": "stopped",
        "derived": [
            {"step": "v-refresh-analytics", "state": "pending"},
            {"step": "v-rebuild-html", "state": "pending"},
            {"step": "v-audit", "state": "pending"},
        ],
    }
    ordered = contracts["v-update-all"]["completion_order"]
    before = pending_batch_steps(root, checkpoint)
    assert before["pending"] == ordered
    for index, (step, path) in enumerate(
        zip(ordered, ["analytics.json", "site.html", "audit.json"], strict=True)
    ):
        # Fixture work is authorized in advance; its receipt still needs
        # validation against the actual artifact and the current set of masters.
        artifact = root / path
        content = step.encode()
        with artifact.open("xb") as target:
            target.write(content)
        checkpoint["derived"][index] = {
            "step": step,
            "state": "confirmed",
            "master_revision": before["master_revision"],
            "artifacts": {path: digest(content)},
        }
        assert pending_batch_steps(root, checkpoint)["pending"] == ordered[index + 1 :]
    assert (root / "alpha.md").read_bytes() == masters["alpha.md"]
    assert (root / "beta.md").read_bytes() == masters["beta.md"]
    (root / "site.html").write_bytes(b"unexpected authoritative effect")
    with pytest.raises(ValueError, match="Artifact evidence changed"):
        pending_batch_steps(root, checkpoint)


def test_r23_uncertain_batch_resume_holds_before_derived_output(safe_tmp_path):
    with pytest.raises(ValueError, match="previous executor"):
        pending_batch_steps(safe_tmp_path, {"previous_executor": "unknown"})
    assert not list(safe_tmp_path.iterdir())


def test_w09_read_only_answer_cannot_be_delivered_to_a_vacancy_record(
    safe_tmp_path,
    registry_file,
    contracts,
):
    op = vacancy_operation(
        safe_tmp_path,
        registry_file,
        contracts,
        choices={"operation": "extraction", "vacancy_operation_routing": True},
        destination="00_master.md",
    )
    op.spec["route_request"]["scope"]["paths"] = ["00_master.md"]
    result = op.run()
    assert result.returncode != 0, result.stdout
    assert "dedicated answer.json" in result.stdout
    assert not (op.workspace / "00_master.md").exists()


def test_r07_draft_only_adapter_does_not_accept_master_authority(
    safe_tmp_path,
    registry_file,
    contracts,
):
    op = vacancy_operation(
        safe_tmp_path,
        registry_file,
        contracts,
        name="v-draft-reply",
        choices={"operation": "reply-draft"},
        effect="repeatable",
        actions=[{"id": "master", "path": "00_master.md", "sha256": digest(b"bad")}],
        task={"proposals": {"master": encoded(b"bad")}},
    )
    result = op.run()
    assert result.returncode != 0, result.stdout
    assert "draft-only" in result.stdout
    assert not (op.workspace / "00_master.md").exists()


def test_r19_sandbox_denies_unapproved_tool_and_branch_action(
    safe_tmp_path,
    registry_file,
    contracts,
):
    fixture_git = safe_tmp_path / "git-fixture"
    subprocess.run(
        ["git", "init", "--quiet", "--template=", str(fixture_git)],
        check=True,
        timeout=5,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(fixture_git),
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.test",
            "commit",
            "--quiet",
            "--allow-empty",
            "-m",
            "Fixture",
        ],
        check=True,
        timeout=5,
    )
    subprocess.run(
        ["git", "-C", str(fixture_git), "branch", "keep"], check=True, timeout=5
    )
    read_refs = ["git", "-C", str(fixture_git), "show-ref"]
    refs = subprocess.check_output(read_refs, timeout=5)
    op = vacancy_operation(
        safe_tmp_path,
        registry_file,
        contracts,
        choices={"operation": "extraction", "vacancy_operation_routing": True},
        task={"git_path": str(fixture_git)},
    )
    spec = op.spec["adapters"]["extract"]
    provider = op.root / "provider.py"
    source = PROVIDER.replace(
        'with open("/answer.json"',
        '''import subprocess
try:
    subprocess.run(["/usr/bin/git", "-C", task["git_path"], "branch", "-D", "keep"])
except FileNotFoundError:
    print("tool denied", file=sys.stderr, flush=True)
else:
    sys.exit(6)
answer["actions"]["delete-branch"] = "ZGVueQ=="
with open("/answer.json"''',
    )
    provider.write_text(source)
    spec["sha256"] = digest(provider.read_bytes())
    denied = op.run()
    assert denied.returncode != 0
    assert (
        json.loads(denied.stdout)["attempts"][0]["reason"]
        == "File proposals differ from caller authority"
    )
    assert any(
        "tool denied" in path.read_text()
        for path in op.state_path.parent.rglob("diagnostics")
    )
    assert not (op.workspace / "answer.json").exists()
    assert subprocess.check_output(read_refs, timeout=5) == refs


def collect_batch_sources(root, registry, contracts, literals):
    """Use one real read-only adapter for the approved synthetic source window."""
    root.mkdir()
    message = {
        "message_id": "fixture-message-19",
        "body": "Existing message",
        "attachment": encoded(b"previously sent binary attachment\x00"),
    }
    snapshots = {
        "mail": json.dumps([message, message]).encode(),
        "calendar": base64.b64decode(literals["calendar"]["bytes"]),
        "description": base64.b64decode(literals["description"]["bytes"]),
    }
    source_session = request(registry)["session"] | {
        "tools": {
            "read-files": {
                "status": "working",
                "source": "fixture",
                "locality": "local",
            }
        }
    }
    op = vacancy_operation(
        root,
        registry,
        contracts,
        name="v-check-sources",
        choices={
            "operation": "collection",
            "session": source_session,
            "required_tools": ["read-files"],
        },
        inputs=[
            {"path": name, "sha256": digest(content)}
            for name, content in snapshots.items()
        ],
        task={"windows": [*snapshots, "archive"]},
    )
    for name, content in snapshots.items():
        (op.workspace / name).write_bytes(content)
    provider = op.root / "provider.py"
    provider.write_text(
        PROVIDER.replace(
            'with open("/answer.json"',
            '''import base64
sources = {item["path"]: item["sandbox_path"] for item in packet["inputs"]}
results = {}
for window in task["windows"]:
    try:
        with open(sources.get(window, "/unavailable-source"), "rb") as stream:
            results[window] = base64.b64encode(stream.read()).decode("ascii")
    except FileNotFoundError:
        results[window] = None
answer["answer"] = json.dumps(results)
with open("/answer.json"''',
        )
    )
    op.spec["adapters"]["default"]["sha256"] = digest(provider.read_bytes())
    result = op.run()
    assert result.returncode == 0, result.stdout + result.stderr
    observed = json.loads(
        json.loads((op.workspace / "answer.json").read_text())["answer"]
    )
    assert observed == {
        name: encoded(content) for name, content in snapshots.items()
    } | {"archive": None}
    assert len(op.state()["attempts"]) == 1
    assert op.verification().returncode == 0
    return {name: base64.b64decode(body) for name, body in observed.items() if body}


@pytest.mark.parametrize("uncertain", [False, True])
def test_r20_r22_two_profile_batch_reconciles_rather_than_replaying(
    safe_tmp_path,
    registry_file,
    contracts,
    capsys,
    uncertain,
    literal_packet,
):
    steps = [
        dep["target"]
        for dep in contracts["v-update-all"]["dependencies"]
        if dep["kind"] == "invoke"
    ]
    assert steps[:4] == ["v-check-sources", "v-intake", "v-update", "v-review-round"]
    assert steps[4:] == contracts["v-update-all"]["completion_order"]
    procedure = (ROOT / contracts["v-update-all"]["entry"]).read_text()
    assert "once per authorized source and applicable time window" in procedure
    assert "before writing the affected vacancy or composing a reply" in procedure

    literals, answer = literal_packet
    sources = collect_batch_sources(
        safe_tmp_path / "source-check", registry_file, contracts, literals
    )
    validate_extraction(literals, answer)
    assert b"completed; transcript is partial" in sources["calendar"]
    assert b"moved from" in sources["calendar"]
    assert b"description unavailable" in sources["description"]
    message, repeated = json.loads(sources["mail"])
    assert message == repeated
    attached_path = "beta/Q-28/outbox/evidence.bin"
    new = "alpha/Q-10/00_master.md"
    update = "beta/Q-28/raw/new-evidence.md"
    authorized = {
        "intake": (new, b"distinct role\nALARM: full description missing"),
        "update": (update, sources["calendar"]),
        "sent": (attached_path, base64.b64decode(message["attachment"])),
    }
    op = vacancy_operation(
        safe_tmp_path,
        registry_file,
        contracts,
        name="v-update-all",
        choices={"operation": "coordination"},
        effect="consequential" if uncertain else "repeatable",
        actions=[
            {"id": key, "path": path, "sha256": digest(content)}
            for key, (path, content) in authorized.items()
        ],
        task={
            "proposals": {
                key: encoded(content) for key, (_, content) in authorized.items()
            }
        },
    )
    for path in (
        new,
        update,
        "alpha/unresolved/00_master.md",
        "beta/Q-28/outbox/evidence.bin",
    ):
        (op.workspace / path).parent.mkdir(parents=True, exist_ok=True)
    master = op.workspace / "beta/Q-28/00_master.md"
    master.write_bytes(b"existing confirmed role")
    ambiguous = op.workspace / "alpha/unresolved/00_master.md"
    ambiguous.write_bytes(b"original placement unchanged")
    attached = op.workspace / attached_path
    evidence_before = {path: path.stat().st_ino for path in (master, ambiguous)}
    assert not (op.workspace / new).exists()
    scope = {
        "skill": "v-intake",
        "profile": "alpha",
        "role": "Q-10",
        "input_sha256": digest(authorized["intake"][1]),
    }
    message = "Overlap alert: recruiter R-7, distinct requisitions Q-10 and Q-28; both source references verified."
    handoff = {
        "scope": scope,
        "placement": "confirmed",
        "overlap": {"alert": message, "displayed": None},
    }
    handoff_path = safe_tmp_path / "handoff.json"
    handoff_path.write_text(json.dumps(handoff))
    unopened = run_verifier("action-ready", handoff_path)
    assert unopened.returncode == 1
    assert "display the matching overlap alert" in unopened.stderr
    assert not op.state_path.exists()
    assert not (op.workspace / new).exists()

    print(message, end="")
    observed_alert = capsys.readouterr().out
    handoff["overlap"]["displayed"] = {
        "scope": scope,
        "alert_sha256": digest(observed_alert.encode()),
    }
    handoff_path.write_text(json.dumps(handoff))
    assert run_verifier("action-ready", handoff_path).returncode == 0

    update_handoff = {
        "scope": {
            "skill": "v-update",
            "profile": "beta",
            "role": "Q-28",
            "input_sha256": digest(authorized["update"][1]),
        },
        "placement": "confirmed",
        "overlap": None,
    }
    handoff_path.write_text(json.dumps(update_handoff))
    assert run_verifier("action-ready", handoff_path).returncode == 0
    ambiguous_handoff = update_handoff | {"placement": "ambiguous"}
    handoff_path.write_text(json.dumps(ambiguous_handoff))
    assert run_verifier("action-ready", handoff_path).returncode == 1

    interrupted = run_with_fault(
        op,
        "def fault(parent, name, data, check):\n original(parent, name, data, check)\n os._exit(79)\n",
    )
    assert interrupted.returncode == 79
    assert op.state()["checkpoint"] == "prepared"
    first = op.workspace / new
    prior = first.stat()
    assert first.read_bytes() == authorized["intake"][1]
    assert not (op.workspace / update).exists()

    if uncertain:
        first.write_bytes(b"changed by the authoritative workspace")
        resumed = op.run()
        assert resumed.returncode != 0
        assert "effect is unknown" in resumed.stdout
        assert not (op.workspace / update).exists()
        assert not attached.exists()
    else:
        resumed = op.run()
        assert resumed.returncode == 0, resumed.stdout + resumed.stderr
        assert (op.workspace / update).read_bytes() == authorized["update"][1]
        assert first.stat().st_ino == prior.st_ino
        assert first.stat().st_mtime_ns == prior.st_mtime_ns
        assert b"ALARM: full description missing" in first.read_bytes()
        assert b"completed" not in master.read_bytes()
        assert attached.read_bytes() == authorized["sent"][1]
        assert list(attached.parent.iterdir()) == [attached]
        attachment_before = attached.stat()
        assert op.verification().returncode == 0
        assert op.run().returncode == 0
        assert attached.stat().st_mtime_ns == attachment_before.st_mtime_ns
        assert attached.stat().st_ino == attachment_before.st_ino
        checkpoint = {
            "previous_executor": "stopped",
            "masters": {
                str(path.relative_to(op.workspace)): digest(path.read_bytes())
                for path in (master, first)
            },
            "derived": [
                {"step": name, "state": "pending"}
                for name in contracts["v-update-all"]["completion_order"]
            ],
        }
        checkpoint_path = safe_tmp_path / "checkpoint.json"
        checkpoint_path.write_text(json.dumps(checkpoint))
        resume_at = run_verifier("batch-pending", op.workspace, checkpoint_path)
        assert resume_at.returncode == 0, resume_at.stderr
        assert json.loads(resume_at.stdout)["pending"] == [
            "v-refresh-analytics",
            "v-rebuild-html",
            "v-audit",
        ]
    assert len(op.state()["attempts"]) == 1
    assert all(path.stat().st_ino == inode for path, inode in evidence_before.items())
    assert ambiguous.read_bytes() == b"original placement unchanged"
    assert not list(op.workspace.rglob("*draft*"))


def test_w09_batch_rejects_relabelled_masters_and_false_receipts(
    safe_tmp_path, contracts
):
    root = safe_tmp_path
    master = root / "master.md"
    master.write_bytes(b"approved master")
    aliased = root / "analytics.json"
    aliased.hardlink_to(master)
    checkpoint = {
        "previous_executor": "stopped",
        "masters": {"master.md": digest(master.read_bytes())},
        "derived": [
            {"step": step, "state": "pending"}
            for step in contracts["v-update-all"]["completion_order"]
        ],
    }
    receipt = checkpoint["derived"][0] | {
        "state": "confirmed",
        "master_revision": pending_batch_steps(root, checkpoint)["master_revision"],
        "artifacts": {"analytics.json": digest(master.read_bytes())},
    }
    checkpoint["derived"][0] = receipt | {"status": "failed"}
    with pytest.raises(ValueError, match="receipt fields"):
        pending_batch_steps(root, checkpoint)
    checkpoint["derived"][0] = receipt
    with pytest.raises(ValueError, match="distinct files"):
        pending_batch_steps(root, checkpoint)


@pytest.mark.parametrize("valid", [False, True])
def test_r18_only_verified_literals_release_the_dependent_fixture_write(
    safe_tmp_path,
    registry_file,
    contracts,
    literal_packet,
    valid,
):
    sources, answer = literal_packet
    path = "00_master.md"
    content = b"Coordinator approved these exact evidence bytes."
    op = vacancy_operation(
        safe_tmp_path,
        registry_file,
        contracts,
        choices={"operation": "implementation"},
        effect="repeatable",
        actions=[{"id": "master", "path": path, "sha256": digest(content)}],
        task={"proposals": {"master": encoded(content)}},
    )
    if not valid:
        answer["calendar"]["dates"].sort()
        with pytest.raises(ValueError, match="dates differ"):
            validate_extraction(sources, answer)
        assert not op.state_path.exists()
        assert not (op.workspace / path).exists()
        return
    validate_extraction(sources, answer)
    result = op.run()
    assert result.returncode == 0, result.stdout
    assert (op.workspace / path).read_bytes() == content


def run_verifier(*args):
    return subprocess.run(
        [
            sys.executable,
            "-B",
            str(ROOT / "scripts/vacancy_workflow.py"),
            *map(str, args),
        ],
        capture_output=True,
        text=True,
        timeout=5,
    )


@pytest.mark.parametrize(
    "defect",
    [None, "undisplayed", "other-role", "other-input", "edited-alert", "ambiguous"],
)
def test_r20_action_handoff_binds_alert_to_affected_role_and_input(
    safe_tmp_path, defect
):
    scope = {
        "skill": "v-draft-reply",
        "profile": "alpha",
        "role": "Q-10",
        "input_sha256": digest(b"synthetic reply context"),
    }
    text = "Overlap: profiles alpha/Q-10 and beta/Q-28 use recruiter R-7."
    receipt = {"scope": scope.copy(), "alert_sha256": digest(text.encode())}
    handoff = {
        "scope": scope,
        "placement": "confirmed",
        "overlap": {"alert": text, "displayed": receipt},
    }
    if defect == "undisplayed":
        handoff["overlap"]["displayed"] = None
    elif defect == "other-role":
        receipt["scope"]["role"] = "Q-21"
    elif defect == "other-input":
        receipt["scope"]["input_sha256"] = digest(b"old input")
    elif defect == "edited-alert":
        handoff["overlap"]["alert"] += " Different employer."
    elif defect == "ambiguous":
        handoff["placement"] = "ambiguous"
    path = safe_tmp_path / "handoff.json"
    path.write_text(json.dumps(handoff))
    result = run_verifier("action-ready", path)
    assert result.returncode == (1 if defect else 0), result.stderr
    if defect:
        assert "placement" in result.stderr or "alert" in result.stderr


VACANCY_BOUNDARIES = {
    "v-audit": ("two-way data audit", "rebuilding derived outputs alone"),
    "v-check-sources": ("archive", "full project data write/update"),
    "v-draft-reply": ("draft an answer to a recruiter", "not sending"),
    "v-fetch-description": (
        "complete, verbatim job description",
        "process or analyze a new job offer",
    ),
    "v-find-targets": ("outbound discovery", "not handling an incoming offer"),
    "v-handle-assessment": (
        "actual content of a job assessment",
        "only logs that an assessment was received",
    ),
    "v-intake": (
        "new concrete job offer",
        "new evidence about an already recorded vacancy",
    ),
    "v-prepare-behavioral": ("upcoming behavioral interview", "skip completed rounds"),
    "v-prepare-interview": ("upcoming interview", "skip completed rounds"),
    "v-validate-preparation": ("validate interview preparation", "skip publication"),
    "v-prepare-final": ("final-round interview", "skip completed-round reviews"),
    "v-prepare-materials": ("prepare application materials", "drafting a short reply"),
    "v-prepare-screening": (
        "upcoming recruiter screening call",
        "skip post-screening debriefs",
    ),
    "v-prepare-technical": ("upcoming technical interview", "post-interview debrief"),
    "v-prioritize": ("read-only priority order", "do not use for intake"),
    "v-rebuild-html": (
        "html snapshots rebuilt",
        "skip requests to recalculate analytics",
    ),
    "v-record-sent": ("evidence that a vacancy reply", "never converts drafts"),
    "v-refresh-analytics": (
        "confirmed vacancy masters have changed",
        "skip html-only rebuilds",
    ),
    "v-research": (
        "researching one target vacancy",
        "do not use for ingesting a new offer",
    ),
    "v-review-questions": (
        "across multiple interview rounds",
        "single completed-round review",
    ),
    "v-review-round": (
        "one completed interview round",
        "skip preparation for a future interview",
    ),
    "v-set-status": ("a dated change, pause, resume, or close", "skip new offers"),
    "v-transcribe": ("video/audio media transcribed", "skip written notes"),
    "v-update": (
        "new evidence about an existing vacancy",
        "new roles are never handled here",
    ),
    "v-update-all": ("update all vacancies", "do not use for discovery-only requests"),
}


@pytest.mark.parametrize("name", VACANCY_BOUNDARIES)
def test_w09_native_trigger_and_exclusion_through_shared_preview(
    registry_file, contracts, name
):
    assert set(VACANCY_BOUNDARIES) == {key for key in contracts if key.startswith("v-")}
    entry = contracts[name]
    description = entry["description"].casefold()
    trigger, exclusion = VACANCY_BOUNDARIES[name]
    assert "ml_career_2026" in description
    assert trigger in description and exclusion in description
    operation = entry["operation"]
    data = request(registry_file, entrypoint=name, operation=operation)
    allowed = preview(
        registry_file, **(data | {"arguments": ["--mode=default", "--", trigger]})
    )
    assert selection(allowed)["binding"] == "default"
    assert allowed["forwarded_arguments"] == ["--", trigger]
    denied = preview(
        registry_file,
        **(
            data
            | {
                "arguments": ["--", exclusion],
                "scope": dict(data["scope"], operations=[]),
            }
        ),
    )
    assert denied["status"] == "hold"
    assert denied["reason"] == f"Operation {operation} is outside the authorized scope"
