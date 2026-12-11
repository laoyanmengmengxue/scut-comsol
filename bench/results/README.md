# Recorded benchmarks

The figures below come from the project's December 2026 internal validation. The configuration and counts are recorded in [baseline.json](baseline.json). Both evaluations used the `0.1.0` framework.

## Tool replay

On a local Windows workstation, two evaluators replayed a cylinder setup and two speed revisions through each real MCP stdio server. They checked the SHA-256 of each frozen calculation input. The reference speed was 0.002 m/s, and the revised speeds were 0.004 and 0.006 m/s. The Reynolds number was updated consistently each time.

The tokenizer was [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B/blob/main/tokenizer.json), with SHA-256 `5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42`. Each tool definition list, named request with arguments, and structured receipt was serialized as compact UTF-8 JSON and counted without adding special tokens. The record covers tool traffic. Agent reasoning, chat framing, token caching, and independent model success rates require their own evaluation.

## Native build

On a Linux host, one two-core worker ran COMSOL 6.3 using Python 3.11.18 and MPh. A cold cylinder build and a new warm cylinder build used the same frozen input and produced different `.mph` files. The copper plate run also reused the session and generated a mesh. All three outputs were reopened and checked for the documented boundary bindings, study type, and empty solution. Reported milliseconds measure the end-to-end export request. These figures are individual timings. [Example inputs](../../examples)

## Independent replication

Independent labs can follow the [replication protocol](../README.md#cross-lab-replication). No independent lab results are recorded in this snapshot.
