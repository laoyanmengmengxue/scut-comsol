"""Audit DSH tool isolation, token counts and generated inputs without a model or COMSOL."""

import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from dsh_prompt import prompt
from paired import Runtime, WorkflowService, check_requirements, validate_native

TOOLS = ["mcp__scut__" + name for name in ("eval", "export", "inspect", "tx")]
RESULTS = Path(__file__).resolve().parents[1] / "results"


def assess(row):
    mcp = row["arm"] == "mcp"
    assert row["requests"]
    text = prompt(row['task'], row['arm'], row['guide'])
    assert hashlib.sha256(text.encode()).hexdigest() == row['prompt_sha256']
    usage = []
    for request in row["requests"]:
        assert request["model"] == row["model"]
        assert sorted(request["tools"]) == (TOOLS if mcp else [])
        if "usage" in request:
            u = request["usage"]
            assert u["prompt_tokens"] + u["completion_tokens"] == u["total_tokens"]
            usage.append(u)
        else:
            # Guard rejected a further request before forwarding it to the model.
            assert row["rc"] and request is row["requests"][-1]
    assert usage
    assert all(mcp and c["name"] in TOOLS for c in row["calls"])
    attempts = [c for c in row["calls"] if c["name"] == "mcp__scut__eval"]
    if not mcp:
        attempts = [{"input": {"code": row["answer"], "revision": 0, "out": "input"}}]
    outcomes = []
    with TemporaryDirectory() as tmp:
        runtime = Runtime(tmp, ".", None)
        for call in attempts:
            try:
                if row["arm"] == "json":
                    service = WorkflowService(None, Path(tmp), Path("."))
                    checked = service.validate(json.loads(call["input"]["code"]))
                    if checked["status"] != "validated":
                        raise ValueError(checked["engineering_audit"]["pending_checks"])
                    receipt = service.deliver(checked["validation_id"])
                else:
                    receipt = runtime.evaluate(**call["input"])
            except (ValueError, TypeError, KeyError, AttributeError, IndexError, OverflowError) as exc:
                assert not call.get("sha256")
                outcomes.append(str(exc)[:240])
                continue
            raw = Path(receipt["artifact"]).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == receipt["input_id"]
            if mcp:
                assert receipt["input_id"] == call["sha256"]
            package = json.loads(raw)
            try:
                validate_native(package, False)
                missing = check_requirements(row["task"], package)["missing"]
                outcomes.append("missing " + ", ".join(missing) if missing else "accepted")
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                outcomes.append(str(exc)[:240])
    return dict(
        first=outcomes[:1] == ["accepted"],
        passed="accepted" in outcomes[:3],
        outcomes=outcomes,
        output=sum(u["completion_tokens"] for u in usage),
        total=sum(u["total_tokens"] for u in usage),
        cached=sum(u.get("prompt_tokens_details", {}).get("cached_tokens", 0) for u in usage),
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rows = json.loads(Path(sys.argv[1] if len(sys.argv) > 1 else RESULTS / "dsh.json").read_bytes())
    if len(sys.argv) == 1:
        keys = {(r["model"], r["arm"], r["guide"], r["task"]) for r in rows}
        expected = {
            (model, arm, guide, task)
            for model in ("Qwen3.8-Flash-Next-Q8_0", "Qwen4-35B-A3B-Q8_0")
            for arm, guide in (("json", "json"), ("flow", "guided"), ("mcp", "guided"),
                               ("flow", "pilot"), ("mcp", "pilot"))
            for task in ("cylinder", "copper", "duct")
            if guide != "pilot" or model.startswith("Qwen3.8")
        }
        assert keys == expected and len(rows) == len(expected)
    for item in rows:
        result = assess(item)
        if len(sys.argv) == 1:
            assert result["passed"] == item["accepted"]
            if item["arm"] == "mcp" and not item["rc"]:
                assert item["answer"] == item["calls"][-1]["sha256"]
        print(item["model"].split("-")[0], item["guide"], item["arm"], item["task"],
              item["elapsed"], result["output"], result["total"], result["outcomes"][-1][:150])
