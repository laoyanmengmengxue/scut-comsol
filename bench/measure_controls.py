"""Count engineering source and context text, independently of model billing."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from comsol_agent.runtime import Runtime
from comsol_workflow import WorkflowService, validate_native

SHA = "5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42"
CASES = ("array", "fins", "microchannels", "counterflow", "rans", "phasefield", "pcm")


def packed(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def measure(tokenizer):
    def tokens(text):
        return len(tokenizer.encode(text, add_special_tokens=False).ids)

    rows = []
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        service = WorkflowService(None, root / "legacy", root)
        for name in CASES:
            runtime = Runtime(root / "compact", root, None)
            source = (ROOT / "examples" / (name + ".flow")).read_text(encoding="utf8").strip()
            receipt = runtime.evaluate(source, 0, out="input")
            validate_native(runtime.active, False)
            full = packed(runtime.active["case"])
            old = service.deliver(service.validate(json.loads(full))["validation_id"])
            data = Path(receipt["artifact"]).read_bytes()
            if (
                Path(old["artifact"]).read_bytes() != data
                or hashlib.sha256(data).hexdigest() != receipt["input_id"]
            ):
                raise ValueError("artifact mismatch: " + name)
            rows.append(
                {
                    "example": name,
                    "json": tokens(full),
                    "commands": tokens(source),
                    "geometry_reply": tokens(packed(runtime.inspect(section="geometry"))),
                    "summary_reply": tokens(packed(runtime.inspect(section="summary"))),
                    "sha256": receipt["input_id"],
                }
            )
            runtime.close()
        guides = {
            k: tokens(packed(runtime.inspect(section=k)))
            for k in ("compact", "quick", "topics", "shapes", "streams", "thermal", "grid", "numerics")
        }
    return {"tokenizer_sha256": SHA, "syntax_reply": guides, "cases": rows}


if __name__ == "__main__":
    from tokenizers import Tokenizer

    parser = argparse.ArgumentParser()
    parser.add_argument("tokenizer", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if hashlib.sha256(args.tokenizer.read_bytes()).hexdigest() != SHA:
        parser.error("use the pinned Qwen3.5-4B tokenizer")
    results = measure(Tokenizer.from_file(str(args.tokenizer)))
    if args.check and results != json.loads((ROOT / "bench/results/controls.json").read_bytes()):
        raise SystemExit("saved measurements differ")
    print(json.dumps(results, indent=2))
