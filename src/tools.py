"""
Real tool implementations. The LLM never sees this code - it only sees the
function *declarations* (name/description/parameters) wired up in agent.py,
and decides for itself whether and when to call each one. These functions
just need to do real work when called; how "smart" the retrieval is isn't
the point of the assignment, having genuine tool-calling round-trips is.
"""
import json
import os
import time
import uuid
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
ESCALATIONS_LOG = Path(__file__).resolve().parent.parent / "human_escalations.log"


def _load(name):
    with open(DATA_DIR / name, encoding="utf-8") as f:
        return json.load(f)


def _score(text: str, keywords) -> int:
    """Tiny bag-of-words overlap scorer. Deliberately simple - it's the
    *tool's* internal retrieval, not the classification decision itself,
    which is what the assignment requires to come from real reasoning."""
    text_lower = text.lower()
    return sum(1 for kw in keywords if kw.lower() in text_lower)


def knowledge_base_lookup(query: str) -> dict:
    """Search the internal KB of known issues/FAQs for anything matching `query`."""
    kb = _load("knowledge_base.json")
    scored = [(entry, _score(query, entry["keywords"])) for entry in kb]
    scored = [pair for pair in scored if pair[1] > 0]
    scored.sort(key=lambda pair: pair[1], reverse=True)
    top = [entry for entry, _ in scored[:3]]
    return {
        "query": query,
        "matches_found": len(top),
        "matches": [
            {"id": e["id"], "title": e["title"], "category_hint": e["category_hint"], "resolution": e["resolution"]}
            for e in top
        ],
    }


def similar_ticket_search(query: str, top_k: int = 3) -> dict:
    """Search resolved past tickets for ones similar to `query`, to see how they
    were historically categorized/prioritized/resolved (for consistency)."""
    tickets = _load("past_tickets.json")
    words = set(query.lower().split())
    scored = []
    for t in tickets:
        overlap = len(words & set(t["text"].lower().split()))
        if overlap > 0:
            scored.append((t, overlap))
    scored.sort(key=lambda pair: pair[1], reverse=True)
    top = [t for t, _ in scored[:top_k]]
    return {
        "query": query,
        "matches_found": len(top),
        "matches": [
            {
                "id": t["id"],
                "text": t["text"],
                "category": t["category"],
                "priority": t["priority"],
                "resolution_summary": t["resolution_summary"],
            }
            for t in top
        ],
    }


_SLA_HOURS = {"P0": 1, "P1": 8, "P2": 48}


def draft_acknowledgment(customer_name: str, category: str, priority: str, summary: str) -> dict:
    """Draft a customer-facing acknowledgment email for the given ticket."""
    sla = _SLA_HOURS.get(priority, 48)
    greeting = f"Hi {customer_name}," if customer_name else "Hi there,"
    message = (
        f"{greeting}\n\n"
        f"Thanks for reaching out. We've logged your request as a "
        f"{category.replace('_', ' ')} issue (priority {priority}). {summary}\n\n"
        f"You can expect an update from our team within {sla} hour(s). "
        f"We'll follow up as soon as we have more information.\n\n"
        f"— Support Team"
    )
    return {"message": message, "estimated_response_hours": sla}


def escalate_to_human(reason: str, confidence: float) -> dict:
    """Log a low-confidence or sensitive ticket for a human reviewer instead of
    letting the agent decide unsupervised. Stretch goal: human-in-the-loop path."""
    ticket_id = f"esc-{uuid.uuid4().hex[:8]}"
    entry = {
        "ticket_id": ticket_id,
        "reason": reason,
        "confidence": confidence,
        "timestamp": time.time(),
    }
    with open(ESCALATIONS_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return {"escalation_id": ticket_id, "status": "queued_for_human_review"}


# Registry the agent's tool-calling loop dispatches through by name.
TOOL_REGISTRY = {
    "knowledge_base_lookup": knowledge_base_lookup,
    "similar_ticket_search": similar_ticket_search,
    "draft_acknowledgment": draft_acknowledgment,
    "escalate_to_human": escalate_to_human,
}

# Gemini function-declaration schemas (plain dicts - the google-generativeai
# SDK accepts this shape directly under `tools=[{"function_declarations": [...]}]`).
FUNCTION_DECLARATIONS = [
    {
        "name": "knowledge_base_lookup",
        "description": "Search the internal knowledge base of known bugs/FAQs for "
                        "anything matching the ticket's content. Use this first for "
                        "anything that sounds like a known bug or common question.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Key terms or a short paraphrase of the issue."}
            },
            "required": ["query"],
        },
    },
    {
        "name": "similar_ticket_search",
        "description": "Search resolved past tickets for similar ones, to see how they "
                        "were historically categorized and prioritized. Use this when the "
                        "correct category or priority isn't obvious, or to sanity-check consistency.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The ticket text or a paraphrase of it."},
                "top_k": {"type": "integer", "description": "How many similar tickets to return (default 3)."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "draft_acknowledgment",
        "description": "Draft a customer-facing acknowledgment reply. Call this once you "
                        "have settled on category and priority and next_tool is "
                        "'draft_acknowledgment'.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_name": {"type": "string", "description": "Customer's name if known, else empty string."},
                "category": {"type": "string", "description": "The chosen category."},
                "priority": {"type": "string", "description": "The chosen priority (P0/P1/P2)."},
                "summary": {"type": "string", "description": "One sentence describing the issue back to the customer."},
            },
            "required": ["customer_name", "category", "priority", "summary"],
        },
    },
    {
        "name": "escalate_to_human",
        "description": "Flag this ticket for a human reviewer instead of deciding "
                        "automatically. Use this when confidence is low (below ~0.5) "
                        "or the ticket involves active security compromise, legal, or "
                        "self-harm/safety concerns.",
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "Why this needs a human."},
                "confidence": {"type": "number", "description": "Your current confidence, 0 to 1."},
            },
            "required": ["reason", "confidence"],
        },
    },
]
