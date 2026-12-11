"""Optional engineering commands. Emit standard workflow nodes without launching a kernel."""

import math
import re

TOPICS = {
    "quick": """flow 2 ID | param ID=N[unit] ... | rect|block ID DOMAIN sizes [origin]
fluid ID DOMAIN rho mu [Cp k] | solid ID DOMAIN rho Cp k
laminar DOMAIN | heat | couple one_way|two_way
inlet|outlet|temp|flux ID SEL DOMAIN.SIDE value [expected_W for flux]
mesh 1..9 | steady. One per line, bare SI or parameter. Use compact for full syntax.""",
    "shapes": """holes PREFIX DOMAIN NX NY D X0 Y0 DX DY (2D pitch)
fins PREFIX BASE COUNT WIDTH HEIGHT GAP (on a 3D solid, full x length)
channels PREFIX BASE COUNT WIDTH HEIGHT RIB RHO MU CP K SPEED T_IN (3D x channels with side ribs, 0 Pa outlet)
Declare the solid material before fins/channels. Use heat + couple for channels.""",
    "streams": """stream DOMAIN left|right U T_IN P_OUT (one x-flow per fluid, automatic ports)
counterflow HOT COLD (opposed streams across a solid partition)
Use heat and couple one_way|two_way. For single turbulent flow replace laminar by rans DOMAIN sa.""",
    "thermal": """phasefield FIRST SECOND SIGMA EPSILON (two adjoining fluid regions, N/m and length, replaces laminar)
Use heat + couple two_way, transient and inlet/outlet. Phase initialization follows the two domains.
pcm SOLID T_MELT DELTA_T LATENT_J_PER_KG (stationary material, apparent heat capacity, requires transient)
initial T_K (uniform initial temperature for heat).""",
    "grid": """size SELECTION MAX_LENGTH
layers BOUNDARY COUNT FIRST_HEIGHT GROWTH
Add to mesh PRESET. Local controls switch to user mesh with free triangles or tetrahedra.""",
    "numerics": """transient START OUTPUT_INTERVAL END (seconds, replaces steady)
bdf MAX_STEP_SECONDS
solver fully_coupled|segregated REL_TOL MAX_ITERATIONS
group ID VAR1,VAR2,... (explicit native dependent-variable names, at least two disjoint groups for segregated)
stop ID EXPRESSION lt|gt THRESHOLD (transient global expression without spaces)""",
}

ARITY = {
    "holes": 9,
    "fins": 6,
    "channels": 12,
    "stream": 5,
    "counterflow": 2,
    "rans": 2,
    "phasefield": 4,
    "pcm": 4,
    "initial": 1,
    "size": 2,
    "layers": 4,
    "transient": 3,
    "bdf": 1,
    "solver": 3,
    "group": 2,
    "stop": 4,
}


def count(text, maximum=256):
    if not re.fullmatch(r"[1-9]\d*", text) or int(text) > maximum:
        raise ValueError(f"expected an integer in 1..{maximum}")
    return int(text)


def scalar(text, positive=True):
    value = float(text)
    if not math.isfinite(value) or (positive and value <= 0):
        raise ValueError("expected a finite positive scalar")
    return value


def metres(value):
    return f"{value:.15g}[m]"


def contact(a, b, axis):
    _, lo, hi = a
    _, start, end = b
    return (
        math.isclose(hi[axis], start[axis], abs_tol=1e-14) or math.isclose(end[axis], lo[axis], abs_tol=1e-14)
    ) and all(min(hi[i], end[i]) - max(lo[i], start[i]) > 1e-14 for i in range(len(lo)) if i != axis)


