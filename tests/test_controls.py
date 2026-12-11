import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from comsol_agent.runtime import Runtime
from comsol_workflow import WorkflowService, validate_native

ROOT = Path(__file__).resolve().parents[1]


def example(name):
    return (ROOT / "examples" / (name + ".flow")).read_text(encoding="utf8")


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.rt = Runtime(self.tmp / "agent", ROOT, None)
        self.addCleanup(self.rt.close)

    def compile(self, source):
        receipt = self.rt.evaluate(source, self.rt.revision, out="input")
        payload = json.loads(Path(receipt["artifact"]).read_bytes())
        validate_native(payload, False)
        self.assertIsNone(self.rt.worker.process)
        return payload["case"]

    def test_replay_every_new_example(self):
        baseline = WorkflowService(None, self.tmp / "json", ROOT)
        for row in json.loads((ROOT / "bench/results/controls.json").read_bytes())["cases"]:
            with self.subTest(example=row["example"]):
                case = self.compile(example(row["example"]))
                old = baseline.deliver(baseline.validate(case)["validation_id"])
                self.assertEqual(old["input_id"], row["sha256"])
                self.assertEqual(case["execution"]["mode"], "build_only")

    def test_counterflow(self):
        c = self.compile(example("counterflow"))
        self.assertEqual(c["physics"]["flow"]["direction_mode"], "opposed_streams")
        self.assertEqual(c["physics"]["heat_transfer"]["fluid_domains"], ["hot", "cold"])
        self.assertEqual(len(c["solver"]["coupling"]["groups"]), 2)
        self.assertEqual(len(c["conditions"]["boundaries"]), 6)
        self.assertEqual(c["couplings"][0]["selections"], ["hot", "cold"])
        geometry = {s["id"]: s for s in c["geometry"]["named_selections"]}
        for port, x in [("hotIn", 0), ("coldOut", 0), ("hotOut", 0.06), ("coldIn", 0.06)]:
            props = geometry[port]["criteria"]["properties"]
            self.assertLess(float(props["xmin"][:-3]), x)
            self.assertGreater(float(props["xmax"][:-3]), x)
        for invalid in (
            example("counterflow").replace("cold right", "cold left"),
            example("counterflow").replace("348[K]", "273[K]"),
            example("counterflow").replace("-4[mm]", "-5[mm]"),
            example("counterflow").replace("comp1_T", "comp1_p"),
        ):
            with self.assertRaises(ValueError):
                self.compile(invalid)
        self.assertEqual(self.rt.revision, 1)

    def test_arrays_and_bounded_state(self):
        c = self.compile(example("microchannels"))
        self.assertEqual(len(c["geometry"]["features"]), 18)
        self.assertEqual(len(c["materials"][0]["selections"]), 10)
        self.assertEqual(len(c["physics"]["flow"]["stream_groups"]), 8)
        self.assertEqual(len(c["conditions"]["boundaries"]), 25)
        summary = self.rt.inspect("summary")
        self.assertEqual(len(summary["selections"]), 8)
        self.assertEqual(summary["selection_count"], 35)
        self.assertIn("grid", self.rt.inspect("topics")["topics"])
        self.assertIn("layers", self.rt.inspect("grid")["syntax"])
        changed = self.compile("flow 2 edit\nparam U=0.2[m/s]")
        self.assertEqual({x["id"]: x["value"] for x in changed["parameters"]}["U"], 0.2)
        bank = self.compile(example("array"))
        self.assertEqual(sum(f["operation"] == "Difference" for f in bank["geometry"]["features"]), 15)
        self.assertEqual(bank["mesh"]["elements"][0]["type"], "FreeTri")
        self.assertEqual(c["mesh"]["elements"][0]["type"], "FreeTet")
        self.assertEqual(bank["mesh"]["boundary_layers"][0]["selection"], "p1")

    def test_phasefield_and_storage(self):
        c = self.compile(example("phasefield"))
        self.assertEqual([s["type"] for s in c["study"]["steps"]], ["phase_initialization", "time_dependent"])
        self.assertNotIn("couplings", c)
        self.assertTrue(all(m["scope"] == "global" and "selections" not in m for m in c["materials"]))
        self.assertEqual(c["physics"]["two_phase"]["phase2_initial_selection"], "oilPart")
        pcm = self.compile(example("pcm"))
        self.assertIn("180000.0[J/kg]", pcm["materials"][0]["heat_capacity"])
        self.assertEqual(pcm["convergence"]["monitors"][0]["criterion"], "greater_than")
        self.assertEqual(pcm["conditions"]["initial_values"][0]["values"]["Tinit"], "300[K]")

    def test_rans_and_numerics(self):
        c = self.compile(example("rans"))
        self.assertEqual(c["physics"]["interfaces"][0]["type"], "TurbulentFlowSpalartAllmaras")
        self.assertEqual(c["mesh"]["strategy"], "user_controlled")
        self.assertEqual(c["solver"]["time_stepping"]["maximum_step"], "0.001[s]")
        self.assertEqual(c["study"]["steps"][0]["tlist"], "range(0.0,0.01,1.0)")
        self.assertEqual(c["solver"]["nonlinear"]["maximum_iterations"], 30)

    def test_invalid_controls_are_atomic(self):
        for name, term, replacement in [
            ("array", "5 3", "500 3"),
            ("array", "9[mm]", "2[mm]"),
            ("array", "layers p1", "layers flow"),
            ("microchannels", "8 0.8", "12 0.8"),
            ("fins", "9 1[mm]", "9 -1[mm]"),
            ("counterflow", "group thermal comp1_T", ""),
            ("rans", "0.01 1", "0.03 1"),
            ("rans", "rans domain sa", "rans domain unknown"),
            ("rans", "transient 0 0.01 1", "steady"),
            ("phasefield", "0.03[N/m]", "0.03[K]"),
            ("phasefield", "couple two_way", "couple one_way"),
            ("phasefield", "transient 0 0.001 0.1", "steady"),
            ("pcm", "initial 300", ""),
            ("pcm", "180000", "-1"),
            ("pcm", "0.0001 30", "1.1 30"),
        ]:
            with self.subTest(name=name, term=term), self.assertRaises(ValueError):
                self.compile(example(name).replace(term, replacement))
            self.assertEqual(self.rt.revision, 0)
