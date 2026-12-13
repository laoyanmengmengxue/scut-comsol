"""Server-owned input requirements and stage-aware diagnostics, independent of the LLM."""
import math
import re
from graphlib import TopologicalSorter
from uuid import uuid4

from comsol_workflow import STAGE_DEPENDENCIES, WorkflowViolation

COMMANDS = {
    "parameters": "param",
    "geometry": "rect block hole holes fins channels",
    "materials": "fluid solid",
    "physics": "laminar heat rans pcm phasefield re",
    "conditions": "inlet outlet temp flux stream initial",
    "couplings": "couple counterflow",
    "mesh": "mesh size layers",
    "study": "steady transient",
    "solver": "solver group bdf",
    "convergence": "stop",
}
STAGE = {op: stage for stage, ops in COMMANDS.items() for op in ops.split()}
SYNTAX = {
    "heat": "heat (no arguments)",
    "re": "re LENGTH (one length only, computed using inlet and fluid)",
    "hole": "hole CIRCLE CUT DOMAIN WALL DIAMETER X Y",
    "param": "param NAME=number[unit] ... (space separated)",
    "mesh": "mesh PRESET (integer 1..9)",
    **{op: f"{op} BC_ID SELECTION DOMAIN.SIDE VALUE" + (" WATTS (3D)" if op == "flux" else "")
       for op in ("inlet", "outlet", "temp", "flux")},
}


def normalize(code):
    """Only remove redundant syntax. Never infer an ID, selection or physical value."""
    rows = code.splitlines()
    fixes = []
    for number, tokens in enumerate(rows, 1):
        words = tokens.split()
        if not words:
            continue
        if words[0] == "param":
            clean = re.sub(r"\],\s*(?=[A-Za-z]\w*=)", "] ", tokens)
        elif words == ["heat", "ht"]:
            clean = "heat"
        else:
            continue
        if clean != tokens:
            rows[number - 1] = clean
            fixes.append(number)
    return "\n".join(rows), fixes


def affected_stages(seeds, present):
    """Only report stages in this graph, traversing omitted optional nodes as needed."""
    affected = set(seeds)
    for node in TopologicalSorter(STAGE_DEPENDENCIES).static_order():
        if affected.intersection(STAGE_DEPENDENCIES[node]):
            affected.add(node)
    return affected.intersection(present)


