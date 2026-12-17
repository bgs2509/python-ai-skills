"""Select dispatch candidates from a coordinator's current Beads and Git evidence.

Read a JSON object from standard input. See the shared worktree lifecycle for
the snapshot fields and coordinator checks. The output grants no authority.
"""

import argparse
import json
import sys
from graphlib import TopologicalSorter
from pathlib import PurePosixPath

from resolve_route import names, read_object, record


def identifiers(value: object, field: str) -> list[str]:
    values = names(value, field)
    if len(set(values)) != len(values):
        raise ValueError(f"{field} contains duplicates")
    return values


def entries(value: object, field: str) -> dict[str, list[str]]:
    return {
        key: identifiers(items, f"{field}.{key}")
        for key, items in record(value, field).items()
    }


def write_path(value: str) -> PurePosixPath:
    path = PurePosixPath(value)
    if (
        not path.name
        or path.anchor
        or ".." in path.parts
        or path.as_posix() != value
        or "\0" in value
    ):
        raise ValueError("Write sets require canonical repository-relative paths")
    return path


def overlapping(paths: set[PurePosixPath], occupied: set[PurePosixPath]) -> bool:
    return any(
        left.is_relative_to(right) or right.is_relative_to(left)
        for left in paths
        for right in occupied
    )


def reserved_paths(
    reserved: set[str], writes: dict[str, set[PurePosixPath]]
) -> set[PurePosixPath]:
    occupied: set[PurePosixPath] = set()
    for issue in sorted(reserved):
        if issue not in writes:
            raise ValueError("Unknown write scope for a current reservation")
        if overlapping(writes[issue], occupied):
            raise ValueError("Competing reservations have overlapping write paths")
        occupied.update(writes[issue])
    return occupied


def obsolete_closures(
    dependencies: dict[str, list[str]],
    observed: set[str],
    closed: set[str],
    conflicting: set[str],
) -> set[str]:
    predecessors = {issue for parents in dependencies.values() for issue in parents}
    if missing := (observed | predecessors) - dependencies.keys():
        raise ValueError(f"Missing dependency records: {', '.join(sorted(missing))}")
    obsolete = closed & conflicting
    for issue in TopologicalSorter(dependencies).static_order():
        if issue in closed and any(
            parent not in closed or parent in obsolete for parent in dependencies[issue]
        ):
            obsolete.add(issue)
    return obsolete


def select(snapshot: dict, limit: int) -> dict:
    plan = identifiers(snapshot["plan"], "plan")
    dependencies = entries(snapshot["dependencies"], "dependencies")
    ready = set(identifiers(snapshot["beads_ready"], "beads_ready"))
    closed = set(identifiers(snapshot["verified_closed"], "verified_closed"))
    reserved = set(identifiers(snapshot["reserved"], "reserved"))
    held = set(identifiers(snapshot["held"], "held"))
    writes = {
        issue: {write_path(path) for path in paths}
        for issue, paths in entries(snapshot["write_sets"], "write_sets").items()
    }
    all_ids = set(plan) | ready | closed | reserved | held | writes.keys()
    inconsistent = obsolete_closures(
        dependencies, all_ids, closed, ready | reserved | held
    )
    closed -= inconsistent

    occupied = reserved_paths(reserved, writes)
    dispatch: list[str] = []
    blocked = {
        issue: "inconsistent closure evidence"
        for issue in plan
        if issue in inconsistent
    }
    excluded = closed | reserved | inconsistent
    for issue in (item for item in plan if item not in excluded):
        if issue in held:
            blocked[issue] = "held"
        elif not closed.issuperset(dependencies[issue]):
            blocked[issue] = "predecessor not verified"
        elif issue not in ready:
            blocked[issue] = "not ready in Beads"
        elif issue not in writes:
            blocked[issue] = "unknown write scope"
        elif overlapping(writes[issue], occupied):
            blocked[issue] = "overlapping writes"
        elif len(dispatch) == limit:
            blocked[issue] = "no dispatch slot"
        else:
            dispatch.append(issue)
            occupied.update(writes[issue])
    return {"dispatch": dispatch, "blocked": blocked}


def main() -> int:
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        snapshot = read_object(sys.stdin.read(), "Ready-work snapshot")
        limit = snapshot["limit"]
        if type(limit) is not int or limit < 0:
            raise ValueError("limit must be a non-negative integer")
        result = select(snapshot, limit)
    except (KeyError, ValueError) as error:
        print(f"Ready work held: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
