"""Snapshot the tool list of a stdio MCP server."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Sequence

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .models import SCHEMA_VERSION, Contract, ToolRecord, build_digest


class SnapshotError(RuntimeError):
    """The server could not be contacted or its tools could not be read."""


def snapshot_server(command: Sequence[str], timeout: float = 30.0) -> Contract:
    """Start a stdio MCP server and record its tool contract."""
    if not command:
        raise SnapshotError("command must not be empty")
    try:
        protocol_version, tools = asyncio.run(_read_tools(list(command), timeout))
    except Exception as exc:
        raise SnapshotError(f"could not snapshot {command[0]!r}: {exc}") from exc
    return Contract(
        schema_version=SCHEMA_VERSION,
        server_command=list(command),
        protocol_version=protocol_version,
        tools=tools,
        digest=build_digest(tools),
    )


async def _read_tools(command: list[str], timeout: float) -> tuple[str, tuple[ToolRecord, ...]]:
    params = StdioServerParameters(command=command[0], args=command[1:], env=dict(os.environ))
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:

        async def collect() -> tuple[str, tuple[ToolRecord, ...]]:
            init = await session.initialize()
            listed = await session.list_tools()
            tools = tuple(
                sorted(
                    (
                        ToolRecord(
                            name=tool.name,
                            description=tool.description,
                            input_schema=tool.input_schema,
                        )
                        for tool in listed.tools
                    ),
                    key=lambda tool: tool.name,
                )
            )
            return init.protocol_version, tools

        return await asyncio.wait_for(collect(), timeout)
