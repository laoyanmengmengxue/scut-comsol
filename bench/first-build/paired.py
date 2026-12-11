"""Blind, offline, three-attempt comparison. Native execution is never enabled."""

import json
import re
import sys
import time
from pathlib import Path

from evaluate import CASES, ROOT, Runtime, WorkflowService, check_requirements, validate_native, write

from comsol_agent.compact import GUIDE
from comsol_agent.language import read_json

LEGACY = """Return a single JSON object with case_id, problem_type and execution {mode:"build_only",comsol_version:"6.3"}.
Use numeric parameters:[{id,value,unit}]. Use geometry:{dimension,length_unit:"m",features:[{id,operation,parameters:{size,pos,r},depends_on,inputs,input_selections:{input2:[cut_id]}}],named_selections:[{id,entity_dimension,source_feature OR criteria:{type:"Box",properties:{condition:"inside",xmin,xmax,...}}}]}.
materials:[{id,selections:[domain],density,dynamic_viscosity,heat_capacity,thermal_conductivity}] with parameter references or number[unit] strings.
physics:{interfaces:[{id,type,selections:[domain]}],flow:{physics:"spf",direction_mode:"one_way"},heat_transfer:{physics:"ht",fluid_domains:[domain]}}.
conditions:{boundaries:[{id,type,physics,selection,values:{...}}]}. couplings:[{id,type,source_physics,target_physics,mode:"two_way",selections:[domain]}].
engineering:{quantities:{density,dynamic_viscosity,velocity,length},declared_dimensionless:{Re:number},heat_load_checks:[{id,boundary,selection,area,expected_power,uniform_flux:true}]}.
mesh:{strategy:"physics_controlled",global_size:{preset:5},build:true}, study:{steps:[{id:"stat",type:"stationary"}]}. Omit inapplicable fields."""


def run(lane, task):
    if not re.fullmatch(r"[a-z0-9]+-(legacy|compact)", lane) or task not in (*CASES, "brief"):
        raise ValueError("Check lane and task")
    compact = lane.endswith("-compact")
    folder = ROOT / "runs" / lane
    folder.mkdir(parents=True, exist_ok=True)
    if task == "brief":
        with (folder / "begin.json").open("x") as f:
            json.dump({"started": time.time()}, f)
        print(GUIDE if compact else LEGACY)
        print("## cylinder" + (ROOT / "tasks.md").read_text(encoding="utf8").split("## cylinder", 1)[1])
        return
    submitted = time.time()
    source = sys.stdin.read().strip()
    seq = 1 + len(list(folder.glob(task + "-*.json")))
    if seq > 3:
        raise ValueError("attempt budget exhausted")
    base = json.loads((folder / "begin.json").read_bytes())["started"]
    started = time.perf_counter()
    events = []
    try:
        if compact:
            runtime = Runtime(folder / "state", folder, None)
            req = {"name": "eval", "arguments": {"code": source, "revision": 0, "out": "input"}}
            receipt = runtime.evaluate(**req["arguments"])
        else:
            service = WorkflowService(None, folder / "state", folder)
            req = {"name": "validate_workflow_input", "arguments": {"case": read_json(source)}}
            checked = service.validate(req["arguments"]["case"])
            if checked["status"] != "validated":
                raise ValueError(str(checked["engineering_audit"]["pending_checks"]))
            events.append([req, checked])
            req = {"name": "deliver_workflow_input", "arguments": {"validation_id": checked["validation_id"]}}
            receipt = service.deliver(checked["validation_id"])
        events.append([req, receipt])
        package = json.loads(Path(receipt["artifact"]).read_bytes())
        validate_native(package, False)
        missing = check_requirements(task, package)["missing"]
        if missing:
            raise ValueError("missing or incorrect: " + ", ".join(missing))
        result = "accepted"
    except (ValueError, TypeError, AttributeError, KeyError, IndexError, OverflowError) as e:
        result = str(e)[:600]
        if not events:
            events.append([locals().get("req", {"raw": source}), {"error": result}])
    record = {
        "task": task,
        "attempt": seq,
        "source": source,
        "events": events,
        "result": result,
        "submitted": submitted,
        "started": base,
        "finished": time.time(),
        "offline_ms": 1000 * (time.perf_counter() - started),
    }
    write(folder / f"{task}-{seq}.json", record)
    print(task, seq, result)


if __name__ == "__main__":
    sys.stdin.reconfigure(encoding="utf8")
    sys.stdout.reconfigure(encoding="utf8")
    run(*sys.argv[1:])
