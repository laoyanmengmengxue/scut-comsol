# COMSOL gallery and data sources

## Demo

[English MP4](demo.mp4) · [中文 MP4](demo.zh-CN.mp4)

The animation reconstructs two archived runs. The opening request paraphrases the build specification. The illustrations and tool summaries were drawn from model data and receipts. The timeline is edited for readability. It is not a screen recording or an end-to-end timing.

| Time | What the animation shows | Source |
|---|---|---|
| 0–6 s | A 220 × 41 mm channel, a 10 mm obstacle and a uniform 0.002 m/s water inlet. Re = 19.92016. | [Flow 1 cylinder program](../examples/cylinder.flow), same executable lines as the original v0.1 fixture |
| 6–12 s | The warm worker saved and reopened an unsolved MPH in one 1.869 s export. The readback matched laminar flow, inlet 1, outlet 4 and a stationary study. | [Native measurements](../bench/results/README.md#native-build), archived export receipt and independent readback |
| 12–17 s | A separate DFG Re = 20 model uses a 2.2 × 0.41 m channel, 0.1 m obstacle and a parabolic inlet. The original mesh has 2,811 vertices and 5,312 triangles. | Saved COMSOL mesh, with 8,123 distinct edges |
| 17–24 s | White tracers follow the saved steady velocity field. The drag and lift coefficients are 5.5189 and 0.01017. The pressure difference is 0.11728 Pa. | [Archived field](cases/dfg-cylinder-re20.png) and matching DFG preflight metrics |

The second case has a different inlet profile, length scale and material. Tracer motion visualizes a steady solution at display speed. It does not represent transient solver steps. Neither case is part of the v0.2 agent timing comparison.

中文版与英文版使用相同数据。开场提问根据建模设置改写，画面按存档和回执重绘。第一例的 1.869 秒是复用会话时一次导出、保存和回读的用时。第二例使用独立模型的网格和速度采样，白点沿稳态速度场移动，播放时间不代表仿真时间。

| Archived artifact | SHA-256 |
|---|---|
| Warm cylinder build | `e1d2b66e880e15bab0dc787f8b3982a44eceb569c3c542561c15fd0ce69ea1ad` |
| Solved DFG model | `421c92eb7669cdc825c10cbc423b1703e4f16ee3f424e443ac1edb2c944728a7` |
| DFG velocity samples | `9672400661e6c4aac211c6c935f62fcfd3299176c32d2346dd2e2a71a5a25c9e` |

## README cover and examples

The [cover](overview.png) traces paths through the archived FIM-251 midplane velocity data below. Line colour follows three-component speed. The view is tilted and compressed vertically for the masthead. Use the scaled panels below for comparisons. The three numbers summarize the [nine paired offline trials](../bench/results/flow2.md) against full JSON. The measurements do not include a solver call.

The [example strip](examples.png) renders the same four illustrative meshes as the case atlas below. The array's support and height show placement, and the heat exchanger is exploded to separate its two streams. Colour identifies parts. The [editable examples](../examples) define the actual dimensions and modeling intent.

## FIM-251

[3D tour](fim-251.mp4) · [三维巡览](fim-251.zh-CN.mp4)

The tour uses the simulation geometry from V34F iteration 251, before fabrication changes. The original half-domain contour file has SHA-256 `53909d730361eafb3c38d2baac7b2a5377d869d16f56af69f2489a7a565ad12e`. Reflection about y = 0 yields 80 internal copper islands and 10 wall-connected regions. The 4 mm extrusions sit on a 0.5 mm base. Independent mesh checks gave closed parts, no non-manifold edges, and copper volumes of 1,389.406 mm³ above the 650 mm³ base.

The 26-second camera tour shows the 2D layout, extrusion, midplane flow, heated underside and an exploded comparison. The animated geometry illustrates the construction sequence. The model was solved at its final dimensions. The exploded gaps are only for visibility.

The saved FIM-TO solution at 0.01 m/s supplied two planes. Speed at z = 2 mm includes all three components. White tracers follow the in-plane components at playback speed. The 30 × 30 mm heated surface lies at z = −0.5 mm. The two white marks show the reflected location of the maximum. No volume field was reconstructed between the planes.

The archived report lists a peak of 364.94 K, a 1.548 Pa pressure drop and a 5.44% relative energy residual. Treat these as results of this run only. The archive illustrates the design and is excluded from framework performance and accuracy claims.

三维巡览使用第 251 步原始仿真轮廓，按半板对称关系展开。流道中面的颜色表示三分量速度大小，白点沿面内速度移动。底面两个标记是半板最高温位置及其镜像。分层展示拉开了间距，层间没有补造体场。该工况的能量相对残差为 5.44%，仅用于展示已有设计和求解记录。

## Cold plates

[![Copper cold plates and midplane flow](cold-plates.png)](cold-plates.png)

The three columns follow TO-333, IM-239 and FIM-251 throughout. The upper views are rendered from archived G14 manufacturing meshes with the same camera and lighting. The CAD includes port and clearance details for fabrication. The lower views use the original simulation domains for the corresponding design families. They do not validate those manufacturing changes.

[![Cold-plate surface temperatures](plate-temperature.png)](plate-temperature.png)

The source data are archived samples from three solved 3D COMSOL conjugate heat transfer models. The inlet speed is 0.01 m/s and the base is 0.5 mm thick. The source export recorded the `thermalData` dataset, coordinates verified by interpolation, zero PDE calls and zero model saves. The original half-domains are reflected across y = 0. The sign of the transverse velocity reverses on reflection.

- **Speed** uses the magnitude of all three velocity components at z = 2 mm. Streamlines follow the in-plane components. The white spaces are outside the sampled fluid. The common range is 0–17 mm/s.
- **Temperature** uses the heated base at z = −0.5 mm. Contours are 5 K apart. The crosses identify the reflected sample maxima. A mesh or parameter study would be needed to interpret small differences between designs.

| Archived design | Peak sampled speed (mm/s) | Peak sampled temperature (K) |
|---|---:|---:|
| TO-333 | 16.47 | 364.40 |
| IM-239 | 15.99 | 364.93 |
| FIM-251 | 16.36 | 364.94 |

## Native plot exports

[Temperature slice](cases/temperature-slice.png) and [X displacement at 220 kHz](cases/bridge-displacement.png) are unmodified COMSOL plot exports from two separate archived projects. They have no quantitative color legends and should be read as qualitative images.

All project images on the homepage come from prior work. The benchmark measures input generation on a separate set of tasks. The gallery does not establish that the current command language can regenerate these archived studies or perform topology optimization.

<details>
<summary>Archived file fingerprints</summary>

| Family | Local source basename | SHA-256 |
|---|---|---|
| TO-333 | `U001_TO-333_G14.stl` | `fafc749c21dbd544d7ef63fbf0c7c2c77aff53818b243ed1a9f773c0aafa7af0` |
| TO-333 | `TO_u010_fields.npz` | `9a71354725b32d680b29692269694d04a7cb34de9212995f42cecb82bc6d1b91` |
| IM-239 | `U001_IM-239_G14.stl` | `0f600777b74a853d4f3d9ccc21196ebe5a49199bbb9e8195bc8ed5f677a25ae9` |
| IM-239 | `IMTO_u010_fields.npz` | `3756ebca4213fe79594d83b6ac2a28be3e6b5865e00231eb8ba9fa162e200adc` |
| FIM-251 | `U001_FIM-251_G14.stl` | `37690b15ca9b7f13ea6c5bb133aa141e7874f427555cc358d4ba6d1326421673` |
| FIM-251 | `FIMTO_u010_fields.npz` | `697218ca2cff3c1270168d5c2251227235321ea319eab45dd1deb3ec4f46c121` |
| Native plot | `comsol_pg_temperature.png` | `5186421f7798e8527c7551a4cc35156f2434130509cdf8c9f387669130e93155` |
| Native plot | `wet_solid_displacement_x_220kHz.png` | `11cea8320fdfbdd8dd949abcae653537a7f365d4d6b17b3ff8c8e554ec295191` |

</details>

## Agent performance and previous illustrations

[Session token chart](session-tokens.png) compares the three sessions per workflow using the same 0–4,800 token scale for each model. The percentage is the change in output tokens relative to full JSON, including retries.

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
