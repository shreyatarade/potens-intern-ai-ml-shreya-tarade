"""
Compares the tool-calling agent with the baseline classifier.

It runs both models on the same tickets and saves the comparison
results in the outputs folder.

Usage:
    python -m examples.run_examples
    python -m examples.compare_baseline
"""

import json
import sys
from pathlib import Path

# Allows this file to be run directly from the project folder.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
load_dotenv()

from src.baseline import BaselineClassifier

HERE = Path(__file__).resolve().parent
OUTPUTS_DIR = HERE / "outputs"


def main():

    # Load all example tickets.
    with open(HERE / "inputs.json", encoding="utf-8") as f:
        examples = json.load(f)

    # Create the baseline classifier.
    baseline = BaselineClassifier()

    rows = []
    agree_category = 0
    agree_priority = 0

    # Compare the results for each ticket.
    for ex in examples:

        agent_out_path = OUTPUTS_DIR / f"{ex['id']}.json"

        # Skip if the agent output doesn't exist.
        if not agent_out_path.exists():
            print(f"Skipping {ex['id']}: run examples/run_examples.py first.")
            continue

        # Load the agent's result.
        with open(agent_out_path, encoding="utf-8") as f:
            agent_result = json.load(f)["decision"]

        print(f"Running baseline on {ex['id']}...")

        # Get the baseline prediction.
        baseline_result = baseline.run(ex["text"])

        # Check whether both models agree.
        cat_match = (
            agent_result.get("category") ==
            baseline_result.get("category")
        )

        pri_match = (
            agent_result.get("priority") ==
            baseline_result.get("priority")
        )

        agree_category += cat_match
        agree_priority += pri_match

        # Store the comparison results.
        rows.append({
            "id": ex["id"],
            "text": ex["text"],
            "agent": agent_result,
            "baseline": baseline_result,
            "category_match": cat_match,
            "priority_match": pri_match,
        })

    n = len(rows)

    # Create the comparison report.
    lines = [
        "# Agent vs Baseline comparison\n",
        f"Agreement: category {agree_category}/{n}, priority {agree_priority}/{n}\n",
        "| id | category (agent / baseline) | priority (agent / baseline) | agent conf | baseline conf |",
        "|---|---|---|---|---|",
    ]

    for r in rows:
        lines.append(
            f"| {r['id']} | "
            f"{r['agent']['category']} / {r['baseline']['category']} "
            f"| {r['agent']['priority']} / {r['baseline']['priority']} "
            f"| {r['agent']['confidence']} "
            f"| {r['baseline']['confidence']} |"
        )

    # Save the comparison report.
    with open(OUTPUTS_DIR / "comparison.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    # Save all baseline results.
    with open(OUTPUTS_DIR / "baseline_outputs.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)

    print(f"\nWrote comparison to {OUTPUTS_DIR / 'comparison.md'}")


if __name__ == "__main__":
    main()