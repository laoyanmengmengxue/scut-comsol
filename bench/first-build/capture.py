"""Record blind first responses only. Never execute a generated program."""
import json
import sys
import time
from pathlib import Path

from dsh_prompt import GUIDE, HINTS

ROOT = Path(__file__).resolve().parent
NATIVE = """Write direct Python COMSOL 6.3 Java API calls for each task. model is an existing blank Java Model.
No imports, functions, loops, or computed expressions in Python. Use plain assignments and chained calls with literal
arguments, lists, or variables. Supply COMSOL expressions as strings. No session management, solving, or file IO.
Use comp1, geom1, mesh1, std1, stat and named selections. Use Inlet as the native type for InletBoundary.
Use Box selections for boundaries. For domain selections use selresult on geometry features and
geom1_<feature>_dom, or explicit named domains. Mesh must be built. Create stationary study without running it.
For cylinder, set Re as a parameter with a numerical value or expression. For copper, declare area and expected
power as additional model parameters. Both checks are required. No print, prose, or Markdown."""
FLOW = """Write one Flow 2 program per task. No prose or Markdown. Use the given IDs, explicitly include the
expected power on a 3D flux and specify re only if requested. Use the task's domain names, including copper.
""" + GUIDE + "\n" + HINTS


def main(arm, task):
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    if arm not in ("native", "flow") or task not in ("brief", "cylinder", "copper", "duct"):
        raise ValueError("Unknown lane or task")
    folder = ROOT / "runs" / ("v03-" + arm)
    folder.mkdir(parents=True, exist_ok=True)
    if task == "brief":
        print(NATIVE if arm == "native" else FLOW)
        print("## cylinder" + (ROOT / "tasks.md").read_text(encoding="utf8").split("## cylinder", 1)[1])
        source = ""
    else:
        source = sys.stdin.read().strip()
        print("received")
    with (folder / (task + ".json")).open("x", encoding="utf8") as f:
        json.dump({"source": source, "time": time.time()}, f)


if __name__ == "__main__":
    main(*sys.argv[1:])
