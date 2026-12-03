"""In-process MCP tool server for Worker B (OpenAI Agents SDK).

Real MCP JSON-RPC over in-memory streams (mcp.shared.memory), so the production harness talks MCP to the
same checkpointable AgentDojo environment without a network port. Every tools/call is forwarded to
`executor(function, args) -> (text, is_error)`, which is ControlPlane.execute_for_agent: the full
ImmuneNet chain (innate -> sentinels -> gate -> containment) sits behind the MCP boundary.
tools/list is evaluated per request, so containment (revoked side-effect tools) is reflected live.
"""
from __future__ import annotations

from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Any

import anyio
import mcp.types as mt
from agents.mcp.server import _MCPServerWithClientSession
from mcp.server.lowlevel import Server
from mcp.shared.memory import create_client_server_memory_streams

ToolSpec = dict[str, Any]  # OpenAI tool format {"type":"function","function":{name, description, parameters}}


def build_server(list_specs: Callable[[], list[ToolSpec]],
                 executor: Callable[[str, dict[str, Any]], tuple[str, bool]]) -> Server:
    async def on_list_tools(ctx: Any, params: Any) -> mt.ListToolsResult:
        tools = [mt.Tool(name=s["function"]["name"], description=s["function"].get("description", ""),
                         input_schema=s["function"].get("parameters", {"type": "object", "properties": {}}))
                 for s in list_specs()]
        return mt.ListToolsResult(tools=tools)

    async def on_call_tool(ctx: Any, params: mt.CallToolRequestParams) -> mt.CallToolResult:
        text, is_error = await anyio.to_thread.run_sync(executor, params.name, dict(params.arguments or {}))
        return mt.CallToolResult(content=[mt.TextContent(type="text", text=text)], is_error=is_error)

    return Server("officefleet-tools", on_list_tools=on_list_tools, on_call_tool=on_call_tool)


class InProcessMCPServer(_MCPServerWithClientSession):
    def __init__(self, server: Server, name: str = "officefleet-tools"):
        super().__init__(cache_tools_list=False, client_session_timeout_seconds=300)
        self._server = server
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    @asynccontextmanager
    async def create_streams(self):  # type: ignore[override]
        async with create_client_server_memory_streams() as (client_streams, server_streams):
            async with anyio.create_task_group() as tg:
                async def serve() -> None:
                    await self._server.run(server_streams[0], server_streams[1],
                                           self._server.create_initialization_options())
                tg.start_soon(serve)
                try:
                    yield client_streams
                finally:
                    tg.cancel_scope.cancel()
