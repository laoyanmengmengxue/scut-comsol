# Flow 2 engineering commands

A complete program starts a new case. Use `scut-comsol spec compact` or `inspect(section="compact")` for the same syntax. No case ID selects a template.

```text
flow 2 CASE_ID   (new COMSOL 6.3 build_only input; one command per line)
param NAME=number[unit] ...   (separate values and units in the compiled case)
rect FEATURE DOMAIN WIDTH HEIGHT [X Y]
block FEATURE DOMAIN WIDTH DEPTH HEIGHT [X Y Z]
hole CIRCLE_ID DIFFERENCE_ID DOMAIN WALL_NAME DIAMETER X Y  (2D)
fluid MATERIAL_ID DOMAIN DENSITY VISCOSITY [CP K]
solid MATERIAL_ID DOMAIN DENSITY CP K
laminar DOMAIN   (spf)
heat             (ht, default solid, explicitly assigns fluid)
couple one_way|two_way   (nitf, required for flow + heat)
inlet|outlet|temp|flux BC_ID SELECTION DOMAIN.SIDE VALUE [EXPECTED_WATTS for 3D flux]
Sides left/right (x), bottom/top (last axis), front/back (3D y). Repeat name + side to share a selection.
re LENGTH  (derive Re from the single inlet and fluid)
mesh PRESET   (physics controlled, 1-9, normal 5)
steady
Lengths, BCs and properties take a parameter name, number[unit], or bare SI number. Negative offsets like -t allowed.
Default origin zero. SI order kg/m^3 Pa*s J/(kg*K) W/(m*K). Inlet normal speed, outlet gauge Pa, temp K, inward flux W/m^2.
Use flow 2 edit followed by param assignments to change existing values and regenerate dependent declarations.
```

[Channel with a cutout](../../examples/channel.flow) · [Copper slab](../../examples/slab.flow) · [Two-domain duct](../../examples/duct.flow)

A domain refers to its geometry feature or the final boolean difference. Each face selection uses an inside box extended by 1e-5 of the smallest domain dimension. Coordinates are resolved in metres. The circular wall uses a box padded by 1e-5 of its radius. Boundary conditions use the default normal inlet, gauge pressure, prescribed temperature or inward flux. Remaining walls rely on interface defaults. For conjugate heat transfer, use adjacent rectangles or blocks with the default union and retained interface. Shared faces cannot be assigned exterior conditions. The default solid feature covers solid regions and the explicit fluid feature covers the fluid domain.

Use K and Pa for temperatures and pressures. The Re command requires an explicit reference length and one velocity inlet. Expected power checks use uniform flux times the computed rectangular face area. A mismatch blocks delivery.

```text
flow 2 edit
param U=0.004[m/s]
```

Send this to an active channel revision. The runtime recompiles the source, refreshing selectors and Re. An invalid edit keeps the previous revision. Checkpoints restore both the case and editable program. Use an entire Flow 1 model to switch dialects.

See [engineering commands](controls.md) for repeated geometry, multiple streams, turbulence, two-phase heat transfer, latent heat storage, mesh controls and transient solvers. Use Flow 1 for configuration outside the compact command set. Flow 2 only prepares build-only cases. Offline checks cannot confirm native entity counts, convergence or the validity of a physical assumption.

# Flow 1 language

The first significant line is `flow 1`. Each following line contains a statement with JSON values. Line comments begin with `#`.

```text
flow 1
model {"case_id":"demo","problem_type":"flow"}
set execution.mode "input_only"
set parameters[U] {"value":0.004,"unit":"m/s"}
```

`model` sets case metadata. `set section <value>` replaces a section. `set section.field <value>` changes its field. `set section.field[id] <object>` inserts or updates a named row. On update, the top-level keys in the supplied object replace those keys on the existing row. `remove section` removes an optional section.

This fragment demonstrates the syntax. A complete engineering case also declares accepted geometry, physics and boundary data. Use `scut-comsol spec <section>` or `inspect(section=...)` to read the current schema. The [cylinder example](../../examples/cylinder.flow) and [copper plate example](../../examples/copper_plate.flow) contain full declarations for their delivery targets.
