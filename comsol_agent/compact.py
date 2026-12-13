"""Flow 2. Lower engineering primitives to the existing checked case contract."""

import math
import re
from copy import deepcopy

from comsol_workflow import dimensionless_numbers, quantity_si

from .controls import ARITY, Controls
from .stages import STAGE

GUIDE = """flow 2 CASE_ID   (new COMSOL 6.3 build_only input; one command per line)
param NAME=number[unit] ...   (separate values and units in the compiled case)
rect FEATURE DOMAIN WIDTH HEIGHT [X Y]
block FEATURE DOMAIN WIDTH DEPTH HEIGHT [X Y Z]
hole CIRCLE_ID DIFFERENCE_ID DOMAIN WALL_NAME DIAMETER X Y  (2D)
fluid MATERIAL_ID DOMAIN DENSITY VISCOSITY [CP K]
solid MATERIAL_ID DOMAIN DENSITY CP K
laminar DOMAIN   (spf)
heat             (ht, default solid, explicitly assigns fluid)
couple one_way|two_way   (nitf, required for flow + heat)
inlet|outlet|temp|flux BC_ID SELECTION DOMAIN.SIDE VALUE [EXPECTED_WATTS for 3D flux]
Sides left/right (x), bottom/top (last axis), front/back (3D y). Repeat name + side to share a selection.
re LENGTH  (derive Re from the single inlet and fluid)
mesh PRESET   (physics controlled, 1-9, normal 5)
steady
Lengths, BCs and properties take a parameter name, number[unit], or bare SI number. Negative offsets like -t allowed.
Default origin zero. SI order kg/m^3 Pa*s J/(kg*K) W/(m*K). Inlet normal speed, outlet gauge Pa, temp K, inward flux W/m^2.
Use flow 2 edit followed by param assignments to change existing values and regenerate dependent declarations."""
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
SI = {
    "length": "m",
    "density": "kg/m^3",
    "dynamic_viscosity": "Pa*s",
    "heat_capacity": "J/(kg*K)",
    "thermal_conductivity": "W/(m*K)",
    "velocity": "m/s",
    "pressure": "Pa",
    "temperature": "K",
    "heat_flux": "W/m^2",
    "power": "W",
    "surface_tension": "N/m",
}
BC = {
    "inlet": ("spf", "InletBoundary", "U0in", "velocity"),
    "outlet": ("spf", "Outlet", "p0", "pressure"),
    "temp": ("ht", "TemperatureBoundary", "T0", "temperature"),
    "flux": ("ht", "HeatFluxBoundary", "q0_input", "heat_flux"),
}


def identifier(name):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
        raise ValueError(f"Invalid identifier {name}")
    return name


def literal(text):
    match = re.fullmatch(rf"({NUMBER})\[([A-Za-z0-9/*^()._-]+)\]", text)
    if not match or not math.isfinite(float(match[1])):
        raise ValueError(f"Expected finite number[unit], got {text}")
    return {"value": float(match[1]), "unit": match[2]}


def lines(code):
    return [
        (i, line.split())
        for i, line in enumerate(code.splitlines(), 1)
        if line.strip() and not line.lstrip().startswith("#")
    ]


