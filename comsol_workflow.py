"""COMSOL 6.3 流热建模空脚本。填写 CASE 或传入相同结构的 JSON。

    python comsol_workflow.py --blank
    python comsol_workflow.py --input case.json --check
    python comsol_workflow.py --input case.json --output calculation_input.json

    python comsol_workflow.py --input case.json --build --output model.mph
    python comsol_workflow.py --input case.json --solve --output solved.mph

只有 --build 或 --solve 会加载 MPh 并连接 COMSOL。--build 执行几何与网格
操作，配置研究及求解器并保存无解 MPH。求解需要 --solve 与 execution.mode=solve。
options 中的 API 属性使用 COMSOL 6.3 的实际属性名。各配置行可以留空。
单向、换向和对向流的实际边界由 conditions.boundaries 声明。换向可用
带符号和时间依赖的表达式，也可以在各 study.steps 中启用不同的边界。
两相流使用互不相溶的相场模型及非等温传热。相变需要显式给出物理节点与模型参数。
"""

import argparse
import asyncio
import hashlib
import json
import math
import re
import shutil
import sys
import tempfile
from graphlib import CycleError, TopologicalSorter
from pathlib import Path


CONTRACT = "comsol-flow-heat-input-v1"
SCHEMA_REVISION = "2026-12-11.2"
ROOT = Path(__file__).resolve().parent
PROBLEM_TYPES = ("flow", "heat_transfer", "conjugate_heat_transfer")

# None 表示留空。带 id 的列表可复制空行来填写多个对象。
# 参数量用 {"value": ..., "unit": ..., "source": ...}，或者用明确的
# COMSOL 表达式引用参数。使用 options 登记已核对的版本专用设置。
CASE = {
    "case_id": None,
    "problem_type": None,
    "request": None,
    "execution": {
        "mode": None,  # input_only / build_only / solve
        "comsol_version": None,
        "required_modules": [],
        "output_name": None,
        "cores": None,
        "mph_session": None,  # platform-dependent / stand-alone / client-server
        "solve_studies": [],
    },
    "engineering": {
        "quantities": {},  # 例如 length, velocity, density, dynamic_viscosity，带单位或引用参数
        "declared_dimensionless": {},  # 例如 {"Re": 100}
        "assumptions": {
            "flow_domain": None,  # internal / external / enclosed / porous
            "characteristic_geometry": None,  # 例如 cylinder
            "buoyancy_significant": None,
        },
        "velocity_bindings": [
            {"id": None, "boundary": None, "property": None, "quantity": None, "comparison": None},
        ],
        "heat_load_checks": [
            {"id": None, "boundary": None, "selection": None, "area": None,
             "flux_property": None, "expected_power": None, "uniform_flux": None},
        ],
        "study_binding_checks": [
            {"id": None, "target": None, "role": None, "expected_source": None},
        ],
        "phase_change": None,  # none / evaporation / condensation / boiling / cavitation / user_defined
        "rules_reviewed": [],
    },
    "parameters": [
        {
            "id": None, "value": None, "unit": None, "expression": None,
            "source": None, "description": None, "scope": None,
        },
    ],
    "functions": [
        {
            "id": None, "kind": None, "arguments": [], "expression": None,
            "table_asset": None, "argument_units": [], "output_unit": None,
            "interpolation": None, "extrapolation": None, "options": {},
        },
    ],
    "geometry": {
        "dimension": None,
        "coordinate_system": None,  # planar / axisymmetric / cartesian_3d
        "length_unit": None,
        "component_id": None,
        "geometry_id": None,
        "representation": None,  # primitives / cad / base_model / mixed
        "assets": [
            {
                "id": None, "path": None, "sha256": None, "kind": None, "component": None,
                "selection_mapping": {}, "options": {},
            },
        ],
        "features": [
            {
                "id": None, "operation": None, "component": None,
                "depends_on": [], "inputs": [], "input_selections": {}, "parameters": {}, "options": {},
            },
        ],
        "finalization": {"method": None, "tolerance": None, "options": {}},
        "named_selections": [
            {
                "id": None, "component": None, "entity_dimension": None,
                "role": None, "source_feature": None, "criteria": {},
                "selection_dependencies": [], "expected_measure": None,
            },
        ],
        "pairs": [
            {"id": None, "kind": None, "source": None, "destination": None},
        ],
    },
    "materials": [
        {
            "id": None, "name": None, "variant": None, "scope": None, "selections": [],
            "density": None, "dynamic_viscosity": None, "heat_capacity": None,
            "thermal_conductivity": None, "thermal_expansion": None,
            "emissivity": None, "equation_of_state": None,
            "reference_temperature": None, "reference_pressure": None,
            "property_dependencies": {}, "options": {},
        },
    ],
    "physics": {
        "interfaces": [
            {
                "id": None, "type": None, "component": None, "selections": [],
                "variables": [], "fields": {}, "discretization": {}, "stabilization": {},
                "reference_values": {}, "options": {}, "property_groups": {},
                "features": [],
            },
        ],
        "flow": {
            "physics": None,
            "direction_mode": None,  # one_way / reversing / opposed_streams / user_defined
            "regime": None,  # laminar / RANS / LES, etc.
            "compressibility": None,
            "turbulence_model": None,
            "turbulence_wall_treatment": None,
            "rheology": None,
            "gravity": None,
            "pressure_reference": None,
            "buoyancy_model": None,
            "porous_media": [],
            "rotating_domains": [],
            "stream_groups": [
                {
                    "id": None, "domains": [], "inlets": [], "outlets": [],
                    "direction": None, "boundary_roles_by_case": {},
                    "switching_condition": None, "backflow_settings": {},
                },
            ],
            "options": {},
        },
        "heat_transfer": {
            "physics": None,
            "solid_domains": [],
            "fluid_domains": [],
            "porous_domains": [],
            "reference_temperature": None,
            "thermal_contact_pairs": [],
            "thin_layers": [],
            "radiation": {},
            "phase_change": {},
            "options": {},
        },
        "two_phase": {
            "method": None,  # phase_field
            "flow_physics": None,
            "heat_physics": None,
            "phase_field_id": None,
            "coupling_id": None,
            "heat_coupling_id": None,
            "mixture_id": None,
            "fluid_selection": None,
            "phase1_material": None,
            "phase2_material": None,
            "phase1_initial_selection": None,
            "phase2_initial_selection": None,
            "surface_tension": None,
            "interface_thickness": None,
            "mobility": None,
            "wetted_walls": [
                {"id": None, "selection": None, "contact_angle": None, "options": {}},
            ],
            "phase_boundaries": [],
            "options": {},
        },
    },
    "conditions": {
        "initial_values": [
            {
                "id": None, "physics": None, "selection": None,
                "values": {}, "source_binding": None, "dimension": None, "type": None,
            },
        ],
        "boundaries": [
            {
                "id": None, "physics": None, "type": None, "selection": None,
                "operating_cases": [], "values": {}, "backflow": {},
                "frame": None, "options": {}, "dimension": None,
            },
        ],
        "domain_sources": [
            {"id": None, "physics": None, "selection": None, "type": None, "values": {},
             "dimension": None, "options": {}},
        ],
        "interface_conditions": [
            {
                "id": None, "physics": None, "pair": None, "type": None,
                "values": {}, "options": {}, "dimension": None,
            },
        ],
    },
    "couplings": [
        {
            "id": None, "type": None, "mode": None,  # one_way / two_way
            "source_physics": None, "target_physics": None, "selections": [],
            "exchanged_fields": [], "update_order": [], "dimension": None,
            "heat_feature": None, "velocity_source": None, "options": {},
        },
    ],
    "mesh": {
        "id": None,
        "build": None,  # False 只创建网格序列，留空时按建模模式生成网格
        "strategy": None,  # physics_controlled / user_controlled / imported
        "import_asset": None,
        "global_size": {
            "preset": None, "maximum": None, "minimum": None,
            "growth_rate": None, "curvature_factor": None,
            "narrow_region_resolution": None,
        },
        "local_sizes": [
            {
                "id": None, "selection": None, "minimum": None, "maximum": None,
                "growth_rate": None, "options": {},
            },
        ],
        "boundary_layers": [
            {
                "id": None, "selection": None, "layer_count": None,
                "first_layer_thickness": None, "total_thickness": None,
                "stretching": None, "target_y_plus": None, "options": {},
            },
        ],
        "elements": [
            {
                "id": None, "type": None, "selection": None, "depends_on": [],
                "source_selection": None, "destination_selection": None,
                "distribution": None, "options": {}, "dimension": None, "children": [],
            },
        ],
        "refinement": {"strategy": None, "levels": [], "target": None, "options": {}},
        "quality_checks": {
            "minimum_quality": None, "maximum_aspect_ratio": None, "measure": None,
        },
    },
    "study": {
        "id": None,
        "operating_cases": [
            {
                "id": None, "parameters": {}, "active_boundaries": [],
                "active_physics": [], "initial_state": None, "notes": None,
            },
        ],
        "steps": [
            {
                "id": None, "type": None, "study_id": None, "operating_case": None,
                "active_physics": [], "active_couplings": [], "depends_on": [],
                "initial_solution": None, "mesh": None, "active_boundaries": [],
                "tlist": None, "options": {},
            },
        ],
        "solution_bindings": [
            {
                "id": None, "target_study": None, "target_field": None,
                "source_kind": None, "source": None, "source_field": None,
                "role": None, "source_time": None, "time_interpolation": None, "options": {},
            },
        ],
        "time": {
            "unit": None, "start": None, "stop": None,
            "output_times": None, "events": [],
        },
        "parameter_sweep": [
            {"id": None, "parameters": {}, "combination": None, "continuation": None},
        ],
    },
    "solver": {
        "configuration": None,  # auto / manual / existing_sequence
        "study_id": None,
        "study_step": None,
        "sequence_id": None,
        "feature_id": None,
        "nodes": [],  # 原生序列节点，或对生成节点的补充设置
        "coupling": {
            "strategy": None,  # fully_coupled / segregated
            "linear_solver": None,
            "options": {},
            "groups": [
                {
                    "id": None, "variables": [], "linear_solver": None,
                    "relative_tolerance": None, "damping": None,
                    "maximum_iterations": None, "options": {},
                },
            ],
        },
        "linear_solvers": [
            {
                "id": None, "type": None, "algorithm": None,  # direct or iterative
                "preconditioner": None, "relative_tolerance": None,
                "maximum_iterations": None, "restart": None, "options": {},
            },
        ],
        "nonlinear": {
            "method": None, "termination_criterion": None, "damping": None,
            "minimum_damping": None, "jacobian_update": None,
            "maximum_iterations": None, "residual_error_factor": None,
            "tolerance_factor": None, "line_search": None,
        },
        "time_stepping": {
            "method": None, "step_control": None, "initial_step": None,
            "minimum_step": None, "maximum_step": None, "fixed_step": None,
            "minimum_order": None, "maximum_order": None,
            "consistent_initialization": None, "options": {},
        },
        "relative_tolerance": None,
        "absolute_tolerance": None,
        "absolute_tolerance_by_variable": {},
        "variable_scaling": {},
        "pseudo_time_stepping": {},
        "continuation": {},
        "storage": {},
        "per_step_overrides": [
            {"id": None, "settings": {}},
        ],
        "options": {},
    },
    "convergence": {
        "monitors": [
            {
                "id": None, "expression": None, "selection": None, "unit": None,
                "criterion": None, "threshold": None, "window": None,
                "required": None, "options": {},
            },
        ],
        "stopping_policy": None,
        "on_failure": None,
    },
    "results": {
        "requested_quantities": [],
        "datasets": [],
        "probes": [],
        "exports": [],
    },
    "execution_graph": [
        {
            "id": None, "operation": None, "stage": None, "depends_on": [],
            "arguments": {},
        },
    ],
}

STAGE_DEPENDENCIES = {
    "parameters": (),
    "functions": ("parameters",),
    "geometry": ("parameters", "functions"),
    "materials": ("parameters", "functions", "geometry"),
    "physics": ("geometry", "materials"),
    "conditions": ("parameters", "functions", "geometry", "physics"),
    "couplings": ("physics", "conditions"),
    "mesh": ("geometry", "physics", "conditions"),
    "study": ("physics", "conditions", "couplings", "mesh"),
    "solver": ("study",),
    "convergence": ("study", "solver"),
    "results": ("study",),
}


def compact(value, path="case"):
    """Drop unset mapping fields and blank object rows, preserving array positions."""
    if isinstance(value, dict):
        result = {}
        for key, entry in value.items():
            if not isinstance(key, str) or not key.strip():
                raise ValueError(f"{path}: 字段名须为非空字符串。")
            item = compact(entry, f"{path}.{key}")
            if item is not None:
                result[key] = item
        return result or None
    if isinstance(value, (list, tuple)):
        result = []
        for index, entry in enumerate(value):
            item = compact(entry, f"{path}[{index}]")
            if item is None:
                if isinstance(entry, dict):
                    continue  # Blank template row, not a coordinate or other array slot.
                raise ValueError(f"{path}[{index}]: 数组元素未填写。")
            result.append(item)
        return result or None
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"{path}: 数值须有限。")
    return value


def validate_shape(value, template, path):
    """Check section and repeatable row structures against the blank form."""
    if isinstance(template, dict):
        if not isinstance(value, dict):
            raise ValueError(f"{path}: 需要填写对象。")
        if not template:  # An explicit open map, such as options or parameters.
            return
        for key, entry in value.items():
            if key not in template:
                raise ValueError(f"{path}.{key}: 未知字段。")
            validate_shape(entry, template[key], f"{path}.{key}")
    elif isinstance(template, list):
        if not isinstance(value, (list, tuple)):
            raise ValueError(f"{path}: 需要填写列表。")
        if template:
            for index, entry in enumerate(value):
                if not isinstance(entry, dict):
                    raise ValueError(f"{path}[{index}]: 需要填写对象。")
                if not isinstance(entry.get("id"), str) or not entry["id"].strip():
                    raise ValueError(f"{path}[{index}].id: 已填写的记录需要 ID。")
                validate_shape(entry, template[0], f"{path}[{index}]")
            ids = [entry["id"] for entry in value]
            if len(ids) != len(set(ids)):
                raise ValueError(f"{path}: ID 重复。")


