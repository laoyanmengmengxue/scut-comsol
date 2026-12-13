"""Recheck the frozen Flow 2 pilot, including rejected attempts and token arithmetic."""

import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import paired

METRICS = ("input_tokens", "cached_input_tokens", "output_tokens", "total_tokens", "reasoning_output_tokens")


def replay(row):
    lane = "check-" + row["arm"]
    with TemporaryDirectory() as tmp, patch.object(paired, "ROOT", Path(tmp)), redirect_stdout(io.StringIO()):
        folder = Path(tmp) / "runs" / lane
        folder.mkdir(parents=True)
        (folder / "begin.json").write_text('{"started":0}', encoding="utf8")
        for attempt in row["attempts"]:
            with patch.object(sys, "stdin", io.StringIO(attempt["source"])):
                paired.run(lane, attempt["task"])
            path = folder / (attempt["task"] + "-" + str(attempt["attempt"]) + ".json")
            result = json.loads(path.read_bytes())
            assert result["result"] == attempt["result"], (row["model"], path, result["result"])
            if result["result"] == "accepted":
                assert result["events"][-1][-1]["input_id"] == attempt["sha256"]
    usage = [row["brief_usage"], row["closing_usage"]] + [a["usage"] for a in row["attempts"]]
    for key in METRICS:
        assert sum(u[key] for u in usage) == row["session_usage"][key]
    assert sum(a["result"] == "accepted" for a in row["attempts"]) == row["final_pass"]
    assert sum(a["result"] == "accepted" and a["attempt"] == 1 for a in row["attempts"]) == row["first_pass"]


if __name__ == "__main__":
    data = json.loads((paired.ROOT.parent / "results" / "flow2.json").read_bytes())
    for row in data:
        replay(row)
    for row in json.loads((paired.ROOT.parent / "results" / "astra63.json").read_bytes()):
        replay(row)
    print("Astra 6.3 replay passed, including the repeat control")
    for arm in ("legacy", "compact"):
        rows = [r for r in data if r["arm"] == arm]
        trials = [a for r in rows for a in r["attempts"]]
        print(
            arm,
            len(trials),
            "attempts",
            sum(r["final_pass"] for r in rows),
            "accepted",
            {k: sum(r["session_usage"][k] for r in rows) for k in METRICS},
        )
