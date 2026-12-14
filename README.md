<h1 align="center"><img width="100%" src="assets/overview.png" alt="scut-comsol 0.2 · Flow and heat transfer for AI agents"></h1>

<p align="center">
  <a href="#token-savings">Tokens</a> ·
  <a href="#quickstart">Start</a> ·
  <a href="#demo">Demo</a> ·
  <a href="#examples">Examples</a> ·
  <a href="#benchmarks">Tests</a> ·
  <a href="#gallery">Gallery</a> ·
  <a href="#docs">Docs</a> ·
  <a href="LICENSE">MIT License</a> ·
  <a href="README.zh-CN.md">中文</a>
</p>

**scut-comsol** lets an AI agent prepare a COMSOL input, change one parameter and roll back an entire case. Use the CLI for a file or MCP for a live session. A licensed COMSOL worker can build and reopen the `.mph` on request.

**New in 0.3** · [Task constraints, line repairs and stage-specific retrieval](docs/reference/repair.md). After a rejected first submission, the agent can resend just the changed lines. The runtime reuses an unchanged compiler prefix and checks the complete input before delivery.

### 0.3 · Direct Python API vs Flow 2

GPT-6.3 Astra submitted both formats for three tasks. The cylinder and copper plate matched both static checks. The duct had different coupling properties and is [reported separately](bench/results/astra03.md).

| Two matched tasks | Direct Python | Flow 2 | Saved | Reduction |
|---|---:|---:|---:|---:|
| Output tokens | 1,559 | 382 | 1,177 | 75.5% |
| Total including cached input | 49,013 | 48,257 | 756 | 1.5% |
| Time to submit | 46.82 s | 19.19 s | 27.63 s | 59.0% |

One submission per case and format. No native builds or solves. The cover image and next table retain the 0.2 full-JSON baseline.

## Token savings

Three models each prepared three flow and heat transfer cases. Counts include retries through acceptance or the three-attempt limit.

| Tokens | Full JSON → scut-comsol | Saved (reduction) |
|---|---:|---:|
| **Output** | **10,248 → 2,271** | **7,977 (77.8%)** |
| Input | 593,361 → 451,038 | 142,323 (24.0%) |
| **Total** | **603,609 → 453,309** | **150,300 (24.9%)** |

The **77.8%** reduction in the banner applies to model output. Total usage including cached input fell **24.9%**. Cache hits varied, so the counts alone cannot establish cost savings.