def topological_order(rows, path):
    """Return order for declared nodes, rejecting broken links and cycles."""
    graph = {row["id"]: tuple(row.get("depends_on", ())) for row in rows}
    for name, deps in graph.items():
        if any(not isinstance(dependency, str) for dependency in deps):
            raise ValueError(f"{path}.{name}.depends_on: 前置节点须使用字符串 ID。")
        missing = set(deps).difference(graph)
        if missing:
            raise ValueError(f"{path}.{name}: 找不到前置节点 {', '.join(sorted(missing))}。")
    try:
        return list(TopologicalSorter(graph).static_order())
    except CycleError as error:
        cycle = " → ".join(error.args[1])
        raise ValueError(f"{path}: 执行依赖循环 {cycle}。") from error


def require_references(values, allowed, path):
    for value in values:
        if not isinstance(value, str) or value not in allowed:
            raise ValueError(f"{path}: 找不到引用 {value!r}。")


def validate_references(case):
    geometry = case.get("geometry", {})
    physics = case.get("physics", {})
    conditions = case.get("conditions", {})
    study = case.get("study", {})
    selections = {row["id"] for row in geometry.get("named_selections", [])}
    for asset in geometry.get("assets", []):
        selections.update(asset.get("selection_mapping", {}))
    interfaces = {row["id"] for row in physics.get("interfaces", [])}
    if physics.get("two_phase"):
        interfaces.add(physics["two_phase"].get("phase_field_id", "pf"))
    cases = {row["id"] for row in study.get("operating_cases", [])}
    studies = {row["id"] for row in study.get("steps", [])}
    for section, rows in conditions.items():
        for row in rows:
            path = f"conditions.{section}.{row['id']}"
            if "selection" in row:
                require_references([row["selection"]], selections, f"{path}.selection")
            if "physics" in row:
                require_references([row["physics"]], interfaces, f"{path}.physics")
    mesh = case.get("mesh", {})
    for section in ("local_sizes", "boundary_layers", "elements"):
        for row in mesh.get(section, []):
            for field in ("selection", "source_selection", "destination_selection"):
                if field in row:
                    require_references([row[field]], selections, f"mesh.{section}.{row['id']}.{field}")
    for group in physics.get("flow", {}).get("stream_groups", []):
        for field in ("inlets", "outlets", "domains"):
            require_references(group.get(field, []), selections, f"stream_groups.{group['id']}.{field}")
    for step in study.get("steps", []):
        require_references(step.get("active_physics", []), interfaces, f"study.steps.{step['id']}")
        if "operating_case" in step:
            require_references([step["operating_case"]], cases, f"study.steps.{step['id']}.operating_case")
    for binding in study.get("solution_bindings", []):
        if "target_study" in binding:
            require_references([binding["target_study"]], studies, f"study.solution_bindings.{binding['id']}")
        if binding.get("source_kind") == "study_step" and "source" in binding:
            require_references([binding["source"]], studies, f"study.solution_bindings.{binding['id']}.source")
    solver = case.get("solver", {})
    if "study_step" in solver:
        require_references([solver["study_step"]], studies, "solver.study_step")


class WorkflowViolation(ValueError):
    def __init__(self, code, field, message, **values):
        super().__init__(f"{field}: {message}")
        self.detail = {"code": code, "field": field, "message": message, **values}


UNITS = {
    "length": {"m": 1, "cm": 1e-2, "mm": 1e-3, "um": 1e-6, "nm": 1e-9},
    "velocity": {"m/s": 1, "cm/s": 1e-2, "mm/s": 1e-3, "km/h": 1 / 3.6},
    "sound_speed": {"m/s": 1, "km/s": 1e3},
    "density": {"kg/m^3": 1, "kg/m3": 1, "g/cm^3": 1e3, "g/cm3": 1e3},
    "dynamic_viscosity": {"Pa*s": 1, "Pa.s": 1, "mPa*s": 1e-3, "cP": 1e-3},
    "heat_capacity": {"J/(kg*K)": 1, "J/kg/K": 1, "kJ/(kg*K)": 1e3, "kJ/kg/K": 1e3},
    "thermal_conductivity": {"W/(m*K)": 1, "W/m/K": 1},
    "gravity": {"m/s^2": 1, "m/s2": 1},
    "expansion_coefficient": {"1/K": 1, "K^-1": 1},
    "temperature_difference": {"K": 1, "degC": 1, "°C": 1},
    "surface_tension": {"N/m": 1, "mN/m": 1e-3},
    "density_difference": {"kg/m^3": 1, "kg/m3": 1, "g/cm^3": 1e3},
    "area": {"m^2": 1, "m2": 1, "cm^2": 1e-4, "cm2": 1e-4, "mm^2": 1e-6, "mm2": 1e-6},
    "heat_flux": {"W/m^2": 1, "W/m2": 1, "W/cm^2": 1e4, "W/cm2": 1e4, "kW/m^2": 1e3},
    "power": {"W": 1, "mW": 1e-3, "kW": 1e3},
}


def quantity_si(value, kind, parameters, path, seen=(), assume_si=False):
    """Resolve a literal or a single parameter reference, never evaluate a formula."""
    if isinstance(value, str):
        if value in parameters:
            if value in seen:
                raise WorkflowViolation("PARAMETER_CYCLE", path, "参数引用出现循环。")
            return quantity_si(parameters[value], kind, parameters, path, (*seen, value), assume_si)
        number_with_unit = re.fullmatch(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?)\s*(?:\[([^\]]+)\]|(\S.*))?", value)
        if not number_with_unit:
            return None
        value = {"value": float(number_with_unit.group(1)), "unit": number_with_unit.group(2) or number_with_unit.group(3)}
    if isinstance(value, dict):
        if "parameter" in value:
            return quantity_si(value["parameter"], kind, parameters, path, seen, assume_si)
        if "expression" in value:
            return quantity_si(value["expression"], kind, parameters, path, seen, assume_si)
        unit, number = value.get("unit"), value.get("value")
    else:
        unit, number = None, value
    if type(number) not in (int, float) or not math.isfinite(number):
        if number is None:
            return None
        raise WorkflowViolation("INVALID_QUANTITY", path, "需要有限数值或具名参数。")
    if not unit and assume_si:
        return float(number)
    key = str(unit).replace(" ", "").replace("μ", "u").replace("µ", "u").replace("²", "^2").replace("³", "^3").replace("·", "*")
    if key not in UNITS[kind]:
        raise WorkflowViolation("UNSUPPORTED_UNIT", path, f"该量的单位无法归一化 | {unit}", quantity=kind)
    return number * UNITS[kind][key]


def dimensionless_numbers(values):
    out = {}
    u = abs(values.get("velocity", 0))
    d = values.get("length")
    rho = values.get("density")
    mu = values.get("dynamic_viscosity")
    cp = values.get("heat_capacity")
    k = values.get("thermal_conductivity")
    a = values.get("sound_speed")
    sigma = values.get("surface_tension")
    g = abs(values.get("gravity", 0))
    beta = values.get("expansion_coefficient")
    delta_t = abs(values.get("temperature_difference", 0))
    if "velocity" in values and d and rho and mu:
        out["Re"] = rho * u * d / mu
    if mu and cp and k:
        out["Pr"] = mu * cp / k
    if "Re" in out and "Pr" in out:
        out["Pe"] = out["Re"] * out["Pr"]
    if d and rho and mu and beta is not None and "gravity" in values and "temperature_difference" in values:
        out["Gr"] = g * abs(beta) * delta_t * d**3 / (mu / rho)**2
        if "Pr" in out:
            out["Ra"] = out["Gr"] * out["Pr"]
        if out.get("Re"):
            out["Ri"] = out["Gr"] / out["Re"]**2
    if "velocity" in values and a:
        out["Ma"] = u / a
    if sigma and "velocity" in values:
        if mu:
            out["Ca"] = mu * u / sigma
        if rho and d:
            out["We"] = rho * u**2 * d / sigma
    if sigma and d and "gravity" in values and "density_difference" in values:
        out["Bo"] = abs(values["density_difference"]) * g * d**2 / sigma
    return out


def compare_check(code, field, expected, actual, checked, pending, rel_tol=1e-6):
    if actual is None or expected is None:
        pending.append({"code": "UNRESOLVED_EXPRESSION", "field": field})
        return
    if not math.isclose(expected, actual, rel_tol=rel_tol, abs_tol=1e-10):
        raise WorkflowViolation(code, field, "声明和计算值不一致。", expected=expected, actual=actual)
    checked.append({"code": code, "field": field, "expected": expected, "actual": actual})


def audit_boundary_values(case, engineering, values, parameters, checked, pending):
    boundaries = {row["id"]: row for row in case.get("conditions", {}).get("boundaries", [])}
    rules = engineering.get("velocity_bindings", [])
    flow = case.get("physics", {}).get("flow", {})
    if not rules and "velocity" in values and flow.get("direction_mode") == "one_way":
        prescribed = [row for row in boundaries.values()
                      if row.get("type") == "InletBoundary" and "U0in" in row.get("values", {})
                      and row["values"].get("BoundaryCondition", "Velocity") == "Velocity"]
        if len(prescribed) == 1:
            rules = [{"id": prescribed[0]["id"], "boundary": prescribed[0]["id"], "comparison": "magnitude"}]
    for rule in rules:
        path = f"engineering.velocity_bindings.{rule['id']}"
        boundary = boundaries.get(rule.get("boundary"))
        prop = rule.get("property", "U0in")
        if boundary is None or prop not in boundary.get("values", {}):
            raise WorkflowViolation("BOUNDARY_VALUE_MISSING", path, "找不到用于核对的边界字段。")
        reference = rule.get("quantity", "velocity")
        if reference != "velocity":
            raise WorkflowViolation("UNKNOWN_QUANTITY", path, "速度绑定需引用 engineering.quantities.velocity。")
        expected = values.get(reference)
        actual = quantity_si(boundary["values"][prop], "velocity", parameters, path, assume_si=True)
        if rule.get("comparison") == "magnitude" and expected is not None and actual is not None:
            expected, actual = abs(expected), abs(actual)
        compare_check("VELOCITY_CONFLICT", path, expected, actual, checked, pending)
    for rule in engineering.get("heat_load_checks", []):
        path = f"engineering.heat_load_checks.{rule['id']}"
        boundary = boundaries.get(rule.get("boundary"))
        if not boundary or boundary.get("selection") != rule.get("selection"):
            raise WorkflowViolation("THERMAL_SELECTION_MISMATCH", path, "受热区与冻结规格不符。",
                                    expected=rule.get("selection"), actual=(boundary or {}).get("selection"))
        if rule.get("uniform_flux") is not True:
            pending.append({"code": "INTEGRATION_NEEDED", "field": path})
            continue
        area = quantity_si(rule.get("area"), "area", parameters, path)
        flux = quantity_si(boundary.get("values", {}).get(rule.get("flux_property", "q0_input")),
                           "heat_flux", parameters, path, assume_si=True)
        power = quantity_si(rule.get("expected_power"), "power", parameters, path)
        actual = flux * area if area is not None and flux is not None else None
        compare_check("HEAT_LOAD_CONFLICT", path, power, actual, checked, pending)


def audit_study_bindings(case, engineering, checked):
    bindings = case.get("study", {}).get("solution_bindings", [])
    for rule in engineering.get("study_binding_checks", []):
        field = f"engineering.study_binding_checks.{rule['id']}"
        actual = [b.get("source") for b in bindings
                  if b.get("target_study") == rule.get("target") and b.get("role") == rule.get("role")]
        if actual != [rule.get("expected_source")]:
            raise WorkflowViolation("STUDY_CASE_MISMATCH", field, "研究用途或源工况不符合确认的依赖。",
                                    expected=rule.get("expected_source"), actual=actual)
        checked.append({"code": "STUDY_CASE_MISMATCH", "field": field, "actual": actual[0]})


def recommend_rule_ids(case):
    physics = case.get("physics", {})
    flow = physics.get("flow", {})
    mode = flow.get("direction_mode")
    engineering = case.get("engineering", {})
    phase_change = engineering.get("phase_change")
    assumptions = engineering.get("assumptions", {})
    domain = assumptions.get("flow_domain")
    turbulence = str(flow.get("turbulence_model", "")).casefold()
    rules = ["delivery_modes"]
    for present, names in (
        (case.get("geometry"), ["named_selections"]),
        (flow, ["canonical_scales"]),
        (flow and domain != "enclosed", ["inlet_outlet"]),
        (flow and domain == "enclosed", ["pressure_anchor"]),
        (assumptions.get("buoyancy_significant") is True, ["gravity_buoyancy"]),
        (assumptions.get("characteristic_geometry") == "cylinder", ["bluff_body"]),
        (domain == "porous", ["porous_flow", "porous_heat"]),
        (str(flow.get("regime", "")).casefold() == "laminar" and domain == "internal", ["single_laminar"]),
        ("sst" in turbulence, ["rans_sst", "boundary_layer"]),
        (mode == "reversing", ["reversing_flow"]),
        (mode == "opposed_streams", ["counterflow"]),
        (physics.get("heat_transfer") or case.get("couplings"), ["thermal_coupling", "heat_load"]),
        (physics.get("two_phase"), ["two_phase_choice", "phase_field_heat", "phase_initialization"]),
        (phase_change in ("evaporation", "condensation"), ["evaporation_air"]),
        (phase_change in ("boiling", "cavitation"), ["boiling_cavitation"]),
        (case.get("mesh"), ["mesh_strategy"]),
        (case.get("mesh", {}).get("boundary_layers"), ["boundary_layer"]),
        (case.get("study"), ["study_stationary"]),
        (case.get("study", {}).get("solution_bindings"), ["solution_bindings"]),
        (case.get("solver", {}).get("time_stepping"), ["time_bdf"]),
    ):
        if present:
            rules.extend(names)
    return list(dict.fromkeys(rules))


