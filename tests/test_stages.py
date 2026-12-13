import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from comsol_agent.runtime import Runtime
from comsol_workflow import WorkflowViolation

ROOT = Path(__file__).resolve().parents[1]


def example(name):
    return (ROOT / "examples" / (name + ".flow")).read_text(encoding="utf-8")


def requirements(name):
    return json.loads((ROOT / "bench/first-build/requirements" / (name + ".json")).read_bytes())


class Stages(unittest.TestCase):
    def runtime(self, task=None, **options):
        path = self.enterContext(TemporaryDirectory())
        rt = Runtime(path, ROOT, options.pop("knowledge", None),
                     requirements=requirements(task) if task else None, **options)
        self.addCleanup(rt.close)
        return rt

    def test_rejected_first_input_then_patch_without_repeating_geometry(self):
        rt = self.runtime("cylinder")
        code = example("channel").replace("inlet fluid.left", "fluid.left")
        with self.assertRaises(ValueError):
            rt.evaluate(code, 0, "input")
        info = rt.inspect("repair")["repair"]
        self.assertEqual((info["stage"], info["line"]), ("conditions", 7))
        self.assertEqual(rt.revision, 0)
        self.assertFalse(list(rt.state_dir.rglob("*.json")))
        patch_code = f"flow 2 patch {info['draft']}\n7 inlet inl1 inlet fluid.left U"
        got = rt.evaluate(patch_code, 0, "input")
        self.assertGreaterEqual(rt.inspect("stages")["reused_commands"], 4)
        self.assertEqual(got["input_id"], self.runtime().evaluate(example("channel"), 0, "input")["input_id"])
        self.assertIsNone(rt.repair)
        with self.assertRaisesRegex(WorkflowViolation, "repair"):
            rt.evaluate(patch_code, 1)

    def test_guard_against_stale_and_bad_edits(self):
        rt = self.runtime("copper")
        rt.evaluate(example("slab"), 0)
        rt.transaction("checkpoint", 1)
        with self.assertRaises(ValueError):
            rt.evaluate("flow 2 edit\nparam L=0.2[m]", 1, "input")
        key = rt.repair["draft"]
        with self.assertRaises(ValueError):
            rt.evaluate(f"flow 2 patch {key}\n2 param L=0.3[m]", 1)
        self.assertEqual(rt.revision, 1)
        self.assertEqual(rt.inspect("stages")["power_W"], {"hf1": 10})
        with self.assertRaises(WorkflowViolation):
            rt.evaluate(f"flow 2 patch {key}\n2 param L=0.1[m]", 1)
        rt.transaction("rollback", 1)
        self.assertIsNone(rt.repair)
        self.assertEqual(rt.inspect("stages")["revision"], 2)

    def test_rejects_wrong_face_even_when_names_match(self):
        rt = self.runtime("copper")
        code = example("slab").replace("copper.top", "copper.front").replace("q_hot 10", "q_hot 0.2")
        with self.assertRaisesRegex(ValueError, "power_W"):
            rt.evaluate(code, 0, "input")
        code = example("slab").replace("copper.top", "copper.bottom").replace("cold copper.bottom", "cold copper.top")
        with self.assertRaisesRegex(ValueError, "faces"):
            rt.evaluate(code, 0, "input")
        self.assertEqual(rt.revision, 0)

    def test_heat_load_and_dimension_guards(self):
        for name, old, new in [
            ("slab", "q_hot 10", "q_hot"),
            ("slab", "q_hot 10", "q_hot 99"),
            ("copper_plate", '"heat_load_checks"', '"other"'),
            ("cylinder", '"selection":"inlet"', '"selection":"fluid"'),
            ("cylinder", "19.920159680638722", "19.96"),
            ("cylinder", "19.920159680638722", "100"),
        ]:
            with self.subTest(old=old, new=new):
                rt = self.runtime()
                with self.assertRaises(ValueError):
                    rt.evaluate(example(name).replace(old, new), 0, "input")
                self.assertEqual(rt.revision, 0)

    def test_qwen_files_do_not_silently_pass(self):
        data = json.loads((ROOT / "bench/results/dsh.json").read_bytes())
        for task in ("copper", "duct"):
            rt = self.runtime(task)
            call, = [c for r in data if r["task"] == task and r["guide"] == "guided"
                     for c in r["calls"] if c.get("sha256")]
            with self.assertRaisesRegex(WorkflowViolation, "不一致"):
                rt.evaluate(**call["input"])
            self.assertFalse(list(rt.state_dir.rglob("*.json")))
            if task == "duct":
                fix = f"flow 2 patch {rt.repair['draft']}\n13 temp temp_wall heated_wall solid.bottom T_wall"
                self.assertEqual(rt.evaluate(fix, 0, "input")["status"], "input_ready")

    def test_append_delete_and_cache_invalidation(self):
        rt = self.runtime()
        with self.assertRaises(ValueError):
            rt.evaluate(example("channel").replace("steady", "bad"), 0)
        rt.evaluate(f"flow 2 patch {rt.repair['draft']}\n11\n+ steady", 0)
        rt.evaluate("flow 2 edit\nparam D=12[mm]", 1)
        self.assertEqual(rt.inspect("stages")["reused_commands"], 0)
        self.assertAlmostEqual(rt.inspect()["dimensionless"]["Re"], 23.9041916168)

    def test_normalize_only_supported_shorthand(self):
        a = self.runtime()
        b = self.runtime()
        x = a.evaluate(example("slab").replace("] H=", "], H=").replace("\nheat\n", "\nheat ht\n"), 0, "input")
        self.assertEqual(x["input_id"], b.evaluate(example("slab"), 0, "input")["input_id"])
        self.assertEqual(x["normalized_lines"], [2, 5])

    def test_retrieval_uses_repair_stage_and_enforces_host_holdout(self):
        rt = self.runtime(knowledge=ROOT, exclude_case_groups=["reserved"])
        with self.assertRaises(ValueError):
            rt.evaluate(example("channel").replace("inlet fluid.left", "fluid.left"), 0)
        with patch.object(rt.workflow, "retrieve", return_value={
            "knowledge_version": "test", "matches": [{"id":"one", "choice":"a"*300, "sources":["hidden"]}]
        }) as search:
            doc = rt.inspect(query="inlet", stage="repair", exclude_case_groups=["extra"])
            self.assertEqual(search.call_args.args[0]["stage"], "conditions")
            self.assertEqual(search.call_args.args[0]["exclude_case_groups"], ["extra", "reserved"])
            self.assertEqual(len(doc["matches"][0]["choice"]), 180)
            self.assertNotIn("sources", doc["matches"][0])
            self.assertEqual(rt.inspect("evidence")["retrievals"][0]["ids"], ["one"])
