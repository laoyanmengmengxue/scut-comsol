# First build with Codex agents

Six isolated local Agent sessions ran the same [three cases](../first-build/tasks.md) from scratch. Each model had one legacy full-case lane and one scut-comsol lane. The goal was a checked COMSOL `build_only` calculation input. The [evaluation protocol](../first-build/README.md) covers the timer, acceptance checks, repairs, and token counting. [Machine-readable results](agent-first-build.json)

## Results by model and workflow

| Model | Workflow | First pass, original gate | First pass, equivalent literals | Three-case time | Accepted local validation median | Tool traffic |
|---|---|---:|---:|---:|---:|---:|
| GPT‑6.2 Sol | Legacy | 2/3 | 2/3 | 67.2 s | 11.1 ms | 4,226 |
| GPT‑6.2 Sol | scut-comsol | 2/3 | 2/3 | 69.8 s | 8.5 ms | 4,177 |
| GPT‑6.2 Astra | Legacy | 2/3 | 2/3 | 66.3 s | 10.5 ms | 4,130 |
| GPT‑6.2 Astra | scut-comsol | 2/3 | 2/3 | 78.1 s | 14.0 ms | 4,161 |
| GPT‑6.0 Sol | Legacy | 0/3 | 1/3 | 257.4 s | — | 8,332 |
| GPT‑6.0 Sol | scut-comsol | 1/3 | 1/3 | 192.3 s | 9.4 ms | 6,353 |

Tool traffic is requests plus structured receipts in Qwen3.5-4B tokens, including repairs. The six batch times include Agent interaction and evaluator calls. The local validation median counts accepted original-gate submissions. Both pass columns are unchanged after the allowed repair in this run.

## First submission by case

| Model and workflow | Cylinder | Copper plate | Heated duct |
|---|---|---|---|
| GPT‑6.2 Sol · legacy | 16.7 s · fail | 16.6 s · pass | 27.3 s · pass |
| GPT‑6.2 Sol · scut-comsol | 17.6 s · fail | 20.6 s · pass | 25.2 s · pass |
| GPT‑6.2 Astra · legacy | 21.8 s · fail | 14.4 s · pass | 25.2 s · pass |
| GPT‑6.2 Astra · scut-comsol | 20.5 s · fail | 18.1 s · pass | 33.8 s · pass |
| GPT‑6.0 Sol · legacy | 58.2 s · fail | 52.0 s · fail | 65.8 s · pass with equivalent literals |
| GPT‑6.0 Sol · scut-comsol | 40.5 s · fail | 32.7 s · fail | 47.0 s · pass |

The cylinder failed on every lane. The recorded failures include missing or non-numeric declared Re, unrecognized names for engineering quantities, and mismatched inlet field declarations. The GPT‑6.0 legacy duct input passed the core workflow and used literals such as `0.1[m]`. The post-run equivalence check accepted that concrete representation, giving 1/3 for both GPT‑6.0 lanes. This pilot shows where the first-build contract needs clearer field guidance and a larger suite. [Normalized trial data](agent-first-build.json)
