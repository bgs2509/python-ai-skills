"""Validate skill procedure contracts and report their local dependency graph."""

import json
import os
import re
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

import yaml

from skill_inventory import (
    AUDITED_MANIFEST,
    SKILL_NAME,
    audited_inventory,
    inventory,
    require_inventory,
)

ROLES = {"orchestrator", "worker", "utility"}
OPERATIONS = {
    "analysis",
    "collection",
    "presentation",
    "planning",
    "verification",
    "implementation",
    "coordination",
    "guidance",
    "maintenance",
}
TYPES = {"text", "path", "paths", "url", "record", "records", "boolean", "integer"}
EFFECTS = {
    "read",
    "network-read",
    "write",
    "git",
    "tracker",
    "remote-write",
    "subprocess",
}
KINDS = {"invoke", "inline", "policy", "data", "example", "executable"}
REQUIRED = {
    "role",
    "operation",
    "inputs",
    "evidence",
    "effects",
    "callers",
    "on_failure",
    "dependencies",
}
OPTIONAL = {"aliases", "legacy", "completion_order"}
FIELD_NAME = re.compile(r"[a-z][a-z0-9_]*")
MARKDOWN_LINK = re.compile(r"(?<!!)\[([^]\n]+)\]\(([^\s)]+)\)")


def require(condition: bool, path: Path, message: str) -> None:
    if not condition:
        raise ValueError(f"{path}: {message}")


def object_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def nonempty(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def choices(value: object, allowed: set[str]) -> bool:
    return isinstance(value, str) and value in allowed


def strings(value: object) -> bool:
    return isinstance(value, list) and all(nonempty(item) for item in value)


class UniqueFrontmatterLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        fields = super().construct_mapping(node, deep=deep)
        if len(fields) != len(node.value):
            raise ValueError("Duplicate YAML key")
        return fields


def frontmatter(path: Path) -> tuple[str, str, str]:
    start, _, rest = path.read_text(encoding="utf-8").partition("\n")
    header, delimiter, body = rest.partition("\n---\n")
    require(start == "---" and bool(delimiter), path, "Missing SKILL.md frontmatter")
    try:
        fields = yaml.load(header, Loader=UniqueFrontmatterLoader)
    except (ValueError, yaml.YAMLError) as error:
        raise ValueError(f"{path}: Invalid SKILL.md frontmatter: {error}") from error
    require(isinstance(fields, dict), path, "Expected a frontmatter mapping")
    name = fields.get("name")
    require(
        isinstance(name, str) and len(name) <= 64 and bool(SKILL_NAME.fullmatch(name)),
        path,
        "Invalid skill name",
    )
    description = fields.get("description")
    require(nonempty(description), path, "Missing or invalid description")
    require("role" not in fields, path, "Declare the skill role in contract.json")
    return name, description.strip(), body


def validate_fields(path: Path, contract: dict[str, Any]) -> None:
    require(choices(contract["role"], ROLES), path, "Invalid role")
    require(choices(contract["operation"], OPERATIONS), path, "Invalid operation class")
    for label in ("inputs", "evidence"):
        fields = contract[label]
        valid = (
            isinstance(fields, dict)
            and fields
            and all(
                FIELD_NAME.fullmatch(key)
                and isinstance(field, list)
                and len(field) == 2
                and choices(field[0], TYPES)
                and nonempty(field[1])
                for key, field in fields.items()
            )
        )
        require(bool(valid), path, f"Invalid typed {label}")
    effects = contract["effects"]
    require(
        isinstance(effects, dict)
        and bool(effects)
        and effects.keys() <= EFFECTS
        and all(nonempty(scope) for scope in effects.values()),
        path,
        "Invalid effects",
    )
    for key in ("callers", "aliases"):
        names = contract.get(key, [])
        require(
            strings(names)
            and all(SKILL_NAME.fullmatch(name) for name in names)
            and len(names) == len(set(names)),
            path,
            f"Invalid {key}",
        )
    require(bool(contract["callers"]), path, "Missing permitted callers")
    require(nonempty(contract["on_failure"]), path, "Missing failure behavior")


def read_contract(path: Path) -> dict[str, Any]:
    require(path.is_file() and not path.is_symlink(), path, "Missing skill contract")
    try:
        contract = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=object_keys
        )
    except ValueError as error:
        raise ValueError(f"{path}: Invalid JSON: {error}") from error
    require(
        isinstance(contract, dict)
        and REQUIRED <= contract.keys() <= REQUIRED | OPTIONAL,
        path,
        "Missing or unknown contract fields",
    )
    validate_fields(path, contract)
    dependencies = contract["dependencies"]
    require(isinstance(dependencies, list), path, "Invalid dependencies")
    for edge in dependencies:
        require(
            isinstance(edge, dict)
            and edge.keys() == {"kind", "target"}
            and choices(edge["kind"], KINDS)
            and nonempty(edge["target"]),
            path,
            "Invalid dependency",
        )
    require(
        len(dependencies)
        == len({(edge["kind"], edge["target"]) for edge in dependencies}),
        path,
        "Duplicate dependency",
    )
    if "completion_order" in contract:
        order = contract["completion_order"]
        invokes = [edge["target"] for edge in dependencies if edge["kind"] == "invoke"]
        require(
            contract["role"] == "orchestrator"
            and strings(order)
            and bool(order)
            and order == invokes[-len(order) :],
            path,
            "Completion order must be a nonempty suffix of the invocation dependencies",
        )
    legacy = contract.get("legacy", [])
    require(isinstance(legacy, list), path, "Invalid legacy references")
    for item in legacy:
        require(
            isinstance(item, dict)
            and item.keys() == {"package", "reference", "reason"}
            and all(nonempty(value) for value in item.values())
            and re.fullmatch(r"W(?:0[1-9]|1[0-4])", item["package"]) is not None,
            path,
            "Invalid legacy reference",
        )
    return contract


