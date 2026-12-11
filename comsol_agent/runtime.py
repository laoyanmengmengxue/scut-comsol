"""Transactional model specifications and explicit simulation exports."""

from copy import deepcopy
from pathlib import Path
from uuid import uuid4

from comsol_workflow import PROBLEM_TYPES, STAGE_DEPENDENCIES, WorkflowService, WorkflowViolation, file_sha256

from .language import DIALECT, SECTIONS, apply_program
from .native import NativeWorker
from .controls import TOPICS
from .compact import compile_flow, GUIDE, lines


class Runtime:
    def __init__(self, state_dir, asset_root, knowledge_dir, native="off"):
        self.state_dir = Path(state_dir).resolve()
        self.asset_root = Path(asset_root).resolve()
        knowledge_path = Path(knowledge_dir).resolve() if knowledge_dir is not None else None
        self.workflow = WorkflowService(knowledge_path, self.state_dir, self.asset_root)
        self.native = native
        self.worker = NativeWorker()
        self.revision = 0
        self.active = {"case": {}}
        self.checkpoints = {}
        self.sources = {}
        self.source = None
        self.latest_native = None

    def require_revision(self, revision):
        if revision != self.revision:
            raise WorkflowViolation("REVISION_CONFLICT", "revision", "请读取当前版本后再提交。",
                                    current_revision=self.revision)

    def commit(self, package):
        previous = self.active["case"]
        current = package["case"]
        changes = {key for key in previous.keys() | current.keys() if previous.get(key) != current.get(key)}
        affected = changes & STAGE_DEPENDENCIES.keys()
        if changes & {"execution", "execution_graph", "problem_type"}:
            affected |= (previous.keys() | current.keys()) & STAGE_DEPENDENCIES.keys()
        prior_count = -1
        while prior_count != len(affected):
            prior_count = len(affected)
            affected.update(stage for stage, dependencies in STAGE_DEPENDENCIES.items()
                            if (stage in previous or stage in current) and affected.intersection(dependencies))
        self.active = package
        self.revision += 1
        self.latest_native = None
        return self.inspect() | {"changed_sections": sorted(changes), "affected_stages": sorted(affected)}

    def freeze(self, case):
        assessment = self.workflow.validate(case)
        if assessment["status"] != "validated":
            raise WorkflowViolation("REVIEW_REQUIRED", "engineering", "请先补齐工程检查。",
                                    pending_checks=assessment["engineering_audit"]["pending_checks"])
        return self.workflow.deliver(assessment["validation_id"])

    def evaluate(self, code, revision, out=None):
        self.require_revision(revision)
        if out not in (None, "input"):
            raise ValueError("Use export for explicit native targets")
        rows = lines(code)
        source = None
        if rows and rows[0][1][:2] == ["flow", "2"]:
            candidate, source = compile_flow(code, self.source)
        else:
            if self.source and not any(row[0] == "model" for _, row in rows[1:]):
                raise ValueError("Use flow 2 edit or submit a complete flow 1 model")
            candidate = apply_program(code, {} if self.source else self.active["case"])
        if candidate.get("problem_type") not in PROBLEM_TYPES:
            raise ValueError("model.problem_type 须为 flow、heat_transfer 或 conjugate_heat_transfer。")
        package = self.workflow.assess_input(candidate)
        if out:
            receipt = self.freeze(candidate)
        self.source = source
        state = self.commit(package)
        if out:
            return {key: receipt[key] for key in ("status", "input_id", "artifact")} | {
                "revision": self.revision, "dimensionless": state["dimensionless"]}
        return state

    def inspect(self, section=None, query=None):
        if section is not None and query is not None:
            raise ValueError("字段查询和知识检索请分开提交。")
        if query is not None:
            if self.workflow.knowledge_dir is None:
                raise WorkflowViolation("RAG_UNCONFIGURED", "query", "启动时用 --knowledge-dir 配置本地知识库。")
            evidence = self.workflow.retrieve({"query": query, "limit": 3})
            fields = ("id", "title", "kind", "matched_section", "evidence_status", "choice", "summary", "source_ids")
            evidence["matches"] = [{key: match[key] for key in fields if key in match}
                                   for match in evidence["matches"]]
            return evidence
        if section == "topics":
            return {"topics": ["compact", "summary", *TOPICS], "edit":"flow 2 edit\nparam NAME=number[unit]"}
        if section in TOPICS:
            return {"syntax": TOPICS[section]}
        if section == "summary":
            case = self.active["case"]
            audit = self.active.get("engineering_audit", {})
            selections = case.get("geometry", {}).get("named_selections", [])
            parameters = case.get("parameters", [])
            return {
                "revision": self.revision,
                "case": case.get("case_id"),
                "parameters": {
                    r["id"]: r.get("expression", str(r.get("value")) + "[" + str(r.get("unit", "")) + "]")
                    for r in parameters[:8]
                },
                "parameter_count": len(parameters),
                "selections": [s["id"] for s in selections[:8]],
                "selection_count": len(selections),
                "derived": audit.get("dimensionless", {}),
                "pending": len(audit.get("pending_checks", [])),
            }
        if section == "compact":
            return {"syntax": GUIDE}
        if section == "language":
            return {"dialect": DIALECT, "header": "flow 1", "compact": "spec compact for flow 2", "sections": list(SECTIONS),
                    "statements": ["model <JSON object>", "set <target> <JSON>", "remove <section>"],
                    "targets": ["execution.mode", "parameters[U]", "geometry.features[plate]"],
                    "stages": list(STAGE_DEPENDENCIES)}
        if section is not None:
            return self.workflow.schema({"section": section}) | {"value": deepcopy(self.active["case"].get(section))}
        audit = self.active.get("engineering_audit", {})
        mode = self.active["case"].get("execution", {}).get("mode")
        state = "empty"
        if self.active["case"]:
            state = "review_required" if audit.get("pending_checks") else "offline_checked"
        return {"dialect": "comsol-flow/2" if self.source else DIALECT, "revision": self.revision, "status": state, "goal": mode,
                "case_id": self.active["case"].get("case_id"), "checkpoint_tags": sorted(self.checkpoints),
                "stage_order": self.active.get("stage_order", []), "dimensionless": audit.get("dimensionless", {}),
                "pending_checks": audit.get("pending_checks", []), "native_receipt": self.latest_native}

    def transaction(self, action, revision, tag="default"):
        self.require_revision(revision)
        if not tag.strip():
            raise ValueError("检查点名称不能为空。")
        if action == "checkpoint":
            if tag in self.checkpoints:
                raise ValueError(f"检查点已存在 | {tag}")
            self.checkpoints[tag] = self.active
            self.sources[tag] = self.source
            return self.inspect()
        if action == "rollback":
            if tag not in self.checkpoints:
                raise ValueError(f"检查点不存在 | {tag}")
            self.source = self.sources[tag]
            return self.commit(self.checkpoints[tag])
        raise ValueError(f"未知事务操作 | {action}")

    def export(self, target, revision):
        self.require_revision(revision)
        if target not in ("input", "mph", "solved_mph"):
            raise ValueError(f"未知交付类型 | {target}")
        expected_mode = {"mph": "build_only", "solved_mph": "solve"}.get(target)
        if expected_mode and self.native not in ({"build", "solve"} if target == "mph" else {"solve"}):
            raise WorkflowViolation("NATIVE_DISABLED", "target", "当前进程未启用所请求的 COMSOL 执行模式。")
        case = self.active["case"]
        if expected_mode and case.get("execution", {}).get("mode") != expected_mode:
            raise ValueError(f"此产物需要 execution.mode={expected_mode}。")
        receipt = self.freeze(case) | {"revision": revision}
        if target == "input":
            return receipt
        folder = self.state_dir / "native" / uuid4().hex
        folder.mkdir(parents=True)
        output = folder / "model.mph"
        try:
            result = self.worker.build(self.active, output, self.asset_root, target == "solved_mph")
            receipt.update(result, frozen_input=receipt["artifact"], artifact_sha256=file_sha256(output))
        except BaseException:
            output.unlink(missing_ok=True)
            folder.rmdir()
            raise
        self.latest_native = receipt
        return receipt

    def close(self):
        self.worker.close()
