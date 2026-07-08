"""
Baseline: one single Gemini call, no tools, no lookups - just "here's the
ticket, give me JSON". This exists purely so we can measure what real tool
calling actually buys us (see examples/compare_baseline.py).
"""
import json
import os
import re
import time

from google import genai
from google.genai import errors

from . import schema

MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

BASELINE_PROMPT = f"""Classify this support ticket. Respond with ONLY a JSON
object with exactly these keys: category (one of {schema.CATEGORIES}),
priority (one of {schema.PRIORITIES}), next_tool (one of {schema.NEXT_TOOL_OPTIONS}),
confidence (0 to 1), reasoning (short), why (one plain-English sentence).
No markdown fences, no extra text, no tool calls - just classify from the text alone.

TICKET:
{{ticket_text}}
"""


def _extract_json(text: str) -> dict:
    cleaned = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return json.loads(cleaned)


def _generate_content_with_retry(client, model, contents, max_retries: int = 8, initial_delay: float = 5.0):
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
        api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("No Gemini API key found. Set GEMINI_API_KEY.")
        self.client = genai.Client(api_key=api_key)

    def run(self, ticket_text: str) -> dict:
        prompt = BASELINE_PROMPT.format(ticket_text=ticket_text)
        response = _generate_content_with_retry(
            client=self.client,
            model=MODEL_NAME,
            contents=prompt,
        )
        try:
            return _extract_json(response.text)
        except Exception as e:
            return {
                "category": "general_inquiry",
                "priority": "P2",
                "next_tool": "escalate_to_human",
                "confidence": 0.0,
                "reasoning": f"Failed to parse baseline output: {e}",
                "why": "Baseline could not produce valid JSON.",
            }