[Qwen and Astra 6.3](#dsh-with-and-without-mcp) · [By model and task](#benchmarks) · [Session records](bench/results/flow2.json) · [Cover artwork](assets/hero-sources.md)

## Quickstart

With Node.js 20+, Python 3.11+ and Git installed, try the cylinder case offline.

```bash
npm install -g git+https://github.com/laoyanmengmengxue/scut-comsol.git
scut-comsol demo channel
```

Look for **`input_ready`** and **Re = 19.92016**. The JSON at `artifact` contains the geometry, material, boundary conditions, mesh and study. Its SHA-256 is the `input_id`.

<details>
<summary><strong>Python installation and MCP configuration</strong></summary>

Run from a clone with Python 3.11+. Point the MCP client to the same interpreter.

```bash
python -m pip install -e ".[mcp]"
scut-comsol run examples/channel.flow --export input
python examples/revise_channel.py
```

```json
{
  "mcpServers": {
    "scut-comsol": { "command": "python", "args": ["-m", "scut_comsol", "mcp"] }
  }
}
```

Using npm? Install `python -m pip install "mcp>=1.12,<2"` and set the command to `scut-comsol-mcp` with no arguments. [Windows and virtual environments](docs/agent-setup.md)

</details>

<details>
<summary><strong>View the 11-line cylinder input</strong></summary>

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

</details>

## Demo

**24 seconds · Two cylinder cases.** Follow a v0.1 build through the saved, unsolved MPH and its readback. At 12 seconds, the replay switches to a separate DFG benchmark with a saved mesh and steady velocity field.

[![Cylinder request, native MPH readback, then a separate 5,312-element DFG mesh and steady flow with moving tracers](assets/demo.gif)](assets/demo.mp4)

[MP4](assets/demo.mp4) · [Transcript and source records](assets/hero-sources.md#demo) · [Build input](examples/cylinder.flow)

### Change one parameter, then undo it

> Double the inlet speed. Keep the geometry and fluid properties fixed. Then restore my original case.

In one MCP session, load [channel.flow](examples/channel.flow) and save a checkpoint with `tx`. The agent sends just two lines to `eval` for the change.

```text
flow 2 edit
param U=0.004[m/s]
```

| Action | Revision | Reynolds number | Input SHA-256 prefix |
|---|---|---:|---|
| Start at 0.002 m/s | 1 | 19.92016 | `3934814b3f3d` |
| Double the speed | 2 | 39.84032 | `19a645af8570` |
| Reject stale revision 1 | 2 | 39.84032 | `19a645af8570` |
| Restore the checkpoint | 3 | 19.92016 | `3934814b3f3d` |

The [runnable MCP example](examples/revise_channel.py) verifies `REVISION_CONFLICT` and compares the restored input to the original byte for byte. It runs without COMSOL.

## Examples

![Geometry illustrations of a pin array, fins, microchannels and counterflow](assets/examples.png)

Run `scut-comsol demo microchannels` to define eight water passages and nine ribs on a copper base. One `channels` command assigns materials and ports. Use `scut-comsol examples` to list all 12 inputs. The illustrations show geometry only.

| What to model | Open an input | Engineering controls |
|---|---|---|
| Flow | [Cylinder](examples/channel.flow) · [Array](examples/array.flow) · [RANS](examples/rans.flow) | Named boundaries, local refinement, boundary layers, transient BDF |
| Solid conduction | [Slab](examples/slab.flow) · [Fins](examples/fins.flow) | Heat load, materials, repeated geometry |
| Conjugate heat transfer | [Duct](examples/duct.flow) · [Cold plate](examples/microchannels.flow) · [Counterflow](examples/counterflow.flow) | One-way or two-way coupling, four ports, segregated solver |
| Interfaces and storage | [Phase field](examples/phasefield.flow) · [Phase change](examples/pcm.flow) | Immiscible fluids, latent heat, stop conditions |

### Source tokens for seven engineering inputs

Repeated geometry benefits most. One `channels` line expands into fluid passages, solid ribs, material assignments, velocity and temperature inlets, and pressure outlets. These are **source token counts** for seven additional examples, measured with the same tokenizer on both representations. Each pair produced byte-identical frozen input. No agent timing or native verification was performed for this table.

| Example | Expanded JSON | Commands | Saved | Reduction |
|---|---:|---:|---:|---:|
| [Cylinder bank with local size and boundary layers](examples/array.flow) | 3,178 | 144 | 3,034 | 95.5% |
| [Aluminium heat sink with 9 fins](examples/fins.flow) | 1,310 | 103 | 1,207 | 92.1% |
| [8 parallel microchannels on a copper base](examples/microchannels.flow) | 6,164 | 156 | 6,008 | 97.5% |
| [Four-port counterflow with segregated groups](examples/counterflow.flow) | 1,371 | 259 | 1,112 | 81.1% |
| [Spalart–Allmaras flow with transient BDF](examples/rans.flow) | 863 | 155 | 708 | 82.0% |
| [Two-fluid phase field with heat transfer](examples/phasefield.flow) | 952 | 225 | 727 | 76.4% |
| [Solid–liquid thermal storage and stop condition](examples/pcm.flow) | 682 | 144 | 538 | 78.9% |

Use `inspect(section="quick")` for basic syntax, `topics` to find specialized instructions, and `summary` for a bounded state read. On the microchannel example the summary takes 91 tokens. The full geometry reply takes 4,299 and includes all coordinates. [Commands and limits](docs/reference/controls.md) · [Measurements](bench/results/controls.json) · [Reproduce](bench/measure_controls.py)

### Choose a delivery target

| Target | Artifact | Environment |
|---|---|---|
| `input` | Checked JSON and SHA-256 | Python backend, default |
| `mph` | Unsolved model and readback receipt | Licensed COMSOL 6.3, MPh and `--native build` |
| `solved_mph` | Model after a requested solve | Same backend, `--native solve` and case mode `solve` |

Flow 2 creates build-only cases. See [native setup](docs/agent-setup.md#native-comsol-backend) and [model lifecycle](docs/architecture.md) for execution and verification details.

## Benchmarks

### Agent performance

Three models each prepared a cylinder, a copper slab and a heated duct. Six sessions covered nine pairs. **First-pass acceptance rose from 6/9 to 9/9.** With up to three attempts, full JSON reached 8/9. Each pair ran once. Timings include retries and exclude COMSOL builds and solves.

![Session output tokens for three models using full JSON and scut-comsol](assets/session-tokens.png)

### Output tokens per model

| Model | Full JSON | scut-comsol 0.2 | Saved | Reduction | Ratio |
|---|---:|---:|---:|---:|---:|
| GPT-6.2 Sol | 3,302 | 683 | 2,619 | 79.3% | 4.83× |
| GPT-6.2 Astra | 2,203 | 579 | 1,624 | 73.7% | 3.80× |
| GPT-6 Sol | 4,743 | 1,009 | 3,734 | 78.7% | 4.70× |
| **Token total** | **10,248** | **2,271** | **7,977** | **77.8%** | **4.51×** |
| `Claude Opus 5.5` (final submissions, examples visible) | 8,479 chars | 900 chars | 7,579 chars | 89.4% | 9.42× |

### Time to prepare three inputs

| Model | Full JSON | scut-comsol 0.2 | Speedup |
|---|---:|---:|---:|
| GPT-6.2 Sol | 78.53 s | 34.43 s | **2.28×** |
| GPT-6.2 Astra | 67.75 s | 23.21 s | **2.92×** |
| GPT-6 Sol | 127.54 s | 27.24 s | **4.68×** |
| **Sum of timers** | **273.82 s** | **84.88 s** | **3.23×** |
| `Claude Opus 5.5` (reported separately, examples visible) | 55.0 s | 16.9 s | **3.25×** |

### Performance by task · GPT-6.2 Astra

| Task | Full JSON | scut-comsol 0.2 | Task output tokens |
|---|---:|---:|---:|
| [Cylinder flow](examples/channel.flow) | 20.38 s | **8.73 s** | 649 → 160 |
| [Copper slab](examples/slab.flow) | 17.89 s | **6.36 s** | 582 → 131 |
| [Conjugate heat transfer](examples/duct.flow) | 29.48 s | **8.12 s** | 878 → 201 |

### Task output including repairs

Each cell counts submission and repair output only. The session totals above also include the opening and closing messages.

| Model | Task | Full JSON | Flow 2 | Saved | Reduction |
|---|---|---:|---:|---:|---:|
| GPT-6.2 Sol | Cylinder | 822 | 175 | 647 | 78.7% |
| GPT-6.2 Sol | Copper | 1,291 | 162 | 1,129 | 87.5% |
| GPT-6.2 Sol | Duct | 1,088 | 251 | 837 | 76.9% |
| GPT-6.2 Astra | Cylinder | 649 | 160 | 489 | 75.3% |
| GPT-6.2 Astra | Copper | 582 | 131 | 451 | 77.5% |
| GPT-6.2 Astra | Duct | 878 | 201 | 677 | 77.1% |
| GPT-6 Sol | Cylinder | 1,542 | 270 | 1,272 | 82.5% |
| GPT-6 Sol | Copper | 1,901 | 250 | 1,651 | 86.8% |
| GPT-6 Sol | Duct | 1,118 | 335 | 783 | 70.0% |

The GPT-6 Sol full-JSON copper case used all three attempts without passing.

[All nine pairs](bench/results/flow2.md) · [Every attempt](bench/results/flow2.json)

### DSH with and without MCP

DSH runs the agent loop. scut-comsol checks and freezes model inputs. Both Qwen models attempted the cylinder, slab and duct tasks. The text controls had zero tools. Only four scut-comsol tools were available in the MCP arm. Both excluded the legacy servers.

| Model | DSH mode | Pass | Seconds | Output tokens | Total tokens | Cached input |
|---|---|---:|---:|---:|---:|---:|
| Qwen3.8 Flash Q8 | JSON · no tools | 0/3 | 55.708 | 1,771 | 4,358 | 0 |
| Qwen3.8 Flash Q8 | Flow 2 · no tools | **2/3** | 32.454 | 422 | 3,942 | 0 |
| Qwen3.8 Flash Q8 | Flow 2 · MCP | 1/3 | 59.124 | 1,198 | 15,886 | 8,601 |
| Qwen4-35B Q8 | JSON · no tools | 0/3 | 29.882 | 2,759 | 5,382 | 0 |
| Qwen4-35B Q8 | Flow 2 · no tools | 0/3 | 12.997 | 445 | 4,001 | 0 |
| Qwen4-35B Q8 | Flow 2 · MCP | 0/3 | 23.519 | 1,606 | 20,025 | 12,633 |

**Both models used more total tokens with MCP.** Compared with JSON, output fell 32.4% for Flash and 41.8% for Qwen4. Additional turns increased input. Compare the Flow 2 rows to hold syntax fixed. Three files passed hash verification and one passed the task checks. Text timers end before offline scoring. MCP timers include validation and retries. Each cell covers three tasks run once, including failures.

### GPT-6.3 Astra follow-up

Both front ends reached 3/3. Full JSON → Flow 2 reduced output from **1,845 to 654 (64.6%)** and total tokens from 146,282 to 117,835. The initial JSON run took 403.11 s including an unusually long first response. An independent JSON repeat took 66.95 s and 2,361 output tokens. Flow 2 took 21.95 s. This separate input-format comparison is excluded from the original nine pairs.

[Per-case results and failures](bench/results/agent-inputs.md) · [DSH records](bench/results/dsh.json) · [Astra records](bench/results/astra63.json)

### Native build and readback

| Case | First build | Warm build | Artifact check |
|---|---:|---:|---|
| Cylinder flow, same frozen input | 12.949 s | **1.869 s** | Inlet and outlet bindings, stationary study, empty solution |
| Copper plate conduction | — | **4.388 s** | Heat-flux and temperature faces, 4,815 mesh elements, empty solution |

These [earlier v0.1 measurements](bench/results/README.md#native-build) used a two-core COMSOL 6.3 worker on Linux. Each timing covers one export, save and reopen cycle. All three files were unsolved. Independent replication is pending.

<details>
<summary><strong>Cross-lab results and replication protocol</strong></summary>

| Lab or environment | Comparison | Coverage | Result |
|---|---|---|---|
| Internal Windows workstation | Previous MCP vs scut-comsol | Cylinder setup and two revisions | Same frozen inputs on both routes |
| Internal 0.2 agent pilot | Full JSON vs scut-comsol | Three models, three tasks each | [Nine paired trials](bench/results/flow2.md) |
| Internal legacy agent pilot | Previous MCP vs scut-comsol | Six Agent sessions across three models and three cold cases | [Measured first-build results](bench/results/agent-first-build.md) |
| Internal Linux COMSOL host | Cold vs warm scut-comsol worker | Cylinder flow and copper conduction | Native build and `.mph` readback passed |
| Independent labs | Direct COMSOL API vs scut-comsol | Matched prompts, model snapshots, budgets and acceptance checks | Pending independent runs |

The independent-lab protocol reports artifact pass rate, elapsed time and model usage by case and model snapshot. Each lab publishes its environment and auditable run records before its results enter the comparison. [Cross-lab protocol](bench/README.md#cross-lab-replication) · [Run metadata](bench/run.schema.json)

</details>

## Gallery

### From a 2D topology to a 3D cold plate

The FIM-251 design has 80 internal copper islands. Watch water split around them at mid-height, then [watch the 26-second rotation](assets/fim-251.mp4) to see the heated underside and the three layers separately.

[![FIM-251 copper islands with moving tracers on the channel midplane](assets/fim-251.gif)](assets/fim-251.mp4)

The geometry follows the original simulation contours. The two planes come from a saved 3D COMSOL study. The run had a 5.44% relative energy residual. [Field locations and limitations](assets/hero-sources.md#fim-251)

### Compare three designs

**Three topology-optimized cold plates** · Compare the part, midplane speed and heated surface by column. All three use a 0.01 m/s inlet. The CAD includes fabrication changes. The fields are from the original COMSOL studies, separate from the framework tests.

![Cold plate geometry and midplane speed](assets/cold-plates.png)

![Heated surfaces on the three cold plates in the same order as above](assets/plate-temperature.png)

Crosses mark sampled temperature maxima. [Field notes and source fingerprints](assets/hero-sources.md).

<details>
<summary><strong>More COMSOL exports · temperature slice and submerged structures</strong></summary>

<p align="center">
  <a href="assets/cases/temperature-slice.png"><img src="assets/cases/temperature-slice.png" alt="COMSOL temperature slice" width="46%"></a>
  <a href="assets/cases/bridge-displacement.png"><img src="assets/cases/bridge-displacement.png" alt="COMSOL x-displacement at 220 kHz" width="51%"></a>
</p>

**Left** · Temperature slice in a three-dimensional channel model. &nbsp; **Right** · X displacement of a submerged structure at 220 kHz.

These archived COMSOL exports illustrate separate projects. They are qualitative views and are excluded from agent timings. [Full-size images and data sources](assets/hero-sources.md)

</details>

## Docs

[Installation](docs/agent-setup.md) · [Flow syntax](docs/reference/language.md) · [Engineering controls](docs/reference/controls.md) · [MCP tools](docs/reference/api.md) · [Architecture](docs/architecture.md)

[Agent guide](AGENTS.md) · [Skill](SKILL.md) · [llms.txt](llms.txt) · [Contribute](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Distribution](NOTICE.md)
