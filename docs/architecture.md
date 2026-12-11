# Architecture

`scut-comsol` separates the Agent interaction loop, the engineering input contract, and execution in COMSOL.

```mermaid
flowchart TD
    CLI[CLI] --> Runtime
    MCP[MCP stdio] --> Runtime
    Runtime --> Language[Flow parser]
    Language --> Contract[Engineering contract]
    Contract --> State[Revision and stage order]
    State --> Input[Frozen calculation input]
    Input --> Worker[Native worker]
    Worker --> COMSOL[COMSOL Java API]
    COMSOL --> MPH[MPH with readback receipt]
    Knowledge[Optional local knowledge bundle] --> Runtime
```

## Model lifecycle

1. Compile a `flow 2` program or parse a `flow 1` declaration to a candidate case. Resolve structural references, order the declared stages, and check engineering consistency before committing a revision.
2. Return the stage order, changed sections and pending checks. A revision conflict or invalid update leaves the preceding state available for repair.
3. Freeze a validated input using its SHA-256. Stop at this point for an input-only delivery.
4. For a native request, send the validated package to a dedicated worker process. It reuses its MPh client while using a separate model for each export. The existing COMSOL API adapter builds the geometry, selections, material and physics nodes, mesh and study, then saves and reopens the file.
5. Start a numerical study only for an explicitly enabled solve target. A saved solution shows that a solve produced an artifact. Physics acceptance requires checks tied to the case and quantities of interest.

The modeling adapter lives in `comsol_workflow.py`. `comsol_agent/compact.py` and `controls.py` expand compact engineering commands, `language.py` parses full declarations, `runtime.py` manages state and exports, `native.py` manages the native process, and `__main__.py` exposes CLI and MCP.

Checkpoints are scoped to an MCP process. Frozen inputs survive restart and can be imported into a new session. The dependency report identifies affected stages, while the current native worker rebuilds each requested artifact in full.
