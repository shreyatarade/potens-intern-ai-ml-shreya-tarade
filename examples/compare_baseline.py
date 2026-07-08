"""
Stretch goal: runs the same examples through the tool-using TriageAgent
(reusing already-saved outputs if present) and the no-tools BaselineClassifier,
then writes a side-by-side comparison to examples/outputs/comparison.md.

Usage:
    python -m examples.run_examples          # generate agent outputs first
    python -m examples.compare_baseline       # then compare
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv
load_dotenv()

from src.baseline import BaselineClassifier

HERE = Path(__file__).resolve().parent
OUTPUTS_DIR = HERE / "outputs"


def main():
    with open(HERE / "inputs.json", encoding="utf-8") as f:
        examples = json.load(f)

    baseline = BaselineClassifier()
    rows = []
    agree_category = agree_priority = 0

    for ex in examples:
        agent_out_path = OUTPUTS_DIR / f"{ex['id']}.json"
        if not agent_out_path.exists():
            print(f"Skipping {ex['id']}: run examples/run_examples.py first.")
            continue
        with open(agent_out_path, encoding="utf-8") as f:
            agent_result = json.load(f)["decision"]

        print(f"Running baseline on {ex['id']}...")
        baseline_result = baseline.run(ex["text"])

        cat_match = agent_result.get("category") == baseline_result.get("category")
        pri_match = agent_result.get("priority") == baseline_result.get("priority")
        agree_category += cat_match
        agree_priority += pri_match

        rows.append({
            "id": ex["id"], "text": ex["text"],
            "agent": agent_result, "baseline": baseline_result,
            "category_match": cat_match, "priority_match": pri_match,
        })

    n = len(rows)
    lines = ["# Agent vs Baseline comparison\n",
             f"Agreement: category {agree_category}/{n}, priority {agree_priority}/{n}\n",
             "| id | category (agent / baseline) | priority (agent / baseline) | agent conf | baseline conf |",
             "|---|---|---|---|---|"]
    for r in rows:
        lines.append(
            f"| {r['id']} | {r['agent']['category']} / {r['baseline']['category']} "
            f"| {r['agent']['priority']} / {r['baseline']['priority']} "
            f"| {r['agent']['confidence']} | {r['baseline']['confidence']} |"
        )

    with open(OUTPUTS_DIR / "comparison.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    with open(OUTPUTS_DIR / "baseline_outputs.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)

    print(f"\nWrote comparison to {OUTPUTS_DIR / 'comparison.md'}")


if __name__ == "__main__":
    main()
