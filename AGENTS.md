# Working with scut-comsol

Use the requested delivery target to decide where to stop. Start with the examples and use `scut-comsol spec <section>` or `inspect(section=...)` when a field is missing.

1. Read the user request and clarify any condition that changes the geometry, boundary conditions, physics formulation, or delivery goal.
2. Start with `inspect(section="quick")` and request the relevant command topic from `topics` for specialized Flow 2 cases. Use `summary` for state checks and `eval(code, revision, out="input")` for a frozen input. Use Flow 1 for more specialized setups. Keep quantities and applied boundary conditions consistent.
3. Read the return status. Resolve pending engineering checks and stale revisions before exporting. Report what the resulting artifact establishes.
4. Export `input` for an input package and `mph` for an unsolved model. Use `solved_mph` when the user requests a solve and the native server is enabled for it.

For a rejected Flow 2 draft use the returned repair ID and line with `flow 2 patch DRAFT` followed by the numbered replacement. Use `inspect(query=..., stage="repair")` for targeted guidance when a local index is configured. See [staged repairs](docs/reference/repair.md).

For repository changes, run `python -m unittest discover -s tests` and the optional MCP smoke command in the contributing guide. Record measured data with a case revision and provenance before updating comparisons.
