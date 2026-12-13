# Agent input trials · 2026-12-13

The [three tasks](../first-build/tasks.md) cover flow around a cylinder, heat conduction through a copper plate and conjugate heat transfer in a duct. We tested revision `6017f34`. Each accepted submission passed offline validation and the [task checks](../first-build/evaluate.py), including required identifiers. These checks cover selected fields. They cannot establish complete physical equivalence, mesh quality or convergence. No native build or solve ran.

## DSH with and without tools

The Qwen model proposes actions. DeepSeek Harness (DSH) runs the agent loop. The scut-comsol MCP server validates and freezes input on request. All three modes received the same problem text. JSON vs MCP changes **both** the representation and the tool access. Compare the two Flow 2 rows to hold the language and grammar guide fixed.

| Model | DSH mode | Pass | Seconds | Output tokens | Total tokens | Cached input |
|---|---|---:|---:|---:|---:|---:|
| Flash‑Next Q8 | JSON · no tools | 0/3 | 55.708 | 1,771 | 4,358 | 0 |
| Flash‑Next Q8 | Flow 2 · no tools | **2/3** | 32.454 | 422 | 3,942 | 0 |
| Flash‑Next Q8 | Flow 2 · MCP | 1/3 | 59.124 | 1,198 | 15,886 | 8,601 |
| Qwen4‑35B Q8 | JSON · no tools | 0/3 | 29.882 | 2,759 | 5,382 | 0 |
| Qwen4‑35B Q8 | Flow 2 · no tools | 0/3 | 12.997 | 445 | 4,001 | 0 |
| Qwen4‑35B Q8 | Flow 2 · MCP | 0/3 | 23.519 | 1,606 | 20,025 | 12,633 |

Across the three tasks, Flash emitted 573 fewer tokens (32.4%) with MCP than in JSON mode, but total usage increased by 11,528. Qwen4 emitted 1,153 fewer (41.8%) and total usage increased by 14,643. These totals include failed tasks. **They do not establish a saving per valid input.** Compared with plain Flow 2, both models used more tokens with MCP. The server returned three verified file hashes across six MCP sessions. Only one of those files met the full benchmark checklist.

### Each case

Cells show **task result · seconds · output / total tokens**. “File” means a hash-verified input that failed the external task check. “Fail” includes rejected text or exhausted attempts. Text-only times end at the DSH response. Their offline assessment runs separately. MCP times include the calls, any repairs and the final response or budget stop.

| Model | Task | JSON · no tools | Flow 2 · no tools | Flow 2 · MCP |
|---|---|---|---|---|
| Flash | Cylinder | Fail · 19.999 · 609 / 1,445 | Pass · 10.806 · 133 / 1,280 | Pass · 16.046 · 244 / 4,301 |
| Flash | Copper | Fail · 11.426 · 289 / 1,094 | Fail · 9.781 · 104 / 1,220 | File · 15.891 · 234 / 4,187 |
| Flash | Duct | Fail · 24.283 · 873 / 1,819 | Pass · 11.867 · 185 / 1,442 | Fail · 27.187 · 720 / 7,398 |
| Qwen4 | Cylinder | Fail · 7.549 · 592 / 1,440 | Fail · 4.771 · 160 / 1,319 | Fail · 8.204 · 630 / 6,681 |
| Qwen4 | Copper | Fail · 6.825 · 522 / 1,339 | Fail · 3.721 · 99 / 1,227 | Fail · 7.231 · 448 / 6,215 |
| Qwen4 | Duct | Fail · 15.508 · 1,645 / 2,603 | Fail · 4.505 · 186 / 1,455 | File · 8.084 · 528 / 7,129 |

- **Cylinder.** Both JSON submissions used lowercase geometry operation names and missed the Re check. Flash produced an input with Re ≈ 19.92016 through MCP. Its file appeared at about 12.77 s and DSH finished at 16.05 s. Qwen4 supplied four operands to `re`, which accepts only a length.
- **Copper.** Flash's JSON was malformed. Qwen4 failed unit validation. Flash delivered a file through MCP, but used `t` instead of `H`, changed the domain name and renamed both boundary features. Qwen4 added arguments to the zero-argument `heat` command.
- **Duct.** Flash's JSON failed the heat-load check. Qwen4 missed several required feature types and boundary bindings. With MCP, Flash tried to use an internal face and later supplied velocity as the Re length. Qwen4 fixed inlet selection reuse on its second call, then froze the lower boundary under `temp_wall` where the task required `heated_wall`. A naming mismatch alone does not establish a physics error.

