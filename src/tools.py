"""
Helper functions used by the AI agent.

These functions search project data and return useful information
for the agent while processing support tickets.
"""

import json
import os
import time
import uuid
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
ESCALATIONS_LOG = Path(__file__).resolve().parent.parent / "human_escalations.log"


# Load a JSON file from the data folder.
def _load(name):
    with open(DATA_DIR / name, encoding="utf-8") as f:
        return json.load(f)


def _score(text: str, keywords) -> int:
    """Calculate a simple keyword match score."""
    text_lower = text.lower()
    return sum(1 for kw in keywords if kw.lower() in text_lower)


def knowledge_base_lookup(query: str) -> dict:
    """Search the knowledge base for matching issues."""
    kb = _load("knowledge_base.json")

    scored = [(entry, _score(query, entry["keywords"])) for entry in kb]
    scored = [pair for pair in scored if pair[1] > 0]

    # Sort results by score.
    scored.sort(key=lambda pair: pair[1], reverse=True)

    # Return the top 3 matching results.
    top = [entry for entry, _ in scored[:3]]

    return {
        "query": query,
        "matches_found": len(top),
        "matches": [
            {
                "id": e["id"],
                "title": e["title"],
                "category_hint": e["category_hint"],
                "resolution": e["resolution"],
            }
            for e in top
        ],
    }


def similar_ticket_search(query: str, top_k: int = 3) -> dict:
    """Find similar tickets from past records."""
    tickets = _load("past_tickets.json")

    words = set(query.lower().split())
    scored = []

    # Compare the current ticket with previous tickets.
    for t in tickets:
        overlap = len(words & set(t["text"].lower().split()))

        if overlap > 0:
            scored.append((t, overlap))

    # Sort by the number of matching words.
    scored.sort(key=lambda pair: pair[1], reverse=True)

    # Return the best matching tickets.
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


# Expected response time for each priority.
_SLA_HOURS = {
    "P0": 1,
    "P1": 8,
    "P2": 48,
}


def draft_acknowledgment(customer_name: str, category: str, priority: str, summary: str) -> dict:
    """Create a reply for the customer."""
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

    return {
        "message": message,
        "estimated_response_hours": sla,
    }


def escalate_to_human(reason: str, confidence: float) -> dict:
    """Send the ticket to a human reviewer."""

    ticket_id = f"esc-{uuid.uuid4().hex[:8]}"

    entry = {
        "ticket_id": ticket_id,
        "reason": reason,
        "confidence": confidence,
        "timestamp": time.time(),
    }

    # Save the escalation details.
    with open(ESCALATIONS_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

    return {
        "escalation_id": ticket_id,
        "status": "queued_for_human_review",
    }


# Map tool names to their Python functions.
TOOL_REGISTRY = {
    "knowledge_base_lookup": knowledge_base_lookup,
    "similar_ticket_search": similar_ticket_search,
    "draft_acknowledgment": draft_acknowledgment,
    "escalate_to_human": escalate_to_human,
}


# Tool information shared with Gemini.
FUNCTION_DECLARATIONS = [
    {
        "name": "knowledge_base_lookup",
        "description": "Search the knowledge base for related information.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Ticket summary."
                }
            },
            "required": ["query"],
        },
    },
    {
        "name": "similar_ticket_search",
        "description": "Find similar tickets from previous support requests.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Ticket text."
                },
                "top_k": {
                    "type": "integer",
                    "description": "Number of matching tickets."
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "draft_acknowledgment",
        "description": "Generate a reply for the customer.",
        "parameters": {
            "type": "object",
            "properties": {
                "customer_name": {
                    "type": "string",
                    "description": "Customer name."
                },
                "category": {
                    "type": "string",
                    "description": "Ticket category."
                },
                "priority": {
                    "type": "string",
                    "description": "Ticket priority."
                },
                "summary": {
                    "type": "string",
                    "description": "Short issue summary."
                },
            },
            "required": [
                "customer_name",
                "category",
                "priority",
                "summary",
            ],
        },
    },
    {
        "name": "escalate_to_human",
        "description": "Send the ticket to a human when needed.",
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Reason for escalation."
                },
                "confidence": {
                    "type": "number",
                    "description": "Confidence score."
                },
            },
            "required": ["reason", "confidence"],
        },
    },
]