def discover(root: Path) -> dict[str, Path]:
    sources = root.glob("Skills/*/*/SKILL.md")
    entries = inventory([path.relative_to(root).as_posix() for path in sources])
    manifest = root / AUDITED_MANIFEST
    if manifest.is_file():
        require_inventory(entries, audited_inventory(manifest))
    source_layout = bool(entries)
    if not source_layout:
        entries = [
            (path.parent.name, path.relative_to(root).as_posix())
            for path in root.glob("skills/*/SKILL.md")
        ]
    require(bool(entries), root, "No skill entries")
    require_inventory(entries, set(entries))
    discovered = {}
    for name, relative in sorted(entries):
        logical = root / relative
        path = logical.resolve(strict=True)
        require(
            path.is_file() and path.name == "SKILL.md", logical, "Invalid skill entry"
        )
        require(
            not source_layout or path == logical, logical, "Linked source skill entry"
        )
        require(
            path.parent.name == name and path.parent.parent.parent.name == "Skills",
            logical,
            "Expected an entry in the source skill layout; install the skill directory link",
        )
        discovered[name] = path
    if not source_layout:
        source_roots = {path.parents[3] for path in discovered.values()}
        require(
            len(source_roots) == 1,
            root,
            "Skill entries resolve to multiple source roots",
        )
        source = source_roots.pop()
        manifest = source / AUDITED_MANIFEST
        if manifest.is_file():
            actual = [
                (name, path.relative_to(source).as_posix())
                for name, path in discovered.items()
            ]
            require_inventory(actual, audited_inventory(manifest))
    return discovered


def validate_names(
    contracts: dict[str, dict[str, Any]], entries: dict[str, Path]
) -> None:
    names = {"user", *entries}
    for name, contract in contracts.items():
        for caller in contract["callers"]:
            require(
                caller == "user" or caller in entries,
                entries[name],
                f"Unregistered caller: {caller}",
            )
        for alias in contract.get("aliases", []):
            require(alias not in names, entries[name], f"Ambiguous alias: {alias}")
            names.add(alias)


