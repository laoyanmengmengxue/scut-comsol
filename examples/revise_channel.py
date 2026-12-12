"""Reproduce the offline edit, stale-write rejection and rollback in the README."""
import asyncio
from hashlib import sha256
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def check_input(receipt, expected_re):
    content = Path(receipt["artifact"]).read_bytes()
    assert receipt["status"] == "input_ready"
    assert sha256(content).hexdigest() == receipt["input_id"]
    re = receipt["dimensionless"]["Re"]
    assert math.isclose(re, expected_re)
    print(f"r{receipt['revision']}   Re {re:8.5f}   {receipt['input_id'][:12]}")
    return content


async def main():
    root = Path(__file__).resolve().parents[1]
    program = (root / "examples/channel.flow").read_text(encoding="utf-8")
    with TemporaryDirectory() as state:
        server = StdioServerParameters(command=sys.executable, cwd=str(root),
            args=["-m", "scut_comsol", "--state-dir", state, "--native", "off", "mcp"])
        async with stdio_client(server) as streams, ClientSession(*streams) as client:
            await client.initialize()

            async def call(name, **args):
                reply = await client.call_tool(name, args)
                assert not reply.isError, reply
                return reply.structuredContent

            initial = await call("inspect")
            first = await call("eval", code=program, revision=initial["revision"], out="input")
            expected = 998 * 0.002 * 0.010 / 0.001002
            baseline = check_input(first, expected)
            await call("tx", action="checkpoint", revision=first["revision"], tag="baseline")

            edit = "flow 2 edit\nparam U=0.004[m/s]"
            second = await call("eval", code=edit, revision=first["revision"], out="input")
            assert check_input(second, 2 * expected) != baseline

            stale = await client.call_tool("eval", {"code": program, "revision": first["revision"]})
            assert stale.isError and stale.structuredContent["error"]["code"] == "REVISION_CONFLICT"
            current = await call("inspect")
            assert current["revision"] == second["revision"]
            assert current["dimensionless"] == second["dimensionless"]
            print(f"r{current['revision']}   REVISION_CONFLICT   state unchanged")

            restored = await call("tx", action="rollback", revision=current["revision"], tag="baseline")
            output = await call("export", target="input", revision=restored["revision"])
            recovered = check_input(output | {"revision": restored["revision"],
                                              "dimensionless": restored["dimensionless"]}, expected)
            assert recovered == baseline
            print("Restored input matches the original byte for byte.")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(), timeout=60))
