# Engineering commands in scut-comsol 0.2

Start with `scut-comsol spec quick`. A program starts with `flow 2 CASE_ID`. Put one command per line. The [core reference](language.md) covers parameters, geometry and boundary conditions. These extensions produce build-only inputs for the existing COMSOL adapter. Their acceptance tests run offline. Check entity bindings, module availability, solver variables and physical assumptions in the target COMSOL installation before relying on a model.

## Ask only for the required context

| MCP request | What the agent receives | Reference tokens |
|---|---|---:|
| `inspect(section="topics")` | Topic names and edit syntax | 34 |
| `inspect(section="quick")` | Core declarations | 103 |
| `inspect(section="compact")` | Detailed core grammar including units and defaults | 337 |
| `inspect(section="shapes")` | Arrays, fins and channels | 89 |
| `inspect(section="streams")` | Ports, counterflow and turbulence | 63 |
| `inspect(section="thermal")` | Phase field and thermal storage | 88 |
| `inspect(section="grid")` | Local mesh commands | 42 |
| `inspect(section="numerics")` | Studies, solvers and stop conditions | 79 |

Use `inspect(section="summary")` for the current revision, case, counts, first eight parameters and selection names, dimensionless values and number of unresolved checks. Read the full section before changing a selection outside that list. A saved checkpoint includes the editable commands. Changing a parameter through `flow 2 edit` regenerates all affected geometry, selections and derived values. Edit through the compiler when varying geometry. Array positions and bounding boxes are resolved numerically at compile time.

## Repeated geometry

- [Hole array](../../examples/array.flow) uses `holes PREFIX DOMAIN NX NY DIAMETER X0 Y0 DX DY`. The first center is at X0, Y0. Numbering advances along x first. Every hole creates a subtraction and a named wall. Intersections, tangencies and cuts through an exterior face are rejected. The limit is 256 holes per command.
- [Fins](../../examples/fins.flow) use `fins PREFIX BASE COUNT WIDTH HEIGHT GAP`. The centered array spans the top of a solid block along y. Each fin extends along x and inherits the base material. The example covers conduction with an imposed end temperature. Ambient convection is not inferred.
- [Parallel channels](../../examples/microchannels.flow) use `channels PREFIX BASE COUNT WIDTH HEIGHT RIB RHO MU CP K SPEED T_IN`. Each passage runs along +x and has an inlet temperature, velocity and 0 Pa gauge outlet. The compiler also creates COUNT + 1 ribs. Declare the base and solid material first. At most 128 fins or passages per command. Top faces use interface defaults. Supply separate geometry for a lid or manifolds.

## Independent streams and heat exchange

```text
stream hot left Uhot Th 0
stream cold right Ucold Tc 0
counterflow hot cold
heat
couple two_way
```

The [four-port exchanger](../../examples/counterflow.flow) uses two distinct fluid regions with separate properties and one shared metal partition. Each stream declares its inlet side, inlet speed, inlet temperature and outlet pressure. The compiler associates each boundary with its own fluid region and checks for opposing directions, a common solid divider and hot inlet temperature above cold inlet temperature. It rejects an open interface between separate streams. The two streams share a flow interface scoped to the disconnected fluid domains. Heat transfer spans the whole structure.

`couple one_way` passes the flow field to the thermal equation. `couple two_way` creates the nonisothermal multiphysics coupling. The material law determines whether temperature changes momentum. Stream direction is independent of coupling mode.

## Thermal and flow formulations

- [RANS](../../examples/rans.flow) uses `rans DOMAIN sa` for Spalart–Allmaras instead of the laminar command. Specify the wall mesh and check the inlet turbulence settings and wall resolution before a native run. No turbulence model is chosen from Re alone.
- [Nonisothermal phase field](../../examples/phasefield.flow) uses `phasefield FIRST SECOND SIGMA EPSILON` with two adjoining fluid regions. Supply surface tension in N/m and interface thickness as a length. It registers two global materials, the initial fluid regions, phase initialization followed by a transient step, and the thermal coupling. The example leaves phase-port and wetting settings at native defaults. Confirm them and resolve the interface with an appropriate mesh before solving. This describes immiscible fluids without interphase mass transfer. See [COMSOL phase initialization](https://doc.comsol.com/6.3/doc/com.comsol.help.cfd/cfd_ug_fluidflow_multi.09.136.html).
- [Solid–liquid storage](../../examples/pcm.flow) uses `initial T_K` and `pcm SOLID T_MELT DELTA_T LATENT_J_PER_KG`. This simplified constant-density model adds L/ΔT to the specific heat inside a symmetric transition interval of width ΔT. The added heat capacity integrates to L. The material stays stationary. No liquid motion, volume change, boiling, evaporation or condensation model is included. Check temperature and time resolution across the transition.

## Numerical controls

| Command | Effect and constraints |
|---|---|
| `mesh 4` | Global preset from 1 through 9. |
| `size wall 0.15[mm]` | Maximum local element size on a named selection. |
| `layers wall 5 10[um] 1.2` | Boundary selection, layer count, first height and stretching factor. Local controls switch to a user mesh with free triangles in 2D or tetrahedra in 3D. |
| `transient 0 0.01 1` | Output schedule in seconds. Interval must divide the requested span. Choose steady or transient. |
| `bdf 0.001` | Maximum internal BDF step in seconds, independent of the output interval. |
| `solver segregated 0.001 40` | Relative tolerance and maximum iterations. Use `fully_coupled` for a single nonlinear group. |
| `group momentum comp1_u,comp1_p` | Explicit native variable IDs. Segregated solves require at least two nonoverlapping groups. Confirm variable names and coverage on the target model. |
| `stop limit t gt 590[s]` | Global transient stop condition. Use `lt` or `gt` and a single expression with no spaces. This example is a time cutoff. Physical convergence needs a meaningful monitored quantity. |

## Reproducing the example counts

The [measurement script](../../bench/measure_controls.py) expands each authored example to a canonical, minified JSON case, revalidates that case using the legacy service and compares both frozen files byte by byte. The comparison quantifies the reduction in representation length. A hand-authored JSON file may omit optional fields. The measurement excludes prompts, MCP envelopes, retries, reasoning and billing. The short syntax help and summary deliberately return less information than the full sections.

Use the [pinned tokenizer](../../bench/results/README.md) and the optional Python `tokenizers` package. Run from the repository root.

```bash
python bench/measure_controls.py /path/to/tokenizer.json --check
python -m unittest discover -s tests
python bench/first-build/replay.py
```

The [stored counts and input hashes](../../bench/results/controls.json) are independent of the [three-model pilot](../../bench/results/flow2.md).