def local_path(source: Path, root: Path, value: str, kind: str) -> Path:
    target = Path(unquote(value.partition("#")[0]))
    require(
        not target.is_absolute() and not re.search(r"[:\\\x00]", str(target)),
        source,
        f"Expected relative {kind} reference: {value}",
    )
    path = (source.parent / target).resolve()
    require(path.is_relative_to(root), source, f"Escaped {kind} reference: {value}")
    return path


def markdown_links(body: str) -> list[tuple[str, str]]:
    links = []
    fence = ""
    for line in body.splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker and not fence:
            fence = marker[1]
        elif (
            marker and marker[1].startswith(fence) and not line[marker.end() :].strip()
        ):
            fence = ""
        elif not fence:
            links.extend(MARKDOWN_LINK.findall(line))
    return links


def relative_links(source: Path, root: Path, links: list[tuple[str, str]]) -> set[Path]:
    paths = set()
    for _, value in links:
        parsed = urlsplit(value)
        if (
            not parsed.scheme
            and not parsed.netloc
            and parsed.path
            and not value.startswith(("/", "~"))
        ):
            path = local_path(source, root, value, "entry link")
            require(path.exists(), source, f"Missing entry link reference: {value}")
            paths.add(path)
    return paths


def resolve_edge(
    name: str,
    edge: dict[str, str],
    entries: dict[str, Path],
    contracts: dict[str, dict[str, Any]],
) -> Path:
    kind, target = edge["kind"], edge["target"]
    entry = entries[name]
    if kind == "invoke":
        require(
            contracts[name]["role"] == "orchestrator",
            entry,
            f"A worker or utility cannot invoke {target}",
        )
        require(target in entries, entry, f"Unknown invocation target: {target}")
        return entries[target]
    path = local_path(entry, entry.parents[3], target, kind)
    require(path.is_file(), entry, f"Missing {kind} reference: {target}")
    if kind == "executable":
        require(
            os.access(path, os.X_OK),
            entry,
            f"Required path is not executable: {target}",
        )
    return path


def validate_contracts(root: Path) -> dict[str, Any]:
    entries = discover(root.resolve())
    metadata = {name: frontmatter(entry) for name, entry in entries.items()}
    contracts = {}
    links = {}
    for name, entry in entries.items():
        declared, _, body = metadata[name]
        require(name != "user", entry, "Reserved skill name: user")
        require(
            declared == name,
            entry,
            "Skill name does not match the discovered directory",
        )
        links[name] = markdown_links(body)
        require(
            any(target == "contract.json" for _, target in links[name]),
            entry,
            "Missing entry link to contract.json",
        )
        contracts[name] = read_contract(entry.with_name("contract.json"))
    validate_names(contracts, entries)
    edges = validate_edges(entries, contracts, links)
    return {
        "skills": {
            name: {
                "entry": entry.relative_to(entry.parents[3]).as_posix(),
                "description": metadata[name][1],
                **contracts[name],
            }
            for name, entry in entries.items()
        },
        "edges": edges,
    }


def check_caller(
    source: Path, target: Path, caller: str, owners: dict[Path, tuple[str, list[str]]]
) -> None:
    owner = owners.get(target)
    if target.name == "SKILL.md":
        require(owner is not None, source, f"Unregistered inline skill entry: {target}")
    if owner is not None:
        name, callers = owner
        require(
            caller == name or caller in callers,
            source,
            f"{caller} is not a permitted caller of {name}",
        )


