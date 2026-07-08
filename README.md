# Triage Agent (Gemini, real tool calling)

An agentic system that takes a free-text ticket (complaint / request / bug
report) and produces a structured triage decision by actually calling tools
via Gemini's function-calling API — not by string-matching keywords.

```
{ category, priority, next_tool, confidence, reasoning, why }
```

Runs entirely on Google Gemini's **free tier** (`gemini-2.0-flash`), no
billing account required — get a key at https://aistudio.google.com/apikey.

## Why "ticket triage"

I framed the input as a support ticket because it's a domain where the four
required pieces (category / priority / next-action / reasoning) map onto
something a real support team actually needs, and where "looking things up
before deciding" (known bugs, past precedent) is a genuinely useful step
rather than a contrived one.

## Categories & priority scheme

**Categories:** `bug_report`, `billing_issue`, `account_access`,
`security_abuse`, `feature_request`, `general_inquiry`
(defined in `src/schema.py`, imported everywhere so agent/baseline can't drift)

**Priority:**
- **P0** — active security incident, data loss, full outage, or money
  already lost at scale. Needs a human *now*.
- **P1** — a single user is materially blocked (locked out, core feature
  broken, real money on the line for them) but contained.
- **P2** — feature requests, cosmetic bugs, general questions — normal queue.

## The three (+one stretch) tools

| Tool | What it really does |
|---|---|
| `knowledge_base_lookup(query)` | Searches a local JSON knowledge base of known bugs/FAQs for matches, returns real resolutions |
| `similar_ticket_search(query, top_k)` | Searches a local JSON archive of past resolved tickets for precedent (category/priority/resolution) |
| `draft_acknowledgment(customer_name, category, priority, summary)` | Actually drafts a customer-facing reply with an SLA-based response-time estimate |
| `escalate_to_human(reason, confidence)` *(stretch)* | Logs a ticket to `human_escalations.log` for manual review when confidence is low or the topic is sensitive |

These are declared as real Gemini function schemas in `src/tools.py`
(`FUNCTION_DECLARATIONS`). Gemini decides at runtime whether to call them,
which one(s), and with what arguments — `src/agent.py` just executes
whatever the model asks for and feeds the real result back in a loop
(`MAX_TOOL_ROUNDS` as a safety valve against infinite loops).

## Reasoning trace

Every run returns `(decision, trace)`. `trace` is a list with one entry per:
`input → model_reasoning → tool_call → tool_result → ... → final_decision`,
so you can see exactly what the model considered, which tools it called,
what came back, and why it landed where it did. Nothing is hidden behind
just the final JSON. The Streamlit UI (`app.py`) renders this as an
expandable tree.

## Setup

```bash
python -m venv .venv && source .venv/bin/activate   # optional but recommended
pip install -r requirements.txt
cp .env.example .env      # then paste your free key from https://aistudio.google.com/apikey
```

## Running it

**Run the 12 example tickets through the agent** (writes one JSON file per
example, including the full trace, to `examples/outputs/`):
```bash
python -m examples.run_examples
```

**Stretch: compare against a single-prompt (no-tools) baseline** on the same
tickets (run the above first):
```bash
python -m examples.compare_baseline
# see examples/outputs/comparison.md
```

**Stretch: interactive UI with the trace rendered as a tree:**
```bash
streamlit run app.py
```

## Design decisions

- **Plain dicts over pydantic/jsonschema** for the output contract
  (`src/schema.py::validate_decision`) — keeps the dependency list to just
  `google-generativeai`, `python-dotenv`, `streamlit`. Validation problems
  are collected as warnings in the trace rather than raised, so a slightly
  malformed model output still surfaces for inspection instead of crashing.
- **Local JSON files as the "world"** for the KB and past-tickets tools
  instead of a real database — keeps the project runnable with zero
  external services, while the tool-calling mechanics are identical to
  what you'd do against a real API/DB.
- **`escalate_to_human` is a real tool, not a hardcoded confidence check.**
  The system prompt tells the model to call it below ~0.5 confidence or for
  security/legal-sensitive topics; the model decides, it's not string-matched.
- **`next_tool` vs. tools called during reasoning are different things.**
  The agent can call `knowledge_base_lookup` / `similar_ticket_search` any
  number of times while figuring out the answer; `next_tool` in the final
  JSON is the model's recommended *next action* for whoever/whatever
  processes this ticket afterward.
- **`ex-09` (`"thing broken pls fix asap!!!"`) is intentionally garbage
  input** — it's there to exercise the low-confidence escalation path.

## What's broken / unfinished

- I could not generate `examples/outputs/*.json` inside this build
  environment — it has no network access to Google's API. Run
  `python -m examples.run_examples` yourself once you've added your key;
  it takes under a minute for all 12 examples on the free tier.
- No automated retry if the model's final JSON is malformed twice in a
  row — it currently falls back to a safe `escalate_to_human` default
  decision rather than re-prompting. A retry-with-error-feedback loop
  would be a quick improvement.
- The KB/past-ticket "search" tools use simple keyword overlap, not
  embeddings — fine for a demo dataset of 6-8 entries, would need real
  vector search to scale.
- No persistence/database for the escalation log beyond an append-only
  text file.

## What I'd build next

- Swap the keyword-overlap search tools for embedding-based retrieval
  (e.g. Gemini's embedding endpoint) once the KB/ticket archive is bigger
  than a toy dataset.
- A feedback loop: when a human resolves an escalated ticket, write it
  back into `past_tickets.json` so `similar_ticket_search` gets smarter
  over time.
- Retry-with-feedback when the model's JSON fails to parse, instead of
  falling straight back to escalation.

## AI use log

- **Claude (Anthropic, this conversation)** — used to design and write the
  entire project (schema, tools, agent loop, baseline, examples, Streamlit
  UI, this README) from the assignment brief. Approx. a few thousand tokens
  across one extended session. I did not have separate Cursor/Copilot/ChatGPT
  sessions for this — all code in this repo came from this Claude conversation.
