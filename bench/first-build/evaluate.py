"""Local first-build evaluator for two real modeling front ends."""

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO))

from comsol_agent.runtime import Runtime
from comsol_workflow import WorkflowService, WorkflowViolation, case_json_schema, validate_native


CASES = {
    "cylinder": {
        "dim": 2, "problem": "flow", "parameters": {"D": 10, "U": .002, "rho0": 998, "mu0": 1.002},
        "units": {"D": "mm", "U": "m/s", "rho0": "kg/m^3", "mu0": "mPa*s"},
        "shape": {"r1": "Rectangle", "c1": "Circle", "dif1": "Difference"},
        "select": ["fluid", "inlet", "outlet", "cylinder"], "physics": {"spf": "LaminarFlow"},
        "boundaries": {"inl1": ("spf", "inlet", "U0in", "U"), "out1": ("spf", "outlet", "p0", "0")},
    },
    "copper": {
        "dim": 3, "problem": "heat_transfer", "parameters": {"L": .1, "H": .002, "q_hot": 1000, "T_cold": 300},
        "units": {"L": "m", "H": "m", "q_hot": "W/m^2", "T_cold": "K"}, "shape": {"plate": "Block"},
        "select": ["copper", "hot", "cold"], "physics": {"ht": "HeatTransferInSolidsAndFluids"},
        "boundaries": {"hf1": ("ht", "hot", "q0_input", "q_hot"), "temp1": ("ht", "cold", "T0", "T_cold")},
    },
    "duct": {
        "dim": 2, "problem": "conjugate_heat_transfer",
        "parameters": {"L": .1, "H": .005, "t": .002, "U": .02, "T_in": 293.15, "T_wall": 313.15},
        "units": {"L": "m", "H": "m", "t": "m", "U": "m/s", "T_in": "K", "T_wall": "K"},
        "shape": {"rfluid": "Rectangle", "rsolid": "Rectangle"},
        "select": ["fluid", "solid", "inlet", "outlet", "heated_wall"],
        "physics": {"spf": "LaminarFlow", "ht": "HeatTransferInSolidsAndFluids"},
        "boundaries": {"inl1": ("spf", "inlet", "U0in", "U"), "out1": ("spf", "outlet", "p0", "0"),
                       "temp_in": ("ht", "inlet", "T0", "T_in"), "temp_wall": ("ht", "heated_wall", "T0", "T_wall")},
    },
}


def index(rows):
    return {row["id"]: row for row in rows}


def value_matches(value, expression):
    if expression == "0":
        return str(value) in {"0", "0.0", "0[Pa]", "0.0[Pa]"}
    return value == expression


def check_requirements(case_id, package):
    required = CASES[case_id]
    case = package["case"]
    geom = case.get("geometry", {})
    selections = index(geom.get("named_selections", []))
    checks = {
        "case_and_goal": (case.get("case_id"), case.get("problem_type"), case["execution"]["mode"])
                         == (case_id, required["problem"], "build_only"),
        "geometry_dimension": geom.get("dimension") == required["dim"],
        "stationary_study": any(row.get("type") in {"stationary", "Stationary"}
                                for row in case.get("study", {}).get("steps", [])),
        "mesh": case.get("mesh", {}).get("strategy") == "physics_controlled"
                and case.get("mesh", {}).get("build", True) is not False,
        "geometry_selections": all(selections.get(tag, {}).get("criteria") or selections.get(tag, {}).get("source_feature")
                                   for tag in required["select"]),
        "materials": bool(case.get("materials")),
    }
    params = index(case.get("parameters", []))
    for tag, expected in required["parameters"].items():
        row = params.get(tag, {})
        got = row.get("value")
        checks[f"parameter.{tag}"] = (type(got) in (int, float) and math.isclose(got, expected, rel_tol=1e-8)
                                     and row.get("unit") == required["units"][tag])
    for tag, kind in required["shape"].items():
        checks[f"geometry.{tag}"] = index(geom.get("features", [])).get(tag, {}).get("operation") == kind
    for tag, kind in required["physics"].items():
        checks[f"physics.{tag}"] = index(case.get("physics", {}).get("interfaces", [])).get(tag, {}).get("type") == kind
    for tag, (physics, selection, key, value) in required["boundaries"].items():
        row = index(case.get("conditions", {}).get("boundaries", [])).get(tag, {})
        checks[f"boundary.{tag}"] = (row.get("physics") == physics and row.get("selection") == selection
                                    and value_matches(row.get("values", {}).get(key), value))
    if case_id == "cylinder":
        checks["declared_Re"] = math.isclose(case.get("engineering", {}).get("declared_dimensionless", {}).get("Re", 0),
                                            19.920159680638722, rel_tol=1e-6)
    if case_id == "copper":
        checks["heat_load"] = bool(case.get("engineering", {}).get("heat_load_checks"))
    if case_id == "duct":
        checks["coupling"] = index(case.get("couplings", [])).get("nitf", {}).get("type") == "NonIsothermalFlow"
        checks["both_materials"] = {"water", "copper"}.issubset(index(case.get("materials", [])))
    return {"checks": checks, "missing": [name for name, passed in checks.items() if not passed]}


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def trial_directory(args):
    if not re.fullmatch(r"[a-z0-9_-]+", args.lane):
        raise ValueError("invalid lane ID")
    return ROOT / "runs" / args.lane / args.case