def require_subset(expected, actual, path):
    """Object keys and tagged rows are requirements. Ordered property vectors match exactly."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        for name, value in expected.items():
            child = f"{path}.{name}" if path else name
            if name not in actual:
                raise WorkflowViolation("REQUIREMENT_MISMATCH", child, "缺少任务要求的字段。")
            require_subset(value, actual[name], child)
        return
    if isinstance(expected, list) and isinstance(actual, list) and expected and all(
        isinstance(r, dict) and "id" in r for r in expected
    ):
        indexed = {r["id"]: r for r in actual if isinstance(r, dict) and "id" in r}
        for row in expected:
            tag = row["id"]
            require_subset(row, indexed.get(tag), f"{path}[{tag}]")
        return
    if isinstance(expected, list) and isinstance(actual, list) and len(actual) == len(expected):
        for i, (left, right) in enumerate(zip(expected, actual)):
            require_subset(left, right, f"{path}[{i}]")
        return
    if type(expected) in (int, float) and type(actual) in (int, float):
        if math.isclose(expected, actual, rel_tol=1e-6, abs_tol=1e-12):
            return
    elif type(expected) is type(actual) and expected == actual:
        return
    raise WorkflowViolation("REQUIREMENT_MISMATCH", path, "与任务要求不一致或缺项。",
                            expected=str(expected)[:150], actual=str(actual)[:150])


def check_stages(package, requirements, faces):
    case = package["case"]
    audit = package["engineering_audit"]
    dim = case.get("geometry", {}).get("dimension")
    selections = {s["id"]: s for s in case.get("geometry", {}).get("named_selections", [])}
    powers = {r["boundary"]: r for r in case.get("engineering", {}).get("heat_load_checks", [])
              if r.get("uniform_flux") is True and "boundary" in r}
    checked = {r["field"]: r["actual"] for r in audit["passed_checks"]
               if r["code"] == "HEAT_LOAD_CONFLICT"}
    watts = {}
    for row in case.get("conditions", {}).get("boundaries", []):
        path = "conditions.boundaries[" + row["id"] + "]"
        names = row.get("selection", [])
        for name in [names] if isinstance(names, str) else names or []:
            if dim and name in selections and selections[name].get("entity_dimension") != dim - 1:
                raise WorkflowViolation("BOUNDARY_DIMENSION", path, "边界选区维度错误。",
                                        selection=name, expected=dim - 1)
        if dim == 3 and row.get("type") == "HeatFluxBoundary" and (
            "q0_input" in row.get("values", {}) or "q0_input" in row.get("options", {})
        ):
            rule = powers.get(row["id"])
            power = checked.get("engineering.heat_load_checks." + rule["id"]) if (
                rule and rule.get("flux_property", "q0_input") == "q0_input"
            ) else None
            if power is None:
                raise WorkflowViolation("HEAT_CHECK_REQUIRED", path,
                                        "三维均匀热流需要面积、热流密度和预期功率。Flow 2 在 flux 末尾填写 W。")
            watts[row["id"]] = power
    for name, stated in case.get("engineering", {}).get("declared_dimensionless", {}).items():
        actual = audit["dimensionless"].get(name)
        if actual is not None and not math.isclose(stated, actual, rel_tol=1e-6, abs_tol=1e-10):
            raise WorkflowViolation("DIMENSIONLESS_CONFLICT", f"engineering.declared_dimensionless.{name}",
                                    "无量纲数与计算工况不符。", expected=actual, actual=stated)
    if requirements:
        require_subset(requirements.get("case", {}), case, "")
        require_subset(requirements.get("dimensionless", {}), audit["dimensionless"], "dimensionless")
        require_subset(requirements.get("power_W", {}), watts, "power_W")
        require_subset(requirements.get("faces", {}), faces, "faces")
    return watts


def repair_info(source, error):
    """Keep rejected source private to the session. Return a minimal revision-bound edit target."""
    detail = getattr(error, "detail", {})
    field = detail.get("field", "")
    match = re.search(r"line (\d+)", str(error))
    number = int(match[1]) if match else None
    rows = source.splitlines()
    tags = re.findall(r"\[([^\]]+)\]", field)
    key = field.split(".")[0].split("[")[0]
    stage = {"faces": "conditions", "power_W": "conditions", "dimensionless": "physics",
             "engineering": "physics"}.get(key, key if key in STAGE_DEPENDENCIES else "case")
    if "heat_load" in field:
        stage = "conditions"
    if not number:
        for i, row in enumerate(rows, 1):
            tokens = row.split()
            if not tokens or tokens[0] not in STAGE:
                continue
            op = tokens[0]
            tag = tags[0] if tags else field.split(".")[-1]
            id_hit = (STAGE[op] == stage and
                      (tag in tokens[1:3] or any(t.startswith(tag + "=") for t in tokens[1:])))
            re_hit = op == "re" and (field.endswith(".Re") or "length" in field)
            face_hit = op in ("inlet", "outlet", "temp", "flux") and len(tokens) > 3 and (
                tokens[3] + " touches " in str(error))
            if id_hit or re_hit or face_hit:
                number = i
                break
    if not number and stage == "case":
        for keyword, kind in (("material", "materials"), ("mesh", "mesh"), ("couple", "couplings"),
                              ("inlet", "conditions"), ("boundary", "conditions"), ("heat", "physics")):
            if keyword in str(error).lower():
                stage = kind
                break
    info = {"draft": uuid4().hex[:16], "stage": stage, "lines": len(rows)}
    if number and 0 < number <= len(rows):
        line = rows[number - 1]
        op = line.strip().split()[0] if line.strip() else ""
        info.update(line=number, statement=line[:240], stage=STAGE.get(op, stage))
        if op in SYNTAX:
            info["syntax"] = SYNTAX[op]
    elif stage in COMMANDS:
        candidates = [(i, row[:140]) for i, row in enumerate(rows, 1)
                      if row.strip() and STAGE.get(row.split()[0]) == stage]
        info["context"] = candidates[:4]
    present = {STAGE.get(row.split()[0]) for row in rows if row.strip()}
    info["affected"] = sorted(affected_stages([info["stage"]], present))
    return info


def apply_patch(source, instructions):
    rows = source.splitlines()
    seen = set()
    last = len(rows)
    if not instructions:
        raise ValueError("Empty patch")
    for _, (position, *tokens) in instructions:
        if position == "+" and tokens:
            rows.append(" ".join(tokens))
        elif position.isdecimal() and 1 <= int(position) <= last and int(position) not in seen:
            i = int(position)
            seen.add(i)
            rows[i-1] = " ".join(tokens)
        else:
            raise ValueError("Use N replacement, N alone to delete, or + command to append")
    return "\n".join(rows)
