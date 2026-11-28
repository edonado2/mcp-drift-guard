"""Standalone stdio MCP server used by snapshot tests."""

import os

from mcp.server.mcpserver import MCPServer

version = os.environ.get("FAKE_VERSION", "v1")
server = MCPServer("fake")


if version == "v2":

    @server.tool(name="echo", description="Echo a message")
    def echo(message: str, query: str) -> str:
        return f"{message}:{query}"

    @server.tool(name="search", description="Search the index")
    def search(query: str) -> str:
        return query

else:

    @server.tool(name="echo", description="Echo a message")
    def echo(message: str) -> str:
        return message


server.run("stdio")
