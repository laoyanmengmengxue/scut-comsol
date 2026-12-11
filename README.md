# scut-comsol

**An agent-first modeling workflow for COMSOL CFD and heat transfer.** Write a short `.flow` program, inspect what changed, and export a validated simulation input or a COMSOL model.

[Quickstart](#quickstart) · [MCP setup](docs/agent-setup.md) · [Architecture](docs/architecture.md) · [Examples](examples) · [Experiments](bench) · [Roadmap](ROADMAP.md) · [中文](README.zh-CN.md)

```mermaid
flowchart LR
    A[Agent or engineer] --> B[Flow program]
    B --> C[Validation and dependency graph]
    C --> D[Versioned model state]
    D --> E[Frozen JSON]
    D --> F[COMSOL worker]
    F --> G[MPH and readback]
    D --> H[Stage receipts]
    H --> A
```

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

## Experiments

The repository includes runnable cylinder and conduction examples, a local software smoke check, and a separate evaluation protocol for comparing agent workflows. Model-comparison results and token benchmarks will be entered after controlled runs. [Experiment protocol](bench/README.md) · [Research tracking](research/README.md)

## Contributing

See the [contributing guide](CONTRIBUTING.md) and [roadmap](ROADMAP.md). The Agent interface draws inspiration from [Sculta](https://github.com/wrong-nebula/sculta). scut-comsol's language, runtime, and COMSOL integration are maintained in this repository. [Attribution and distribution status](NOTICE.md)
