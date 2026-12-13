# GPT-6.3 Astra · direct Python API and Flow 2

Two isolated medium-effort sessions produced first submissions on the same [development tasks](../first-build/tasks.md). One lane wrote Python calls against an existing COMSOL Java model. The other wrote Flow 2 and was checked with scut-comsol 0.3. The [collector](../first-build/capture.py) saved text and returned only an acknowledgement. There was no model repair, RAG, MCP transport measurement or solver run.

## Results

| Case | Direct Python → Flow 2 output tokens | Total tokens with cache | Time to submit (s) | Offline comparison |
|---|---:|---:|---:|---|
| Cylinder | 818 → 205 | 24,107 → 24,011 | 21.575 → 7.826 | Both matched |
| Copper | 741 → 177 | 24,906 → 24,246 | 25.242 → 11.364 | Both matched |
| Heated duct | 1,291 → 245 | 26,257 → 24,549 | 31.252 → 13.705 | Coupling properties differ |
| **Two matched tasks** | **1,559 → 382** | **49,013 → 48,257** | **46.817 → 19.190** | **2/3 paired** |

For those two submissions, output fell by 1,177 tokens (75.5%) and total usage by 756 (1.5%). Submission time fell by 27.627 seconds. This excludes the initial request for each brief and the final acknowledgement. Full sessions across **all three tasks**, including opening and closing, used 2,967 → 747 output tokens and 123,750 → 119,580 total tokens. Cache hits were uncontrolled. The sample is too small to estimate a general speedup.

## Checks and limits

The [replay](../first-build/compare_api.py) parses Python as an AST. It never executes generated Python. Flow 2 passes through the runtime and its ordinary builder using an in-memory call recorder. The recorder supplies dummy dimension and nonempty-entity responses solely to enumerate calls. They do not test a real geometry. Both paths are checked for parameter literals, primitive sizes and positions, selected geometry operations, material properties, physics interfaces, boundary names and property values, box dimensions, mesh run and stationary study creation.

The duct submission sets `FluidFlow` and `HeatTransfer` on the coupling. The project adapter expects `Fluid_physics` and `Heat_physics`. We excluded the task without ruling on native COMSOL support for either spelling. Both direct single-domain scripts use an explicit domain ID of 1. Actual entities, selector extents, material assignments, expression evaluation, mesh resolution and physical equivalence are unverified. The lanes also differ in mesh preset. Static matches cannot be reported as accepted MPH files.

[Raw submissions and counters](astra03.json) · [Replay the paired checks](../first-build/compare_api.py)

```sh
python bench/first-build/compare_api.py
```
