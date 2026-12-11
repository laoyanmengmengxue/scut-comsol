# Agent first-build pilot

Three model variants were each assigned two independent agents, one using the previous full-case COMSOL workflow and one using scut-comsol. Each agent built the same cylinder, copper plate, and heated duct tasks from a blank case. The evaluation used three trials per lane, with one repair allowed per case. The [written tasks](tasks.md) and allowed engineering schema were shared. Existing solutions were withheld from all agents.

The legacy path calls the repository's full-case input validation and delivery functions. The scut-comsol path evaluates a Flow program and exports the input. Both paths run the same baseline contract and predefined case checks. The target is a valid `build_only` input. Native `.mph` production, numerical solve, and solution quality are outside this pilot. The native timings on the homepage were measured separately.

From the repository root:

```bash
python bench/first-build/evaluate.py schema geometry
python bench/first-build/evaluate.py begin lane-one cylinder scut
python bench/first-build/evaluate.py submit lane-one cylinder scut candidate.flow
```

Use `legacy` and a complete case JSON to run the corresponding control. Every attempt writes its status, elapsed time and tool-message receipts under the ignored `runs` directory. Run and freeze each proposed case independently.

Batch elapsed time runs from the first case's start to the final receipt, including retries, schema consultation, and transitions. Per-case times for later cases use the preceding case's final receipt as their start to avoid incorrectly short values when an agent put its start and submit commands in the same tool call. Local validation time covers evaluator submission through its checked package or rejection. Tool counts use compact requests and receipts with a Qwen3.5-4B tokenizer and normalize local artifact paths. They exclude hidden reasoning, Agent harness messages, cache billing, and models' provider-specific tokenization. Treat the three-case results as preliminary.

The original gate requires numeric values and units as separate fields. A post-run sensitivity check also recognizes a literal with exactly equivalent units when the original submission reached a valid frozen input. Both scores are retained in the [trial results](../results/agent-first-build.md).