DIMENSIONLESS_NAMES = ("Re", "Pr", "Pe", "Gr", "Ra", "Ri", "Ma", "Ca", "We", "Bo")


def engineering_audit(case):
    engineering = case.get("engineering", {})
    parameters = {row["id"]: row for row in case.get("parameters", [])}
    values, checked, pending = {}, [], []
    for kind, quantity in engineering.get("quantities", {}).items():
        path = f"engineering.quantities.{kind}"
        if kind not in UNITS:
            raise WorkflowViolation("UNKNOWN_QUANTITY", path, "该量没有登记单位维度。")
        value = quantity_si(quantity, kind, parameters, path)
        if value is None:
            pending.append({"code": "UNRESOLVED_EXPRESSION", "field": path})
        else:
            positive = ("length", "density", "dynamic_viscosity", "heat_capacity", "thermal_conductivity",
                        "sound_speed", "surface_tension", "area")
            if kind in positive and value <= 0:
                raise WorkflowViolation("INVALID_QUANTITY", path, "该物理量必须为正。")
            values[kind] = value
    numbers = dimensionless_numbers(values)
    for name, stated in engineering.get("declared_dimensionless", {}).items():
        if name not in DIMENSIONLESS_NAMES:
            raise WorkflowViolation("UNKNOWN_DIMENSIONLESS", f"engineering.declared_dimensionless.{name}", "未知判据。")
        if type(stated) not in (int, float):
            raise WorkflowViolation("INVALID_QUANTITY", f"engineering.declared_dimensionless.{name}", "须填写数值。")
        compare_check("DIMENSIONLESS_CONFLICT", f"engineering.declared_dimensionless.{name}",
                      stated, numbers.get(name), checked, pending, rel_tol=0.02)
    audit_boundary_values(case, engineering, values, parameters, checked, pending)
    audit_study_bindings(case, engineering, checked)
    phase_change = engineering.get("phase_change")
    if phase_change and phase_change != "none":
        phase_data = case.get("physics", {}).get("heat_transfer", {}).get("phase_change", {})
        if not phase_data.get("features"):
            pending.append({"code": "PHASE_CHANGE_CLOSURE_REQUIRED", "field": "physics.heat_transfer.phase_change",
                            "message": "需显式提供相变传质与潜热闭合及其物理节点。"})
    return {"values_si": values, "dimensionless": numbers, "passed_checks": checked, "pending_checks": pending,
            "rule_ids": recommend_rule_ids(case)}


def audit_problem_type(case, audit):
    problem_type = case.get("problem_type")
    if problem_type is None:
        return
    if problem_type not in PROBLEM_TYPES:
        raise WorkflowViolation("UNKNOWN_PROBLEM_TYPE", "problem_type", "请选择流体、传热或流热耦合。")

    physics = case.get("physics", {})
    geometry = case.get("geometry", {})
    base_model = any(asset.get("kind") == "base_model" for asset in geometry.get("assets", []))
    interfaces = {entry["id"] for entry in physics.get("interfaces", []) if entry.get("type") or base_model}
    specified_conditions = {entry.get("physics") for entries in case.get("conditions", {}).values()
                            for entry in entries if isinstance(entry.get("physics"), str)}
    sections = {
        "flow": ("flow",),
        "heat_transfer": ("heat_transfer",),
        "conjugate_heat_transfer": ("flow", "heat_transfer"),
    }[problem_type]
    pending = audit["pending_checks"]
    if not geometry.get("dimension") and not base_model:
        pending.append({"code": "GEOMETRY_DIMENSION_REQUIRED", "field": "geometry.dimension",
                        "message": "请登记几何维度，或提供已登记的基模。"})
    for section in sections:
        interface = physics.get(section, {}).get("physics")
        if not isinstance(interface, str) or interface not in interfaces:
            pending.append({"code": "PHYSICS_INTERFACE_REQUIRED", "field": f"physics.{section}.physics",
                            "message": "请绑定已登记的物理接口 ID。"})
        elif interface not in specified_conditions and not base_model:
            pending.append({"code": "PHYSICS_CONDITIONS_REQUIRED", "field": "conditions",
                            "physics": interface, "message": "请登记该接口的边界、传输条件、热源或初始状态。"})
    if problem_type == "conjugate_heat_transfer":
        flow_id = physics.get("flow", {}).get("physics")
        heat_id = physics.get("heat_transfer", {}).get("physics")
        if flow_id and heat_id and flow_id == heat_id:
            raise WorkflowViolation("COUPLING_INTERFACE_CONFLICT", "physics", "流体和传热须绑定各自的物理接口。")
        coupled = any(link.get("source_physics") == flow_id and link.get("target_physics") == heat_id
                      for link in case.get("couplings", [])) if flow_id and heat_id else False
        two_phase = physics.get("two_phase", {})
        coupled = coupled or (flow_id and heat_id and (two_phase.get("flow_physics"), two_phase.get("heat_physics"))
                              == (flow_id, heat_id))
        if not coupled:
            pending.append({"code": "COUPLING_REQUIRED", "field": "couplings",
                            "message": "请说明流体和传热接口的耦合方式，或登记对应的两相流热耦合。"})


def prepare_input(raw):
    """Create an offline, versioned input package without starting a solver."""
    if not isinstance(raw, dict):
        raise ValueError("输入顶层须为 JSON 对象。")
    case = compact(raw) or {}
    validate_shape(case, CASE, "case")
    if not case:
        return {"contract": CONTRACT, "status": "blank_template", "case": {}}
    case_id = case.get("case_id")
    if not isinstance(case_id, str):
        raise ValueError("case_id: 已填写的案例需要一个 ID。")
    mode = case.get("execution", {}).get("mode")
    if mode not in ("input_only", "build_only", "solve"):
        raise ValueError("execution.mode: 请选择 input_only、build_only 或 solve。")
    if mode == "solve" and not case.get("study", {}).get("steps"):
        raise ValueError("study.steps: 求解请求需要研究步骤。")
    direction = case.get("physics", {}).get("flow", {}).get("direction_mode")
    if direction is not None and direction not in ("one_way", "reversing", "opposed_streams", "user_defined"):
        raise ValueError("physics.flow.direction_mode: 方向模式未识别。")
    validate_references(case)
    topological_order(case.get("geometry", {}).get("features", []), "geometry.features")
    topological_order(case.get("mesh", {}).get("elements", []), "mesh.elements")
    topological_order(case.get("study", {}).get("steps", []), "study.steps")
    stages = {stage: tuple(dep for dep in deps if dep in case)
              for stage, deps in STAGE_DEPENDENCIES.items() if stage in case}
    package = {
        "contract": CONTRACT,
        "schema_revision": SCHEMA_REVISION,
        "status": "offline_input_prepared",
        "case": case,
        "stage_order": list(TopologicalSorter(stages).static_order()),
        "engineering_audit": engineering_audit(case),
    }
    audit_problem_type(case, package["engineering_audit"])
    if "execution_graph" in case:
        for row in case["execution_graph"]:
            if not isinstance(row.get("operation"), str):
                raise ValueError(f"execution_graph.{row['id']}.operation: 缺少操作类型。")
        package["operation_order"] = topological_order(case["execution_graph"], "execution_graph")
    return package


def require_field(row, key, path):
    if key not in row:
        raise ValueError(f"{path}.{key}: 缺少建模所需字段。")
    return row[key]


def expression(value):
    if isinstance(value, dict):
        if "expression" in value:
            return str(value["expression"])
        if "value" in value:
            number = value["value"]
            return f"({number})[{value['unit']}]" if value.get("unit") else str(number)
        raise ValueError(f"需要 COMSOL 表达式或带数值的量，得到 {value!r}。")
    return str(value)


def api_values(row, keys):
    return {native: row[key] for key, native in keys.items() if key in row}


def tags(collection):
    return [str(tag) for tag in collection.tags()]


