# Staged input delivery in 0.3

Use one stdio session per task. Submit the entire program once. If validation fails, send only the changed lines. A failed draft cannot replace the last accepted input. No COMSOL process is needed for any operation below.

## Freeze the task outside the model

From a source checkout, start the server with a trusted requirements document.

```sh
python -m scut_comsol --requirements bench/first-build/requirements/cylinder.json mcp
```

The host supplies a partial case specification. It remains fixed until the process exits. Omitted requirements are unconstrained. Arrays of objects with IDs select rows by ID. Other arrays match in order. Numeric comparisons use relative tolerance 1e-6 and absolute tolerance 1e-12. Strings, including unit names, match literally. Use the same parameterization on both sides.

```json
{
  "case": {
    "case_id": "cylinder",
    "parameters": [{"id": "D", "value": 10, "unit": "mm"}],
    "conditions": {"boundaries": [{"id": "inl1", "selection": "inlet"}]}
  },
  "dimensionless": {"Re": 19.920159680638722},
  "faces": {"inlet": "fluid.left", "outlet": "fluid.right"}
}
```

Use `power_W` keyed by heat-flux boundary ID for required integrated powers. Face bindings require Flow 2 and refer to declared domain sides. For curved or imported geometry use the case fields and confirm native entities separately. This runtime cannot derive unspecified constraints from prose. The [three benchmark specifications](../../bench/first-build/requirements) are explicit development fixtures.

The runtime checks declared boundary dimensions, computed dimensionless numbers and 3D uniform heat flux with a `q0_input` value. Such fluxes require an area and expected watts. Flow 2 derives area from the rectangular face. Flow 1 relies on the supplied area. A reviewed base model or a separate readback is needed for measured areas. No offline rule proves convergence or geometric equivalence.

## Repair a first attempt

For a reproducible example, remove the selection name from line 7 of [channel.flow](../../examples/channel.flow), leaving `inlet inl1 fluid.left U`. Submit that program as `eval(code, revision=0, out="input")`. Read the rejection's `repair` object or call `inspect(section="repair")`. It includes a draft ID, stage, affected stages and, where known, a one-based line number and syntax. Location hints can be approximate for errors involving several stages.

Send the following program through the same eval tool at revision 0, replacing DRAFT with the returned identifier.

```text
flow 2 patch DRAFT
7 inlet inl1 inlet fluid.left U
```

A number replaces the original line. A bare number clears that line. A leading `+` appends a new command. Blank lines and comments count toward the original line numbers. After a failed correction, use the latest draft ID. Accepted submissions and rollback discard the draft. The CLI is one-shot, so correct the file there. Flow 1 retains its original set/remove protocol.

Compiler snapshots reuse an identical prefix up to a prior stage boundary, with at most twelve snapshots per session. The first changed command invalidates subsequent snapshots. Changes to case ID or parameter values invalidate all snapshots. The compiler still performs final checks on the entire candidate. Command order in source matters for declarations and their uses. The workflow graph determines the downstream stages and the native build order. No native partial replay is implied.

Read `inspect(section="stages")` for the accepted revision, stage order, affected stages, reused command count, normalized lines, bound faces, computed quantities, verified powers and pending checks. The runtime only removes commas separating parameter assignments and reduces `heat ht` to `heat`. It leaves physical values, selection names and boundary locations to the caller.

## Local retrieval

Use a local flow-heat knowledge bundle with its matching index and embedding model. Install the optional dependencies with `python -m pip install -e ".[mcp,rag]"`. The bundle stays outside the package.

```sh
python -m scut_comsol --knowledge-dir /path/to/knowledge search "圆柱绕流 来流 柱径 Re" --stage physics
python -m scut_comsol --knowledge-dir /path/to/knowledge --holdout HELD_OUT_GROUP mcp
python scripts/smoke_mcp.py --knowledge-dir /path/to/knowledge
```

Before generation, ask `inspect(query="圆柱绕流 来流 柱径 Re", stage="physics")`. After a rejection use `inspect(query="入口速度选区", stage="repair")` to search the failed stage. The host's repeatable `--holdout` excludes specified case groups even if the client omits its own `exclude_case_groups`. Check `inspect(section="evidence")` for the last sixteen retrievals and matched IDs. Rules without case groups remain eligible. Returned guidance is advisory and cannot change the specification.

Retrieval is explicit. Omit the knowledge directory to keep the four-tool workflow fully offline without an index. The smoke test exercises both routes. It does not measure the effect of retrieval on a model's success rate.
