"""
Central place for the categories/priorities/output-contract the whole project
agrees on. Both the agent and the baseline import from here so they can never
silently drift apart (e.g. one using "bug" and the other "bug_report").
"""

CATEGORIES = [
    "bug_report",       # something in the product is broken
    "billing_issue",    # payments, invoices, refunds, overcharges
    "account_access",   # login, 2FA, locked out, permissions
    "security_abuse",   # suspected compromise, phishing, abuse reports
    "feature_request",  # "it would be nice if..."
    "general_inquiry",  # everything else - questions, feedback, unclear intent
]

PRIORITIES = ["P0", "P1", "P2"]

PRIORITY_DEFINITIONS = {
    "P0": "Critical - active security incident, data loss, full outage, or "
          "money already lost/charged incorrectly at scale. Needs a human now.",
    "P1": "High - a single user is materially blocked (locked out, core "
          "feature broken, real money on the line for them) but it's contained.",
    "P2": "Normal/Low - feature requests, cosmetic bugs, general questions, "
          "anything that can wait for the normal queue.",
}

NEXT_TOOL_OPTIONS = [
    "draft_acknowledgment",   # we know enough - send the customer a reply
    "similar_ticket_search",  # need more precedent before deciding
    "escalate_to_human",      # confidence too low / too sensitive to automate
    "none",                   # no further tool action needed
]

# The exact JSON shape the model must return as its final answer.
# Kept as a plain dict (not pydantic/jsonschema) on purpose - zero extra
# dependencies, and the validation logic in agent.py is ~15 lines.
OUTPUT_CONTRACT = {
    "category": "one of CATEGORIES",
    "priority": "one of PRIORITIES",
    "next_tool": "one of NEXT_TOOL_OPTIONS",
    "confidence": "float between 0 and 1",
    "reasoning": "step-by-step trace of HOW the decision was reached, "
                 "referencing any tool outputs used",
    "why": "one short paragraph, plain English, for a non-technical reader",
}


def validate_decision(decision: dict) -> list:
    """Returns a list of problems (empty list = valid). Not raising on purpose -
    the caller decides whether a bad decision should be retried or surfaced as-is."""
    problems = []
    if decision.get("category") not in CATEGORIES:
        problems.append(f"category '{decision.get('category')}' not in {CATEGORIES}")
    if decision.get("priority") not in PRIORITIES:
        problems.append(f"priority '{decision.get('priority')}' not in {PRIORITIES}")
    if decision.get("next_tool") not in NEXT_TOOL_OPTIONS:
        problems.append(f"next_tool '{decision.get('next_tool')}' not in {NEXT_TOOL_OPTIONS}")
    conf = decision.get("confidence")
    if not isinstance(conf, (int, float)) or not (0 <= conf <= 1):
        problems.append(f"confidence '{conf}' is not a float in [0, 1]")
    if not decision.get("reasoning"):
        problems.append("reasoning is empty")
    if not decision.get("why"):
        problems.append("why is empty")
    return problems