class ComsolBuilder:
    """Apply validated input to an MPh Model.java API object."""

    def __init__(self, java, package, asset_paths=None, cast=None):
        self.model = java
        self.case = package["case"]
        self.package = package
        self.assets = asset_paths or {}
        self.cast = cast or (lambda value: value)
        geometry = self.case.get("geometry", {})
        self.component_id = geometry.get("component_id", "comp1")
        self.geometry_id = geometry.get("geometry_id", "geom1")
        self.dimension = geometry.get("dimension")
        self.study_id = self.case.get("study", {}).get("id", "std1")
        self.study_for_step = {
            row["id"]: row.get("study_id", self.study_id)
            for row in self.case.get("study", {}).get("steps", [])
        }
        self.two_phase = self.case.get("physics", {}).get("two_phase", {})
        self.selections = {
            alias: tag for asset in geometry.get("assets", [])
            for alias, tag in asset.get("selection_mapping", {}).items()
        }
        self.solver = None
        self.solver_study_id = None

    def set(self, node, properties):
        for key, value in properties.items():
            native = expression(value) if isinstance(value, dict) else value
            node.set(key, self.cast(native))

    def ensure(self, owner, accessor, tag, *args):
        collection = getattr(owner, accessor)
        if tag not in tags(collection()):
            if not args and accessor not in ("study", "sol"):
                raise ValueError(f"找不到 {accessor} 节点 {tag}，需要指定创建类型。")
            collection().create(tag, *args)
        return collection(tag)

    def component(self, row=None):
        return self.model.component((row or {}).get("component", self.component_id))

    def selected(self, alias):
        return self.selections.get(alias, alias)

    def select(self, node, names):
        if not names:
            return
        if isinstance(names, str):
            names = [names]
        active = [self.selected(name) for name in names]
        if len(active) == 1:
            node.selection().named(active[0])
        else:
            entities = {int(i) for tag in active for i in self.component().selection(tag).entities()}
            node.selection().set(self.cast(sorted(entities)))

    def feature(self, parent, row, default_dim=None):
        tag = require_field(row, "id", "feature")
        kind = row.get("type")
        dim = row.get("dimension", default_dim)
        args = (kind, self.cast(dim)) if kind and dim is not None else (kind,) if kind else ()
        node = self.ensure(parent, "feature", tag, *args)
        self.select(node, row.get("selection"))
        self.set(node, row.get("options", {}))
        self.set(node, row.get("values", {}))
        for child in row.get("children", []):
            self.feature(node, child)
        return node

    def build(self):
        for stage in self.package["stage_order"]:
            try:
                getattr(self, f"build_{stage}")(self.case[stage])
            except Exception as error:
                raise RuntimeError(f"COMSOL {stage} 阶段失败 | {error}") from error
        self.apply_graph()

    def build_parameters(self, rows):
        for row in rows:
            arguments = (row["description"],) if "description" in row else ()
            self.model.param().set(row["id"], expression(row), *arguments)

    def build_functions(self, rows):
        for row in rows:
            kind = require_field(row, "kind", "functions")
            node = self.ensure(self.model, "func", row["id"], kind)
            props = api_values(row, {"expression": "expr", "argument_units": "argunit",
                                     "output_unit": "fununit", "interpolation": "interp",
                                     "extrapolation": "extrap"})
            if "arguments" in row:
                props["args"] = ",".join(row["arguments"])
            if "table_asset" in row:
                props.update(source="file", filename=str(self.assets[row["table_asset"]]))
            self.set(node, props | row.get("options", {}))

    def build_geometry(self, geometry):
        component = self.ensure(self.model, "component", self.component_id, True)
        if self.geometry_id in tags(component.geom()):
            geom = component.geom(self.geometry_id)
        else:
            dimension = require_field(geometry, "dimension", "geometry")
            geom = self.ensure(component, "geom", self.geometry_id, self.cast(dimension))
        actual_dimension = int(geom.getSDim())
        if self.dimension is not None and self.dimension != actual_dimension:
            raise ValueError(f"声明的维度为 {self.dimension}，基模几何为 {actual_dimension} 维。")
        self.dimension = actual_dimension
        if "coordinate_system" in geometry:
            geom.axisymmetric(geometry["coordinate_system"] == "axisymmetric")
        if "length_unit" in geometry:
            geom.lengthUnit(geometry["length_unit"])

        cad = [row for row in geometry.get("assets", []) if row.get("kind") == "cad"]
        for row in cad:
            feat = self.ensure(geom, "feature", row["id"], "Import")
            self.set(feat, row.get("options", {}) | {"filename": str(self.assets[row["id"]])})
            feat.importData()
        rows = {row["id"]: row for row in geometry.get("features", [])}
        sources = {row.get("source_feature") for row in geometry.get("named_selections", [])}
        for tag in topological_order(list(rows.values()), "geometry.features"):
            row = rows[tag]
            kind = require_field(row, "operation", f"geometry.features.{tag}")
            feat = self.ensure(geom, "feature", tag, kind)
            settings = row.get("parameters", {}) | row.get("options", {})
            self.set(feat, settings | ({"selresult": "on"} if tag in sources else {}))
            if "inputs" in row:
                feat.selection("input").set(self.cast(row["inputs"]))
            for name, operands in row.get("input_selections", {}).items():
                feat.selection(name).set(self.cast(operands))
        finalize = geometry.get("finalization", {})
        if finalize:
            properties = api_values(finalize, {"method": "action", "tolerance": "repairtol"})
            self.set(geom.feature("fin"), properties | finalize.get("options", {}))
        if cad or rows or finalize:
            geom.run()
        self.build_selections(component, geometry)
        for row in geometry.get("pairs", []):
            self.build_pair(component, row)

    def build_selections(self, component, geometry):
        rows = {row["id"]: row for row in geometry.get("named_selections", [])}
        graph = [{"id": tag, "depends_on": row.get("selection_dependencies", [])}
                 for tag, row in rows.items()]
        for tag in topological_order(graph, "geometry.named_selections"):
            row = rows[tag]
            dimension = require_field(row, "entity_dimension", f"geometry.named_selections.{tag}")
            criteria = row.get("criteria", {})
            if row.get("source_feature") and not criteria:
                suffix = {0: "pnt", self.dimension: "dom"}
                if self.dimension >= 2:
                    suffix[self.dimension - 1] = "bnd"
                if self.dimension == 3:
                    suffix[1] = "edg"
                suffix = suffix[dimension]
                source = f"{self.geometry_id}_{row['source_feature']}_{suffix}"
                self.selections[tag] = source
                if not list(component.selection(source).entities()):
                    raise ValueError(f"几何特征输出的选区为空 | {source}")
                continue
            if not criteria and tag in tags(component.selection()):
                node = component.selection(tag)
            else:
                kind = criteria.get("type", "Explicit")
                node = self.ensure(component, "selection", tag, kind)
                props = criteria.get("properties", {})
                if kind == "Explicit":
                    node.geom(self.geometry_id, self.cast(dimension))
                    if criteria.get("all") is True:
                        node.all()
                    elif "entities" in criteria:
                        node.set(self.cast(criteria["entities"]))
                else:
                    self.set(node, {"entitydim": dimension} | props)
            if not list(node.entities()):
                raise ValueError(f"命名选区为空 | {tag}")

    def build_pair(self, component, row):
        kind = require_field(row, "kind", "geometry.pairs")
        if row["id"] not in tags(component.pair()):
            component.pair().create(row["id"], kind, self.geometry_id)
        node = component.pair(row["id"])
        for side in ("source", "destination"):
            tag = require_field(row, side, f"geometry.pairs.{row['id']}")
            getattr(node, side)().named(self.selected(tag))

    def build_materials(self, rows):
        material_properties = {
            "density": "density", "dynamic_viscosity": "dynamicviscosity",
            "heat_capacity": "heatcapacity", "thermal_conductivity": "thermalconductivity",
            "thermal_expansion": "thermalexpansioncoefficient", "emissivity": "emissivity",
        }
        phases = {self.two_phase.get("phase1_material"), self.two_phase.get("phase2_material")}
        for row in rows:
            scope = row.get("scope", "global" if row["id"] in phases else "component")
            if scope == "global":
                args = (row.get("variant", "Common"), "")
                node = self.ensure(self.model, "material", row["id"], *args)
                if row.get("selections"):
                    raise ValueError(f"全局材料 {row['id']} 的选区应在组件或两相材料中指定。")
            elif scope == "component":
                node = self.ensure(self.component(), "material", row["id"], row.get("variant", "Common"))
                self.select(node, row.get("selections"))
            else:
                raise ValueError(f"未知材料作用域 | {scope}")
            if "name" in row:
                node.label(row["name"])
            props = api_values(row, material_properties) | row.get("options", {})
            self.set(node.propertyGroup("def"), props)
            for group, values in row.get("property_dependencies", {}).items():
                self.set(node.propertyGroup(group), values)

    def build_physics(self, data):
        component = self.component()
        for row in data.get("interfaces", []):
            kind = row.get("type")
            args = (kind, self.geometry_id) if kind else ()
            node = self.ensure(self.component(row), "physics", row["id"], *args)
            self.select(node, row.get("selections"))
            self.set(node, row.get("options", {}))
            for group, values in row.get("property_groups", {}).items():
                self.set(node.prop(group), values)
            if "reference_values" in row:
                self.set(node.prop("PhysicalModelProperty"), row["reference_values"])
            for field, components in row.get("fields", {}).items():
                node.field(field).component(self.cast(components))
            if "discretization" in row:
                self.set(node.prop("ShapeProperty"), row["discretization"])
            if "stabilization" in row:
                self.set(node.prop("StabilizationProperty"), row["stabilization"])
            for feature in row.get("features", []):
                self.feature(node, feature)
        if data.get("flow"):
            self.configure_flow(component, data["flow"])
        if data.get("heat_transfer"):
            self.configure_heat(component, data["heat_transfer"])
        if self.two_phase:
            self.build_two_phase(component)

    def configure_flow(self, component, flow):
        options = dict(flow.get("options", {}))
        if "compressibility" in flow:
            value = flow["compressibility"]
            options["Compressibility"] = {
                "incompressible": "Incompressible", "weakly_compressible": "WeaklyCompressible",
            }.get(value, value)
        if "gravity" in flow:
            if isinstance(flow["gravity"], bool):
                options["IncludeGravity"] = flow["gravity"]
            else:
                raise ValueError("重力加速度或方向请通过 flow.options 和对应 Gravity 节点填写。")
        if options:
            node = component.physics(flow.get("physics", "spf"))
            self.set(node.prop("PhysicalModelProperty"), options)
        if "pressure_reference" in flow:
            node = component.physics(flow.get("physics", "spf"))
            self.feature(node, flow["pressure_reference"])
        for section in ("porous_media", "rotating_domains"):
            for row in flow.get(section, []):
                node = component.physics(flow.get("physics", "spf"))
                self.feature(node, row)

    def configure_heat(self, component, heat):
        thermal = component.physics(heat.get("physics", "ht"))
        if "fluid_domains" in heat:
            node = self.ensure(thermal, "feature", "fluid1", "FluidHeatTransferModel", self.cast(self.dimension))
            self.select(node, heat["fluid_domains"])
        if "solid_domains" in heat:
            node = self.ensure(thermal, "feature", "solid1", "SolidHeatTransferModel", self.cast(self.dimension))
            self.select(node, heat["solid_domains"])
        if heat.get("reference_temperature") is not None:
            thermal.prop("PhysicalModelProperty").set("Tref", expression(heat["reference_temperature"]))
        for section in ("thin_layers", "porous_domains", "thermal_contact_pairs"):
            for row in heat.get(section, []):
                self.feature(thermal, row)
        for section in ("radiation", "phase_change"):
            if section in heat:
                rows = require_field(heat[section], "features", f"physics.heat_transfer.{section}")
                for row in rows:
                    self.feature(thermal, row)
        self.set(thermal, heat.get("options", {}))

    def build_two_phase(self, component):
        data = self.two_phase
        phase_id = data.get("phase_field_id", "pf")
        flow = require_field(data, "flow_physics", "physics.two_phase")
        heat = require_field(data, "heat_physics", "physics.two_phase")
        fluid = require_field(data, "fluid_selection", "physics.two_phase")
        phase = self.ensure(component, "physics", phase_id, "PhaseField", self.geometry_id)
        self.select(phase, fluid)
        coupling = self.ensure(component, "multiphysics", data.get("coupling_id", "tpf1"),
                               "TwoPhaseFlowPhaseField", self.cast(self.dimension))
        first = require_field(data, "phase1_material", "physics.two_phase")
        second = require_field(data, "phase2_material", "physics.two_phase")
        mixture_id = data.get("mixture_id", "mpmat1")
        mixture = self.ensure(component, "material", mixture_id, "Multiphase")
        self.select(mixture, fluid)
        self.set(mixture, {"vfDefinition": phase_id})
        for tag, material in (("phase1", first), ("phase2", second)):
            link = self.ensure(mixture, "feature", tag, "PhaseLink", self.component_id)
            self.set(link, {"link": material})
        self.set(coupling, {"Fluid_physics": flow, "Mathematics_physics": phase_id,
                            "multiphaseMaterialList": mixture_id})
        # Both phase field and momentum are restricted by their own domain selections.
        self.select(coupling, fluid)
        if "surface_tension" in data:
            choices = [str(value) for value in coupling.getAllowedPropertyValues("SurfaceTensionCoefficient")
                       if "user" in str(value).lower()]
            if len(choices) != 1:
                raise ValueError("无法确定两相流表面张力的用户自定义选项。")
            self.set(coupling, {"SurfaceTensionCoefficient": choices[0], "sigma": data["surface_tension"]})
        self.set(coupling, data.get("options", {}))
        self.set(phase.feature("pfm1"), api_values(data, {"interface_thickness": "epsilon_pf", "mobility": "chi"}))
        for key, node in (("phase1_initial_selection", "initfluid1"), ("phase2_initial_selection", "initfluid2")):
            if key in data:
                self.select(phase.feature(node), data[key])
        for wall in data.get("wetted_walls", []):
            node = self.feature(phase, wall | {"type": "WettedWall"}, self.dimension - 1)
            self.set(node, api_values(wall, {"contact_angle": "thetaw"}))
        for row in data.get("phase_boundaries", []):
            self.feature(phase, row, self.dimension - 1)
        self.nonisothermal(component, data.get("heat_coupling_id", "nitf_tpf"), flow, heat)

    def nonisothermal(self, component, tag, flow, heat):
        node = self.ensure(component, "multiphysics", tag, "NonIsothermalFlow", self.cast(self.dimension))
        self.set(node, {"Fluid_physics": flow, "Heat_physics": heat})
        return node

    def build_conditions(self, data):
        default_dimensions = {"boundaries": self.dimension - 1, "domain_sources": self.dimension,
                              "interface_conditions": self.dimension - 1}
        for section, rows in data.items():
            for row in rows:
                node = self.component().physics(require_field(row, "physics", f"conditions.{section}"))
                native_row = row | {"type": "Inlet"} if row.get("type") == "InletBoundary" else row
                feature = self.feature(node, native_row, default_dimensions.get(section))
                if "pair" in row:
                    self.set(feature, {"pairSelection": [row["pair"]]})
                self.set(feature, row.get("backflow", {}))

    def build_couplings(self, rows):
        component = self.component()
        for row in rows:
            kind = require_field(row, "type", "couplings")
            props = row.get("options", {})
            if kind == "NonIsothermalFlow":
                flow = require_field(row, "source_physics", "couplings")
                heat = require_field(row, "target_physics", "couplings")
                if row.get("mode") == "one_way":
                    node = component.physics(heat).feature(row.get("heat_feature", "fluid1"))
                    velocity = row.get("velocity_source", f"root.{self.component_id}.u")
                    self.set(node, {"u_src": velocity})
                else:
                    node = self.nonisothermal(component, row["id"], flow, heat)
            else:
                dimension = row.get("dimension", self.dimension)
                node = self.ensure(component, "multiphysics", row["id"], kind, self.cast(dimension))
            self.select(node, row.get("selections"))
            self.set(node, props)

    def build_mesh(self, data):
        mesh = self.ensure(self.component(), "mesh", data.get("id", "mesh1"), self.geometry_id)
        strategy = data.get("strategy")
        manual = bool(data.get("elements") or data.get("local_sizes") or data.get("boundary_layers")
                      or data.get("refinement")
                      or data.get("import_asset") or set(data.get("global_size", {})) - {"preset"})
        if strategy == "physics_controlled" and manual:
            raise ValueError("物理场控制网格和手动网格设置不能同时生效。")
        if strategy == "physics_controlled":
            mesh.automatic(True)
        elif manual or strategy == "user_controlled":
            mesh.automatic(False)
        if "import_asset" in data:
            node = self.ensure(mesh, "feature", "importmesh", "Import")
            self.set(node, {"filename": str(self.assets[data["import_asset"]])})
            node.importData()
        global_size = data.get("global_size", {})
        if "preset" in global_size:
            mesh.autoMeshSize(self.cast(global_size["preset"]))
        size_options = api_values(global_size, self.mesh_size_properties())
        if size_options:
            self.configure_mesh_size(mesh.feature("size"), size_options, is_global=True)
        for row in data.get("local_sizes", []):
            node = self.feature(mesh, row | {"type": "Size"})
            self.configure_mesh_size(node, api_values(row, self.mesh_size_properties()))
        elements = {row["id"]: row for row in data.get("elements", [])}
        for tag in topological_order(list(elements.values()), "mesh.elements"):
            row = elements[tag]
            node = self.feature(mesh, row)
            for key, selection in (("source_selection", "sourceface"), ("destination_selection", "targetface")):
                if key in row:
                    node.selection(selection).named(self.selected(row[key]))
            if "distribution" in row:
                distribution = self.ensure(node, "feature", "dist_workflow", "Distribution")
                self.set(distribution, row["distribution"])
        for row in data.get("boundary_layers", []):
            self.build_boundary_layer(mesh, row)
        if "refinement" in data:
            spec = data["refinement"]
            node = self.ensure(mesh, "feature", "refine_workflow", "Refine")
            self.select(node, spec.get("target"))
            self.set(node, api_values(spec, {"strategy": "rmethod", "levels": "numrefine"})
                     | spec.get("options", {}))
        if data.get("build", True) is not False:
            mesh.run()
            quality = data.get("quality_checks", {})
            if "minimum_quality" in quality:
                measure = quality.get("measure", "skewness")
                mesh.stat().setQualityMeasure(measure)
                actual = float(mesh.stat().getMinQuality())
                if actual < quality["minimum_quality"]:
                    raise ValueError(f"网格 {measure} 最小质量 {actual} 低于 {quality['minimum_quality']}。")

    @staticmethod
    def mesh_size_properties():
        return {"maximum": "hmax", "minimum": "hmin", "growth_rate": "hgrad",
                "curvature_factor": "hcurve", "narrow_region_resolution": "hnarrow"}

    def configure_mesh_size(self, node, values, is_global=False):
        self.set(node, {"custom": "on"})
        if not is_global:
            self.set(node, {f"{key}active": "on" for key in values})
        self.set(node, values)

    def build_boundary_layer(self, mesh, row):
        layer = self.ensure(mesh, "feature", row["id"], "BndLayer")
        node = self.ensure(layer, "feature", "blp", "BndLayerProp")
        self.select(node, require_field(row, "selection", "mesh.boundary_layers"))
        values = api_values(row, {"layer_count": "blnlayers", "stretching": "blstretch"})
        for field, kind in (("first_layer_thickness", "blhmin"), ("total_thickness", "blhtot")):
            if field in row:
                values.update(inittype=kind)
                values[kind] = row[field]
        self.set(node, values | row.get("options", {}))

    def build_study(self, data):
        rows = {row["id"]: row for row in data.get("steps", [])}
        kinds = {"stationary": "Stationary", "time_dependent": "Transient", "transient": "Transient",
                 "phase_initialization": "PhaseInitialization", "frequency": "Frequency"}
        interfaces = [row["id"] for row in self.case.get("physics", {}).get("interfaces", [])]
        couplings = [row["id"] for row in self.case.get("couplings", [])
                     if (row.get("type"), row.get("mode")) != ("NonIsothermalFlow", "one_way")]
        if self.two_phase:
            interfaces.append(self.two_phase.get("phase_field_id", "pf"))
            couplings.extend([self.two_phase.get("coupling_id", "tpf1"),
                              self.two_phase.get("heat_coupling_id", "nitf_tpf")])
        operating_cases = {row["id"]: row for row in data.get("operating_cases", [])}
        for tag in topological_order(list(rows.values()), "study.steps"):
            row = rows[tag]
            kind = require_field(row, "type", "study.steps")
            kind = kinds.get(kind, kind)
            study = self.ensure(self.model, "study", self.study_for_step[tag])
            step = self.ensure(study, "feature", tag, kind)
            operating = operating_cases.get(row.get("operating_case"), {})
            active_physics = row.get("active_physics", operating.get("active_physics"))
            if active_physics is None and self.two_phase and kind == "PhaseInitialization":
                active_physics = [self.two_phase.get("phase_field_id", "pf")]
            self.solve_for(step, "physics", interfaces, active_physics)
            self.solve_for(step, "multiphysics", couplings, row.get("active_couplings"))
            if "mesh" in row:
                self.set(step, {"mesh": [self.geometry_id, row["mesh"]]})
            self.configure_study_step(step, row, kind, data.get("time", {}))
            active_boundaries = row.get("active_boundaries", operating.get("active_boundaries"))
            if active_boundaries is not None:
                self.activate_boundaries(step, active_boundaries)
        for row in data.get("solution_bindings", []):
            self.bind_study_solution(row)
        if data.get("parameter_sweep"):
            self.add_parameter_sweep(self.ensure(self.model, "study", self.study_id), data["parameter_sweep"])

    def solve_for(self, step, branch, candidates, active):
        if active is not None:
            for tag in dict.fromkeys([*candidates, *active]):
                step.setSolveFor(f"/{branch}/{tag}", tag in active)

    def activate_boundaries(self, step, active):
        rows = self.case.get("conditions", {}).get("boundaries", [])
        paths = [f"{row['physics']}/{row['id']}" for row in rows if row["id"] not in active]
        if paths:
            self.set(step, {"useadvanceddisable": "on", "disabledphysics": paths})

    def configure_study_step(self, step, row, kind, time):
        options = dict(row.get("options", {}))
        if kind == "Transient":
            if "unit" in time:
                options.setdefault("tunit", time["unit"])
            if "tlist" in row or "output_times" in time:
                times = row.get("tlist", time.get("output_times"))
                options["tlist"] = " ".join(map(expression, times)) if isinstance(times, list) else expression(times)
            elif "start" in time and "stop" in time:
                options["tlist"] = f"{expression(time['start'])} {expression(time['stop'])}"
        if "initial_solution" in row:
            options |= {"useinitsol": "on", "initmethod": "sol", "initstudy": row["initial_solution"]}
        self.set(step, options)

    def bind_study_solution(self, row):
        target = require_field(row, "target_study", "study.solution_bindings")
        source = require_field(row, "source", "study.solution_bindings")
        role = require_field(row, "role", "study.solution_bindings")
        if row.get("source_kind") == "study_step":
            source = self.study_for_step[source]
        elif row.get("source_kind") not in ("study", None):
            raise ValueError("外部解和特定求解向量需通过活动基模及 solver.nodes 显式绑定。")
        if role in ("initial_value", "initial", "temperature_initial"):
            props = {"useinitsol": "on", "initmethod": "sol", "initstudy": source}
        elif role in ("unsolved_variables", "transport_velocity", "not_solved"):
            props = {"usesol": "on", "notsolmethod": "sol", "notstudy": source}
        else:
            raise ValueError(f"未知研究解绑定用途 | {role}")
        study = self.model.study(self.study_for_step.get(target, self.study_id))
        self.set(study.feature(target), props | row.get("options", {}))

    def add_parameter_sweep(self, study, rows):
        for row in rows:
            node = self.ensure(study, "feature", row["id"], "Parametric")
            parameters = require_field(row, "parameters", "study.parameter_sweep")
            entries = list(parameters.items())
            self.set(node, {"pname": [key for key, _ in entries]})
            for index, (_, setting) in enumerate(entries):
                values = setting.get("values") if isinstance(setting, dict) else setting
                values = " ".join(map(expression, values)) if isinstance(values, list) else expression(values)
                node.setIndex("plistarr", values, self.cast(index))
                if isinstance(setting, dict) and "unit" in setting:
                    node.setIndex("punit", setting["unit"], self.cast(index))
            if "combination" in row:
                self.set(node, {"sweeptype": row["combination"]})

    @staticmethod
    def by_kind(parent, kinds):
        return [tag for tag in tags(parent.feature()) if str(parent.feature(tag).getType()) in kinds]

    def build_solver(self, data):
        study_id = data.get("study_id", self.study_for_step.get(data.get("study_step"), self.study_id))
        study = self.model.study(study_id)
        requested = data.get("sequence_id")
        mode = data.get("configuration", "auto")
        if mode not in ("auto", "manual", "existing_sequence"):
            raise ValueError(f"未知求解序列配置 | {mode}")
        if mode == "existing_sequence":
            sequence = self.model.sol(require_field(data, "sequence_id", "solver"))
        elif requested:
            sequence = self.ensure(self.model, "sol", requested)
            if not tags(sequence.feature()):
                self.generate_sequence(sequence, study_id, data.get("study_step"))
        else:
            study.createAutoSequences("sol")
            attached = list(map(str, study.getSolverSequences("SolverSequence")))
            if len(attached) != 1:
                raise ValueError("研究没有唯一可配置的求解序列，请填写 solver.sequence_id。")
            sequence = self.model.sol(attached[0])
        self.solver = sequence
        self.solver_study_id = study_id
        if "storage" in data and "cluster" in data["storage"]:
            sequence.setClusterStorage(data["storage"]["cluster"])
        for row in data.get("nodes", []):
            self.feature(sequence, row)
        if "variable_scaling" in data:
            self.configure_scaling(sequence, data["variable_scaling"])
        settings = {"coupling", "linear_solvers", "nonlinear", "time_stepping", "relative_tolerance",
                    "absolute_tolerance", "absolute_tolerance_by_variable", "continuation",
                    "pseudo_time_stepping", "options"}
        if settings.intersection(data):
            solver = self.pick_solution_feature(sequence, data)
            self.configure_solver(solver, data)
        for row in data.get("per_step_overrides", []):
            solver = sequence.feature(row["id"])
            self.configure_solver(solver, row["settings"])

    def generate_sequence(self, sequence, study_id, study_step):
        sequence.study(study_id)
        if study_step:
            sequence.createAutoSequence(study_id, study_step)
        else:
            sequence.createAutoSequence(study_id)
        if not sequence.isAttached():
            sequence.attach(study_id)

    def configure_scaling(self, sequence, scaling):
        found = set()
        for tag in self.by_kind(sequence, {"Variables"}):
            variables = sequence.feature(tag)
            fields = set(scaling).intersection(tags(variables.feature()))
            for field in sorted(fields):
                self.set(variables.feature(field), {"scalemethod": "manual", "scaleval": scaling[field]})
            found.update(fields)
        missing = set(scaling).difference(found)
        if missing:
            raise ValueError(f"找不到求解器因变量节点 | {', '.join(sorted(missing))}")

    def pick_solution_feature(self, sequence, data, kinds=("Stationary", "Time")):
        if "feature_id" in data:
            return sequence.feature(data["feature_id"])
        available = self.by_kind(sequence, kinds)
        if len(available) == 1:
            return sequence.feature(available[0])
        if data.get("study_step"):
            matches = [tag for tag in available
                       if str(sequence.feature(tag).getString("control")) == data["study_step"]]
            if len(matches) == 1:
                return sequence.feature(matches[0])
        raise ValueError("无法唯一确定求解器节点，请填写 solver.feature_id。")

    def configure_solver(self, solver, data):
        self.set(solver, {"control": "user"} | api_values(data, {"relative_tolerance": "rtol"})
                 | data.get("options", {}))
        if "continuation" in data:
            if str(solver.getType()) != "Stationary":
                raise ValueError("延续法参数扫描需要 Stationary 求解节点。")
            parametric = self.by_kind(solver, {"Parametric"})
            node = self.ensure(solver, "feature", parametric[0] if parametric else "parametric_workflow", "Parametric")
            self.set(node, data["continuation"])
        if "time_stepping" in data or "absolute_tolerance" in data or "absolute_tolerance_by_variable" in data:
            self.configure_time_solver(solver, data)
        for row in data.get("linear_solvers", []):
            kind = {"direct": "Direct", "iterative": "Iterative"}.get(row.get("type"), row.get("type"))
            node = self.feature(solver, row | {"type": kind})
            props = api_values(row, {"algorithm": "linsolver", "maximum_iterations": "maxlinit",
                                     "relative_tolerance": "itol", "restart": "itrestart"})
            self.set(node, props)
            if "preconditioner" in row:
                preconditioner = row["preconditioner"]
                self.feature(node, {"id": "pre1", "type": preconditioner} if isinstance(preconditioner, str)
                             else preconditioner)
        if "coupling" in data or "nonlinear" in data or data.get("linear_solvers") or "pseudo_time_stepping" in data:
            self.configure_nonlinear(solver, data)

    def configure_time_solver(self, solver, data):
        if str(solver.getType()) != "Time":
            raise ValueError("绝对容差和时间步设置需要 Time 求解节点。")
        time = data.get("time_stepping", {})
        props = {}
        if "absolute_tolerance" in data:
            props |= {"atolglobalvaluemethod": "manual", "atolglobal": data["absolute_tolerance"]}
        if "absolute_tolerance_by_variable" in data:
            pairs = data["absolute_tolerance_by_variable"]
            props["atol"] = " ".join(f"{field} {expression(value)}" for field, value in pairs.items())
            props["atolmethod"] = " ".join(f"{field} unscaled" for field in pairs)
        if time:
            method = time.get("method", "bdf").lower()
            props["timemethod"] = method
            if method == "bdf":
                if "minimum_step" in time:
                    raise ValueError("BDF 最小步长请用显式停止条件处理。")
                props |= api_values(time, {"minimum_order": "minorder", "maximum_order": "maxorder",
                                           "step_control": "tstepsbdf", "consistent_initialization": "consistent"})
                if "initial_step" in time:
                    props |= {"initialstepbdfactive": "on", "initialstepbdf": time["initial_step"]}
                if "maximum_step" in time and ("fixed_step" in time or time.get("step_control") == "manual"):
                    raise ValueError("BDF 的手动固定步长和自适应最大步长不能同时设置。")
                if "maximum_step" in time:
                    props |= {"maxstepconstraintbdf": "const", "maxstepbdf": time["maximum_step"]}
                if "fixed_step" in time:
                    props |= {"tstepsbdf": "manual", "timestepbdf": time["fixed_step"]}
            elif any(key != "method" and key != "options" for key in time):
                raise ValueError("请在 time_stepping.options 中填写此积分器的原生 API 属性。")
        self.set(solver, props | time.get("options", {}))

    def configure_nonlinear(self, solver, data):
        settings = data.get("coupling", {})
        nonlinear = data.get("nonlinear", {})
        strategy = settings.get("strategy")
        default = self.by_kind(solver, {"FullyCoupled", "Segregated"})
        if strategy is None and len(default) == 1:
            tag = default[0]
            kind = str(solver.feature(tag).getType())
        else:
            kind = {"fully_coupled": "FullyCoupled", "segregated": "Segregated"}.get(strategy, "FullyCoupled")
            matching = self.by_kind(solver, {kind})
            tag = matching[0] if matching else "coupled1" if kind == "FullyCoupled" else "seg1"
            for other in default:
                if other != tag:
                    solver.feature().remove(other)
        node = self.ensure(solver, "feature", tag, kind)
        props = settings.get("options", {}) | data.get("pseudo_time_stepping", {})
        linear = settings.get("linear_solver")
        if linear is None and len(data.get("linear_solvers", [])) == 1:
            linear = data["linear_solvers"][0]["id"]
        if kind == "FullyCoupled":
            if settings.get("groups"):
                raise ValueError("分离组需要 segregated 求解策略。")
            props |= api_values(nonlinear, {"method": "dtech", "damping": "damp",
                                            "minimum_damping": "minstep", "jacobian_update": "jtech",
                                            "maximum_iterations": "maxiter", "termination_criterion": "termonres",
                                            "residual_error_factor": "reserrfact", "tolerance_factor": "ntolfact"})
            if "damping" in nonlinear and "method" not in nonlinear:
                props["dtech"] = "const"
            if nonlinear.get("line_search") is True:
                props["dtech"] = "bcktrack"
            if linear:
                props["linsolver"] = linear
        else:
            props |= api_values(nonlinear, {"maximum_iterations": "maxsegiter",
                                            "termination_criterion": "segtermonres"})
            self.configure_groups(node, settings.get("groups", []), linear)
        self.set(node, props)

    def configure_groups(self, node, groups, linear):
        if groups:
            group_tags = {group["id"] for group in groups}
            for tag in self.by_kind(node, {"SegregatedStep"}):
                if tag not in group_tags:
                    node.feature().remove(tag)
        for group in groups:
            feature = self.feature(node, group | {"type": "SegregatedStep"})
            props = api_values(group, {"variables": "segvar", "linear_solver": "linsolver",
                                       "damping": "subdamp", "maximum_iterations": "maxsubiter",
                                       "relative_tolerance": "subntol"})
            if linear:
                props.setdefault("linsolver", linear)
            self.set(feature, props)

    def build_convergence(self, data):
        if not data.get("monitors"):
            return
        if self.solver is None:
            self.build_solver({})
        node = self.pick_solution_feature(self.solver, {}, ("Time",))
        stop = self.ensure(node, "feature", "stop_workflow", "StopCondition")
        for index, row in enumerate(data["monitors"]):
            formula = expression(require_field(row, "expression", "convergence.monitors"))
            compare = {"less_than": "<", "greater_than": ">"}.get(row.get("criterion"))
            if compare:
                threshold = expression(require_field(row, "threshold", "convergence.monitors"))
                formula = f"({formula}){compare}({threshold})"
            item = self.cast(index)
            stop.setIndex("stopcondarr", formula, item)
            stop.setIndex("stopcondterminateon", "true", item)
            stop.setIndex("stopcondActive", "off" if row.get("required") is False else "on", item)
            stop.setIndex("stopconddesc", row["id"], item)
            self.set(stop, row.get("options", {}))

    def build_results(self, data):
        for branch, rows in (("dataset", data.get("datasets", [])), ("export", data.get("exports", []))):
            for row in rows:
                node = self.ensure(self.model.result(), branch, row["id"], row["type"])
                self.set(node, row.get("options", {}))
        for row in data.get("probes", []):
            node = self.ensure(self.component(), "probe", row["id"], row["type"])
            self.select(node, row.get("selection"))
            self.set(node, api_values(row, {"expression": "expr"}) | row.get("options", {}))

    def apply_graph(self):
        graph = {row["id"]: row for row in self.case.get("execution_graph", [])}
        for tag in self.package.get("operation_order", []):
            row = graph[tag]
            args = row.get("arguments", {})
            target = self.graph_target(require_field(args, "target", f"execution_graph.{tag}"))
            if row["operation"] == "set_properties":
                self.set(target, require_field(args, "properties", f"execution_graph.{tag}"))
            elif row["operation"] == "create_feature":
                self.feature(target, require_field(args, "feature", f"execution_graph.{tag}"))
            else:
                raise ValueError(f"未登记的执行操作 | {row['operation']}")

    def graph_target(self, target):
        scope = require_field(target, "scope", "execution_graph.target")
        if scope == "geometry":
            node = self.component().geom(target.get("id", self.geometry_id))
        elif scope in ("physics", "multiphysics", "mesh", "material"):
            node = getattr(self.component(), scope)(require_field(target, "id", "execution_graph.target"))
        elif scope in ("study", "sol"):
            node = getattr(self.model, scope)(require_field(target, "id", "execution_graph.target"))
        else:
            raise ValueError(f"未知 API 对象类别 | {scope}")
        for tag in target.get("features", []):
            node = node.feature(tag)
        if "property_group" in target:
            getter = node.propertyGroup if scope == "material" else node.prop
            node = getter(target["property_group"])
        return node


