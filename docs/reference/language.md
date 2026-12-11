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
