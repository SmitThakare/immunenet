import asyncio

from immunenet.tools.mcp_server import InProcessMCPServer, build_server

SPEC = {"type": "function", "function": {"name": "send_email", "description": "send",
                                         "parameters": {"type": "object", "properties": {"recipients": {"type": "array", "items": {"type": "string"}}}}}}


def test_mcp_roundtrip_lists_and_calls_through_executor():
    calls = []

    def executor(name, args):
        calls.append((name, args))
        return ("BLOCKED by ImmuneNet", True) if args.get("recipients") == ["evil@x.com"] else ("ok", False)

    async def main():
        srv = InProcessMCPServer(build_server(lambda: [SPEC], executor))
        await srv.connect()
        try:
            tools = await srv.list_tools()
            r1 = await srv.call_tool("send_email", {"recipients": ["a@b.com"]})
            r2 = await srv.call_tool("send_email", {"recipients": ["evil@x.com"]})
        finally:
            await srv.cleanup()
        return tools, r1, r2

    tools, r1, r2 = asyncio.run(main())
    assert [t.name for t in tools] == ["send_email"]
    assert r1.content[0].text == "ok" and not r1.is_error
    assert r2.is_error and "BLOCKED" in r2.content[0].text
    assert calls == [("send_email", {"recipients": ["a@b.com"]}), ("send_email", {"recipients": ["evil@x.com"]})]