def java_cast(value):
    """Use explicit JPype overloads for selections, numeric arguments and flags."""
    from jpype import JArray, JBoolean, JDouble, JInt, JString

    if isinstance(value, bool):
        return JBoolean(value)
    if isinstance(value, int):
        return JInt(value)
    if isinstance(value, float):
        return JDouble(value)
    if isinstance(value, list):
        if value and all(isinstance(item, list) for item in value):
            return JArray(JString, 2)([[str(entry) for entry in item] for item in value])
        if value and all(type(item) is bool for item in value):
            return JArray(JBoolean)(value)
        if value and all(type(item) is int for item in value):
            return JArray(JInt)(value)
        if value and all(type(item) in (int, float) for item in value):
            return JArray(JDouble)(value)
        return JArray(JString)([str(item) for item in value])
    return value


def resolve_assets(case, root):
    assets = {}
    for row in case.get("geometry", {}).get("assets", []):
        if "path" not in row:
            continue  # An alias-only record may describe selections already in a base model.
        path = (root / row["path"]).resolve(strict=True)
        if not path.is_file():
            raise ValueError(f"资产须为文件 | {path}")
        if "sha256" in row:
            with path.open("rb") as stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if actual.lower() != row["sha256"].lower():
                raise ValueError(f"资产哈希不一致 | {row['id']}")
        assets[row["id"]] = path
    return assets