class Controls:
    def control(self, op, args):
        if len(args) != ARITY[op]:
            raise ValueError(f"expected {ARITY[op]} arguments")
        if op == "holes":
            prefix, dom, nx, ny, d, *locations = args
            nx, ny = count(nx), count(ny)
            if nx * ny > 256:
                raise ValueError("use at most 256 holes per array")
            x, y, dx, dy = [self.read(v, "length")[1] for v in locations]
            for j in range(ny):
                for i in range(nx):
                    tag = prefix + str(j * nx + i + 1)
                    self.add(
                        "hole",
                        [tag + "circle", tag + "cut", dom, tag, d, metres(x + i * dx), metres(y + j * dy)],
                    )
        elif op in ("fins", "channels"):
            self.ribs(*args)
        elif op == "stream":
            domain, side, speed, temp, pressure = args
            if domain in self.streams or side not in ("left", "right"):
                raise ValueError("unique stream domain and left/right inlet required")
            other = "right" if side == "left" else "left"
            for kind, suffix, wall, val in [
                ("inlet", "In", side, speed),
                ("outlet", "Out", other, pressure),
                ("temp", "In", side, temp),
            ]:
                self.boundary(kind, kind + domain, domain + suffix, domain + "." + wall, val)
            self.streams[domain] = {
                "id": domain,
                "domains": [domain],
                "inlets": [domain + "In"],
                "outlets": [domain + "Out"],
                "direction": "+x" if side == "left" else "-x",
            }
        elif op in ("size", "layers", "group", "stop"):
            self.more.setdefault(op, []).append(args)
        else:
            if op in self.more:
                raise ValueError("duplicate control")
            self.more[op] = args

    def ribs(self, prefix, base, n, w, h, gap, *fluid):
        if self.dim != 3 or base not in self.materials or "dynamic_viscosity" in self.materials[base]:
            raise ValueError("declare a solid block and material first")
        _, low, high = self.domains[base]
        n = count(n, 128)
        width, height, separation = [self.read(v, "length", True)[1] for v in (w, h, gap)]
        span = n * width + (n + 1 if fluid else n - 1) * separation
        if span > high[1] - low[1] + 1e-14:
            raise ValueError("array wider than base")
        y = (high[1] + low[1] - span) / 2
        for i in range(2 * n + 1 if fluid else 2 * n - 1):
            channel = bool(fluid and i % 2)
            thickness = width if i % 2 == int(bool(fluid)) else separation
            if fluid or i % 2 == 0:
                name = prefix + ("ch" if channel else "fin") + str(i // 2 + 1)
                self.add(
                    "block",
                    [
                        name + "Block",
                        name,
                        *map(metres, (high[0] - low[0], thickness, height, low[0], y, high[2])),
                    ],
                )
                if channel:
                    self.add("fluid", [name + "Mat", name, *fluid[:4]])
                    self.control("stream", [name, "left", *fluid[4:], "0"])
                else:
                    self.materials[base]["selections"].append(name)
                    self.rib_domains.add(name)
            y += thickness

    def flow_domains(self, fluids):
        modes = [
            x
            for x in ("laminar", "rans", "phasefield", "stream")
            if x in self.ops or x in self.more or (x == "stream" and self.streams)
        ]
        if len(modes) > 1:
            raise ValueError("choose a single flow formulation")
        if self.streams:
            required = list(self.streams)
            if "heat" not in self.ops:
                raise ValueError("stream requires heat")
            if sum(b["physics"] == "spf" for b in self.bcs.values()) != 2 * len(required):
                raise ValueError("stream defines both ports, remove extra flow BCs")
            for i, a in enumerate(required):
                for b in required[i + 1 :]:
                    if any(contact(self.domains[a], self.domains[b], axis) for axis in range(self.dim)):
                        raise ValueError("independent streams cannot share an open interface")
        elif "phasefield" in self.more:
            required = self.more["phasefield"][:2]
            if self.ops.get("couple") != "two_way" or "transient" not in self.more or "heat" not in self.ops:
                raise ValueError("phasefield requires heat, couple two_way and transient")
            if any(name not in self.domains for name in required) or not any(
                contact(self.domains[required[0]], self.domains[required[1]], a) for a in range(self.dim)
            ):
                raise ValueError("initial phase regions must share a face")
        elif "rans" in self.more:
            dom, model = self.more["rans"]
            if model != "sa":
                raise ValueError("supported RANS command: rans DOMAIN sa")
            required = [dom]
        else:
            required = [self.ops["laminar"]] if "laminar" in self.ops else []
        if sorted(fluids) != sorted(required):
            raise ValueError("flow formulation must match all fluid domains")
        if "re" in self.ops and len(required) != 1:
            raise ValueError("Re needs one fluid")
        if "counterflow" in self.more:
            hot, cold = self.more["counterflow"]
            if (
                len(required) != 2
                or set(self.streams) != {hot, cold}
                or self.streams[hot]["direction"] == self.streams[cold]["direction"]
            ):
                raise ValueError("counterflow requires exactly two opposing streams")
            if not any(
                all(contact(self.domains[plate], self.domains[d], axis) for d in (hot, cold))
                and (self.domains[hot][1][axis] - self.domains[plate][1][axis])
                * (self.domains[cold][1][axis] - self.domains[plate][1][axis])
                < 0
                for plate in self.domains.keys() - set(required)
                for axis in range(1, self.dim)
            ):
                raise ValueError("counterflow needs a shared solid partition")
            temps = [self.read(self.bcs["temp" + d]["values"]["T0"], "temperature")[1] for d in (hot, cold)]
            if temps[0] <= temps[1]:
                raise ValueError("hot inlet must be warmer than cold inlet")
        return required

    def apply_controls(self):
        c, m = self.case, self.more
        physics = c["physics"]
        if self.streams:
            physics["flow"].update(
                stream_groups=list(self.streams.values()),
                direction_mode="opposed_streams" if "counterflow" in m else "user_defined",
            )
        if "rans" in m:
            physics["interfaces"][0]["type"] = "TurbulentFlowSpalartAllmaras"
            physics["flow"].update(regime="RANS", turbulence_model="Spalart-Allmaras")
        transient = "transient" in m
        if transient:
            start, step, end = [scalar(x, False) for x in m["transient"]]
            if (
                start < 0
                or step <= 0
                or end <= start
                or not math.isfinite((end - start) / step)
                or not math.isclose((end - start) / step, round((end - start) / step), rel_tol=1e-10)
            ):
                raise ValueError("require 0 <= start < end and positive output interval dividing span")
            c["study"] = {
                "steps": [{"id": "time", "type": "time_dependent", "tlist": f"range({start},{step},{end})"}],
                "time": {"unit": "s"},
            }
        self.thermal_controls(c, m, physics, transient)
        self.mesh_controls(c, m)
        self.solver_controls(c, m, transient)

    def thermal_controls(self, c, m, physics, transient):
        if "initial" in m:
            if "heat_transfer" not in physics or not transient:
                raise ValueError("initial needs transient heat")
            c["conditions"]["initial_values"] = [
                {
                    "id": "init1",
                    "physics": "ht",
                    "values": {"Tinit": self.read(m["initial"][0], "temperature", True)[0]},
                }
            ]
        if "phasefield" in m:
            a, b, sigma, epsilon = m["phasefield"]
            for d in (a, b):
                self.materials[d].pop("selections")
                self.materials[d]["scope"] = "global"
            c.pop("couplings")
            physics["two_phase"] = {
                "method": "phase_field",
                "flow_physics": "spf",
                "heat_physics": "ht",
                "fluid_selection": [a, b],
                "phase1_material": self.materials[a]["id"],
                "phase2_material": self.materials[b]["id"],
                "phase1_initial_selection": a,
                "phase2_initial_selection": b,
                "surface_tension": self.read(sigma, "surface_tension", True)[0],
                "interface_thickness": self.read(epsilon, "length", True)[0],
            }
            steps = c["study"]["steps"]
            steps[0]["depends_on"] = ["initphase"]
            steps.insert(0, {"id": "initphase", "type": "phase_initialization"})
        if "pcm" in m:
            dom, tm, dt, latent = m["pcm"]
            if "initial" not in m or dom not in self.materials or "dynamic_viscosity" in self.materials[dom]:
                raise ValueError("PCM requires transient solid heat and initial temperature")
            row = self.materials[dom]
            melt = self.read(tm, "temperature", True)[0]
            width = self.read(dt, "temperature", True)[0]
            energy = scalar(latent)
            row["heat_capacity"] = (
                f"({row['heat_capacity']})+if(abs(T-({melt}))<({width})/2,{energy}[J/kg]/({width}),0[J/(kg*K)])"
            )

    def mesh_controls(self, c, m):
        if "size" in m or "layers" in m:
            mesh = c["mesh"]
            mesh.update(
                strategy="user_controlled",
                elements=[{"id": "free1", "type": "FreeTri" if self.dim == 2 else "FreeTet"}],
            )
            for sel, maximum in m.get("size", []):
                if sel not in self.selectors:
                    raise ValueError("unknown size selection")
                mesh.setdefault("local_sizes", []).append(
                    {"id": "size_" + sel, "selection": sel, "maximum": self.read(maximum, "length", True)[0]}
                )
            for sel, n, first, ratio in m.get("layers", []):
                if (
                    sel not in self.selectors
                    or self.selectors[sel]["entity_dimension"] != self.dim - 1
                    or scalar(ratio) < 1
                ):
                    raise ValueError("layers needs a boundary and growth >=1")
                mesh.setdefault("boundary_layers", []).append(
                    {
                        "id": "bl_" + sel,
                        "selection": sel,
                        "layer_count": count(n),
                        "first_layer_thickness": self.read(first, "length", True)[0],
                        "stretching": float(ratio),
                    }
                )

    @staticmethod
    def solver_controls(c, m, transient):
        if "solver" in m:
            strategy, tol, iterations = m["solver"]
            if strategy not in ("fully_coupled", "segregated") or scalar(tol) >= 1:
                raise ValueError("invalid solver or tolerance")
            groups = []
            seen = set()
            for tag, names in m.get("group", []):
                variables = names.split(",")
                for name in variables:
                    if not re.fullmatch(r"[a-zA-Z_]\w*(?:\.\w+)*", name) or name in seen:
                        raise ValueError("invalid or repeated variable")
                    seen.add(name)
                groups.append({"id": tag, "variables": variables})
            if (strategy == "segregated" and len(groups) < 2) or (strategy == "fully_coupled" and groups):
                raise ValueError("segregated requires >=2 groups; fully_coupled takes none")
            c["solver"] = {
                "configuration": "auto",
                "study_step": "time" if transient else "stat",
                "relative_tolerance": float(tol),
                "nonlinear": {"maximum_iterations": count(iterations, 100000)},
                "coupling": {"strategy": strategy, "groups": groups},
            }
        elif "group" in m:
            raise ValueError("group requires solver segregated")
        if "bdf" in m or "stop" in m:
            if not transient:
                raise ValueError("bdf and stop need transient")
            if "bdf" in m:
                c.setdefault("solver", {"study_step": "time"})["time_stepping"] = {
                    "method": "bdf",
                    "maximum_step": f"{scalar(m['bdf'][0])}[s]",
                }
            for tag, expression, op, value in m.get("stop", []):
                if op not in ("lt", "gt"):
                    raise ValueError("stop comparison: lt or gt")
                c.setdefault("convergence", {"monitors": []})["monitors"].append(
                    {
                        "id": tag,
                        "expression": expression,
                        "criterion": "less_than" if op == "lt" else "greater_than",
                        "threshold": value,
                        "required": True,
                    }
                )
