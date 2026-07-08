"""
Runs every ticket in inputs.json through the real TriageAgent and writes
one JSON file per example to examples/outputs/, containing the final
decision AND the full reasoning trace (tool calls, tool results, everything).

Usage:
    python -m examples.run_examples
Requires GEMINI_API_KEY to be set (see .env.example).
"""
import json
import os
import sys
from pathlib import Path

# allow running as `python examples/run_examples.py` from repo root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
load_dotenv()

from src.agent import TriageAgent

HERE = Path(__file__).resolve().parent
OUTPUTS_DIR = HERE / "outputs"


def main():
    agent = TriageAgent()
    with open(HERE / "inputs.json", encoding="utf-8") as f:
        examples = json.load(f)

    OUTPUTS_DIR.mkdir(exist_ok=True)
    summary_rows = []

    for ex in examples:
        print(f"Running {ex['id']}...")
        decision, trace = agent.run(ex["text"], ex.get("metadata"))

        out_path = OUTPUTS_DIR / f"{ex['id']}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(
                {"id": ex["id"], "input": ex["text"], "metadata": ex.get("metadata"),
                 "decision": decision, "trace": trace},
                f, indent=2,
            )

        summary_rows.append((ex["id"], decision.get("category"), decision.get("priority"),
                              decision.get("next_tool"), decision.get("confidence")))

    print("\n--- Summary ---")
    print(f"{'id':8}{'category':18}{'priority':10}{'next_tool':22}{'confidence'}")
    for row in summary_rows:
        print(f"{row[0]:8}{str(row[1]):18}{str(row[2]):10}{str(row[3]):22}{row[4]}")


if __name__ == "__main__":
    main()