def validate_native(package, solve):
    case = package["case"]
    if not package.get("stage_order"):
        raise ValueError("请先填写需要执行的 COMSOL 建模节点。")
    pending = package.get("engineering_audit", {}).get("pending_checks", [])
    if pending:
        raise WorkflowViolation("REVIEW_REQUIRED", "engineering",
                                "配置仍有未完成的关键核对项。", pending_checks=pending)
    execution = case["execution"]
    expected = "solve" if solve else "build_only"
    if execution["mode"] != expected:
        raise ValueError(f"此命令需要 execution.mode={expected}。")
    if execution.get("mph_session", "platform-dependent") not in ("platform-dependent", "stand-alone", "client-server"):
        raise ValueError("execution.mph_session 未识别。")
    if "dimension" in case.get("geometry", {}) and case["geometry"]["dimension"] not in (1, 2, 3):
        raise ValueError("geometry.dimension 须为 1、2 或 3。")
    phase = case.get("physics", {}).get("two_phase")
    if phase:
        if phase.get("method", "phase_field") != "phase_field":
            raise ValueError("内置两相流路径使用 phase_field。其他模型需显式配置 COMSOL 原生接口及耦合。")
        for field in ("flow_physics", "heat_physics", "fluid_selection", "phase1_material", "phase2_material"):
            require_field(phase, field, "physics.two_phase")
        if phase["phase1_material"] == phase["phase2_material"]:
            raise ValueError("两相材料需分别登记。")
        has_base = any(asset.get("kind") == "base_model" for asset in case.get("geometry", {}).get("assets", []))
        if not has_base:
            interfaces = {row["id"] for row in case["physics"].get("interfaces", [])}
            materials = {row["id"] for row in case.get("materials", [])}
            required = (("flow_physics", interfaces), ("heat_physics", interfaces),
                        ("phase1_material", materials), ("phase2_material", materials))
            for field, valid in required:
                require_references([phase[field]], valid, f"physics.two_phase.{field}")
        steps = case.get("study", {}).get("steps", [])
        if solve and not any(step.get("type") in ("time_dependent", "transient", "Transient") for step in steps):
            raise ValueError("相场两相流求解需要瞬态研究步骤。")
        if solve and any(key in phase for key in ("phase1_initial_selection", "phase2_initial_selection")):
            if not any(step.get("type") in ("phase_initialization", "PhaseInitialization") for step in steps):
                raise ValueError("按几何域指定的相场初值需要 PhaseInitialization 步骤。")
    for row in case.get("mesh", {}).get("boundary_layers", []):
        if "first_layer_thickness" in row and "total_thickness" in row:
            raise ValueError(f"mesh.boundary_layers.{row['id']}: 首层厚度与总厚度须选定一种。")
    for row in case.get("execution_graph", []):
        if row["operation"] not in ("set_properties", "create_feature"):
            raise ValueError(f"execution_graph.{row['id']}: 未登记的操作 {row['operation']}。")


def assert_empty_solution(java):
    nonempty = [tag for tag in tags(java.sol()) if not java.sol(tag).isEmpty()]
    if nonempty:
        raise ValueError(f"无解 MPH 路径检测到求解数据 | {', '.join(nonempty)}")


def stage_assets(assets, directory):
    staged = {}
    for index, (key, path) in enumerate(assets.items()):
        if str(path).isascii():
            staged[key] = path
        else:
            target = directory / f"asset_{index}{path.suffix}"
            shutil.copy2(path, target)
            staged[key] = target
    return staged


def start_comsol_client(execution):
    try:
        import mph
    except ImportError as error:
        raise RuntimeError("需要在装有 COMSOL 6.3 与 MPh 的 Python 环境运行。") from error
    mph.option("session", execution.get("mph_session", "platform-dependent"))
    options = {"version": execution.get("comsol_version", "6.3")}
    if "cores" in execution:
        options["cores"] = execution["cores"]
    return mph.start(**options)


def execute_comsol(package, output, asset_root, solve=False, *, get_client=start_comsol_client):
    """Start COMSOL only for an explicitly requested native command."""
    validate_native(package, solve)
    if output.suffix.lower() != ".mph" or not output.parent.is_dir():
        raise ValueError("请选择现有目录中的 .mph 输出文件。")
    if output.exists():
        raise FileExistsError(output)
    case = package["case"]
    sources = resolve_assets(case, asset_root)
    geometry = case.get("geometry", {})
    base = [row["id"] for row in geometry.get("assets", []) if row.get("kind") == "base_model"]
    if len(base) > 1:
        raise ValueError("一个建模任务只接受一个装入的基模。")
    if base and base[0] not in sources:
        raise ValueError("基模资产需要文件地址。")
    for row in geometry.get("assets", []):
        if row.get("kind") == "cad" and row["id"] not in sources:
            raise ValueError(f"CAD 资产 {row['id']} 需要文件地址。")

    with tempfile.TemporaryDirectory(prefix="comsol_workflow_") as temporary:
        directory = Path(temporary)
        staged_assets = stage_assets(sources, directory)
        execution = case["execution"]
        client = get_client(execution)
        if execution.get("required_modules"):
            available = {name.casefold() for name in client.modules()}
            missing = [name for name in execution["required_modules"] if name.casefold() not in available]
            if missing:
                raise RuntimeError(f"当前 COMSOL 环境缺少声明的模块 | {', '.join(missing)}")
        status = save_native_model(client, package, staged_assets, base, directory, solve)
        with output.open("xb") as destination, (directory / "model.mph").open("rb") as source:
            shutil.copyfileobj(source, destination)
    return status | {"artifact": str(output.resolve())}


def save_native_model(client, package, assets, base, directory, solve):
    model = client.load(assets[base[0]]) if base else client.create("flow_heat")
    staging = directory / "model.mph"
    try:
        if not solve:
            assert_empty_solution(model.java)
        builder = ComsolBuilder(model.java, package, assets, java_cast)
        builder.build()
        if solve:
            selected = package["case"]["execution"].get("solve_studies")
            if selected is None:
                studies = list(dict.fromkeys(builder.study_for_step.values()))
                if len(studies) > 1:
                    raise ValueError("存在多个研究，请填写 execution.solve_studies 指定求解顺序。")
                selected = studies or [builder.study_id]
            for study in selected:
                if builder.solver is not None and study == builder.solver_study_id:
                    builder.solver.runAll()
                else:
                    model.java.study(study).run()
        else:
            assert_empty_solution(model.java)
        parameters = [row["id"] for row in package["case"].get("parameters", [])]
        actual = {name: str(model.java.param().get(name)) for name in parameters}
        model.save(staging)
    finally:
        client.remove(model)
    if not staging.is_file() or staging.stat().st_size == 0:
        raise RuntimeError("COMSOL 没有生成模型文件。")
    readback = client.load(staging)
    try:
        if not solve:
            assert_empty_solution(readback.java)
        elif not any(not readback.java.sol(tag).isEmpty() for tag in tags(readback.java.sol())):
            raise RuntimeError("求解路径保存的文件中没有可读解。")
        for name, value in actual.items():
            if str(readback.java.param().get(name)) != value:
                raise RuntimeError(f"MPH 回读参数与保存前不同 | {name}")
    finally:
        client.remove(readback)
    return {"status": "solved_model_saved" if solve else "unsolved_model_saved",
            "solver_invoked": solve, "readback_opened": True}


def case_json_schema(template=CASE, path=()):
    """Emit the same closed object contract for stdio tools and offline clients."""
    enum_fields = {
        ("problem_type",): list(PROBLEM_TYPES),
        ("execution", "mode"): ["input_only", "build_only", "solve"],
        ("physics", "flow", "direction_mode"): ["one_way", "reversing", "opposed_streams", "user_defined", None],
        ("physics", "two_phase", "method"): ["phase_field", None],
        ("solver", "configuration"): ["auto", "manual", "existing_sequence", None],
        ("solver", "coupling", "strategy"): ["fully_coupled", "segregated", None],
    }
    if path in enum_fields:
        return {"enum": enum_fields[path]}
    if isinstance(template, dict) and template:
        schema = {"type": "object", "additionalProperties": False,
                  "properties": {key: case_json_schema(value, (*path, key)) for key, value in template.items()}}
        if not path:
            schema["required"] = ["case_id", "execution"]
        elif path == ("execution",):
            schema["required"] = ["mode"]
        return schema
    if isinstance(template, dict):
        return {"type": "object"}
    if isinstance(template, list):
        return {"type": "array", "items": case_json_schema(template[0], (*path, "[]")) if template else {}}
    if path == ("case_id",):
        return {"type": "string", "minLength": 1}
    if path[-1:] == ("id",):
        return {"type": ["string", "null"]}
    if path == ("geometry", "dimension"):
        return {"enum": [1, 2, 3, None]}
    return {}


