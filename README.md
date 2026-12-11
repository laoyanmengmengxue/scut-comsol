# scut-comsol

**A declarative COMSOL workspace for AI agents.** Build the geometry, selections, physics, mesh and study in one `.flow` program. Change a named parameter in one line, then export a checked input or an `.mph` model from the same session.

<p align="center">
  <img src="assets/readme_hero.png" alt="scut-comsol workflow comparison and a gallery of fluid and thermal simulation cases" width="100%" />
</p>

[Quickstart](#quickstart) · [MCP](#for-ai-agents) · [Benchmarks](#benchmarks) · [Architecture](docs/architecture.md) · [中文](README.zh-CN.md)

Sculta shows how a compact modeling language and four tools give an agent a practical workspace. scut-comsol applies that pattern to simulation, with engineering checks before export and a warm worker for native COMSOL builds. [Sculta](https://github.com/wrong-nebula/sculta) · [Gallery sources](assets/hero-sources.md)

## At a glance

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
scut-comsol spec
scut-comsol run examples/cylinder.flow --export input
scut-comsol run examples/copper_plate.flow --export input
```

The last two commands validate engineering inputs and return the path and SHA-256 of the frozen JSON. They run without a COMSOL installation. Additional install options and command flags are in the [setup guide](docs/agent-setup.md).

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

With the cylinder model loaded, this program changes the inlet speed while keeping the declared Reynolds number consistent:

```text
flow 1
set parameters[U] {"value":0.004}
set engineering.declared_dimensionless {"Re":39.840319361277444}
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

### 2. Cross-lab results

| Lab or environment | Comparison | Coverage | Result |
|---|---|---|---|
| Internal Windows workstation | Previous MCP vs scut-comsol | Cylinder setup and two revisions | Same frozen inputs on both routes |
| Internal Linux COMSOL host | Cold vs warm scut-comsol worker | Cylinder flow and copper conduction | Native build and `.mph` readback passed |
| Independent labs | Direct COMSOL API vs scut-comsol | Matched prompts, model snapshots, budgets and acceptance checks | Pending independent runs |

The independent-lab protocol reports artifact pass rate, elapsed time and model usage by case and model snapshot. Each lab publishes its environment and auditable run records before its results enter the comparison. [Cross-lab protocol](bench/README.md#cross-lab-replication) · [Run metadata](bench/run.schema.json)

## Contributing

See the [contributing guide](CONTRIBUTING.md) and [roadmap](ROADMAP.md). The Agent interface draws inspiration from [Sculta](https://github.com/wrong-nebula/sculta). scut-comsol's language, runtime, and COMSOL integration are maintained in this repository. [Attribution and distribution status](NOTICE.md)