def submit(args):
    location = trial_directory(args)
    base = json.loads((location / "start.json").read_bytes())
    seq = 1 + len(list(location.glob("attempt-*.json")))
    first_submit = time.time()
    content = args.source.read_text(encoding="utf-8-sig")
    start = time.perf_counter()
    request = None
    events = []
    try:
        if args.path == "legacy":
            workflow = WorkflowService(None, location / "state", location)
            raw = json.loads(content)
            request = {"name": "validate_workflow_input", "arguments": {"case": raw}}
            result = workflow.validate(raw)
            events.append({"request": request, "receipt": result})
            if result["status"] != "validated":
                raise ValueError("validation: " + json.dumps(result["engineering_audit"]["pending_checks"], ensure_ascii=False))
            delivery = workflow.deliver(result["validation_id"])
            events.append({"request": {"name": "deliver_workflow_input", "arguments": {"validation_id": result["validation_id"]}},
                           "receipt": delivery})
        else:
            runtime = Runtime(location / "state", location, None)
            request = {"name": "eval", "arguments": {"code": content, "revision": 0}}
            result = runtime.evaluate(content, 0)
            events.append({"request": request, "receipt": result})
            delivery = runtime.export("input", result["revision"])
            events.append({"request": {"name": "export", "arguments": {"target": "input", "revision": result["revision"]}},
                           "receipt": delivery})
        package = json.loads(Path(delivery["artifact"]).read_bytes())
        validate_native(package, solve=False)
        check = check_requirements(args.case, package)
        if check["missing"]:
            raise ValueError("task requirements: " + ", ".join(check["missing"]))
        report = {"status": "accepted", "input_id": delivery["input_id"], "checks": check["checks"]}
    except (ValueError, KeyError, AttributeError, TypeError) as error:
        detail = error.detail if isinstance(error, WorkflowViolation) else {"message": str(error)}
        if request is not None and not events:
            events.append({"request": request, "receipt": {"status": "rejected", "error": detail}})
        report = {"status": "failed", "error": detail}
    report |= {"case": args.case, "path": args.path, "lane": args.lane, "attempt": seq,
               "agent_elapsed_s": round(first_submit - base["started"], 3),
               "offline_build_ms": round(1000 * (time.perf_counter() - start), 3),
               "events": events}
    write(location / f"attempt-{seq}.json", report)
    print(json.dumps({k: v for k, v in report.items() if k != "events"}, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    schema = sub.add_parser("schema")
    schema.add_argument("section", nargs="?")
    for action in ("begin", "submit"):
        command = sub.add_parser(action)
        command.add_argument("lane")
        command.add_argument("case", choices=CASES)
        command.add_argument("path", choices=("legacy", "scut"))
        if action == "submit":
            command.add_argument("source", type=Path)
    args = parser.parse_args()
    if args.action == "schema":
        schema = case_json_schema()
        value = schema["properties"][args.section] if args.section else schema
        print(json.dumps(value, ensure_ascii=False, separators=(",", ":")))
    elif args.action == "begin":
        directory = trial_directory(args)
        directory.mkdir(parents=True, exist_ok=True)
        with (directory / "start.json").open("x", encoding="utf-8") as stream:
            json.dump({"started": time.time()}, stream)
        print("started", args.case)
    else:
        submit(args)
