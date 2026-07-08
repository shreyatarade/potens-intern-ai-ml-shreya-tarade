"""
The triage agent. This is real tool calling: we hand Gemini the function
declarations from tools.py, Gemini's model decides which (if any) to call
and with what arguments, we execute the real Python function, feed the
result back, and let the model keep going until it produces a final JSON
decision. Every step is appended to `trace` so nothing is hidden.
"""
import json
import os
import re
import time

from google import genai
from google.genai import types, errors

from . import schema
from .tools import TOOL_REGISTRY, FUNCTION_DECLARATIONS

MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
MAX_TOOL_ROUNDS = 6  # safety valve so a confused model can't loop forever

SYSTEM_PROMPT = f"""You are a support-ticket triage agent. Given a free-text
ticket (and optional metadata), you must decide:

- category: exactly one of {schema.CATEGORIES}
- priority: exactly one of {schema.PRIORITIES}
  {json.dumps(schema.PRIORITY_DEFINITIONS, indent=2)}
- next_tool: exactly one of {schema.NEXT_TOOL_OPTIONS}
  (which tool should be called next to actually handle this ticket -
  'draft_acknowledgment' if you have enough info to reply to the customer,
  'escalate_to_human' if you are not confident or it's security/legal-sensitive,
  'similar_ticket_search' if you still need more precedent, 'none' otherwise)
- confidence: your honest confidence in this classification, 0 to 1
- reasoning: your step-by-step reasoning, referencing any tool results you used
- why: one short paragraph in plain English a non-technical person could read

You have tools available: knowledge_base_lookup, similar_ticket_search,
draft_acknowledgment, escalate_to_human. Use them for real - look things up
before you decide, don't just guess. If your confidence would be below 0.5,
call escalate_to_human instead of forcing a guess.

When you are done reasoning and (optionally) calling tools, respond with
ONLY a single JSON object with exactly these keys: category, priority,
next_tool, confidence, reasoning, why. No markdown fences, no extra text.
"""


def _extract_json(text: str) -> dict:
    """Model sometimes wraps JSON in ```json fences despite instructions not to -
    strip those defensively before parsing."""
    cleaned = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return json.loads(cleaned)


def _build_user_message(ticket_text: str, metadata: dict | None) -> str:
    msg = f"TICKET:\n{ticket_text}"
    if metadata:
        msg += f"\n\nMETADATA:\n{json.dumps(metadata, indent=2)}"
    return msg


def _send_message_with_retry(chat, message, max_retries: int = 8, initial_delay: float = 5.0):
    delay = initial_delay
    for attempt in range(max_retries):
        try:
            return chat.send_message(message)
        except errors.APIError as e:
            if e.code == 429:
                if attempt == max_retries - 1:
                    raise e
                print(f"Rate limit (429) hit. Retrying in {delay}s...")
                time.sleep(delay)
                delay *= 2
            else:
                raise e


class TriageAgent:
    def __init__(self, api_key: str | None = None):
        api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "No Gemini API key found. Set GEMINI_API_KEY in your environment "
                "or .env file. Get a free one at https://aistudio.google.com/apikey"
            )
        self.client = genai.Client(api_key=api_key)

    def run(self, ticket_text: str, metadata: dict | None = None) -> tuple[dict, list]:
        """Returns (decision_dict, trace_list). Trace has one entry per
        model-turn / tool-call / tool-result so the whole reasoning process
        is inspectable, not just the final answer."""
        trace = []
        
        # Convert function declarations into Tool objects
        tools = [types.Tool(function_declarations=FUNCTION_DECLARATIONS)]
        
        chat = self.client.chats.create(
            model=MODEL_NAME,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                tools=tools,
            )
        )

        user_message = _build_user_message(ticket_text, metadata)
        trace.append({"step": "input", "content": user_message})

        response = _send_message_with_retry(chat, user_message)

        for round_num in range(MAX_TOOL_ROUNDS):
            candidate = response.candidates[0]
            parts = candidate.content.parts

            text_pieces = [p.text for p in parts if getattr(p, "text", None)]
            if text_pieces:
                trace.append({"step": "model_reasoning", "round": round_num, "content": "".join(text_pieces)})

            calls = [p.function_call for p in parts if getattr(p, "function_call", None)]
            if not calls:
                break  # model gave a final text answer, no more tool calls

            response_parts = []
            for call in calls:
                name = call.name
                args = {k: v for k, v in call.args.items()}
                call_id = getattr(call, "id", None)
                trace.append({"step": "tool_call", "round": round_num, "tool": name, "arguments": args})

                fn = TOOL_REGISTRY.get(name)
                if fn is None:
                    result = {"error": f"unknown tool '{name}'"}
                else:
                    try:
                        result = fn(**args)
                    except Exception as e:  # tool errors surface in the trace, not silently swallowed
                        result = {"error": str(e)}

                trace.append({"step": "tool_result", "round": round_num, "tool": name, "result": result})
                
                # Use types.Part with types.FunctionResponse directly to support id parameter
                part = types.Part(
                    function_response=types.FunctionResponse(
                        name=name,
                        response={"result": result},
                        id=call_id
                    )
                )
                response_parts.append(part)

            response = _send_message_with_retry(chat, response_parts)
        else:
            trace.append({"step": "warning", "content": f"Hit MAX_TOOL_ROUNDS={MAX_TOOL_ROUNDS} without a final answer."})

        final_text = "".join(text_pieces) if text_pieces else ""
        try:
            decision = _extract_json(final_text)
        except Exception as e:
            decision = {
                "category": "general_inquiry",
                "priority": "P2",
                "next_tool": "escalate_to_human",
                "confidence": 0.0,
                "reasoning": f"Failed to parse model's final JSON output: {e}. Raw output: {final_text!r}",
                "why": "The agent could not produce a valid structured decision, so this was routed to a human as a safe default.",
            }

        problems = schema.validate_decision(decision)
        if problems:
            trace.append({"step": "validation_warning", "content": problems})

        trace.append({"step": "final_decision", "content": decision})
        return decision, trace