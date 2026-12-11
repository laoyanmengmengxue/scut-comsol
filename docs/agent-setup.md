# CLI and Agent setup

Use a dedicated Python 3.11 or newer environment. Run these commands from a clone of the repository.

```bash
python -m pip install -e .
scut-comsol spec quick
scut-comsol spec topics
scut-comsol run examples/cylinder.flow --export input
```

Install MCP support with `python -m pip install -e '.[mcp]'`. A client can run `python -m scut_comsol mcp` over stdio. Use the absolute path to the environment's Python executable if the client starts outside that environment. Pass `--state-dir` and `--asset-root` before `mcp` to select explicit directories. The default state folder is `.scut-comsol` under the working directory.

## Native COMSOL backend

Install a licensed COMSOL 6.3 backend supported by MPh, then use `python -m pip install -e '.[native]'`. Run a `build_only` program with the explicit build gate.

```bash
scut-comsol --native build run examples/cylinder.flow --export mph
```

For an MCP session, install both extras and start `python -m scut_comsol --native build mcp`. Solved delivery additionally requires the server capability `--native solve`, `execution.mode` equal to `solve`, and a `solved_mph` export. Use only trusted assets and job inputs for a native worker. The adapter exposes COMSOL configuration properties and assumes the host applies its own access controls.

## Optional local retrieval

Install `.[mcp,rag]` and point `--knowledge-dir` at a compatible, locally managed knowledge bundle. `inspect(query=...)` returns compact matches. The core CLI and MCP run independently of the source data and embedding model.
