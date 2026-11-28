"""Contract model and canonical digest for MCP tool sets."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass

SCHEMA_VERSION = 1

_CONTRACT_FIELDS = ("schema_version", "server_command", "protocol_version", "tools", "digest")
_TOOL_FIELDS = ("name", "description", "input_schema")


@dataclass(frozen=True)
class ToolRecord:
    name: str
    description: str | None
    input_schema: dict


@dataclass(frozen=True)
class Contract:
    schema_version: int
    server_command: list[str]
    protocol_version: str
    tools: tuple[ToolRecord, ...]
    digest: str

    @classmethod
    def from_dict(cls, data: dict) -> Contract:
        _require_fields(data, _CONTRACT_FIELDS, "contract")
        if data["schema_version"] != SCHEMA_VERSION:
            raise ValueError(f"unsupported schema_version: {data['schema_version']!r}")
        if not isinstance(data["server_command"], list):
            raise ValueError("server_command must be a list")
        if not isinstance(data["tools"], list):
            raise ValueError("tools must be a list")
        tools = []
        for raw in data["tools"]:
            _require_fields(raw, _TOOL_FIELDS, "tool")
            tools.append(
                ToolRecord(
                    name=raw["name"],
                    description=raw["description"],
                    input_schema=raw["input_schema"],
                )
            )
        return cls(
            schema_version=data["schema_version"],
            server_command=list(data["server_command"]),
            protocol_version=data["protocol_version"],
            tools=tuple(tools),
            digest=data["digest"],
        )

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "server_command": list(self.server_command),
            "protocol_version": self.protocol_version,
            "tools": [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.input_schema,
                }
                for tool in self.tools
            ],
            "digest": self.digest,
        }


def _require_fields(data: object, fields: tuple[str, ...], label: str) -> None:
    if not isinstance(data, dict):
        raise ValueError(f"{label} must be a dict")
    missing = [field for field in fields if field not in data]
    if missing:
        raise ValueError(f"{label} missing fields: {', '.join(missing)}")


def canonical_tools(tools: Sequence[ToolRecord]) -> str:
    """Compact JSON of tools sorted by name, with all object keys sorted."""
    payload = [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.input_schema,
        }
        for tool in sorted(tools, key=lambda tool: tool.name)
    ]
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def build_digest(tools: Sequence[ToolRecord]) -> str:
    return hashlib.sha256(canonical_tools(tools).encode("utf-8")).hexdigest()
