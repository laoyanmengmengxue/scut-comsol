# Working with scut-comsol

Use the requested delivery target to decide where to stop. Start with the examples and use `scut-comsol spec <section>` or `inspect(section=...)` when a field is missing.

1. Read the user request and clarify any condition that changes the geometry, boundary conditions, physics formulation, or delivery goal.
2. Build a complete `flow 1` program or edit the active revision with a named-node change. Keep quantities and applied boundary conditions consistent.
3. Read the return status. Resolve pending engineering checks and stale revisions before exporting. Report what the resulting artifact establishes.
4. Export `input` for an input package and `mph` for an unsolved model. Use `solved_mph` when the user requests a solve and the native server is enabled for it.

For repository changes, run `python -m unittest discover -s tests` and the optional MCP smoke command in the contributing guide. Record measured data with a case revision and provenance before updating comparisons.
