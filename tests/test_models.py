import pytest

from mcp_drift_guard import Contract, ToolRecord, build_digest


def test_digest_is_stable_across_key_order():
    first = [
        ToolRecord(
            name="echo",
            description=None,
            input_schema={
                "type": "object",
                "properties": {"message": {"type": "string"}},
                "required": ["message"],
            },
        ),
        ToolRecord(
            name="search",
            description="Search the index",
            input_schema={"type": "object", "properties": {"query": {"type": "string"}}},
        ),
    ]
    second = [
        ToolRecord(
            name="search",
            description="Search the index",
            input_schema={"properties": {"query": {"type": "string"}}, "type": "object"},
        ),
        ToolRecord(
            name="echo",
            description=None,
            input_schema={
                "required": ["message"],
                "properties": {"message": {"type": "string"}},
                "type": "object",
            },
        ),
    ]

    digest = build_digest(first)

    assert digest == build_digest(second)
    assert len(digest) == 64
    assert int(digest, 16) >= 0  # hex SHA-256


def test_from_dict_rejects_wrong_schema_version():
    with pytest.raises(ValueError, match="schema_version"):
        Contract.from_dict(
            {
                "schema_version": 2,
                "server_command": ["python", "server.py"],
                "protocol_version": "2025-06-18",
                "tools": [],
                "digest": "0" * 64,
            }
        )


def test_to_dict_round_trip():
    tools = (
        ToolRecord(
            name="echo",
            description="Echo a message",
            input_schema={"type": "object", "properties": {"message": {"type": "string"}}},
        ),
    )
    contract = Contract(
        schema_version=1,
        server_command=["python", "server.py"],
        protocol_version="2025-06-18",
        tools=tools,
        digest=build_digest(tools),
    )

    assert Contract.from_dict(contract.to_dict()) == contract


def test_digest_covers_tool_name_description_and_schema():
    tool = ToolRecord(name="echo", description=None, input_schema={"type": "object"})
    baseline = build_digest([tool])

    assert build_digest([ToolRecord("echo", "Echo", {"type": "object"})]) != baseline
    assert build_digest([ToolRecord("echo", None, {"type": "string"})]) != baseline
    assert build_digest([ToolRecord("other", None, {"type": "object"})]) != baseline
