"""
Simple version of the ticket classifier.

Unlike the main agent, this version does not use any tools.
It sends the ticket directly to Gemini and returns the JSON response.

This is used to compare the results of the tool-calling agent.
"""

import json
import os
import re
import time

from google import genai
from google.genai import errors

from . import schema

MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

# Instructions sent to Gemini for the baseline classifier.
BASELINE_PROMPT = f"""Classify this support ticket. Respond with ONLY a JSON
object with exactly these keys: category (one of {schema.CATEGORIES}),
priority (one of {schema.PRIORITIES}), next_tool (one of {schema.NEXT_TOOL_OPTIONS}),
confidence (0 to 1), reasoning (short), why (one plain-English sentence).
No markdown fences, no extra text, no tool calls - just classify from the text alone.

TICKET:
{{ticket_text}}
"""


def _extract_json(text: str) -> dict:
    """Extract the JSON response if Gemini adds markdown formatting."""
    cleaned = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return json.loads(cleaned)


def _generate_content_with_retry(
    client,
    model,
    contents,
    max_retries: int = 8,
    initial_delay: float = 5.0,
):
    """
    Retry the request if the API hits a rate limit.
    The waiting time increases after every retry.
    """

    delay = initial_delay

    for attempt in range(max_retries):
        try:
            return client.models.generate_content(
                model=model,
                contents=contents,
            )

        except errors.APIError as e:

            if e.code == 429:

                if attempt == max_retries - 1:
                    raise e

                print(f"Rate limit (429) hit. Retrying in {delay}s...")
                time.sleep(delay)
                delay *= 2

            else:
                raise e


class BaselineClassifier:

    def __init__(self, api_key: str | None = None):
        """Create the Gemini client using the API key."""

        api_key = api_key or os.environ.get("GEMINI_API_KEY")

        if not api_key:
            raise RuntimeError("No Gemini API key found. Set GEMINI_API_KEY.")

        self.client = genai.Client(api_key=api_key)

    def run(self, ticket_text: str) -> dict:
        """Send the ticket to Gemini and return the classification."""

        # Create the final prompt by inserting the ticket text.
        prompt = BASELINE_PROMPT.format(ticket_text=ticket_text)

        # Send the request to Gemini.
        response = _generate_content_with_retry(
            client=self.client,
            model=MODEL_NAME,
            contents=prompt,
        )

        try:
            # Convert Gemini's response into a Python dictionary.
            return _extract_json(response.text)

        except Exception as e:
            # Return a safe default if the response cannot be parsed.
            return {
                "category": "general_inquiry",
                "priority": "P2",
                "next_tool": "escalate_to_human",
                "confidence": 0.0,
                "reasoning": f"Failed to parse baseline output: {e}",
                "why": "Baseline could not produce valid JSON.",
            }