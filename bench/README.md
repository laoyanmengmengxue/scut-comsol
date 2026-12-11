# Experiments

[Engineering source lengths](../docs/reference/controls.md) cover seven extra examples and compare byte-identical input delivery.

The [Flow 2 paired pilot](results/flow2.md) covers measured model usage and includes a local replay of every submission.

The [local Agent first-build pilot](first-build/README.md) runs both real input paths on the same three tasks. It is separate from the native COMSOL timing and the cross-lab replication protocol below.

## Main agent comparison

For each model and case, compare a direct COMSOL API workflow with the scut-comsol workflow. Hold the user prompt, model snapshot, reasoning settings, source assets, delivery goal, and budget constant. Use the same correctness checks on the final artifact. Record each trial independently, including timeouts and incomplete deliveries.

The first tracks are complete model creation, revision of an accepted case, and repair after an invalid update. The initial examples are cylinder flow and copper plate conduction. Expand to independently sourced heat-transfer and CFD cases after verifying their specifications and expected checks.

## Runtime measurements

Separate cold startup, a fresh build in a warm worker, and artifact reuse. Time the same accepted input through each path. A fresh build must produce an independent artifact. Include saved file readback and report whether the job invokes a solve.

## Tool communication and quality

Record tool definitions, requests, responses, model-generated tokens, model-reported usage, and cache state separately. Count serialized messages with the documented tokenizer and configuration. A short trace is meaningful when it yields the required product and passes the same checks.

## Cross-lab replication

Distribute the same case specification, starting assets, run schema and acceptance procedure to each lab. Pin the framework revision and report the COMSOL version, model snapshot, reasoner settings, hardware and cache policy. Each lab runs both workflows under the same deadline and publishes the result by case before aggregation.

The first comparison tracks full model creation, a parameter update that changes a derived quantity, and recovery after a rejected edit. For a `build_only` task, acceptance requires correct geometry and bindings, a readable model, the specified study, and an empty solution. Report passes, rejections, timeouts and incomplete deliveries separately. Keep solved cases in their own track with numerical and physical checks defined before execution.

The [current records](results/README.md) come from the project team. They establish working reference cases and replay costs for future replication.

## Run records

Use [run.schema.json](run.schema.json) for reproducibility metadata. Preserve the original transcript and validation receipt in an experiment workspace. Report the status of both input validation and native verification. Publish a comparison after recording the underlying runs and reviewing their quality criteria. The software smoke checks in [tests](../tests) exercise the framework without the model comparison or a numerical solve.
