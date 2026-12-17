"""Verify vacancy evidence, outbox records and independently checked batch steps."""

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from pathlib import Path, PurePosixPath

import operation_io as io
from operation_receipts import decode
from resolve_route import names, read_object, record, require, sequence, text

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("identifiers", "quotes", "dates")


def offsets(value: list, size: int) -> tuple[int, int]:
    require(
        isinstance(value, list)
        and len(value) == 2
        and all(type(offset) is int for offset in value)
        and 0 <= value[0] <= value[1] <= size,
        "Invalid source byte range",
    )
    return value[0], value[1]


def literal_values(data: bytes, ranges: list) -> list[str]:
    literals = []
    previous = -1
    for span in sequence(ranges, "source ranges"):
        start, stop = offsets(span, len(data))
        require(previous < start < stop, "Expected nonempty ranges in source order")
        previous = start
        literals.append(data[start:stop].decode("utf-8"))
    return literals


def validate_extraction(sources: dict, answer: dict) -> None:
    require(sources and sources.keys() == answer.keys(), "Extraction coverage differs")
    for reference, spec in sources.items():
        spec = record(spec, "trusted source")
        result = record(answer[reference], "extracted source")
        require(
            set(spec) == {*FIELDS, "bytes", "body"}
            and set(result) == {*FIELDS, "body"},
            "Unexpected or missing extraction fields",
        )
        data = decode(spec["bytes"])
        for field in FIELDS:
            require(
                result[field] == literal_values(data, spec[field]),
                f"Extracted {field} differ from source literals",
            )
        start, stop = offsets(spec["body"], len(data))
        require(
            decode(result["body"]) == data[start:stop], "Extracted body bytes differ"
        )


def validate_action_handoff(handoff: dict) -> None:
    require(
        set(handoff) == {"scope", "placement", "overlap"},
        "Invalid vacancy handoff fields",
    )
    require(handoff["placement"] == "confirmed", "Vacancy placement is unresolved")
    scope = record(handoff["scope"], "vacancy action scope")
    require(
        set(scope) == {"skill", "profile", "role", "input_sha256"},
        "Incomplete vacancy action scope",
    )
    require(
        scope["skill"] in ("v-intake", "v-update", "v-review-round", "v-draft-reply"),
        "Unexpected vacancy action skill",
    )
    text(scope["profile"], "profile")
    text(scope["role"], "vacancy role")
    require(
        re.fullmatch(r"[a-f0-9]{64}", text(scope["input_sha256"], "input digest")),
        "Invalid vacancy input digest",
    )
    if handoff["overlap"] is None:
        return
    overlap = record(handoff["overlap"], "overlap alert")
    require(set(overlap) == {"alert", "displayed"}, "Incomplete overlap alert evidence")
    alert = text(overlap["alert"], "overlap alert")
    require(
        overlap["displayed"]
        == {"scope": scope, "alert_sha256": io.sha256(alert.encode())},
        "The original chat must display the matching overlap alert before acting",
    )


def outbox_files(directory: int, prefix: PurePosixPath) -> set[str]:
    paths = set()
    with os.scandir(directory) as entries:
        for entry in entries:
            path = prefix / entry.name
            if entry.is_dir(follow_symlinks=False):
                child = os.open(entry.name, io.DIRECTORY, dir_fd=directory)
                try:
                    paths.update(outbox_files(child, path))
                finally:
                    os.close(child)
            else:
                require(
                    entry.is_file(follow_symlinks=False),
                    "Outbox contains a nonregular file",
                )
                paths.add(str(path))
    return paths


