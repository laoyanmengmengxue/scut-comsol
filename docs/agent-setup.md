# CLI and Agent setup

## npm

Use Node.js 20+ and Python 3.11+. The private package bundles the compiler and Flow examples. It installs no Python packages, COMSOL software or project data. Choose one installation method.

```bash
# With authenticated Git access
npm install -g git+https://github.com/laoyanmengmengxue/scut-comsol.git

# Or from a checkout
npm install -g .

# Or from a private archive created with npm pack
npm install -g ./scut-comsol-0.2.0.tgz
```

The package is private. Use the repository URL or local package instead of a registry name. From any writable directory, run the following commands.

```bash
scut-comsol --version
scut-comsol examples
scut-comsol demo channel
scut-comsol demo counterflow
```

A demo accepts one bundled name and always exports a frozen input. For a custom case use `scut-comsol run path/to/model.flow --export input`. Relative paths are resolved from your working directory.

### Connecting the npm launcher to MCP

Activate the desired environment and run `python -m pip install "mcp>=1.12,<2"`. Set `SCUT_COMSOL_PYTHON` to the absolute Python executable path in the client environment if the client uses a different PATH. Use a stdio client with the following configuration.

```json
{
  "mcpServers": {
    "scut-comsol": {
      "command": "scut-comsol-mcp",
      "args": []
    }
  }
}
```

On Windows clients that cannot launch a .cmd shim, set the command to `node` and pass the absolute path to `scut-comsol/bin/scut-comsol-mcp.mjs` beneath `npm root -g` as the only argument. Use a writable working directory. To allow native builds, install `python -m pip install "MPh>=1.3,<2"` in the same environment and add `--native`, `build` to the arguments. Native execution defaults to off.

## Python checkout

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
