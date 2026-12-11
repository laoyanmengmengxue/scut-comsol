# scut-comsol

**A declarative COMSOL workspace for AI agents.** Build the geometry, selections, physics, mesh and study in one `.flow` program. Change a named parameter in one line, then export a checked input or an `.mph` model from the same session.

<p align="center">
  <img src="assets/readme_hero.png" alt="scut-comsol workflow comparison and a gallery of fluid and thermal simulation cases" width="100%" />
</p>

[Quickstart](#quickstart) · [Case gallery](#case-gallery) · [Benchmarks](#benchmarks) · [MCP](#for-ai-agents) · [中文](README.zh-CN.md)

Sculta shows how a compact modeling language and four tools give an agent a practical workspace. scut-comsol applies that pattern to simulation, with engineering checks before export and a warm worker for native COMSOL builds. [Sculta](https://github.com/wrong-nebula/sculta) · [Gallery sources](assets/hero-sources.md)

## First build with Flow 2

**9/9 inputs passed on the first attempt.** Three Codex models built a cylinder channel, a copper slab and a conjugate heat-transfer duct from scratch. Flow 2 expands each physical declaration into the existing COMSOL case schema.

| Internal offline comparison | Full-case JSON | Flow 2 | Change |
|---|---:|---:|---:|
| First-pass inputs | 6/9 | **9/9** | +3 |
| Accepted within three attempts | 8/9 | **9/9** | +1 |
| Model output, whole sessions | 10,248 | **2,271** | −77.8% |
| Total tokens, including cached context | 603,609 | **453,309** | −24.9% |
| Sum of three model timers | 273.82 s | **84.88 s** | −69.0% |

[Results by task and model](bench/results/flow2.md) · [All submissions and usage](bench/results/flow2.json) · [Replay the checks](bench/first-build/replay.py)

Three development cases, one run per model and workflow. The endpoint was a checked calculation input. Native build timings below are from separate Flow 1 runs.

### Cylinder flow in eleven lines

```text
flow 2 cylinder
param D=10[mm] U=0.002[m/s] rho0=998[kg/m^3] mu0=1.002[mPa*s]
rect r1 fluid 220[mm] 41[mm]
hole c1 dif1 fluid cylinder D 20[mm] 20[mm]
fluid water fluid rho0 mu0
laminar fluid
inlet inl1 inlet fluid.left U
outlet out1 outlet fluid.right 0
re D
mesh 5
steady
```

The compiler derives the named selections and Re = 19.92016 from geometry, material and inlet speed. Use `eval(code, revision=0, out="input")` for one-call delivery. [Copper slab](examples/slab.flow) · [Heated duct](examples/duct.flow) · [Language guide](docs/reference/language.md)

## Historical Flow 1 tool replay

| Same cylinder modeling task | Previous full-case MCP | **scut-comsol** | Difference |
|---|---:|---:|---:|
| MCP tool definitions | 3,919 tokens | **293 tokens** | **92.5% fewer** |
| First input handoff, including one tool definition set | 5,303 tokens | **1,570 tokens** | **70.4% fewer** |
| First input handoff, calls and receipts alone | 1,384 tokens | **1,277 tokens** | **7.7% fewer** |
| Two parameter revisions, including both input handoffs | 2,797 tokens | **1,141 tokens** | **59.2% fewer** |

The two MCP routes produced byte-identical frozen input for the cylinder and both revisions. These counts track tool messages on a controlled replay. [Measurement protocol and data](bench/results/README.md)

## Features

- **Declarative simulation programs.** Define parameters, geometry, named selections, materials, physics, boundary conditions, mesh, studies, and solvers. Update a single named node in an existing case.
- **Transactional state.** Apply changes atomically, inspect affected stages, and roll back to a named checkpoint. The runtime rejects conflicting revisions and inconsistent declared quantities.
- **Explicit delivery targets.** Freeze a calculation input offline, build an unsolved `.mph`, or request a solved `.mph` when native execution is enabled. COMSOL supplies its own native modeling and numerical kernel.
- **Reusable native session.** A dedicated worker uses COMSOL through MPh, builds each case in its own model, and reopens the saved artifact to check its state.
- **Four MCP tools.** `eval`, `inspect`, `tx`, and `export` share the same runtime as the CLI. Section schema and optional local knowledge retrieval are available on demand.

## Quickstart

From a clone of this repository, with Python 3.11 or newer:

```bash
python -m pip install -e .
scut-comsol spec compact
scut-comsol run examples/channel.flow --export input
scut-comsol run examples/copper_plate.flow --export input
```

The last two commands validate engineering inputs and return the path and SHA-256 of the frozen JSON. They run without a COMSOL installation. Additional install options and command flags are in the [setup guide](docs/agent-setup.md).

## Case gallery

### Cylinder wake · solved velocity field

<img src="assets/cases/dfg-cylinder-re20.png" alt="Solved COMSOL velocity magnitude downstream of a DFG cylinder at Reynolds number 20, with coordinates and speed scale" width="100%" />

This archived DFG 2D-1 field shows the low-velocity wake and acceleration around the cylinder. It is a separate solved model from the smaller, unsolved cylinder used for the build timing.

| Droplet transport · solved velocity field | Wavy channel · mesh |
|---|---|
| <img src="assets/cases/droplet-channel-velocity.png" alt="Archived COMSOL velocity field in a droplet transport channel with staggered features" width="100%" /> | <img src="assets/cases/wavy-channel-mesh.png" alt="Archived COMSOL triangular mesh across repeating wavy channels" width="100%" /> |
| Velocity magnitude with the original COMSOL scale. | Native mesh record showing the discretized fluid paths. |

The [copper plate example](examples/copper_plate.flow) provides a corresponding unsolved build case with 4,815 mesh elements and verified boundary selections. [Gallery provenance](assets/hero-sources.md)

## For AI Agents

Install the MCP extra with `python -m pip install -e '.[mcp]'` and add this configuration using the environment's Python path where needed.

```json
{
  "mcpServers": {
    "scut-comsol": {
      "command": "python",
      "args": ["-m", "scut_comsol", "mcp"]
    }
  }
}
```

Give the agent [AGENTS.md](AGENTS.md) or the [skill](SKILL.md). The machine-readable navigation starts at [llms.txt](llms.txt).

With the Flow 2 channel example loaded, this program changes the inlet speed while keeping the declared Reynolds number consistent:

```text
flow 2 edit
param U=0.004[m/s]
```

Send it to `eval` with the current revision, then inspect the receipt or export the requested target. [Language reference](docs/reference/language.md) · [Tool reference](docs/reference/api.md)

## Runtime Requirements

The offline compiler runs on Python. The MCP server requires the `mcp` extra. Native `.mph` delivery requires a separately installed, licensed COMSOL 6.3 environment and the `native` extra. Optional RAG accepts a compatible local knowledge bundle. [Agent and native setup](docs/agent-setup.md)

## Benchmarks

### 1. Native COMSOL build and readback

| Case | First build | Warm build | Artifact check |
|---|---:|---:|---|
| Cylinder flow, same frozen input | 12.949 s | **1.869 s** | Inlet and outlet bindings, stationary study, empty solution |
| Copper plate conduction | — | **4.388 s** | Heat-flux and temperature faces, 4,815 mesh elements, empty solution |

Single runs on one Linux host with COMSOL 6.3 and two worker cores. The cylinder warm measurement created and reopened a fresh `.mph`. Times include the MCP export call, native work, save and readback. [Recorded measurements](bench/results/README.md#native-build)

### 2. First build with Codex agents

[Flow 2 results](bench/results/flow2.md) include all six sessions and a breakdown by task. The following table preserves the earlier Flow 1 pilot.

Each model received the same three cases from a blank model. The two independent Agent lanes used the legacy full-case input and scut-comsol respectively. Each cell shows legacy → scut-comsol.

| Model | First pass, equivalent literals | Three-case time | Tool traffic |
|---|---:|---:|---:|
| GPT‑6.2 Sol | 2/3 → 2/3 | 67.2 → 69.8 s | 4,226 → 4,177 tokens |
| GPT‑6.2 Astra | 2/3 → 2/3 | 66.3 → 78.1 s | 4,130 → 4,161 tokens |
| GPT‑6.0 Sol | 1/3 → 1/3 | 257.4 → 192.3 s | 8,332 → 6,353 tokens |

This local pilot ends at validated input delivery. The result details separate first submission, repair, and local validation, and retain the original strict score alongside the equivalent-literal recheck. [Per-case results](bench/results/agent-first-build.md) · [Task prompts and evaluator](bench/first-build/README.md)

### 3. Cross-lab results

| Lab or environment | Comparison | Coverage | Result |
|---|---|---|---|
| Internal Windows workstation | Previous MCP vs scut-comsol | Cylinder setup and two revisions | Same frozen inputs on both routes |
| Internal Flow 2 pilot | Full-case JSON vs Flow 2 | Nine paired offline inputs | [Six sessions and replay](bench/results/flow2.md) |
| Internal local Agent pilot | Previous MCP vs scut-comsol | Six Agent sessions across three models and three cold cases | [Measured first-build results](bench/results/agent-first-build.md) |
| Internal Linux COMSOL host | Cold vs warm scut-comsol worker | Cylinder flow and copper conduction | Native build and `.mph` readback passed |
| Independent labs | Direct COMSOL API vs scut-comsol | Matched prompts, model snapshots, budgets and acceptance checks | Pending independent runs |

The independent-lab protocol reports artifact pass rate, elapsed time and model usage by case and model snapshot. Each lab publishes its environment and auditable run records before its results enter the comparison. [Cross-lab protocol](bench/README.md#cross-lab-replication) · [Run metadata](bench/run.schema.json)

## Contributing

See the [contributing guide](CONTRIBUTING.md) and [roadmap](ROADMAP.md). The Agent interface draws inspiration from [Sculta](https://github.com/wrong-nebula/sculta). scut-comsol's language, runtime, and COMSOL integration are maintained in this repository. [Attribution and distribution status](NOTICE.md)