def validate_outbox(root: Path, evidence: dict) -> None:
    require(
        set(evidence) == {"sent_paths", "marked_drafts"},
        "Expected the sent paths and independently checked draft paths",
    )
    sent = names(evidence["sent_paths"], "sent paths")
    drafts = names(evidence["marked_drafts"], "marked drafts")
    expected = set(sent + drafts)
    require(
        len(expected) == len(sent) + len(drafts),
        "Duplicate or overlapping sent and draft paths",
    )
    for value in expected:
        path = io.relative(value)
        require(
            len(path.parts) > 1 and path.parts[0] == "outbox",
            "Expected an outbox file path",
        )
    actual = set()
    with io.directory(io.absolute(str(root))) as directory:
        try:
            outbox = os.open("outbox", io.DIRECTORY, dir_fd=directory)
        except FileNotFoundError:
            pass
        else:
            try:
                actual = outbox_files(outbox, PurePosixPath("outbox"))
            finally:
                os.close(outbox)
    require(
        actual == expected, "Outbox files differ from recorded sends and marked drafts"
    )


def check_artifacts(
    root: Path, value: object, label: str, seen: set[tuple[int, int]]
) -> dict:
    paths = record(value, label)
    require(paths, f"Missing {label}")
    for path, digest in paths.items():
        relative = io.relative(path)
        with io.directory(root, relative.parts[:-1]) as parent:
            fd = os.open(relative.name, io.REGULAR, dir_fd=parent)
            with os.fdopen(fd, "rb") as source:
                metadata = os.fstat(source.fileno())
                require(stat.S_ISREG(metadata.st_mode), "Expected a regular file")
                identity = (metadata.st_dev, metadata.st_ino)
                require(
                    identity not in seen,
                    "Derived receipts and masters must use distinct files",
                )
                seen.add(identity)
                actual = hashlib.file_digest(source, "sha256").hexdigest()
        require(actual == digest, f"{label} changed")
    return paths


def pending_batch_steps(root: Path, checkpoint: dict) -> dict:
    from skill_contracts import read_contract

    require(
        checkpoint.get("previous_executor") == "stopped",
        "Confirm the previous executor has stopped",
    )
    root = io.absolute(str(root))
    require(
        set(checkpoint) == {"previous_executor", "masters", "derived"},
        "Unexpected checkpoint fields",
    )
    seen: set[tuple[int, int]] = set()
    masters = check_artifacts(root, checkpoint.get("masters"), "Master evidence", seen)
    revision = io.sha256(io.encode(masters))
    contract = read_contract(ROOT / "Skills/business/v-update-all/contract.json")
    order = contract["completion_order"]
    steps = [
        record(step, "derived step")
        for step in sequence(checkpoint.get("derived"), "derived steps")
    ]
    require(
        [step.get("step") for step in steps] == order,
        "Derived steps differ from the contract order",
    )
    pending = []
    for step in steps:
        if step.get("state") == "pending":
            require(
                set(step) == {"step", "state"},
                "Pending step carries an unreconciled receipt",
            )
            pending.append(step["step"])
            continue
        require(step.get("state") == "confirmed", "A derived effect is uncertain")
        require(
            set(step) == {"step", "state", "master_revision", "artifacts"},
            "Unexpected or missing receipt fields",
        )
        require(not pending, "Confirmed derived step follows a pending dependency")
        require(
            step["master_revision"] == revision,
            "Receipt uses a different master revision",
        )
        check_artifacts(root, step["artifacts"], "Artifact evidence", seen)
    return {"master_revision": revision, "pending": pending}


def load(path: Path) -> dict:
    return read_object(io.read_file(path.absolute()), "verification inputs")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    literal = commands.add_parser("validate-extraction")
    literal.add_argument("sources", type=Path)
    literal.add_argument("answer", type=Path)
    outbox = commands.add_parser("validate-outbox")
    outbox.add_argument("root", type=Path)
    outbox.add_argument("evidence", type=Path)
    action = commands.add_parser("action-ready")
    action.add_argument("handoff", type=Path)
    batch = commands.add_parser("batch-pending")
    batch.add_argument("root", type=Path)
    batch.add_argument("checkpoint", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "validate-extraction":
            validate_extraction(load(args.sources), load(args.answer))
        elif args.command == "action-ready":
            validate_action_handoff(load(args.handoff))
        elif args.command == "validate-outbox":
            validate_outbox(args.root.absolute(), load(args.evidence))
        else:
            print(json.dumps(pending_batch_steps(args.root, load(args.checkpoint))))
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
