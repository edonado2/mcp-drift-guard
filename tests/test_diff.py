"""Tests for classification of MCP contract changes."""

from __future__ import annotations

import json

import pytest

from mcp_drift_guard import Contract, ToolRecord, build_digest
from mcp_drift_guard.diff import diff_contracts


def _tool(schema: dict, description: str | None = None, name: str = "echo") -> ToolRecord:
    return ToolRecord(name=name, description=description, input_schema=schema)


def _contract(*tools: ToolRecord) -> Contract:
    return Contract(
        schema_version=1,
        server_command=["python", "server.py"],
        protocol_version="2025-06-18",
        tools=tools,
        digest=build_digest(tools),
    )


def test_removed_tool_is_breaking():
    baseline = _contract(_tool({"type": "object"}), _tool({"type": "object"}, name="search"))
    candidate = _contract(_tool({"type": "object"}))

    result = diff_contracts(baseline, candidate)

    assert result.baseline_digest == baseline.digest
    assert result.candidate_digest == candidate.digest
    assert [(c.kind, c.severity, c.tool) for c in result.changes] == [
        ("tool_removed", "breaking", "search")
    ]
    assert result.exit_code == 1


def test_new_required_parameter_is_breaking():
    schema = {"type": "object", "properties": {"message": {"type": "string"}}, "required": []}
    baseline = _contract(_tool({**schema, "required": []}))
    candidate = _contract(_tool({**schema, "required": ["message"]}))

    changes = diff_contracts(baseline, candidate).changes

    assert len(changes) == 1
    assert (changes[0].kind, changes[0].severity) == ("required_added", "breaking")
    assert changes[0].tool == "echo"
    assert "message" in changes[0].detail


def test_added_optional_parameter_is_additive():
    baseline = _contract(_tool({"type": "object", "properties": {"message": {"type": "string"}}}))
    candidate = _contract(
        _tool(
            {
                "type": "object",
                "properties": {
                    "message": {"type": "string"},
                    "limit": {"type": "integer"},
                },
            }
        )
    )

    changes = diff_contracts(baseline, candidate).changes

    assert len(changes) == 1
    assert (changes[0].kind, changes[0].severity) == ("property_added", "additive")
    assert changes[0].path == "properties.limit"


def test_enum_narrowing_is_breaking():
    baseline = _contract(
        _tool(
            {
                "type": "object",
                "properties": {"mode": {"type": "string", "enum": ["fast", "slow", "auto"]}},
            }
        )
    )
    candidate = _contract(
        _tool(
            {
                "type": "object",
                "properties": {"mode": {"type": "string", "enum": ["fast", "slow"]}},
            }
        )
    )

    result = diff_contracts(baseline, candidate)

    assert len(result.changes) == 1
    assert (result.changes[0].kind, result.changes[0].severity) == ("enum_narrowed", "breaking")
    assert result.changes[0].path == "properties.mode"
    assert result.exit_code == 1


def test_nested_property_removal_is_breaking():
    baseline = _contract(
        _tool(
            {
                "type": "object",
                "properties": {
                    "config": {
                        "type": "object",
                        "properties": {"host": {"type": "string"}, "port": {"type": "integer"}},
                    }
                },
            }
        )
    )
    candidate = _contract(
        _tool(
            {
                "type": "object",
                "properties": {
                    "config": {
                        "type": "object",
                        "properties": {"host": {"type": "string"}},
                    }
                },
            }
        )
    )

    changes = diff_contracts(baseline, candidate).changes

    assert len(changes) == 1
    assert (changes[0].kind, changes[0].severity) == ("property_removed", "breaking")
    assert changes[0].path == "properties.config.properties.port"


def test_nested_array_item_property_removal_is_breaking():
    baseline = _contract(
        _tool(
            {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"host": {"type": "string"}, "port": {"type": "integer"}},
                },
            }
        )
    )
    candidate = _contract(
        _tool(
            {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"host": {"type": "string"}},
                },
            }
        )
    )

    changes = diff_contracts(baseline, candidate).changes

    assert len(changes) == 1
    assert (changes[0].kind, changes[0].severity) == ("property_removed", "breaking")
    assert changes[0].path == "items.properties.port"