def compile_flow(code, previous=None, *, cache=None, faces=None):
    rows = lines(code)
    if not rows or len(rows[0][1]) != 3 or rows[0][1][:2] != ["flow", "2"]:
        raise ValueError("Expected flow 2 CASE_ID")
    edit = rows[0][1][-1] == "edit"
    if edit and (not previous or len(rows) == 1 or any(r[0] != "param" for _, r in rows[1:])):
        raise ValueError("flow 2 edit requires an active Flow 2 model and param assignments")
    base = lines(previous) if edit else rows
    name = identifier(base[0][1][-1])
    params = {}
    for batch in [base, rows] if edit else [base]:
        seen = set()
        for i, (op, *args) in batch[1:]:
            if op != "param":
                continue
            if not args:
                raise ValueError(f"line {i}: empty param")
            for item in args:
                key, _, value = item.partition("=")
                if key in seen or (batch is not base and key not in params):
                    raise ValueError(f"line {i}: duplicate or unknown parameter {key}")
                params[identifier(key)] = {"id": key, **literal(value)}
                seen.add(key)
    commands = [(i, tokens) for i, tokens in base[1:] if tokens[0] != "param"]
    model = Compiler(name, params)
    start = 0
    if cache is not None:
        # A snapshot contains all compiler state *before* a stage. Never trust a
        # prefix if any parameter, command or its order changed upstream.
        if cache.get("identity") != (name, params):
            cache.clear()
        cache["identity"] = (name, params)
        saved = cache.setdefault("snapshots", {})
        old = cache.get("commands", [])
        common = 0
        for left, right in zip(old, commands):
            if left[1] != right[1]:
                break
            common += 1
        for offset in list(saved):
            if offset > common:
                del saved[offset]
        start = max(saved, default=0)
        if start:
            model = deepcopy(saved[start])
        cache.update(commands=commands, reused=start)
    for offset in range(start, len(commands)):
        i, (op, *args) = commands[offset]
        if cache is not None and offset and STAGE.get(op) != STAGE.get(commands[offset-1][1][0]):
            if len(saved) < 12:
                saved[offset] = deepcopy(model)
        try:
            model.add(op, args)
        except (ValueError, KeyError, IndexError) as exc:
            raise ValueError(f"line {i} ({op}): {exc}") from exc
    source = ["flow 2 " + name]
    if params:
        source.append("param " + " ".join(f"{k}={v['value']!r}[{v['unit']}]" for k, v in params.items()))
    source.extend(" ".join(r) for _, r in base[1:] if r[0] != "param")
    result = model.finish()
    if faces is not None:
        faces.update(model.faces)
    return result, "\n".join(source)


