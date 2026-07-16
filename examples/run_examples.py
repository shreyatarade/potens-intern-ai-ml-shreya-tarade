"""
Runs all sample tickets using the AI agent.

The output for each ticket is saved in the outputs folder,
including the final decision and the complete trace.

Usage:
    python -m examples.run_examples

Make sure GEMINI_API_KEY is set before running.
"""

import json
import os
import sys
from pathlib import Path

# Allows this file to be run directly from the project folder.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
load_dotenv()

from src.agent import TriageAgent

HERE = Path(__file__).resolve().parent
OUTPUTS_DIR = HERE / "outputs"


def main():
    # Create the AI agent.
    agent = TriageAgent()

    # Load all example tickets.
    with open(HERE / "inputs.json", encoding="utf-8") as f:
        examples = json.load(f)

    # Create the output folder if it doesn't exist.
    OUTPUTS_DIR.mkdir(exist_ok=True)

    summary_rows = []

    # Process each ticket one by one.
    for ex in examples:

        print(f"Running {ex['id']}...")

        decision, trace = agent.run(
            ex["text"],
            ex.get("metadata")
        )

        # Save the result for this ticket.
        out_path = OUTPUTS_DIR / f"{ex['id']}.json"

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "id": ex["id"],
                    "input": ex["text"],
                    "metadata": ex.get("metadata"),
                    "decision": decision,
                    "trace": trace,
                },
                f,
                indent=2,
            )

        # Store summary information for display.
        summary_rows.append(
            (
                ex["id"],
                decision.get("category"),
                decision.get("priority"),
                decision.get("next_tool"),
                decision.get("confidence"),
            )
        )

    # Print a summary after all tickets are processed.
    print("\n--- Summary ---")
    print(f"{'id':8}{'category':18}{'priority':10}{'next_tool':22}{'confidence'}")

    for row in summary_rows:
        print(
            f"{row[0]:8}"
            f"{str(row[1]):18}"
            f"{str(row[2]):10}"
            f"{str(row[3]):22}"
            f"{row[4]}"
        )


if __name__ == "__main__":
    main()