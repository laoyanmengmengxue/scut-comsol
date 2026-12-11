# Agent performance and engineering gallery

[Agent performance](agent-performance.png) plots the full-session output counters in [flow2.json](../bench/results/flow2.json). All six bars start at zero and share a linear scale.

[Case atlas](case-atlas.png) shows a projected slice of the archived DFG Re = 20 case below. Speed is computed from the saved velocity components. The white trajectories follow the velocity field. The projected cylinder and channel depth provide visual orientation only. No spanwise data were inferred.

The four shaded solids show the [5 × 3 array](../examples/array.flow), [nine-fin heat sink](../examples/fins.flow), [eight-channel cooling plate](../examples/microchannels.flow) and [four-port exchanger](../examples/counterflow.flow). They are original geometry illustrations. Pin height, support plate and exploded spacing are illustrative. The colors identify components, not solved temperatures. Mesh checks on these render assets do not verify the native COMSOL models.

## Archived artwork

[Earlier workflow panel](readme_hero.png)

The image is an original editorial composition that uses a dark instrument-panel palette, with neutral surfaces for code and independent accents for each kind of engineering evidence. Its two workflow cards show the same parameter edit at different interfaces. The state and export operations are documented in the [MCP API](../docs/reference/api.md).

| Panel | Source and treatment |
|---|---|
| Cylinder wake | Velocity magnitude computed from the saved `u` and `v` arrays in `velocity_field.npz`, an archived solved COMSOL DFG case at Re = 20. The field is recolored with the displayed scale. The masked cylinder is shown in the background color. |
| Copper plate | Axonometric geometry drawn from the 100 × 100 × 2 mm [copper model declaration](../examples/copper_plate.flow). Arrows indicate the specified heat-flux face. The local native acceptance audit recorded 4,815 elements for the unsolved mesh. |
| Droplet transport | Velocity-magnitude crop from the archived COMSOL figure `3-1-1.png`. The field colors are retained and the surrounding plot furniture is omitted in the thumbnail. |
| Wavy channel | Mesh crop from the archived COMSOL figure `7-1.png`, recolored for contrast. This panel shows mesh geometry. |

The cylinder export times compare a cold and warm scut-comsol process using one unsolved build fixture. The wake image comes from a separate solved archive case. Tool-definition tokens were counted with the Qwen3.5-4B tokenizer for the two local MCP schemas. The archived droplet-study panels illustrate case shapes. Reproduction requires the original field and archive records in addition to the visual card treatments described here.

The case gallery preserves the original [DFG velocity plot](cases/dfg-cylinder-re20.png), [droplet velocity plot](cases/droplet-channel-velocity.png), and [wavy-channel mesh](cases/wavy-channel-mesh.png). Its solved plots and mesh illustrate archived projects. The independent first-build trials check structured model inputs and have their own result records.

| Source file | SHA-256 |
|---|---|
| `velocity_field.npz` | `9672400661e6c4aac211c6c935f62fcfd3299176c32d2346dd2e2a71a5a25c9e` |
| `3-1-1.png` | `ad2d8aa4f001cbdc8acb87b393be4a2a53d4df81a691f29ce5d8bb3218f5d7a8` |
| `7-1.png` | `7da99682132a1cdbdaf3ccd95f9f22767401a91a659c0631864acc0f47bdf83b` |
