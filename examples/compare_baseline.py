"""
Compares the tool-calling agent with the baseline classifier.

The script runs both models on the same tickets and saves the
comparison results in the outputs folder.

If the script stops because of a rate limit, you can run it again.
It will continue from where it stopped instead of starting over.

Usage:
    python -m examples.run_examples
    python -m examples.compare_baseline
"""

import json
import sys
import time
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

    baseline_file = OUTPUTS_DIR / "baseline_outputs.json"

    # Load previously completed results if they exist.
    if baseline_file.exists():
        with open(baseline_file, encoding="utf-8") as f:
            rows = json.load(f)
    else:
        rows = []

    # Keep track of completed ticket IDs.
    completed = {row["id"] for row in rows}

    agree_category = 0
    agree_priority = 0

    # Compare each ticket.
    for ex in examples:

        # Skip tickets that were already processed.
        if ex["id"] in completed:
            print(f"Skipping {ex['id']} (already completed)")
            continue

        agent_out_path = OUTPUTS_DIR / f"{ex['id']}.json"

        # Skip if the agent output file doesn't exist.
        if not agent_out_path.exists():
            print(f"Skipping {ex['id']}: run examples/run_examples.py first.")
            continue

        # Load the agent's decision.
        with open(agent_out_path, encoding="utf-8") as f:
            agent_result = json.load(f)["decision"]

        print(f"Running baseline on {ex['id']}...")

        # Get the baseline prediction.
        baseline_result = baseline.run(ex["text"])

        # Wait a little before the next API call.
        time.sleep(2)

        # Check whether both models give the same category.
        cat_match = (
            agent_result.get("category") ==
            baseline_result.get("category")
        )

        # Check whether both models give the same priority.
        pri_match = (
            agent_result.get("priority") ==
            baseline_result.get("priority")
        )

        # Count the matching results.
        agree_category += cat_match
        agree_priority += pri_match

        # Save the comparison for this ticket.
        rows.append({
            "id": ex["id"],
            "text": ex["text"],
            "agent": agent_result,
            "baseline": baseline_result,
            "category_match": cat_match,
            "priority_match": pri_match,
        })

        # Save progress after every ticket.
        with open(baseline_file, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2)

    # Recalculate the agreement values.
    agree_category = sum(row["category_match"] for row in rows)
    agree_priority = sum(row["priority_match"] for row in rows)

    n = len(rows)

    # Create the comparison report.
    lines = [
        "# Agent vs Baseline Comparison\n",
        f"Agreement: category {agree_category}/{n}, priority {agree_priority}/{n}\n",
        "| id | category (agent / baseline) | priority (agent / baseline) | agent confidence | baseline confidence |",
        "|---|---|---|---|---|",
    ]

    # Add one row for every ticket.
    for r in rows:
        lines.append(
            f"| {r['id']} | "
            f"{r['agent']['category']} / {r['baseline']['category']} "
            f"| {r['agent']['priority']} / {r['baseline']['priority']} "
            f"| {r['agent']['confidence']} "
            f"| {r['baseline']['confidence']} |"
        )

    # Save the markdown comparison report.
    with open(OUTPUTS_DIR / "comparison.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\nComparison saved to {OUTPUTS_DIR / 'comparison.md'}")
    print(f"Baseline results saved to {baseline_file}")


if __name__ == "__main__":
    main()