def test_description_change_is_additive():
    baseline = _contract(_tool({"type": "object"}, description="Old description"))
    candidate = _contract(_tool({"type": "object"}, description="New description"))

    changes = diff_contracts(baseline, candidate).changes

    assert len(changes) == 1
    assert (changes[0].kind, changes[0].severity) == ("description_changed", "additive")
    assert changes[0].path == "description"


def test_combinator_and_ref_are_ambiguous():
    for keyword in ("anyOf", "oneOf", "allOf"):
        baseline = _contract(
            _tool({"properties": {"value": {keyword: [{"type": "string"}]}}})
        )
        candidate = _contract(_tool({"properties": {"value": {"type": "string"}}}))

        changes = diff_contracts(baseline, candidate).changes

        assert len(changes) == 1
        assert (changes[0].kind, changes[0].severity) == ("ambiguous_schema", "ambiguous")
        assert changes[0].path == "properties.value"

    baseline = _contract(_tool({"properties": {"value": {"type": "string"}}}))
    candidate = _contract(_tool({"properties": {"value": {"$ref": "#/$defs/value"}}}))

    changes = diff_contracts(baseline, candidate).changes

    assert len(changes) == 1
    assert changes[0].severity == "ambiguous"
    assert changes[0].path == "properties.value"


def test_exit_code_zero_when_only_additive():
    baseline = _contract(_tool({"type": "object"}, description="Old"))
    candidate = _contract(
        _tool(
            {"type": "object", "properties": {"limit": {"type": "integer"}}},
            description="New",
        )
    )

    result = diff_contracts(baseline, candidate)

    assert result.exit_code == 0
    assert {change.severity for change in result.changes} == {"additive"}
    payload = result.to_dict()
    assert payload == {
        "baseline_digest": baseline.digest,
        "candidate_digest": candidate.digest,
        "changes": [
            {
                "kind": change.kind,
                "severity": change.severity,
                "tool": change.tool,
                "path": change.path,
                "detail": change.detail,
            }
            for change in result.changes
        ],
        "exit_code": 0,
    }
    assert json.loads(json.dumps(payload)) == payload


def test_type_change_is_breaking():
    baseline = _contract(_tool({"properties": {"value": {"type": "string"}}}))
    candidate = _contract(_tool({"properties": {"value": {"type": "integer"}}}))

    changes = diff_contracts(baseline, candidate).changes

    assert len(changes) == 1
    assert (changes[0].kind, changes[0].severity) == ("type_changed", "breaking")
    assert changes[0].path == "properties.value"


@pytest.mark.parametrize(
    "constraint",
    [
        {"pattern": "^a$"},
        {"minimum": 2},
        {"format": "date-time"},
        {"additionalProperties": False},
    ],
)
def test_unclassifiable_constraints_are_ambiguous(constraint):
    baseline = _contract(_tool({"properties": {"value": {"type": "string"}}}))
    candidate = _contract(
        _tool({"properties": {"value": {"type": "string", **constraint}}})
    )

    changes = diff_contracts(baseline, candidate).changes

    assert len(changes) == 1
    assert (changes[0].kind, changes[0].severity) == ("ambiguous_schema", "ambiguous")
    assert changes[0].path == "properties.value"


def test_constraint_ambiguity_does_not_hide_new_required_parameter():
    properties = {"a": {"type": "string"}, "b": {"type": "string"}}
    baseline = _contract(_tool({"type": "object", "properties": properties, "required": ["a"]}))
    candidate = _contract(
        _tool(
            {
                "type": "object",
                "properties": properties,
                "required": ["a", "b"],
                "pattern": "^x",
            }
        )
    )

    result = diff_contracts(baseline, candidate)

    assert {(c.kind, c.severity) for c in result.changes} == {
        ("ambiguous_schema", "ambiguous"),
        ("required_added", "breaking"),
    }
    assert result.exit_code == 1