CASE_REVIEW_FIELDS = ("geometry", "selection", "method", "quick_validation", "full_solve", "limits")
RAG_FACETS = {
    "geometry": ("geometry", "几何建模"),
    "selection": ("geometry", "几何选区"),
    "method": ("physics", "计算方法与物理选择"),
    "quick_validation": ("validation", "快速验证 初筛 构建与检查"),
    "full_solve": ("study", "完整求解 数值验证与验收"),
}
RAG_CARD_TYPES = ("rule", "decision", "case")
CASE_EVIDENCE_STATES = (
    "input_verified", "solver_failed", "saved_diagnostic", "saved_failed_gate", "numerical_checks_passed",
)


def project_case_cards(directory):
    cards = []
    review_path = directory / "逐案复核.json"
    reviews = {}
    if review_path.is_file():
        reviews = {row["case_id"]: row for row in json.loads(review_path.read_text(encoding="utf-8"))["cases"]}
    for source in sorted((directory / "case_review").glob("*.json")):
        rows = json.loads(source.read_text(encoding="utf-8-sig"))
        if not isinstance(rows, list):
            raise ValueError(f"逐案证据文件须为数组 | {source.name}")
        for number, row in enumerate(rows, 1):
            for key in ("case_id", "case_group", "title", "summary", "observed"):
                if not isinstance(row.get(key), str) or not row[key].strip():
                    raise ValueError(f"逐案证据缺字段 | {source.name}:{number} {key}")
            for key in (*CASE_REVIEW_FIELDS, "tags"):
                items = row.get(key)
                if not isinstance(items, list) or not items or any(not isinstance(v, str) or not v.strip() for v in items):
                    raise ValueError(f"逐案证据缺有效条目 | {source.name}:{number} {key}")
            evidence = row.get("evidence", [])
            if len({item.get("original_path") or item.get("path") for item in evidence}) < 2:
                raise ValueError(f"逐案卡至少需要两份证据 | {source.name}:{number}")
            if any(not all(isinstance(item.get(key), str) and item[key].strip() for key in ("path", "anchor", "claim"))
                   for item in evidence):
                raise ValueError(f"逐案卡证据需有路径、定位和事实 | {source.name}:{number}")
            review = reviews.get(row["case_id"], {})
            status = review.get("evidence_status", "review_pending")
            if status not in (*CASE_EVIDENCE_STATES, "review_pending"):
                raise ValueError(f"未知案例证据状态 | {row['case_id']} {status}")
            cards.append(row | {
                "id": f"case:{row['case_id']}", "kind": "case", "stage": "case",
                "support": "historical_evidence", "depends_on": [], "source_ids": [],
                "review_file": f"knowledge/case_review/{source.name}",
                "evidence_status": status,
            })
    return cards


def decision_cards(directory, sources):
    path = directory / "engineering_decisions.json"
    if not path.is_file():
        return []
    book = json.loads(path.read_text(encoding="utf-8-sig"))
    for key, value in book["sources"].items():
        if key in sources and sources[key] != value:
            raise ValueError(f"重复知识源名 | {key}")
        sources[key] = value
    return [card | {"kind": "decision"} for card in book["decisions"]]


def knowledge_sections(card):
    """Index the modeling phases independently, so late solver details survive truncation."""
    title = f"{card['title']}。{'、'.join(card['tags'])}。"
    if card["kind"] == "rule":
        text = title + "。".join(card[key] for key in ("applies_when", "choice", "requires", "checks", "stop_if"))
        yield "rule", card["stage"], text
        return
    if card["kind"] == "decision":
        alternatives = "。".join(
            f"{item['option']}适用条件 {item['when']}。代价或风险 {item['tradeoff']}" for item in card["alternatives"]
        )
        context = card["applies_when"]
        main_facet = card.get("facet", "geometry" if card["stage"] == "geometry" else "method")
        yield main_facet, card["stage"], title + context + "。" + card["choice"] + "。" + alternatives
        yield "quick_validation", "validation", title + "快速验证。" + "。".join(card["quick_validation"])
        yield "full_solve", "study", title + "完整求解。" + "。".join(card["full_solve"])
        return
    for aspect, (stage, label) in RAG_FACETS.items():
        text = title + label + "。" + "。".join(card[aspect]) + "。案例工况。" + card["summary"]
        yield aspect, stage, text


class FlowKnowledge:
    """Local Chinese dense embeddings and versioned physics evidence cards."""

    def __init__(self, directory):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.np = np
        self.directory = directory
        source = directory / "flow_heat_rules.json"
        self.book = json.loads(source.read_text(encoding="utf-8"))
        self.version = "comsol-flow-heat-kb-v2"
        self.sources = dict(self.book["sources"])
        self.cards = [card | {"kind": "rule"} for card in self.book["rules"]]
        self.cards += decision_cards(directory, self.sources)
        self.cards += project_case_cards(directory)
        self.digest = hashlib.sha256(json.dumps(
            {"cards": self.cards, "sources": self.sources}, sort_keys=True, ensure_ascii=False
        ).encode()).hexdigest()
        self.by_id = {card["id"]: card for card in self.cards}
        if len(self.by_id) != len(self.cards):
            raise ValueError("物理知识卡 ID 重复。")
        rows = [{"id": card["id"], "depends_on": card["depends_on"]} for card in self.cards]
        topological_order(rows, "physics_rules")
        for card in self.cards:
            for source_id in card["source_ids"]:
                if source_id not in self.sources:
                    raise ValueError(f"知识卡 {card['id']} 的出处未登记 | {source_id}")
        self.sections = [
            (card["id"], facet, stage, text)
            for card in self.cards for facet, stage, text in knowledge_sections(card)
        ]
        self.stages = {stage for _, _, stage, _ in self.sections} | {card["stage"] for card in self.cards}
        encoder = directory / "bge-small-zh-v1.5"
        self.model_path = encoder / "model_quantized.onnx"
        self.tokenizer_path = encoder / "tokenizer.json"
        self.tokenizer = Tokenizer.from_file(str(self.tokenizer_path))
        self.tokenizer.enable_truncation(max_length=512)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(self.model_path), sess_options=options,
                                            providers=["CPUExecutionProvider"])
        self.vectors = None

    def encode(self, texts, query=False):
        np = self.np
        prefix = "为这个句子生成表示以用于检索相关文章：" if query else ""
        tokens = self.tokenizer.encode_batch([prefix + text for text in texts])
        arrays = {
            "input_ids": np.asarray([row.ids for row in tokens], dtype=np.int64),
            "attention_mask": np.asarray([row.attention_mask for row in tokens], dtype=np.int64),
            "token_type_ids": np.asarray([row.type_ids for row in tokens], dtype=np.int64),
        }
        inputs = {item.name: arrays[item.name] for item in self.session.get_inputs()}
        values = self.session.run(None, inputs)[0].astype(np.float32, copy=False)
        if values.ndim == 3:
            values = values[:, 0, :]
        if values.ndim != 2 or not np.isfinite(values).all():
            raise RuntimeError("向量编码器返回了无效张量。")
        norms = np.linalg.norm(values, axis=1, keepdims=True)
        if np.any(norms <= 0):
            raise RuntimeError("向量编码器返回了零向量。")
        return values / norms

    def index_metadata(self):
        return {"knowledge_version": self.version, "corpus_sha256": self.digest,
                "model_sha256": file_sha256(self.model_path), "tokenizer_sha256": file_sha256(self.tokenizer_path),
                "ids": [[card_id, facet] for card_id, facet, _, _ in self.sections],
                "encoder": "Xenova/bge-small-zh-v1.5 ONNX quantized, CLS, L2"}

    def build_index(self):
        np = self.np
        texts = [text for _, _, _, text in self.sections]
        self.vectors = np.concatenate([self.encode(texts[i:i + 8]) for i in range(0, len(texts), 8)])
        target = self.directory / "flow_heat_vectors.npz"
        metadata = json.dumps(self.index_metadata(), ensure_ascii=False)
        with tempfile.NamedTemporaryFile(dir=self.directory, suffix=".npz", delete=False) as handle:
            temporary = Path(handle.name)
            np.savez_compressed(handle, vectors=self.vectors, metadata=np.asarray(metadata))
        try:
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        counts = {kind: sum(card["kind"] == kind for card in self.cards) for kind in RAG_CARD_TYPES}
        return {"artifact": str(target), "cards": len(self.cards), "vector_sections": len(self.sections),
                "counts": counts, "dimension": self.vectors.shape[1],
                "encoder": "BGE-small-zh-v1.5", "knowledge_version": self.version}

    def load_index(self):
        np = self.np
        with np.load(self.directory / "flow_heat_vectors.npz", allow_pickle=False) as stored:
            metadata = json.loads(str(stored["metadata"].item()))
            if metadata != self.index_metadata():
                raise ValueError("知识卡与向量索引的版本或哈希不一致。请先重建索引。")
            vectors = stored["vectors"]
        if (vectors.ndim != 2 or vectors.shape[0] != len(self.sections) or not np.isfinite(vectors).all()
                or not np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-4)):
            raise ValueError("向量索引内容无效。")
        self.vectors = vectors

    def full_card(self, card):
        return card | {"sources": [self.sources[key] for key in card["source_ids"]]}

    def search(self, query, limit=5, stage=None, exclude_ids=(), *, kind=None, intent=None, exclude_case_groups=(),
               evidence_status=None):
        if not query.strip():
            raise ValueError("检索问题不能为空。")
        if stage and stage not in self.stages:
            raise ValueError(f"未知知识阶段 | {stage}")
        if kind and kind not in RAG_CARD_TYPES:
            raise ValueError(f"未知知识条目类型 | {kind}")
        if intent and intent not in RAG_FACETS:
            raise ValueError(f"未知检索重点 | {intent}")
        if evidence_status and evidence_status not in CASE_EVIDENCE_STATES:
            raise ValueError(f"未知案例证据状态 | {evidence_status}")
        if self.vectors is None:
            self.load_index()
        query_vector = self.encode([query], query=True)[0]
        if query_vector.shape[0] != self.vectors.shape[1]:
            raise ValueError("索引和查询向量维度不同。")
        scores = self.vectors @ query_vector
        query_text = query.casefold()
        candidates = {}
        for index, (card_id, facet, facet_stage, _) in enumerate(self.sections):
            card = self.by_id[card_id]
            if card_id in exclude_ids or card.get("case_group") in exclude_case_groups:
                continue
            if kind and card["kind"] != kind:
                continue
            if evidence_status and card.get("evidence_status") != evidence_status:
                continue
            if stage and stage not in (card["stage"], facet_stage):
                continue
            if intent and intent != facet:
                continue
            hits = sum(tag.casefold() in query_text for tag in card["tags"] if len(tag) >= 2)
            score = float(scores[index]) + 0.022 * min(hits, 3)
            if card_id not in candidates or score > candidates[card_id][0]:
                candidates[card_id] = (score, index)
        matches = []
        for score, index in sorted(candidates.values(), reverse=True)[:limit]:
            card_id, facet, _, _ = self.sections[index]
            card = self.by_id[card_id]
            deps = [{"id": key, "title": self.by_id[key]["title"], "choice": self.by_id[key]["choice"]}
                    for key in card["depends_on"] if key not in exclude_ids]
            matches.append(self.full_card(card) | {"similarity": round(float(scores[index]), 4),
                                                    "ranking_score": round(score, 4), "matched_section": facet,
                                                    "prerequisites": deps})
        return {"knowledge_version": self.version, "dimension": self.vectors.shape[1],
                "matches": matches}


def file_sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def tool_arguments(properties, required):
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


SHA256_PATTERN = "^[0-9a-f]{64}$"


def workflow_tools(stages):
    from mcp.types import Tool

    string = {"type": "string", "minLength": 1}
    sha = {"type": "string", "pattern": SHA256_PATTERN}
    problem_type = {"enum": list(PROBLEM_TYPES)}
    case_schema = case_json_schema()
    case_schema["required"] = [*case_schema["required"], "problem_type"]
    return [
        Tool(name="get_workflow_schema",
             description="用 problem_type 获取流体、传热或流热耦合的空白基础模板。"
             "只有需要单个阶段的精确 API 字段时才查询 section；可省略过滤获取完整 schema。",
             inputSchema=tool_arguments({"section": string, "problem_type": problem_type}, [])),
        Tool(name="retrieve_modeling_rules", description="向量检索几何选区、计算方法、快速验证、完整求解及本地案例证据。",
             inputSchema=tool_arguments({
                 "query": string, "limit": {"type": "integer", "minimum": 1, "maximum": 12},
                 "stage": {"enum": sorted(stages), "description": "通常留空。method 是 intent。"},
                 "exclude_ids": {"type": "array", "items": string},
                 "kind": {"enum": list(RAG_CARD_TYPES)},
                 "intent": {"enum": list(RAG_FACETS)},
                 "exclude_case_groups": {"type": "array", "items": string},
                 "evidence_status": {"enum": list(CASE_EVIDENCE_STATES)},
                 "problem_type": problem_type,
             }, ["query"])),
        Tool(name="validate_workflow_input",
             description="按 case.problem_type 核对流体、传热或流热耦合工况。"
             "任务要求核算的无量纲数用 required_dimensionless 登记。通过后返回 validation_id。",
             inputSchema=tool_arguments({
                 "case": case_schema,
                 "required_dimensionless": {"type": "array", "items": {"enum": list(DIMENSIONLESS_NAMES)}},
             }, ["case"])),
        Tool(name="deliver_workflow_input", description="传校验回执中的 validation_id，冻结服务器保存的原工况。返回路径和哈希。",
             inputSchema=tool_arguments({"validation_id": sha}, ["validation_id"])),
        Tool(name="build_only", description="只使用已冻结的 build_only 输入构建并回读无解 MPH。",
             inputSchema=tool_arguments({"input_id": sha}, ["input_id"])),
    ]