class Compiler(Controls):
    def __init__(self, name, params):
        self.params = params
        self.features, self.selectors, self.materials, self.bcs, self.domains = {}, {}, {}, {}, {}
        self.ops, self.faces, self.holes, self.loads = {}, {}, {}, []
        self.planes = {}
        self.streams, self.more, self.rib_domains = {}, {}, set()
        self.dim = None
        self.case = {
            "case_id": name,
            "execution": {"mode": "build_only", "comsol_version": "6.3"},
            "parameters": list(params.values()),
        }

    def read(self, token, kind, positive=False):
        expr = f"{token}[{SI[kind]}]" if re.fullmatch(NUMBER, token) else token
        sign = -1 if expr.startswith("-") and expr[1:] in self.params else 1
        ref = expr[1:] if sign < 0 else expr
        row = self.params[ref] if ref in self.params else literal(ref)
        if kind in ("temperature", "pressure"):
            if row["unit"] != SI[kind]:
                raise ValueError(f"{kind} requires {SI[kind]}")
            number = row["value"]
        else:
            number = quantity_si(row, kind, self.params, token)
        number *= sign
        if not math.isfinite(number) or (positive and number <= 0):
            raise ValueError(f"Invalid {kind} {token}")
        return expr, number

    def add(self, op, args):
        if op in ARITY:
            self.control(op, args)
        elif op in ("rect", "block"):
            n = 2 if op == "rect" else 3
            if len(args) not in (2 + n, 2 + 2 * n) or self.dim not in (None, n):
                raise ValueError("expected feature, domain, sizes and optional origin of matching dimension")
            self.dim = n
            tag, domain = map(identifier, args[:2])
            if tag in self.features or domain in self.selectors:
                raise ValueError("duplicate geometry name")
            sizes, lengths = zip(*(self.read(x, "length", True) for x in args[2 : 2 + n]))
            pos, start = zip(*(self.read(x, "length") for x in (args[2 + n :] or ["0"] * n)))
            end = tuple(a + b for a, b in zip(start, lengths))
            for _, lo, hi in self.domains.values():
                if all(min(a, b) > max(c, d) + 1e-14 for a, b, c, d in zip(end, hi, start, lo)):
                    raise ValueError("overlapping domains")
            self.domains[domain] = (tag, start, end)
            self.features[tag] = {
                "id": tag,
                "operation": "Rectangle" if n == 2 else "Block",
                "parameters": {"size": list(sizes), "pos": list(pos)},
            }
            self.selectors[domain] = {"id": domain, "entity_dimension": n, "source_feature": tag}
        elif op == "hole" and len(args) == 7 and self.dim == 2:
            circle, cut, domain, wall = map(identifier, args[:4])
            old, lo, hi = self.domains[domain]
            if circle == cut or {circle, cut} & self.features.keys() or wall in self.selectors:
                raise ValueError("duplicate cut or selection")
            d, diameter = self.read(args[4], "length", True)
            pos, center = zip(*(self.read(x, "length") for x in args[5:]))
            r = diameter / 2
            if any(not a + r < c < b - r for a, b, c in zip(lo, hi, center)):
                raise ValueError("hole must be strictly inside domain")
            for other, radius in self.holes.values():
                if math.dist(other, center) <= r + radius:
                    raise ValueError("intersecting holes")
            self.holes[wall] = (center, r)
            self.features[circle] = {
                "id": circle,
                "operation": "Circle",
                "parameters": {"r": f"({d})/2", "pos": list(pos)},
            }
            self.features[cut] = {
                "id": cut,
                "operation": "Difference",
                "depends_on": [old, circle],
                "inputs": [old],
                "input_selections": {"input2": [circle]},
            }
            self.domains[domain] = (cut, lo, hi)
            self.selectors[domain]["source_feature"] = cut
            self.box(wall, [c - r for c in center], [c + r for c in center], r)
        elif (op == "fluid" and len(args) in (4, 6)) or (op == "solid" and len(args) == 5):
            tag, dom = map(identifier, args[:2])
            if (
                dom not in self.domains
                or dom in self.materials
                or any(m["id"] == tag for m in self.materials.values())
            ):
                raise ValueError("check material, domain and unique assignment")
            fields = (
                ["density"]
                + (["dynamic_viscosity"] if op == "fluid" else [])
                + ["heat_capacity", "thermal_conductivity"]
            )
            properties = {k: self.read(v, k, True)[0] for k, v in zip(fields, args[2:])}
            self.materials[dom] = dict(id=tag, selections=[dom], **properties)
        elif op in BC and (len(args) == 4 or (op == "flux" and len(args) == 5)):
            self.boundary(op, *args)
        elif op in ("laminar", "couple", "re", "mesh", "steady", "heat") and len(args) == (
            0 if op in ("steady", "heat") else 1
        ):
            if op in self.ops:
                raise ValueError("duplicate command")
            self.ops[op] = args[0] if args else True
        else:
            raise ValueError("unknown command or wrong arity, see spec compact")

    def box(self, tag, lo, hi, scale):
        eps = scale * 1e-5
        props = {"condition": "inside"}
        for axis, a, b in zip("xyz", lo, hi):
            props[axis + "min"] = f"{a - eps:.16g}[m]"
            props[axis + "max"] = f"{b + eps:.16g}[m]"
        self.selectors[tag] = {
            "id": tag,
            "entity_dimension": self.dim - 1,
            "criteria": {"type": "Box", "properties": props},
        }

    def boundary(self, op, tag, sel, face, value, watts=None):
        identifier(tag)
        identifier(sel)
        dom, side = face.split(".")
        _, start, end = self.domains[dom]
        sides = {"left": 0, "right": 0, "bottom": self.dim - 1, "top": self.dim - 1}
        if self.dim == 3:
            sides.update(front=1, back=1)
        axis = sides[side]
        lo, hi = list(start), list(end)
        lo[axis] = hi[axis] = (end if side in ("right", "top", "back") else start)[axis]
        lengths = [b - a for a, b in zip(start, end)]
        if sel in self.selectors and self.faces.get(sel) != face:
            raise ValueError(f"selection {sel} is already bound")
        if face in self.faces.values() and self.faces.get(sel) != face:
            raise ValueError("reuse the existing selection for this face")
        self.faces[sel] = face
        self.planes[sel] = (dom, axis, lo[axis])
        self.box(sel, lo, hi, min(lengths))
        physics, kind, key, unit = BC[op]
        if tag in self.bcs or any(
            b["physics"] == physics and b["selection"] == sel for b in self.bcs.values()
        ):
            raise ValueError("duplicate boundary or conflicting conditions")
        expr, _ = self.read(value, unit, op in ("inlet", "temp"))
        values = {key: expr}
        if op == "inlet":
            values["BoundaryCondition"] = "Velocity"
        self.bcs[tag] = {"id": tag, "physics": physics, "type": kind, "selection": sel, "values": values}
        if watts is not None:
            if self.dim != 3:
                raise ValueError("power requires a 3D face")
            area = math.prod(v for i, v in enumerate(lengths) if i != axis)
            self.loads.append(
                {
                    "id": tag,
                    "boundary": tag,
                    "selection": sel,
                    "uniform_flux": True,
                    "area": f"{area:.16g}[m^2]",
                    "expected_power": self.read(watts, "power")[0],
                }
            )

    def check_faces(self):
        # A box on a shared face would also hit an internal interface. Reject even
        # partial contact rather than guessing which exposed fragments to use.
        for selection, (domain, axis, position) in self.planes.items():
            _, low, high = self.domains[domain]
            eps = min(b - a for a, b in zip(low, high)) * 1e-5
            for other, (_, start, end) in self.domains.items():
                if domain == other or not start[axis] - eps <= position <= end[axis] + eps:
                    continue
                if all(
                    min(high[i], end[i]) > max(low[i], start[i]) + 1e-14 for i in range(self.dim) if i != axis
                ):
                    raise ValueError(f"{self.faces[selection]} touches {other}, use an exterior face")

    def finish(self):
        self.check_faces()
        ops = self.ops
        heat = ops.get("heat")
        if not self.domains or self.domains.keys() != self.materials.keys() | self.rib_domains:
            raise ValueError("each domain needs one material")
        if bool(ops.get("steady")) == ("transient" in self.more) or ops.get("mesh") not in list("123456789"):
            raise ValueError("require physics, mesh 1..9 and exactly one of steady/transient")
        fluids = [k for k, m in self.materials.items() if "dynamic_viscosity" in m]
        selected = self.flow_domains(fluids)
        flow = selected[0] if selected else None
        if not (flow or heat):
            raise ValueError("a flow or heat formulation is required")
        if heat and any("heat_capacity" not in m for m in self.materials.values()):
            raise ValueError("heat requires Cp and k for all materials")
        if bool(flow and heat) != ("couple" in ops) or ops.get("couple", "two_way") not in (
            "one_way",
            "two_way",
        ):
            raise ValueError("use couple one_way or couple two_way only with laminar + heat")
        if flow and not heat and len(self.domains) > 1:
            raise ValueError("extra domains require heat")
        interfaces = []
        physics = {"interfaces": interfaces}
        audit = {}
        if flow:
            interfaces.append({"id": "spf", "type": "LaminarFlow", "selections": selected})
            physics["flow"] = {"physics": "spf", "direction_mode": "one_way", "regime": "laminar"}
            inlets = [b for b in self.bcs.values() if b["type"] == "InletBoundary"]
            if not inlets or not any(b["type"] == "Outlet" for b in self.bcs.values()):
                raise ValueError("laminar requires inlet and outlet")
            if any(
                self.faces[b["selection"]].split(".")[0] not in selected
                for b in self.bcs.values()
                if b["physics"] == "spf"
            ):
                raise ValueError("flow BC must belong to fluid")
            if "re" in ops:
                if len(inlets) != 1:
                    raise ValueError("Re needs an unambiguous inlet")
                mat = self.materials[flow]
                q = {
                    "length": self.read(ops["re"], "length", True)[0],
                    "velocity": inlets[0]["values"]["U0in"],
                    "density": mat["density"],
                    "dynamic_viscosity": mat["dynamic_viscosity"],
                }
                values = {k: quantity_si(v, k, self.params, k) for k, v in q.items()}
                audit.update(quantities=q, declared_dimensionless=dimensionless_numbers(values))
        if heat:
            interfaces.append({"id": "ht", "type": "HeatTransferInSolidsAndFluids"})
            physics["heat_transfer"] = {"physics": "ht"}
            if flow:
                physics["heat_transfer"]["fluid_domains"] = selected
                self.case["couplings"] = [
                    {
                        "id": "nitf",
                        "type": "NonIsothermalFlow",
                        "mode": ops["couple"],
                        "source_physics": "spf",
                        "target_physics": "ht",
                        "selections": selected,
                    }
                ]
            if self.loads:
                audit["heat_load_checks"] = self.loads
        if {b["physics"] for b in self.bcs.values()} != {i["id"] for i in interfaces}:
            raise ValueError("boundary conditions must match active physics")
        self.case.update(
            problem_type="conjugate_heat_transfer" if heat and flow else "heat_transfer" if heat else "flow",
            geometry={
                "dimension": self.dim,
                "length_unit": "m",
                "features": list(self.features.values()),
                "named_selections": list(self.selectors.values()),
            },
            materials=list(self.materials.values()),
            physics=physics,
            engineering=audit,
            conditions={"boundaries": list(self.bcs.values())},
            mesh={
                "strategy": "physics_controlled",
                "global_size": {"preset": int(ops["mesh"])},
                "build": True,
            },
            study={"steps": [{"id": "stat", "type": "stationary"}]},
        )
        self.apply_controls()
        return self.case
