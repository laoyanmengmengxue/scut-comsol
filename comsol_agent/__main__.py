"""Run a modeling program or serve the same runtime over MCP stdio."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from comsol_workflow import FlowKnowledge, PROBLEM_TYPES, WorkflowViolation, tool_arguments

from .language import read_json, write_program
from .runtime import Runtime


def tool_definitions():
    from mcp.types import Tool

    revision = {"type": "integer", "minimum": 0}
    string = {"type": "string", "minLength": 1}
    return [
        Tool(name="eval", description="flow 2 或 flow 1，out=input 冻结。失败可用 flow 2 patch 草稿ID 换行后写 行号 新指令。",
             inputSchema=tool_arguments({"code": string, "revision": revision, "out": {"enum":["input"]}}, ["code", "revision"])),
        Tool(name="inspect", description="section=quick|topics|summary|repair|stages|evidence。query 配合 stage 检索。",
             inputSchema=tool_arguments({"section": string, "query": string, "stage": string,
                                         "exclude_case_groups": {"type": "array", "items": string}}, [])),
        Tool(name="tx", description="建立或恢复工况检查点。rollback 会生成新的当前版本。",
             inputSchema=tool_arguments({"action": {"enum": ["checkpoint", "rollback"]}, "tag": string,
                                         "revision": revision}, ["action", "revision"])),
        Tool(name="export", description="交付冻结输入、未求解 MPH 或求解后的 MPH。原生执行由服务端显式授权。",
             inputSchema=tool_arguments({"target": {"enum": ["input", "mph", "solved_mph"]},
                                         "revision": revision}, ["target", "revision"])),
    ]


async def run_server(runtime):
    import anyio
    from mcp import types
    from mcp.server.lowlevel import Server
    from mcp.server.stdio import stdio_server

    server = Server("scut-comsol", version="0.3.0",
                    instructions="按需查询知识和语法。完整模型一次 eval(out=input)。失败按 repair 局部修改。")
    lock = asyncio.Lock()

    @server.list_tools()
    async def list_tools():
        return tool_definitions()

    @server.call_tool(validate_input=True)
    async def call_tool(name, arguments):
        async with lock:
            try:
                if name == "inspect":
                    return runtime.inspect(**arguments)
                if name == "eval":
                    return runtime.evaluate(**arguments)
                if name == "tx":
                    return runtime.transaction(**arguments)
                if name == "export":
                    return await anyio.to_thread.run_sync(lambda: runtime.export(**arguments))
                raise ValueError(f"未知工具 | {name}")
            except (ValueError, OSError, RuntimeError) as error:
                detail = error.detail if isinstance(error, WorkflowViolation) else {"message": str(error)}
                result = {"status": "rejected", "revision": runtime.revision, "error": detail}
                if name == "eval" and runtime.repair and arguments.get("revision") == runtime.revision:
                    result["repair"] = runtime.repair
                return types.CallToolResult(structuredContent=result, isError=True, content=[
                    types.TextContent(type="text", text=json.dumps(result, ensure_ascii=False))])

    async with stdio_server() as (incoming, outgoing):
        await server.run(incoming, outgoing, server.create_initialization_options())


def main():
    parser = argparse.ArgumentParser(prog="scut-comsol")
    parser.add_argument("--state-dir", type=Path, default=Path(".scut-comsol"))
    parser.add_argument("--asset-root", type=Path, default=Path.cwd())
    parser.add_argument("--knowledge-dir", type=Path, help="Optional local COMSOL flow-heat knowledge bundle.")
    parser.add_argument("--requirements", type=Path, help="Trusted JSON constraints, fixed for this process.")
    parser.add_argument("--holdout", action="append", default=[], help="Exclude a case group from all searches.")
    parser.add_argument("--native", choices=("off", "build", "solve"), default="off")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("mcp", help="Serve the four Agent tools over MCP stdio.")
    spec = commands.add_parser("spec", help="Show the modeling language or a single section schema.")
    spec.add_argument("section", nargs="?", default="language")
    search = commands.add_parser("search", help="Retrieve local engineering guidance before writing code.")
    search.add_argument("query")
    search.add_argument("--stage")
    search.add_argument("--exclude-case-group", action="append", default=[])
    run = commands.add_parser("run", help="Evaluate a modeling program from disk.")
    run.add_argument("program", type=Path)
    run.add_argument("--export", choices=("input", "mph", "solved_mph"))
    convert = commands.add_parser("from-case", help="Print a modeling program from an existing case or frozen input.")
    convert.add_argument("case", type=Path)
    convert.add_argument("--problem-type", choices=PROBLEM_TYPES)
    args = parser.parse_args()
    try:
        requirements = None
        if args.requirements:
            requirements = read_json(args.requirements.read_text(encoding="utf-8-sig"))
            if not isinstance(requirements, dict) or not requirements:
                raise ValueError("Expected a non-empty requirements object")
        runtime = Runtime(args.state_dir, args.asset_root, args.knowledge_dir, args.native,
                          requirements=requirements, exclude_case_groups=args.holdout)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    try:
        if args.command == "mcp":
            if args.knowledge_dir:
                runtime.workflow.knowledge = FlowKnowledge(runtime.workflow.knowledge_dir)
                runtime.workflow.knowledge.load_index()
            asyncio.run(run_server(runtime))
            return
        sys.stdout.reconfigure(encoding="utf-8")
        if args.command == "search":
            result = runtime.inspect(query=args.query, stage=args.stage,
                                     exclude_case_groups=args.exclude_case_group)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        if args.command == "spec":
            print(json.dumps(runtime.inspect(section=args.section), ensure_ascii=False, indent=2))
            return
        if args.command == "from-case":
            payload = read_json(args.case.read_text(encoding="utf-8-sig"))
            if not isinstance(payload, dict):
                raise ValueError("请选择结构化案例对象。")
            case = payload.get("case", payload)
            if not isinstance(case, dict):
                raise ValueError("冻结输入的 case 字段须为对象。")
            if args.problem_type:
                case = case | {"problem_type": args.problem_type}
            if case.get("problem_type") not in PROBLEM_TYPES:
                raise ValueError("旧案例缺少有效的 problem_type，请通过 --problem-type 明确指定。")
            print(write_program(case), end="")
            return
        result = runtime.evaluate(args.program.read_text(encoding="utf-8-sig"), 0)
        if args.export:
            result = runtime.export(args.export, result["revision"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, RuntimeError) as error:
        detail = error.detail if isinstance(error, WorkflowViolation) else {"message": str(error)}
        rejection = {"status": "rejected", "error": detail}
        if runtime.repair:
            rejection["location"] = {k: v for k, v in runtime.repair.items() if k != "draft"}
        parser.exit(2, json.dumps(rejection, ensure_ascii=False) + "\n")
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
