"""Line-oriented COMSOL modeling declarations with JSON values."""

import json
import re
from copy import deepcopy

from comsol_workflow import CASE


DIALECT = "comsol-flow/1"
HEADER = "flow 1"
MODEL_KEYS = ("case_id", "problem_type", "request")
SECTIONS = tuple(key for key in CASE if key not in MODEL_KEYS)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSON 字段重复 | {key}")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"请使用有限 JSON 数值 | {value}")


def read_json(text):
    value = json.loads(text, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    json.dumps(value, allow_nan=False)
    return value


def apply_program(code, current):
    candidate = deepcopy(current)
    lines = [(number, line.strip()) for number, line in enumerate(code.split("\n"), 1)
             if line.strip() and not line.lstrip().startswith("#")]
    if not lines or lines[0][1] != HEADER or len(lines) == 1:
        raise ValueError(f"程序以 {HEADER} 开头，并至少包含一条声明。")
    for number, line in lines[1:]:
        try:
            apply_line(line, candidate)
        except ValueError as error:
            raise ValueError(f"第 {number} 行 | {error}") from error
    return candidate


def apply_line(line, candidate):
    command, *args = line.split(maxsplit=1)
    if command == "model" and args:
        model = read_json(args[0])
        if not isinstance(model, dict) or set(model) - set(MODEL_KEYS):
            raise ValueError("model 只接收 case_id、problem_type、request。")
        candidate.update(model)
        return
    if command == "remove" and args and args[0] in SECTIONS:
        candidate.pop(args[0], None)
        return
    if command == "set" and args:
        target, *values = args[0].split(maxsplit=1)
        if values:
            set_value(candidate, target, read_json(values[0]))
            return
    raise ValueError("使用 model <对象>、set <节点> <JSON> 或 remove <段>。")


def set_value(candidate, target, value):
    match = re.fullmatch(r"([a-z_]+)(?:\.([a-z_]+))?(?:\[([^\[\]\s]+)\])?", target)
    if match is None or match[1] not in SECTIONS:
        raise ValueError(f"未知目标 | {target}")
    section, field, row_id = match.groups()
    parent = candidate
    key = section
    if field:
        parent = candidate.setdefault(section, {})
        key = field
        if not isinstance(parent, dict):
            raise ValueError(f"不能声明子段 | {target}")
    if row_id is None:
        parent[key] = value
        return
    rows = parent.setdefault(key, [])
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError(f"命名节点需要对象列表 | {target}")
    if not isinstance(value, dict) or ("id" in value and value["id"] != row_id):
        raise ValueError(f"命名节点需要匹配其 ID 的对象 | {target}")
    for row in rows:
        if row.get("id") == row_id:
            row.update(value)
            return
    rows.append(value | {"id": row_id})


def write_program(case):
    def encode(value):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)

    model = {key: case[key] for key in MODEL_KEYS if key in case}
    statements = [HEADER, f"model {encode(model)}"]
    statements.extend(f"set {section} {encode(case[section])}" for section in SECTIONS if section in case)
    if set(case) - set(CASE):
        raise ValueError(f"未知工况段 | {sorted(set(case) - set(CASE))}")
    return "\n".join(statements) + "\n"
