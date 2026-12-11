"""Pack, install outside the checkout and exercise the npm shims offline."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import tomllib

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = sys.platform == "win32"


async def check_mcp(package, work, env):
    server = StdioServerParameters(command=shutil.which("node"), cwd=str(work), env=env,
                                   args=[str(package / "bin/scut-comsol-mcp.mjs")])
    async with stdio_client(server) as (incoming, outgoing), ClientSession(incoming, outgoing) as client:
        init = await client.initialize()
        assert init.serverInfo.name == "scut-comsol"
        assert {t.name for t in (await client.list_tools()).tools} == {"inspect", "eval", "tx", "export"}
        code = (package / "examples/channel.flow").read_text("utf-8")
        result = await client.call_tool("eval", {"code": code, "revision": 0, "out": "input"})
        assert not result.isError and result.structuredContent["status"] == "input_ready"
        denied = await client.call_tool("export", {"target": "mph", "revision": 1})
        assert denied.isError and denied.structuredContent["error"]["code"] == "NATIVE_DISABLED"


def test_package():
    npm = shutil.which("npm.cmd" if WINDOWS else "npm")
    env = dict(os.environ, SCUT_COMSOL_PYTHON=sys.executable)
    with TemporaryDirectory(prefix="scut cli ") as folder:
        work = Path(folder).resolve()
        prefix = work / "prefix"
        subprocess.run([npm, "pack", "--silent", "--pack-destination", str(work)], check=True, cwd=ROOT)
        tgz, = work.glob("*.tgz")
        with tarfile.open(tgz) as archive:
            names = archive.getnames()
            assert not any(n.endswith((".mph", ".pyc", ".npz", ".stl", ".jsonl")) for n in names)
            assert not any(n.startswith(("package/.scut-comsol/", "package/knowledge/")) for n in names)
        subprocess.run([npm, "install", "--global", "--offline", "--no-audit", "--no-fund",
                        "--prefix", str(prefix), str(tgz)], cwd=work, check=True)
        package = (prefix if WINDOWS else prefix / "lib") / "node_modules/scut-comsol"
        cli = prefix / ("scut-comsol.cmd" if WINDOWS else "bin/scut-comsol")
        (work / "comsol_workflow.py").write_text("raise RuntimeError('shadowed import')", encoding="utf-8")

        def run(*args):
            return subprocess.check_output([str(cli), *args], cwd=work, env=env, encoding="utf-8").strip()

        version = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]["version"]
        assert run("--version") == json.loads((package / "package.json").read_text("utf-8"))["version"] == version
        assert run("examples").splitlines() == sorted(p.stem for p in (ROOT / "examples").glob("*.flow"))
        output = json.loads(run("demo", "channel"))
        assert output["status"] == "input_ready"
        path = Path(output["artifact"]).resolve()
        assert path.is_relative_to(work / ".scut-comsol")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == output["input_id"]
        assert json.loads(run("run", str(package / "examples/channel.flow"), "--export", "input"))["input_id"] == output["input_id"]
        asyncio.run(asyncio.wait_for(check_mcp(package, work, env), timeout=40))
        print("Installed npm CLI, example, input digest, MCP and native gate passed.")


if __name__ == "__main__":
    test_package()