### Protocol and limitations

- Local RTX 4080 SUPER, Basalt, DSH headless 0.2.2-rc.5, `Qwen3.8-Flash-Next-Q8_0` and `Qwen4-35B-A3B-Q8_0`. One model loaded at a time. Fresh DSH home and empty workspace per task. Timers include DSH startup and exclude model loading. Temperature 0, thinking disabled, 3,072-token completion cap per request. One run per cell, sequential, no cache reset guarantee. The tasks informed prompt design and are development cases.
- A local forwarding process recorded each request's tool names and the model server's streaming usage counters. Both controls exposed zero tools. The MCP arm exposed exactly `mcp__scut__eval`, `mcp__scut__export`, `mcp__scut__inspect`, `mcp__scut__tx`. No legacy MCP, filesystem, shell or search tools were offered. Normal web sessions were outside this experiment.
- JSON and plain Flow 2 return one text response each. We replayed it unchanged through the corresponding offline front end. The MCP arm allowed three eval attempts with real tool feedback, then a final hash response. After three rejections the guard blocked a follow-up request before inference. Blocked requests have no usage. MCP took 7 model requests and 5 tool calls for Flash, 9 requests and 8 calls for Qwen4. Total tokens include cached prefixes each time. Cache misses, output, wall time and cost are separate metrics.
- A preliminary Flash trial with a shorter syntax guide scored 0/3 in both Flow arms. The model conflated selection names and faces, and added commas between parameters. That pilot allowed five model requests despite a three-call prompt. The [records](dsh.json) label its six sessions `pilot` and retain the overrun. We added generic syntax examples to both Flow prompts and enforced the rejection limit for the main comparison. A separate setup probe with default reasoning made eight lookups and failed a numeric domain ID. It is excluded from every table.

## GPT-6.3 Astra · paired front ends

Three isolated Codex sessions at medium effort ran the [paired harness](../first-build/paired.py). This compares **writing JSON against writing Flow 2**. It does not measure MCP transport. Each lane includes all three tasks, with up to three submissions each. Token counts cover opening, repairs and closing. Timers run from the brief to the final submission.

| Session | First pass | Final | Output | Total incl. cached | Seconds |
|---|---:|---:|---:|---:|---:|
| Full JSON | 2/3 | 3/3 | 1,845 | 146,282 | 403.106 |
| Full JSON repeat | 3/3 | 3/3 | 2,361 | 122,772 | 66.952 |
| Flow 2 | 3/3 | 3/3 | 654 | 117,835 | 21.947 |

The initial JSON lane took 370.412 s to submit the cylinder. We launched a repeat while waiting and retained both lanes. The cause of the delay is unknown. The original comparison saved 1,191 output tokens (64.6%) and 28,447 total (19.4%). Against the repeat, the same Flow 2 run saved 1,707 output tokens (72.3%) and 4,937 total (4.0%). Neither timing ratio is a stable speedup estimate.

| Task | JSON seconds · output | Repeat seconds · output | Flow 2 seconds · output |
|---|---:|---:|---:|
| Cylinder | 370.412 · 693 | 18.870 · 686 | 8.020 · 241 |
| Copper | 13.102 · 430 | 21.471 · 624 | 5.687 · 107 |
| Duct | 19.592 · 585 | 26.611 · 919 | 8.240 · 176 |

Task output excludes the opening and closing messages. The first JSON duct attempt failed the flow direction check and passed on revision. [Astra submissions and usage](astra63.json) are separate from the original [nine pairs](flow2.md).

## Verify offline

From the repository root, reconstruct any DSH prompt using task `cylinder|copper|duct`, mode `json|flow|mcp` and optional guide `pilot`. The replay scripts check the stored submissions, tool inventories, prompt hashes, token arithmetic and frozen input digests. They do not invoke an LLM or reproduce timings.

```sh
python bench/first-build/dsh_prompt.py cylinder mcp
python bench/first-build/replay_dsh.py
python bench/first-build/replay.py
```
