import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from comsol_workflow import WorkflowViolation, file_sha256, validate_native

from comsol_agent.language import write_program
from comsol_agent.native import NativeSession, NativeWorker
from comsol_agent.runtime import Runtime


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.runtime = Runtime(directory, ROOT, None)
        self.addCleanup(self.runtime.close)

    def evaluate_example(self, name):
        return self.runtime.evaluate((EXAMPLES / name).read_text(encoding="utf-8"), 0)

    def test_cylinder_export(self):
        result = self.evaluate_example("cylinder.flow")
        self.assertAlmostEqual(result["dimensionless"]["Re"], 19.920159680638722)
        artifact = self.runtime.export("input", 1)
        self.assertEqual(file_sha256(Path(artifact["artifact"])), artifact["input_id"])
        archived = json.loads(Path(__file__).with_name("cylinder_2d.json").read_bytes())
        self.assertEqual(self.runtime.active["case"], archived)
        self.assertNotIn("mph", sys.modules)

    def test_atomic_patch_and_restore(self):
        self.evaluate_example("cylinder.flow")
        self.runtime.transaction("checkpoint", 1, "verified")
        with self.assertRaisesRegex(WorkflowViolation, "Re"):
            self.runtime.evaluate('flow 1\nset parameters[U] {"value":0.004}', 1)
        self.assertEqual(self.runtime.inspect()["revision"], 1)

        with self.assertRaisesRegex(ValueError, "重复"):
            self.runtime.evaluate('flow 1\nset parameters[U] {"value":0.002,"value":0.004}', 1)
        changed = self.runtime.evaluate('flow 1\nset parameters[U] {"value":0.004}\n'
                                        'set engineering.declared_dimensionless {"Re":39.840319361277444}', 1)
        self.assertIn("conditions", changed["affected_stages"])
        self.assertAlmostEqual(changed["dimensionless"]["Re"], 39.840319361277444)
        with self.assertRaisesRegex(WorkflowViolation, "当前版本"):
            self.runtime.export("input", 1)
        restored = self.runtime.transaction("rollback", 2, "verified")
        self.assertEqual(restored["revision"], 3)
        self.assertAlmostEqual(restored["dimensionless"]["Re"], 19.920159680638722)

    def test_optional_retrieval_has_explicit_status(self):
        with self.assertRaises(WorkflowViolation) as error:
            self.runtime.inspect(query="heat transfer")
        self.assertEqual(error.exception.detail["code"], "RAG_UNCONFIGURED")

    def test_copper_compiles_geometry_to_study_and_enforces_native_gate(self):
        result = self.evaluate_example("copper_plate.flow")
        self.assertEqual(result["stage_order"], ["parameters", "geometry", "materials", "physics", "conditions",
                                                "mesh", "study"])
        validate_native(self.runtime.active, solve=False)
        source = Path(self.runtime.export("input", 1)["artifact"])
        case = json.loads(source.read_bytes())["case"]
        self.assertIn('set geometry {', write_program(case))
        with self.assertRaisesRegex(WorkflowViolation, "未启用"):
            self.runtime.export("mph", 1)
        self.assertIsNone(self.runtime.worker.process)

    def test_asset_root_is_checked_before_commit(self):
        self.evaluate_example("cylinder.flow")
        with self.assertRaisesRegex(WorkflowViolation, "工作目录"):
            self.runtime.evaluate('flow 1\nset geometry.assets[bad] {"path":"../outside.step","kind":"cad"}', 1)
        self.assertEqual(self.runtime.inspect()["revision"], 1)


class NativeSessionTests(unittest.TestCase):
    def test_single_session_is_reused_without_importing_mph(self):
        session = NativeSession()
        package = {"case": {"execution": {"mode": "build_only"}}}

        def fake_build(package, output, root, solve, *, get_client):
            self.assertIsNotNone(get_client(package["case"]["execution"]))
            return {"status": "test_only"}

        with patch("comsol_agent.native.execute_comsol", side_effect=fake_build), \
                patch("comsol_agent.native.start_comsol_client", return_value=object()) as start:
            self.assertFalse(session.build(package, "test.mph", ".", False)["session_reused"])
            self.assertTrue(session.build(package, "test2.mph", ".", False)["session_reused"])
            with self.assertRaisesRegex(ValueError, "独立|单独"):
                session.build({"case": {"execution": {"cores": 2}}}, "test3.mph", ".", False)
            start.assert_called_once()

    def test_worker_reports_preflight_error_and_remains_alive(self):
        worker = NativeWorker()
        self.addCleanup(worker.close)
        for _ in range(2):
            with self.assertRaisesRegex(WorkflowViolation, "建模节点"):
                worker.build({"case": {}}, "test.mph", ".", False)
            self.assertTrue(worker.process.is_alive())