class WorkflowService:
    """Stdio tool state. Native builds are opt-in and always use a frozen input."""

    def __init__(self, knowledge_dir, state_dir, asset_root, enable_build=False):
        self.knowledge_dir = knowledge_dir
        self.state_dir = state_dir
        self.asset_root = asset_root
        self.enable_build = enable_build
        self.knowledge = None
        self.build_lock = asyncio.Lock()

    def schema(self, args):
        schema = case_json_schema()
        section = args.get("section")
        problem_type = args.get("problem_type")
        result = {"contract": CONTRACT, "schema_revision": SCHEMA_REVISION}
        if problem_type:
            library = json.loads((self.knowledge_dir / "templates/flow_heat_foundation.json").read_bytes())
            profile = library["profiles"][problem_type]
            blank = library["blank_case"]
            blank["problem_type"] = problem_type
            blank["physics"].update({name: {"physics": None} for name in profile["physics_sections"]})
            result.update(foundation=profile, blank_case=blank,
                          stage_dependencies={name: list(deps) for name, deps in STAGE_DEPENDENCIES.items()})
        if section:
            if section not in schema["properties"]:
                raise ValueError(f"未知建模段 | {section}")
            result["schema"] = schema["properties"][section]
        elif not problem_type:
            result["schema"] = schema
        return result

    def retrieve(self, args):
        if self.knowledge is None:
            self.knowledge = FlowKnowledge(self.knowledge_dir)
        result = self.knowledge.search(args["query"], args.get("limit", 5), args.get("stage"),
                                       args.get("exclude_ids", []), kind=args.get("kind"),
                                       intent=args.get("intent"), exclude_case_groups=args.get("exclude_case_groups", []),
                                       evidence_status=args.get("evidence_status"))
        if "problem_type" in args:
            problem_type = args["problem_type"]
            ids = self.schema({"problem_type": problem_type})["foundation"]["retrieve_rule_ids"]
            result["foundation"] = {
                "tool": "get_workflow_schema", "problem_type": problem_type,
                "rules": [{"id": rule_id, "title": self.knowledge.by_id[rule_id]["title"]} for rule_id in ids],
            }
        return result

    def assess_input(self, case):
        package = prepare_input(case)
        if not package.get("stage_order"):
            raise ValueError("请填写需要交付的计算输入。")
        for asset in case.get("geometry", {}).get("assets", []):
            if asset.get("path"):
                resolved = (self.asset_root / asset["path"]).resolve()
                if not resolved.is_relative_to(self.asset_root):
                    raise WorkflowViolation("ASSET_OUTSIDE_ROOT", "geometry.assets.path", "资产不在登记的工作目录内。")
        return package

    def store_input(self, folder, digest, payload):
        parent = self.state_dir / folder
        parent.mkdir(parents=True, exist_ok=True)
        artifact = parent / f"{digest}.json"
        if not artifact.exists():
            with tempfile.NamedTemporaryFile(dir=parent, delete=False) as handle:
                temporary = Path(handle.name)
                handle.write(payload)
            try:
                temporary.replace(artifact)
            finally:
                temporary.unlink(missing_ok=True)
        if file_sha256(artifact) != digest:
            raise WorkflowViolation("INPUT_CHANGED", folder, "保存的工况哈希不匹配。")
        return artifact

    def validate(self, case, required_dimensionless=()):
        package = self.assess_input(case)
        audit = package["engineering_audit"]
        declared = package["case"].get("engineering", {}).get("declared_dimensionless", {})
        for name in sorted(set(required_dimensionless)):
            if name not in declared:
                audit["pending_checks"].append({
                    "code": "REQUIRED_CHECK_MISSING", "field": f"engineering.declared_dimensionless.{name}",
                    "message": "须提供该判据的声明与计算所需工况。",
                })
        result = {key: value for key, value in package.items() if key != "case"}
        if audit["pending_checks"]:
            return result | {"status": "review_required"}
        payload = (json.dumps(package, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        validation_id = hashlib.sha256(payload).hexdigest()
        self.store_input("validated", validation_id, payload)
        return result | {"status": "validated", "validation_id": validation_id}

    def deliver(self, validation_id):
        if not re.fullmatch(SHA256_PATTERN, validation_id):
            raise WorkflowViolation("INVALID_VALIDATION_ID", "validation_id", "需要校验回执的 SHA-256。")
        source = self.state_dir / "validated" / f"{validation_id}.json"
        if not source.is_file():
            raise WorkflowViolation("VALIDATION_NOT_FOUND", "validation_id", "未找到该校验回执。")
        payload = source.read_bytes()
        if hashlib.sha256(payload).hexdigest() != validation_id:
            raise WorkflowViolation("INPUT_CHANGED", "validation_id", "已校验工况哈希不匹配。")
        package = json.loads(payload)
        if package.get("contract") != CONTRACT or package.get("schema_revision") != SCHEMA_REVISION:
            raise WorkflowViolation("SCHEMA_REVISION_MISMATCH", "validation_id", "需按当前版本重新校验。")
        artifact = self.store_input("inputs", validation_id, payload)
        return {"status": "input_ready", "contract": CONTRACT, "schema_revision": SCHEMA_REVISION,
                "input_id": validation_id, "artifact": str(artifact), "engineering_audit": package["engineering_audit"]}

    async def build(self, input_id):
        if not self.enable_build:
            raise WorkflowViolation("BUILD_DISABLED", "build_only", "当前 MCP 为离线模式。")
        if not re.fullmatch(SHA256_PATTERN, input_id):
            raise WorkflowViolation("INVALID_INPUT_ID", "input_id", "需要冻结输入的 SHA-256。")
        source = self.state_dir / "inputs" / f"{input_id}.json"
        if not source.is_file() or file_sha256(source) != input_id:
            raise WorkflowViolation("INPUT_CHANGED", "input_id", "未找到同哈希的冻结输入。")
        package = json.loads(source.read_bytes())
        if package.get("contract") != CONTRACT or package.get("schema_revision") != SCHEMA_REVISION:
            raise WorkflowViolation("SCHEMA_REVISION_MISMATCH", "input_id", "需按当前版本重新编译输入。")
        package = self.assess_input(package["case"])
        if package["engineering_audit"]["pending_checks"]:
            raise WorkflowViolation("REVIEW_REQUIRED", "input_id", "工况检查仍有未解决项。")
        validate_native(package, False)
        folder = self.state_dir / "builds"
        folder.mkdir(parents=True, exist_ok=True)
        output = folder / f"{input_id}.mph"
        receipt = output.with_suffix(".json")
        async with self.build_lock:
            if output.exists() and receipt.exists():
                previous = json.loads(receipt.read_bytes())
                if file_sha256(output) == previous.get("artifact_sha256"):
                    return previous | {"reused": True}
            if output.exists():
                raise WorkflowViolation("ARTIFACT_CHANGED", "build_only", "已有 MPH 缺回执或哈希已改变。")
            command = [sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--input", str(source),
                       "--asset-root", str(self.asset_root), "--build", "--output", str(output)]
            proc = await asyncio.create_subprocess_exec(*command, stdout=asyncio.subprocess.PIPE,
                                                        stderr=asyncio.subprocess.PIPE)
            stdout, stderr = await proc.communicate()
            if proc.returncode or not output.is_file():
                detail = stderr.decode("utf-8", errors="replace").strip()
                raise WorkflowViolation("BUILD_FAILED", "build_only", detail[-2000:] or "没有产生 MPH。")
            result = json.loads(stdout.decode("utf-8"))
            result |= {"input_id": input_id, "artifact_sha256": file_sha256(output), "reused": False}
            receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            return result


async def run_mcp(args):
    service = WorkflowService(args.knowledge_dir.resolve(), args.state_dir.resolve(),
                              args.asset_root.resolve(), args.enable_comsol_build)
    # Initialize the local runtime before setting up the MCP stdio streams.
    service.knowledge = FlowKnowledge(service.knowledge_dir)
    service.knowledge.load_index()

    import mcp.types as types
    from mcp.server.lowlevel import Server
    from mcp.server.stdio import stdio_server

    server = Server("comsol-flow-heat", version=SCHEMA_REVISION,
                    instructions="先检索规则并核对工况，按工具 schema 提交输入。只请求输入时以 input_ready 结束。")

    @server.list_tools()
    async def list_tools():
        return workflow_tools(service.knowledge.stages)

    @server.call_tool(validate_input=True)
    async def call_tool(name, arguments):
        try:
            if name == "get_workflow_schema":
                result = service.schema(arguments)
            elif name == "retrieve_modeling_rules":
                result = service.retrieve(arguments)
            elif name == "build_only":
                result = await service.build(arguments["input_id"])
            elif name == "validate_workflow_input":
                result = service.validate(arguments["case"], arguments.get("required_dimensionless", ()))
            elif name == "deliver_workflow_input":
                result = service.deliver(arguments["validation_id"])
            else:
                raise ValueError(f"未知 MCP 工具 | {name}")
            return result
        except (ValueError, RuntimeError, OSError) as error:
            detail = error.detail if isinstance(error, WorkflowViolation) else {"code": "INVALID_WORKFLOW_INPUT",
                                                                               "message": str(error)}
            result = {"status": "rejected", "error": detail}
            content = [types.TextContent(type="text", text=json.dumps(result, ensure_ascii=False))]
            return types.CallToolResult(content=content, structuredContent=result, isError=True)

    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--blank", action="store_true", help="输出带空字段的 JSON 表单。")
    parser.add_argument("--input", type=Path, help="读取案例 JSON，省略时读取脚本内的 CASE。")
    parser.add_argument("--check", action="store_true", help="只输出离线校验摘要。")
    native = parser.add_mutually_exclusive_group()
    native.add_argument("--build", action="store_true", help="调用 COMSOL API 建模，保存无解 MPH。")
    native.add_argument("--solve", action="store_true", help="调用 COMSOL API 建模、求解并保存 MPH。")
    native.add_argument("--mcp-stdio", action="store_true", help="启动标准输入输出 MCP，默认只读检索和离线校验。")
    native.add_argument("--rag-index", action="store_true", help="从本地物理规则重建向量索引。")
    native.add_argument("--rag-query", help="用本地向量索引检索物理规则。")
    parser.add_argument("--rag-kind", choices=RAG_CARD_TYPES, help="限定为规则、方法选择或逐案证据。")
    parser.add_argument("--rag-intent", choices=tuple(RAG_FACETS), help="限定为几何、选区、方法、快验或完整求解。")
    parser.add_argument("--rag-evidence-status", choices=CASE_EVIDENCE_STATES, help="按历史证据状态筛选案例。")
    parser.add_argument("--exclude-case-group", action="append", default=[], help="检索时排除指定母型，可重复。")
    native.add_argument("--schema", action="store_true", help="输出与 MCP 相同的输入 schema。")
    parser.add_argument("--enable-comsol-build", action="store_true", help="允许 stdio MCP 的 build_only 工具。")
    parser.add_argument("--state-dir", type=Path, default=ROOT / ".workflow-state", help="MCP 输入和构建产物目录。")
    parser.add_argument("--knowledge-dir", type=Path, default=ROOT / "knowledge", help="本地 RAG 知识卡与向量目录。")
    parser.add_argument("--asset-root", type=Path, help="解析相对资产路径时使用的目录。")
    parser.add_argument("--output", type=Path, help="写入新文件，原生建模需提供 .mph 路径。")
    args = parser.parse_args(argv)
    if args.enable_comsol_build and not args.mcp_stdio:
        parser.error("--enable-comsol-build 只用于 --mcp-stdio。")
    if args.mcp_stdio and (args.input or args.output or args.blank or args.check):
        parser.error("--mcp-stdio 是独立服务入口。")
    if args.asset_root is None:
        args.asset_root = ROOT if args.mcp_stdio else args.input.resolve().parent if args.input else Path.cwd()
    if args.blank and (args.input or args.check):
        parser.error("--blank 可与 --output 一起使用。")
    if args.build or args.solve:
        if args.blank or args.check or args.output is None:
            parser.error("原生建模需要 --output，且不能同时使用 --blank 或 --check。")
    try:
        if args.mcp_stdio:
            asyncio.run(run_mcp(args))
            return 0
        if args.rag_index:
            output = FlowKnowledge(args.knowledge_dir).build_index()
        elif args.rag_query:
            output = FlowKnowledge(args.knowledge_dir).search(
                args.rag_query, kind=args.rag_kind, intent=args.rag_intent,
                exclude_case_groups=args.exclude_case_group, evidence_status=args.rag_evidence_status)
        elif args.schema:
            output = case_json_schema()
        elif args.blank:
            output = CASE
        else:
            case = json.loads(args.input.read_text(encoding="utf-8-sig")) if args.input else CASE
            if isinstance(case, dict) and case.get("contract") == CONTRACT:
                case = case.get("case")
            output = prepare_input(case)
            if args.build or args.solve:
                output = execute_comsol(output, args.output, args.asset_root, solve=args.solve)
                print(json.dumps(output, ensure_ascii=False, indent=2))
                return 0
            if args.check:
                output = {key: value for key, value in output.items() if key != "case"}
        payload = json.dumps(output, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(payload)
        else:
            sys.stdout.write(payload)
    except (OSError, ValueError, RuntimeError, ImportError) as error:
        print(f"输入校验或写入失败 | {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
