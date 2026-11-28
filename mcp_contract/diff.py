"""Classify changes between two MCP tool contracts."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from .models import Contract

BREAKING = "breaking"
ADDITIVE = "additive"
AMBIGUOUS = "ambiguous"

_MISSING = object()
_COMPARATORS = ("anyOf", "oneOf", "allOf", "$ref")
_UNCLASSIFIABLE = ("pattern", "minimum", "format", "additionalProperties")
_HANDLED = frozenset(
    (*_COMPARATORS, *_UNCLASSIFIABLE, "type", "enum", "required", "properties", "items")
)


@dataclass(frozen=True)
class Change:
    kind: str
    severity: str
    tool: str
    path: str
    detail: str


@dataclass(frozen=True)
class DiffResult:
    baseline_digest: str
    candidate_digest: str
    changes: tuple[Change, ...]

    @property
    def exit_code(self) -> int:
        return 1 if any(change.severity == BREAKING for change in self.changes) else 0

    def to_dict(self) -> dict:
        return {
            "baseline_digest": self.baseline_digest,
            "candidate_digest": self.candidate_digest,
            "changes": [asdict(change) for change in self.changes],
            "exit_code": self.exit_code,
        }


def diff_contracts(baseline: Contract, candidate: Contract) -> DiffResult:
    """Compare two contracts, reporting every change with a conservative severity."""
    changes: list[Change] = []
    base_tools = {tool.name: tool for tool in baseline.tools}
    cand_tools = {tool.name: tool for tool in candidate.tools}

    for name in sorted(base_tools.keys() - cand_tools.keys()):
        changes.append(Change("tool_removed", BREAKING, name, "", "tool removed"))
    for name in sorted(cand_tools.keys() - base_tools.keys()):
        changes.append(Change("tool_added", ADDITIVE, name, "", "tool added"))
    for name in sorted(base_tools.keys() & cand_tools.keys()):
        old, new = base_tools[name], cand_tools[name]
        if old.description != new.description:
            changes.append(
                Change(
                    "description_changed",
                    ADDITIVE,
                    name,
                    "description",
                    f"description {old.description!r} -> {new.description!r}",
                )
            )
        _diff_schema(old.input_schema, new.input_schema, name, "", changes)

    return DiffResult(baseline.digest, candidate.digest, tuple(changes))


def _child(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def _ambiguous(tool: str, path: str, detail: str, changes: list[Change]) -> None:
    changes.append(Change("ambiguous_schema", AMBIGUOUS, tool, path, detail))


def _diff_schema(
    baseline: object, candidate: object, tool: str, path: str, changes: list[Change]
) -> None:
    if not isinstance(baseline, dict) or not isinstance(candidate, dict):
        if baseline != candidate:
            _ambiguous(tool, path, "schema is not an object on both sides", changes)
        return

    comparators = [key for key in _COMPARATORS if key in baseline or key in candidate]
    if comparators:
        _ambiguous(tool, path, f"unclassifiable keywords: {', '.join(comparators)}", changes)
        return

    constraints = [
        key
        for key in _UNCLASSIFIABLE
        if baseline.get(key, _MISSING) != candidate.get(key, _MISSING)
    ]
    if constraints:
        _ambiguous(tool, path, f"unclassifiable constraints: {', '.join(constraints)}", changes)
        return

    _diff_type(baseline.get("type", _MISSING), candidate.get("type", _MISSING), tool, path, changes)
    _diff_enum(baseline.get("enum", _MISSING), candidate.get("enum", _MISSING), tool, path, changes)
    _diff_required(
        baseline.get("required", _MISSING), candidate.get("required", _MISSING), tool, path, changes
    )
    _diff_properties(baseline, candidate, tool, path, changes)
    _diff_items(baseline, candidate, tool, path, changes)

    for key in sorted((baseline.keys() | candidate.keys()) - _HANDLED):
        if baseline.get(key, _MISSING) != candidate.get(key, _MISSING):
            _ambiguous(tool, path, f"unclassifiable keyword {key!r} changed", changes)


def _diff_type(
    baseline: object, candidate: object, tool: str, path: str, changes: list[Change]
) -> None:
    if baseline == candidate:
        return
    if isinstance(baseline, str) and isinstance(candidate, str):
        changes.append(
            Change(
                "type_changed",
                BREAKING,
                tool,
                path,
                f"type {baseline!r} -> {candidate!r}",
            )
        )
    else:
        _ambiguous(tool, path, f"type {baseline!r} -> {candidate!r} is not comparable", changes)


def _diff_enum(
    baseline: object, candidate: object, tool: str, path: str, changes: list[Change]
) -> None:
    if baseline == candidate:
        return
    detail = f"enum {baseline!r} -> {candidate!r}"
    if baseline is _MISSING and isinstance(candidate, list):
        changes.append(Change("enum_added", BREAKING, tool, path, f"enum added: {candidate!r}"))
        return
    if candidate is _MISSING and isinstance(baseline, list):
        changes.append(Change("enum_removed", ADDITIVE, tool, path, f"enum removed: {baseline!r}"))
        return
    if not isinstance(baseline, list) or not isinstance(candidate, list):
        _ambiguous(tool, path, f"enum change is not comparable: {detail}", changes)
        return

    old_values = {json.dumps(value, sort_keys=True) for value in baseline}
    new_values = {json.dumps(value, sort_keys=True) for value in candidate}
    if new_values < old_values:
        changes.append(Change("enum_narrowed", BREAKING, tool, path, detail))
    elif old_values < new_values:
        changes.append(Change("enum_widened", ADDITIVE, tool, path, detail))
    else:
        _ambiguous(tool, path, f"enum change is not comparable: {detail}", changes)


def _diff_required(
    baseline: object, candidate: object, tool: str, path: str, changes: list[Change]
) -> None:
    old = [] if baseline is _MISSING else baseline
    new = [] if candidate is _MISSING else candidate
    if not _is_string_list(old) or not _is_string_list(new):
        if old != new:
            _ambiguous(tool, path, "required is not a list of strings on both sides", changes)
        return

    required_path = _child(path, "required")
    for name in sorted(set(new) - set(old)):
        changes.append(
            Change("required_added", BREAKING, tool, required_path, f"required parameter {name!r} added")
        )
    for name in sorted(set(old) - set(new)):
        changes.append(
            Change(
                "required_removed", ADDITIVE, tool, required_path, f"required parameter {name!r} removed"
            )
        )


def _is_string_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _diff_properties(
    baseline: dict, candidate: dict, tool: str, path: str, changes: list[Change]
) -> None:
    old = baseline.get("properties", {})
    new = candidate.get("properties", {})
    if not isinstance(old, dict) or not isinstance(new, dict):
        _ambiguous(tool, path, "properties is not an object on both sides", changes)
        return

    properties_path = _child(path, "properties")
    for name in sorted(old.keys() - new.keys()):
        changes.append(
            Change(
                "property_removed", BREAKING, tool, _child(properties_path, name), f"property {name!r} removed"
            )
        )
    for name in sorted(new.keys() - old.keys()):
        changes.append(
            Change(
                "property_added", ADDITIVE, tool, _child(properties_path, name), f"property {name!r} added"
            )
        )
    for name in sorted(old.keys() & new.keys()):
        _diff_schema(old[name], new[name], tool, _child(properties_path, name), changes)


def _diff_items(
    baseline: dict, candidate: dict, tool: str, path: str, changes: list[Change]
) -> None:
    old = baseline.get("items", _MISSING)
    new = candidate.get("items", _MISSING)
    if old == new:
        return
    if not isinstance(old, dict) or not isinstance(new, dict):
        _ambiguous(tool, path, "items is not an object on both sides", changes)
        return
    _diff_schema(old, new, tool, _child(path, "items"), changes)
