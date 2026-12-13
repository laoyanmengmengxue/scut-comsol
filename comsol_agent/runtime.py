"""Transactional model specifications and explicit simulation exports."""

from copy import deepcopy
from pathlib import Path
from uuid import uuid4

from comsol_workflow import PROBLEM_TYPES, STAGE_DEPENDENCIES, WorkflowService, WorkflowViolation, file_sha256

from .language import DIALECT, SECTIONS, apply_program
from .native import NativeWorker
from .controls import TOPICS
from .compact import compile_flow, GUIDE, lines
from .stages import affected_stages, apply_patch, check_stages, normalize, repair_info


class Runtime:
    def __init__(self, state_dir, asset_root, knowledge_dir, native="off", *, requirements=None,
                 exclude_case_groups=()):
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
        self.requirements = deepcopy(requirements) if requirements is not None else {}
        if (not isinstance(self.requirements, dict)
                or set(self.requirements) - {"case", "dimensionless", "faces", "power_W"}
                or not all(isinstance(v, dict) for v in self.requirements.values())):
            raise ValueError("Requirements must contain only case, dimensionless, faces or power_W objects")
        self._cache = {}
        self._draft = None
        self.repair = None
        self.evidence = []
        self.exclusions = set(exclude_case_groups)
        self.audit = {}
        self.saved_audits = {}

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
        affected = affected_stages(affected, previous.keys() | current.keys())
        self._draft = self.repair = None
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
        header = rows[0][1] if rows else []
        if header[:3] == ["flow", "2", "patch"] and len(header) == 4:
            if not self.repair or header[3] != self.repair["draft"]:
                raise WorkflowViolation("STALE_DRAFT", "draft", "请读取 inspect(section=repair)。")
            code = apply_patch(self._draft, rows[1:])
            patched = lines(code)
            if not patched or patched[0][1][:2] != ["flow", "2"]:
                raise ValueError("Patch requires a Flow 2 program")
            header = patched[0][1]
        source = None
        faces = {}
        compact = header[:2] == ["flow", "2"]
        fixes = []
        try:
            if compact:
                code, fixes = normalize(code)
                candidate, source = compile_flow(code, self.source, cache=self._cache, faces=faces)
            else:
                if self.source and not any(row[0] == "model" for _, row in rows[1:]):
                    raise ValueError("Use flow 2 edit or submit a complete flow 1 model")
                candidate = apply_program(code, {} if self.source else self.active["case"])
            if candidate.get("problem_type") not in PROBLEM_TYPES:
                raise ValueError("model.problem_type 须为 flow、heat_transfer 或 conjugate_heat_transfer。")
            package = self.workflow.assess_input(candidate)
            powers = check_stages(package, self.requirements, faces)
            if out:
                receipt = self.freeze(candidate)
        except ValueError as exc:
            if compact:
                self._draft = code
                self.repair = repair_info(code, exc)
            else:
                self._draft = self.repair = None
            raise
        self.source = source
        state = self.commit(package)
        self.audit = {"order": state["stage_order"], "affected": state["affected_stages"],
                      "revision": self.revision, "power_W": powers, "faces": faces,
                      "dimensionless": state["dimensionless"], "pending": state["pending_checks"],
                      "normalized_lines": fixes,
                      "reused_commands": self._cache.get("reused", 0) if compact else 0}
        if out:
            return {key: receipt[key] for key in ("status", "input_id", "artifact")} | {
                "revision": self.revision, "dimensionless": state["dimensionless"]} | (
                    {"normalized_lines": fixes} if fixes else {})
        return state

    def inspect(self, section=None, query=None, stage=None, exclude_case_groups=None):
        if query is None and (stage is not None or exclude_case_groups is not None):
            raise ValueError("stage and exclude_case_groups require query")
        if section is not None and query is not None:
            raise ValueError("字段查询和知识检索请分开提交。")
        if query is not None:
            if self.workflow.knowledge_dir is None:
                raise WorkflowViolation("RAG_UNCONFIGURED", "query", "启动时用 --knowledge-dir 配置本地知识库。")
            if stage == "repair":
                if not self.repair:
                    raise ValueError("No rejected draft")
                stage = self.repair["stage"]
            stage = {"couplings": "physics", "convergence": "solver"}.get(stage, stage)
            excluded = sorted(self.exclusions.union(exclude_case_groups or ()))
            evidence = self.workflow.retrieve({"query": query, "limit": 3, "stage": stage,
                                               "exclude_case_groups": excluded})
            fields = ("id", "title", "kind", "matched_section", "evidence_status", "choice", "summary", "source_ids")
            matches = []
            for match in evidence["matches"]:
                item = {key: match[key] for key in fields if key in match}
                for key in ("choice", "summary", "title"):
                    if key in item:
                        item[key] = str(item[key])[:180]
                matches.append(item)
            evidence["matches"] = matches
            self.evidence = (self.evidence + [{"revision": self.revision, "stage": stage,
                              "version": evidence["knowledge_version"], "excluded": excluded,
                              "ids": [m["id"] for m in matches]}])[-16:]
            return evidence
        if section == "repair":
            return {"revision": self.revision, "repair": deepcopy(self.repair)}
        if section == "stages":
            return deepcopy(self.audit) or {"revision": self.revision, "order": []}
        if section == "evidence":
            return {"configured": self.workflow.knowledge_dir is not None, "retrievals": deepcopy(self.evidence)}
        if section == "topics":
            return {"topics": ["compact", "summary", "stages", "repair", "evidence", *TOPICS],
                    "edit": "flow 2 edit\nparam NAME=number[unit]",
                    "patch": "flow 2 patch DRAFT\nN replacement command\n+ appended command"}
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
            self.saved_audits[tag] = deepcopy(self.audit)
            return self.inspect()
        if action == "rollback":
            if tag not in self.checkpoints:
                raise ValueError(f"检查点不存在 | {tag}")
            self.source = self.sources[tag]
            state = self.commit(self.checkpoints[tag])
            self.audit = self.saved_audits[tag] | {"revision": self.revision, "affected": state["affected_stages"],
                                                   "reused_commands": 0}
            self._cache.clear()
            return state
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
