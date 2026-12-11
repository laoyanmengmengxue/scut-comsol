"""Test the installed Agent interface with COMSOL disabled."""

import asyncio
import hashlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def smoke():
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as state:
        server = StdioServerParameters(command=sys.executable, cwd=str(root),
                                       args=["-m", "scut_comsol", "--state-dir", state, "mcp"])
        async with stdio_client(server) as (incoming, outgoing), ClientSession(incoming, outgoing) as client:
            init = await client.initialize()
            assert init.serverInfo.name == "scut-comsol"
            tools = await client.list_tools()
            assert {item.name for item in tools.tools} == {"eval", "inspect", "tx", "export"}
            code = (root / "examples/cylinder.flow").read_text(encoding="utf-8")
            evaluated = await client.call_tool("eval", {"code": code, "revision": 0})
            assert not evaluated.isError, evaluated
            revision = evaluated.structuredContent["revision"]
            delivered = await client.call_tool("export", {"target": "input", "revision": revision})
            assert not delivered.isError, delivered
            receipt = delivered.structuredContent
            payload = Path(receipt["artifact"]).read_bytes()
            assert hashlib.sha256(payload).hexdigest() == receipt["input_id"]
            denied = await client.call_tool("export", {"target": "mph", "revision": revision})
            assert denied.isError and denied.structuredContent["error"]["code"] == "NATIVE_DISABLED"
            code = (root / "examples/channel.flow").read_text(encoding="utf-8")
            fused = await client.call_tool("eval", {"code": code, "revision": revision, "out": "input"})
            assert not fused.isError, fused
            data = fused.structuredContent
            assert 19.92 < data["dimensionless"]["Re"] < 19.93
            assert hashlib.sha256(Path(data["artifact"]).read_bytes()).hexdigest() == data["input_id"]
            topic = await client.call_tool("inspect", {"section":"streams"})
            assert "counterflow" in topic.structuredContent["syntax"]
            code = (root / "examples/microchannels.flow").read_text(encoding="utf-8")
            delivery = await client.call_tool("eval", {"code":code, "revision":data["revision"], "out":"input"})
            assert not delivery.isError, delivery
            state = (await client.call_tool("inspect", {"section":"summary"})).structuredContent
            assert state["selection_count"] == 35 and len(state["selections"]) == 8
            print("scut-comsol MCP offline checks passed")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(smoke(), timeout=30))
