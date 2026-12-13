"""Static, model-free comparison. Never import or run a submitted Python program."""
import ast
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluate import CASES, ROOT, Runtime, check_requirements, validate_native
from comsol_workflow import ComsolBuilder


class Recorder:
    """Record setter paths. Stub only the readbacks needed to enumerate generated calls."""
    def __init__(self, log, dimension, path="model"):
        self.log, self.dimension, self.path = log, dimension, path

    def record(self, method, args):
        if method == "tags":
            return []
        if method == "entities":
            return [1]  # Only to get past the nonempty check. Never used as evidence.
        if method == "getSDim":
            return self.dimension
        if method in {"create", "set", "named", "run", "autoMeshSize", "lengthUnit", "automatic"}:
            path = self.path
            if method == "create" and path.endswith((".geom(geom1)", ".physics(spf)", ".physics(ht)", ".study(std1)")):
                path += ".feature()"
            self.log.append((path, method, args))
        return Recorder(self.log, self.dimension, self.path + "." + method + "(" + ",".join(map(str, args)) + ")")

    def __getattr__(self, name):
        return lambda *args: self.record(name, list(args))


def parse_native(code, model):
    names = {"model": model}

    def visit(node):
        if isinstance(node, ast.Name):
            return names[node.id]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and not node.keywords:
            owner = visit(node.func.value)
            if not isinstance(owner, Recorder):
                raise ValueError("Only inert model paths are supported")
            return owner.record(node.func.attr, [visit(arg) for arg in node.args])
        return ast.literal_eval(node)

    for stmt in ast.parse(code).body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            names[stmt.targets[0].id] = visit(stmt.value)
        elif isinstance(stmt, ast.Expr):
            visit(stmt.value)
        else:
            raise ValueError("Only literal call statements and variable bindings are supported")


def trace(arm, item):
    task = item["task"]
    log = []
    spy = Recorder(log, CASES[task]["dim"])
    if arm == "native":
        parse_native(item["source"], spy)
    else:
        spec = json.loads((ROOT / "requirements" / (task + ".json")).read_bytes())
        with TemporaryDirectory() as tmp:
            rt = Runtime(tmp, ROOT, None, requirements=spec)
            rt.evaluate(item["source"], 0, "input")
            assert not check_requirements(task, rt.active)["missing"]
            validate_native(rt.active, False)
            ComsolBuilder(spy, rt.active).build()
            rt.close()
    return log


def assess(task, log):
    required = CASES[task]
    errors = []
    component = "model.component(comp1)"
    geom = component + ".geom(geom1)"

    def expect(path, method, *args):
        if (path, method, list(args)) not in log:
            errors.append(f"{path}.{method}{args}")

    def values(path):
        return {a[0]: a[1] for p, method, a in log if p == path and method == "set" and len(a) == 2}

    def quantity(value):
        text = re.sub(r"^\(([-\d.]+|D)\)", r"\1", str(value))
        return "0" if text == "0[m]" else re.sub(r"(?<=\d)\.0(?=\[|$)", "", text)

    expect("model.component()", "create", "comp1", True)
    expect(component + ".geom()", "create", "geom1", required["dim"])
    expect(geom, "run")
    for key, val in required["parameters"].items():
        if quantity(values("model.param()").get(key)) != quantity(f"{val}[{required['units'][key]}]"):
            errors.append("parameter " + key)
    for key, kind in required["shape"].items():
        expect(geom + ".feature()", "create", key, kind)
    dimensions = {
        "r1": (["220[mm]", "41[mm]"], ["0", "0"]),
        "plate": (["L", "L", "H"], ["0", "0", "0"]),
        "rfluid": (["L", "H"], ["0", "0"]),
        "rsolid": (["L", "t"], ["0", "-t"]),
    }
    for key in required["shape"].keys() & dimensions.keys():
        props = values(geom + f".feature({key})")
        for field, expected in zip(("size", "pos"), dimensions[key]):
            if [quantity(v) for v in props.get(field, [])] != expected:
                errors.append(key + "." + field)
    for key, kind in required["physics"].items():
        expect(component + ".physics()", "create", key, kind, "geom1")
    for key, (physics, name, prop, value) in required["boundaries"].items():
        owner = component + f".physics({physics})"
        kind = {"U0in": "Inlet", "p0": "Outlet", "T0": "TemperatureBoundary", "q0_input": "HeatFluxBoundary"}[prop]
        expect(owner + ".feature()", "create", key, kind, required["dim"]-1)
        node = owner + f".feature({key})"
        expect(node + ".selection()", "named", name)
        if quantity(values(node).get(prop)) != ("0[Pa]" if value == "0" else value):
            errors.append(f"{key}.{prop}")
    for name in set(required["select"]) - {"fluid", "solid", "copper"}:
        expect(component + ".selection()", "create", name, "Box")
        box = values(component + f".selection({name})")
        if box.get("entitydim") != required["dim"]-1 or box.get("condition") != "inside":
            errors.append(name + " boundary box")
    if task == "cylinder":
        circle = values(geom + ".feature(c1)")
        if quantity(circle.get("r")) != "D/2" or circle.get("pos") != ["20[mm]", "20[mm]"]:
            errors.append("cylinder geometry")
        expect(geom + ".feature(dif1).selection(input)", "set", ["r1"])
        expect(geom + ".feature(dif1).selection(input2)", "set", ["c1"])
    if task == "duct":
        expect(component + ".multiphysics()", "create", "nitf", "NonIsothermalFlow", 2)
        node = component + ".multiphysics(nitf)"
        expect(node, "set", "Fluid_physics", "spf")
        expect(node, "set", "Heat_physics", "ht")
    materials = [values(p) for p in {p for p, _, _ in log if p.endswith(".propertyGroup(def)")}]
    water = {"density": "998[kg/m^3]", "dynamicviscosity": "0.001002[Pa*s]",
             "heatcapacity": "4180[J/(kg*K)]", "thermalconductivity": "0.6[W/(m*K)]"}
    copper = {"density": "8960[kg/m^3]", "heatcapacity": "385[J/(kg*K)]",
              "thermalconductivity": "400[W/(m*K)]"}
    for spec in {"duct": [water, copper], "copper": [copper],
                 "cylinder": [{"density": "rho0", "dynamicviscosity": "mu0"}]}[task]:
        if not any(spec.items() <= actual.items() for actual in materials):
            errors.append("material " + str(spec))
    expect(component + ".mesh(mesh1)", "run")
    expect("model.study(std1).feature()", "create", "stat", "Stationary")
    return errors


def main():
    lanes = json.loads((ROOT.parent / "results/astra03.json").read_bytes())
    results = {}
    for lane in lanes:
        assert [t["task"] for t in lane["tasks"]] == list(CASES)
        for metric, total in lane["usage"].items():
            assert total == lane["brief"][metric] + lane["closing"][metric] + sum(
                t["usage"][metric] for t in lane["tasks"])
        for submission in lane["tasks"]:
            arm, task = lane["arm"], submission["task"]
            errors = assess(task, trace(arm, submission))
            results[arm, task] = errors
            print(arm, task, errors or "fields matched")
    common = [t for t in CASES if all(not results[a, t] for a in ("native", "flow"))]
    print("Matched static checks only:", common)
    for lane in lanes:
        paired = [t for t in lane["tasks"] if t["task"] in common]
        print(lane["arm"], round(sum(t["seconds"] for t in paired), 4),
              {k: sum(t["usage"][k] for t in paired) for k in ("output_tokens", "total_tokens")})
    assert common == ["cylinder", "copper"]
    assert all(not results["flow", task] for task in CASES)


if __name__ == "__main__":
    main()
