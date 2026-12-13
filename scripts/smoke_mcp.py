"""Test the installed Agent interface with COMSOL disabled."""

import argparse
import asyncio
import hashlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def smoke(knowledge=None):
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as state:
        options = ["--knowledge-dir", str(knowledge.resolve())] if knowledge else []
        server = StdioServerParameters(command=sys.executable, cwd=str(root),
                                       args=["-m", "scut_comsol", "--state-dir", state, *options, "mcp"])
        async with stdio_client(server) as (incoming, outgoing), ClientSession(incoming, outgoing) as client:
            init = await client.initialize()
            assert init.serverInfo.name == "scut-comsol"
            assert init.serverInfo.version == "0.3.0"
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
            if knowledge:
                result = await client.call_tool("inspect", {"query": "圆柱绕流 来流 柱径 Re", "stage": "physics"})
                assert not result.isError and result.structuredContent["matches"]
                print("Physics:", [m["id"] for m in result.structuredContent["matches"]])
            bad = code.replace("inlet fluid.left", "fluid.left")
            rejected = await client.call_tool("eval", {"code": bad, "revision": revision, "out": "input"})
            assert rejected.isError and rejected.structuredContent["revision"] == revision
            repair = rejected.structuredContent["repair"]
            assert repair["stage"] == "conditions" and repair["line"] == 7
            if knowledge:
                result = await client.call_tool("inspect", {"query": "入口速度边界 选区", "stage": "repair"})
                assert not result.isError and result.structuredContent["matches"]
                trace = (await client.call_tool("inspect", {"section": "evidence"})).structuredContent
                assert [row["stage"] for row in trace["retrievals"]] == ["physics", "conditions"]
                print("Conditions:", trace["retrievals"][-1]["ids"])
            fix = f"flow 2 patch {repair['draft']}\n7 inlet inl1 inlet fluid.left U"
            fused = await client.call_tool("eval", {"code": fix, "revision": revision, "out": "input"})
            assert not fused.isError, fused
            data = fused.structuredContent
            assert 19.92 < data["dimensionless"]["Re"] < 19.93
            assert hashlib.sha256(Path(data["artifact"]).read_bytes()).hexdigest() == data["input_id"]
            stages = (await client.call_tool("inspect", {"section": "stages"})).structuredContent
            assert stages["reused_commands"] >= 4 and not stages["pending"]
            topic = await client.call_tool("inspect", {"section":"streams"})
            assert "counterflow" in topic.structuredContent["syntax"]
            code = (root / "examples/microchannels.flow").read_text(encoding="utf-8")
            delivery = await client.call_tool("eval", {"code":code, "revision":data["revision"], "out":"input"})
            assert not delivery.isError, delivery
            state = (await client.call_tool("inspect", {"section":"summary"})).structuredContent
            assert state["selection_count"] == 35 and len(state["selections"]) == 8
            print("scut-comsol MCP offline checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--knowledge-dir", type=Path)
    asyncio.run(asyncio.wait_for(smoke(parser.parse_args().knowledge_dir), timeout=60))
