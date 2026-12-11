# Experiments

## Main agent comparison

For each model and case, compare a direct COMSOL API workflow with the scut-comsol workflow. Hold the user prompt, model snapshot, reasoning settings, source assets, delivery goal, and budget constant. Use the same correctness checks on the final artifact. Record each trial independently, including timeouts and incomplete deliveries.

The first tracks are complete model creation, revision of an accepted case, and repair after an invalid update. The initial examples are cylinder flow and copper plate conduction. Expand to independently sourced heat-transfer and CFD cases after verifying their specifications and expected checks.

## Runtime measurements

Separate cold startup, a fresh build in a warm worker, and artifact reuse. Time the same accepted input through each path. A fresh build must produce an independent artifact. Include saved file readback and report whether the job invokes a solve.

## Tool communication and quality

Record tool definitions, requests, responses, model-generated tokens, model-reported usage, and cache state separately. Count serialized messages with the documented tokenizer and configuration. A short trace is meaningful when it yields the required product and passes the same checks.

## Run records

Use [run.schema.json](run.schema.json) for reproducibility metadata. Preserve the original transcript and validation receipt in an experiment workspace. Report the status of both input validation and native verification. Publish a comparison after recording the underlying runs and reviewing their quality criteria. The software smoke checks in [tests](../tests) exercise the framework without the model comparison or a numerical solve.
