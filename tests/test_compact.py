import hashlib
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from comsol_agent.runtime import Runtime
from comsol_workflow import validate_native

ROOT = Path(__file__).resolve().parents[1]


def source(name):
    return (ROOT / "examples" / (name + ".flow")).read_text(encoding="utf8")


class CompactTests(unittest.TestCase):
    def setUp(self):
        self.rt = Runtime(self.enterContext(TemporaryDirectory()), ROOT, None)
        self.addCleanup(self.rt.close)

    def submit(self, code):
        result = self.rt.evaluate(code, self.rt.revision, out="input")
        data = Path(result["artifact"]).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), result["input_id"])
        package = json.loads(data)
        validate_native(package, solve=False)
        self.assertFalse(package["engineering_audit"]["pending_checks"])
        self.assertIsNone(self.rt.worker.process)
        self.assertNotIn("mph", sys.modules)
        return package["case"]

    def test_three_programs_and_fresh_case_isolation(self):
        for name, problem in [
            ("duct", "conjugate_heat_transfer"),
            ("slab", "heat_transfer"),
            ("channel", "flow"),
        ]:
            case = self.submit(source(name))
            self.assertEqual(case["problem_type"], problem)
            self.assertEqual("couplings" in case, name == "duct")
            self.assertEqual(case["mesh"]["global_size"]["preset"], 5)
            self.assertEqual(case["execution"]["mode"], "build_only")
        self.assertEqual(case["geometry"]["features"][-1]["input_selections"]["input2"], ["c1"])
        self.assertAlmostEqual(case["engineering"]["declared_dimensionless"]["Re"], 19.92015968)
        self.assertEqual(case["physics"]["interfaces"][0]["selections"], ["fluid"])

    def test_revision_recomputes_geometry_and_scales(self):
        self.submit(source("channel"))
        self.rt.transaction("checkpoint", 1)
        case = self.submit("flow 2 edit\nparam D=12[mm] U=4[mm/s]")
        self.assertAlmostEqual(case["engineering"]["declared_dimensionless"]["Re"], 47.8083832335)
        props = case["geometry"]["named_selections"][1]["criteria"]["properties"]
        self.assertAlmostEqual(float(props["xmin"][:-3]), 0.014, places=6)
        self.rt.transaction("rollback", 2)
        self.submit("flow 2 edit\nparam U=0.004[m/s]")
        self.assertAlmostEqual(self.rt.inspect()["dimensionless"]["Re"], 39.84031936)
        with self.assertRaises(ValueError):
            self.rt.evaluate("flow 2 edit\nparam D=2[mm]", 2)
        with self.assertRaises(ValueError):
            self.rt.evaluate('flow 1\nset parameters[D] {"value":3}', 4)

    def test_slab_area_and_transaction(self):
        case = self.submit(source("slab"))
        self.assertEqual(case["engineering"]["heat_load_checks"][0]["area"], "0.01[m^2]")
        old = self.rt.source
        with self.assertRaisesRegex(ValueError, "power|hf1"):
            self.submit("flow 2 edit\nparam L=0.2[m]")
        with patch.object(self.rt.workflow, "deliver", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.submit(source("channel"))
        self.assertEqual(self.rt.revision, 1)
        self.assertEqual(self.rt.source, old)
        self.assertEqual(self.rt.active["case"], case)

    def test_generalized_non_square_translated_plate(self):
        case = self.submit("""flow 2 sidewall
block b1 body 20[mm] 30[mm] 40[mm] 1[cm] 0 0
solid mat body 1000 600 15
heat
flux f wall body.right 1000 1.2
temp t sink body.left 295
mesh 3
steady""")
        load = case["engineering"]["heat_load_checks"][0]
        self.assertAlmostEqual(float(load["area"][:-5]), 0.0012)
        self.assertEqual(case["mesh"]["global_size"]["preset"], 3)

    def test_duct_coupling_and_inlet_reuse(self):
        case = self.submit(source("duct").replace("two_way", "one_way"))
        self.assertEqual(case["physics"]["heat_transfer"]["fluid_domains"], ["fluid"])
        self.assertEqual(case["couplings"][0]["mode"], "one_way")
        self.assertEqual(case["geometry"]["features"][1]["parameters"]["pos"][1], "-t")
        b = case["conditions"]["boundaries"]
        self.assertEqual(b[0]["selection"], b[2]["selection"])

    def test_invalid_and_ambiguous_inputs(self):
        for code in [
            source("channel").replace("10[mm]", "40[mm]"),
            source("channel").replace("10[mm]", "1[K]"),
            source("channel").replace("rho0 mu0", "rho0 missing"),
            source("channel").replace("mesh 5", "mesh 10"),
            source("duct").replace("solid.bottom", "solid.top"),
            source("duct").replace("couple two_way", ""),
            source("duct").replace("0 -t", "0 0"),
            source("duct").replace("fluid.left T_in", "fluid.right T_in"),
            source("slab").replace("300[K]", "nan[K]"),
            "flow 2 edit\nparam U=1[m/s]",
        ]:
            with self.subTest(code=code), self.assertRaises(ValueError):
                self.submit(code)
            self.assertEqual(self.rt.revision, 0)
        with self.assertRaises(ValueError):
            self.rt.evaluate(source("slab"), 0, out="mph")
        self.assertIsNone(self.rt.worker.process)
