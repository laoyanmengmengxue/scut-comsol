# scut-comsol 0.2

**Build COMSOL flow and heat transfer models from short, checked commands.** AI agents can prepare inputs offline, revise a parameter or request a native model through MCP.

[Install](#install) · [Agent performance](#agent-performance) · [Examples](#engineering-commands) · [MCP](#for-ai-agents) · [Native benchmarks](#benchmarks) · [中文](README.zh-CN.md)

[![Three topology-optimized copper cold plates and their corresponding velocity fields](assets/cold-plates.png)](assets/hero-sources.md)

**Topology-optimized cold plates** · Each column pairs a copper part with the channel speed from its design family. The parts include manufacturing changes. The fields come from archived COMSOL solutions. [Temperature maps](assets/plate-temperature.png) · [Sources and geometry differences](assets/hero-sources.md)

## Install

```bash
npm install -g git+https://github.com/laoyanmengmengxue/scut-comsol.git
scut-comsol demo channel
```

Requires Node.js 20+, Python 3.11+ and Git access to this private repository. The demo writes a checked input and its SHA-256 under `.scut-comsol/`. It needs no COMSOL license. [Install from a clone, configure Python or enable MCP](docs/agent-setup.md)

## Agent performance

![Session output tokens for three models using full JSON and scut-comsol](assets/session-tokens.png)

Six independent agent sessions ran the same three tasks. Each task started with an empty model and allowed up to three submissions. The full JSON workflow passed **6/9** on the first try and **8/9** after repairs. **scut-comsol passed 9/9 on the first try.** All checks ended at a frozen input. These timings exclude COMSOL startup, meshing and solving.

### 1. Model output tokens

| Model | Full JSON | scut-comsol 0.2 | Ratio |
|---|---:|---:|---:|
| GPT-6.2 Sol | 3,302 | 683 | **4.83×** |
| GPT-6.2 Astra | 2,203 | 579 | **3.80×** |
| GPT-6 Sol | 4,743 | 1,009 | **4.70×** |
| **Total** | **10,248** | **2,271** | **4.51×** |

Session output includes retries. Total tokens including cached context fell from 603,609 to 453,309 (24.9%). Cache hits varied across sessions.

### 2. Time to prepare three inputs

| Model | Full JSON | scut-comsol 0.2 | Speedup |
|---|---:|---:|---:|
| GPT-6.2 Sol | 78.53 s | 34.43 s | **2.28×** |
| GPT-6.2 Astra | 67.75 s | 23.21 s | **2.92×** |
| GPT-6 Sol | 127.54 s | 27.24 s | **4.68×** |
| **Sum of timers** | **273.82 s** | **84.88 s** | **3.23×** |

### 3. Performance by task · GPT-6.2 Astra

| Task | Full JSON | scut-comsol 0.2 | Task output tokens |
|---|---:|---:|---:|
| [Cylinder flow](examples/channel.flow) | 20.38 s | **8.73 s** | 649 → 160 |
| [Copper slab](examples/slab.flow) | 17.89 s | **6.36 s** | 582 → 131 |
| [Conjugate heat transfer](examples/duct.flow) | 29.48 s | **8.12 s** | 878 → 201 |

[All nine pairs](bench/results/flow2.md) · [Every attempt](bench/results/flow2.json)

## COMSOL gallery

![Heated surfaces on the three cold plates in the same order as above](assets/plate-temperature.png)

**Heated surface temperature** · The three plots follow the order above. Each uses a 330–366 K scale. The crosses mark the highest sampled temperatures on the mirrored surfaces.

<p align="center">
  <a href="assets/cases/temperature-slice.png"><img src="assets/cases/temperature-slice.png" alt="COMSOL temperature slice" width="46%"></a>
  <a href="assets/cases/bridge-displacement.png"><img src="assets/cases/bridge-displacement.png" alt="COMSOL x-displacement at 220 kHz" width="51%"></a>
</p>

**Left** · Temperature slice in a three-dimensional channel model. &nbsp; **Right** · X displacement of a submerged structure at 220 kHz.

These archived COMSOL exports illustrate separate projects. They are qualitative views and are excluded from agent timings. [Full-size images and data sources](assets/hero-sources.md)

## Engineering commands

Repeated geometry benefits most. One `channels` line expands into fluid passages, solid ribs, material assignments, velocity and temperature inlets, and pressure outlets. These are **source token counts** for seven additional examples, measured with the same tokenizer on both representations. Each pair produced byte-identical frozen input. No agent timing or native verification was performed for this table.

| Example | Expanded JSON | Commands | Fewer source tokens |
|---|---:|---:|---:|
| [Cylinder bank with local size and boundary layers](examples/array.flow) | 3,178 | 144 | 95.5% |
| [Aluminium heat sink with 9 fins](examples/fins.flow) | 1,310 | 103 | 92.1% |
| [8 parallel microchannels on a copper base](examples/microchannels.flow) | 6,164 | 156 | 97.5% |
| [Four-port counterflow with segregated groups](examples/counterflow.flow) | 1,371 | 259 | 81.1% |
| [Spalart–Allmaras flow with transient BDF](examples/rans.flow) | 863 | 155 | 82.0% |
| [Two-fluid phase field with heat transfer](examples/phasefield.flow) | 952 | 225 | 76.4% |
| [Solid–liquid thermal storage and stop condition](examples/pcm.flow) | 682 | 144 | 78.9% |

Use `inspect(section="quick")` for basic syntax, `topics` to find specialized instructions, and `summary` for a bounded state read. On the microchannel example the summary takes 91 tokens. The full geometry reply takes 4,299 and includes all coordinates. [Commands and limits](docs/reference/controls.md) · [Measurements](bench/results/controls.json) · [Reproduce](bench/measure_controls.py)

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

## Python quickstart

From a clone of this repository, with Python 3.11 or newer:

```bash
python -m pip install -e .
scut-comsol spec quick
scut-comsol run examples/channel.flow --export input
scut-comsol run examples/counterflow.flow --export input
```

The last two commands validate engineering inputs and return the path and SHA-256 of the frozen JSON. They run without a COMSOL installation. Additional install options and command flags are in the [setup guide](docs/agent-setup.md).

## For AI Agents

For npm, install `python -m pip install "mcp>=1.12,<2"` in the selected Python environment and set your stdio command to `scut-comsol-mcp`. For a Python checkout, install the MCP extra with `python -m pip install -e '.[mcp]'` and add this configuration using the environment's Python path where needed.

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

### 2. Historical runs

The earlier [agent pilot](bench/results/agent-first-build.md) and [MCP traffic replay](bench/results/README.md) used the first-generation language. [Archived case figures](assets/hero-sources.md) include the droplet velocity field and wavy-channel mesh.

### 3. Cross-lab results

| Lab or environment | Comparison | Coverage | Result |
|---|---|---|---|
| Internal Windows workstation | Previous MCP vs scut-comsol | Cylinder setup and two revisions | Same frozen inputs on both routes |
| Internal 0.2 agent pilot | Full JSON vs scut-comsol | Three models, three tasks each | [Nine paired trials](bench/results/flow2.md) |
| Internal legacy agent pilot | Previous MCP vs scut-comsol | Six Agent sessions across three models and three cold cases | [Measured first-build results](bench/results/agent-first-build.md) |
| Internal Linux COMSOL host | Cold vs warm scut-comsol worker | Cylinder flow and copper conduction | Native build and `.mph` readback passed |
| Independent labs | Direct COMSOL API vs scut-comsol | Matched prompts, model snapshots, budgets and acceptance checks | Pending independent runs |

The independent-lab protocol reports artifact pass rate, elapsed time and model usage by case and model snapshot. Each lab publishes its environment and auditable run records before its results enter the comparison. [Cross-lab protocol](bench/README.md#cross-lab-replication) · [Run metadata](bench/run.schema.json)

## Contributing

[Contributing guide](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Distribution status](NOTICE.md)