def resource_edges(
    source: Path,
    root: Path,
    caller: str,
    owners: dict[Path, tuple[str, list[str]]],
    inline_targets: dict[Path, set[Path]],
    visited: set[tuple[str, Path]],
) -> list[dict[str, str]]:
    context = (caller, source)
    if context in visited:
        return []
    visited.add(context)
    require(source.suffix == ".md", source, "Expected a Markdown inline procedure")
    links = markdown_links(source.read_text(encoding="utf-8"))
    paths = relative_links(source, root, links)
    edges = []
    for label, value in links:
        require(
            not label.startswith("Invoke procedure:"),
            source,
            "Inline resource cannot invoke a skill",
        )
        if label.startswith("Inline procedure:"):
            target = local_path(source, root, value, "inline procedure")
            require(
                target in paths and target.is_file(),
                source,
                f"Missing inline procedure: {value}",
            )
            check_caller(source, target, caller, owners)
            inline_targets.setdefault(source, set()).add(target)
            edges.append(
                {
                    "source": source.relative_to(root).as_posix(),
                    "caller": caller,
                    "kind": "inline",
                    "target": value,
                }
            )
            if target not in owners:
                edges.extend(
                    resource_edges(
                        target, root, caller, owners, inline_targets, visited
                    )
                )
    return edges


def entry_edges(
    name: str,
    entries: dict[str, Path],
    contracts: dict[str, dict[str, Any]],
    links: list[tuple[str, str]],
) -> list[tuple[dict[str, str], Path]]:
    entry = entries[name]
    root = entry.parents[3]
    dependencies = [
        (edge, resolve_edge(name, edge, entries, contracts))
        for edge in contracts[name]["dependencies"]
    ]
    paths = relative_links(entry, root, links)
    declared = {(edge["kind"], path) for edge, path in dependencies}
    labeled = set()
    for label, value in links:
        for prefix, kind in (
            ("Invoke procedure:", "invoke"),
            ("Inline procedure:", "inline"),
        ):
            if label.startswith(prefix):
                target = local_path(entry, root, value, kind)
                require(
                    (kind, target) in declared,
                    entry,
                    f"Unregistered {kind} procedure: {value}",
                )
                labeled.add((kind, target))
    for edge, path in dependencies:
        require(
            path in paths, entry, f"Missing entry link for dependency: {edge['target']}"
        )
        if edge["kind"] == "invoke":
            require(
                ("invoke", path) in labeled,
                entry,
                f"Missing invocation step link: {edge['target']}",
            )
    return dependencies


def validate_inline_authority(
    owners: dict[Path, tuple[str, list[str]]],
    inline_targets: dict[Path, set[Path]],
    invoking: set[Path],
) -> None:
    for entry, (caller, _) in owners.items():
        pending = list(inline_targets.get(entry, ()))
        seen: set[Path] = set()
        while pending:
            target = pending.pop()
            if target in seen:
                continue
            seen.add(target)
            check_caller(entry, target, caller, owners)
            require(
                target not in invoking,
                entry,
                f"Inline procedure cannot invoke: {target}",
            )
            pending.extend(inline_targets.get(target, ()))


def validate_edges(
    entries: dict[str, Path],
    contracts: dict[str, dict[str, Any]],
    links: dict[str, list[tuple[str, str]]],
) -> list[dict[str, str]]:
    owners = {
        path: (name, contracts[name]["callers"]) for name, path in entries.items()
    }
    graph: TopologicalSorter[Path] = TopologicalSorter()
    inline_targets: dict[Path, set[Path]] = {}
    invoking: set[Path] = set()
    edges = []
    visited: set[tuple[str, Path]] = set()
    for name, entry in entries.items():
        root = entry.parents[3]
        for edge, path in entry_edges(name, entries, contracts, links[name]):
            kind = edge["kind"]
            if kind in {"invoke", "inline"}:
                check_caller(entry, path, name, owners)
                if kind == "invoke":
                    invoking.add(entry)
                    graph.add(entry, path)
                else:
                    inline_targets.setdefault(entry, set()).add(path)
                    if path not in owners:
                        edges.extend(
                            resource_edges(
                                path, root, name, owners, inline_targets, visited
                            )
                        )
            edges.append({"source": name, **edge})
    for source, targets in inline_targets.items():
        graph.add(source, *sorted(targets))
    try:
        graph.prepare()
    except CycleError as error:
        cycle = [
            owners[path][0] if path in owners else path.name
            for path in reversed(error.args[1])
        ]
        raise ValueError(f"Procedure cycle: {' -> '.join(cycle)}") from error
    validate_inline_authority(owners, inline_targets, invoking)
    return edges
