# Flow 2 paired first-build pilot

Three models each received the same three [tasks](../first-build/tasks.md) in two separate sessions. The control writes a full case JSON using the legacy workflow. Flow 2 compiles engineering commands and returns a frozen calculation input in one call. We measured the entire session, including rejected attempts, and recorded the time for each task.

**Scope.** Nine pairs on three development tasks. The acceptance gate covers offline inputs only. No COMSOL process ran. Native geometry, mesh quality, solver convergence and physical accuracy remain untested for these submissions. The control uses the existing JSON workflow, not handwritten Java or Python. All runs are internal.

## Full sessions

| Model | First pass | By third attempt | Output tokens | Total tokens including cached input | Three-task time |
|---|---:|---:|---:|---:|---:|
| GPT-6.2 Sol | 2 → 3 | 3 → 3 | 3,302 → 683 | 212,538 → 169,460 | 78.529 → 34.434 s |
| GPT-6.2 Astra | 3 → 3 | 3 → 3 | 2,203 → 579 | 145,490 → 141,151 | 67.750 → 23.212 s |
| GPT-6 Sol | 1 → 3 | 2 → 3 | 4,743 → 1,009 | 245,581 → 142,698 | 127.542 → 27.237 s |
| **All nine** | **6 → 9** | **8 → 9** | **10,248 → 2,271** | **603,609 → 453,309** | **273.821 → 84.883 s** |

Session output fell 77.8% (4.51× ratio). Total usage fell 24.9%. Cached inputs accounted for 529,152 and 394,112 tokens respectively. These are Codex session usage counters. Cache hits were not controlled. They preclude a direct cost comparison. Elapsed time is the sum of the three lane timers per arm, not parallel wall time. The agents ran concurrently and one run per cell cannot estimate variance.

## Modeling by task

Each cell gives the legacy workflow followed by Flow 2. Output here covers the submissions for the indicated task, including repairs, and excludes the opening request for the brief and the final status message.

| Model | Task | Attempts | Output tokens | Cumulative task seconds |
|---|---|---:|---:|---:|
| GPT-6.2 Sol | Cylinder | 1 → 1 | 822 → 175 | 20.82 → 10.34 |
| GPT-6.2 Sol | Copper | 2 → 1 | 1,291 → 162 | 32.51 → 14.64 |
| GPT-6.2 Sol | Duct | 1 → 1 | 1,088 → 251 | 25.20 → 9.45 |
| GPT-6.2 Astra | Cylinder | 1 → 1 | 649 → 160 | 20.38 → 8.73 |
| GPT-6.2 Astra | Copper | 1 → 1 | 582 → 131 | 17.89 → 6.36 |
| GPT-6.2 Astra | Duct | 1 → 1 | 878 → 201 | 29.48 → 8.12 |
| GPT-6 Sol | Cylinder | 2 → 1 | 1,542 → 270 | 42.35 → 8.08 |
| GPT-6 Sol | Copper | 3 failed → 1 | 1,901 → 250 | 56.44 → 8.36 |
| GPT-6 Sol | Duct | 1 → 1 | 1,118 → 335 | 28.75 → 10.80 |

Counting just first submissions gives **7,224 → 1,935** output tokens, down 73.2%. Including repairs gives **9,871 → 1,935**, down 80.4%. The 6.2 Sol control omitted a heat interface binding on copper. GPT-6 Sol initially rounded the cylinder Re to 19.92. This was physically close but missed the benchmark’s strict relative tolerance of 1e-6. Accepting that rounding alone changes control first pass to 7/9. On copper it successively missed the boundary ID, units and interface binding.

## Protocol and audit

- Six blank Codex agents with medium reasoning effort, one per model and workflow. Each received a syntax guide and the three tasks in cylinder, copper, duct order. Each case had a fresh runtime. The conversation persisted within a lane. No examples or reference answers were provided. Each rejection returned a diagnostic. The cutoff was three submissions total.
- Each timer starts when the brief is read or the previous task ends. It stops at the final evaluator receipt. This includes agent latency, local tool startup and offline validation. The recorded local evaluator duration is also available per attempt.
- [Evaluator](../first-build/paired.py) runs the two Python tool implementations directly. Both use the [same field checks](../first-build/evaluate.py), real workflow validation, frozen-file readback and offline native preflight. Passing checks do not establish full equivalence of every field or COMSOL execution.
- [Raw programs and measurements](flow2.json) include each attempt, per-turn usage deltas, opening and closing overhead, diagnostics, and SHA-256 of every accepted file. Session counters include context and cached input. Reasoning tokens are a subset of reported output. Only numerical usage and modeling submissions were retained in the repository.
- Secondary tokenizer counts use Qwen3.5-4B without special tokens. Submitted source was 8,938 → 1,374 tokens. Compact JSON requests plus receipts were 14,284 → 2,801 tokens across 22 → 9 backend calls. Artifact paths were normalized to `inputs/<sha256>.json`. These counts exclude schemas and transport envelopes and differ from session usage.
- Reproduce a fresh run with `python bench/first-build/paired.py test-legacy brief` and pipe each submission into `python bench/first-build/paired.py test-legacy cylinder`, changing the task name in order. Use a separate `test-compact` lane for Flow 2. Record the agent usage for each turn independently.
- Run `python bench/first-build/replay.py` to replay all 22 submissions, compare each outcome and accepted hash, and verify the usage sums. Replay cannot recreate model latency or regenerate provider counters.

## Sculta reference

We followed [Sculta’s paired evaluation](https://github.com/wrong-nebula/sculta/blob/739a894047181249f900253cc953dec98a517fd4/bench/eval_matrix.py) by giving each route a short language reference, counting retries and applying a shared acceptance gate. Its [67 pairs](https://github.com/wrong-nebula/sculta/blob/739a894047181249f900253cc953dec98a517fd4/README.md#benchmarks) compare Blender and Sculta geometry with mesh verification. Sculta reports 294,661 → 84,551 completion tokens and 395,846 → 171,788 total tokens. Our agent context, baseline, problem set and verification depth differ. The ratios describe separate experiments.
