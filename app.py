"""
Small Streamlit UI: paste a ticket, run it live through the agent, and see
the reasoning trace rendered as a tree (nested expanders, one per step),
plus the final structured decision as a card.

Run with: streamlit run app.py
"""
import json
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from src.agent import TriageAgent
from src import schema

st.set_page_config(page_title="Triage Agent", layout="wide")
st.title("Triage Agent")
st.caption("Real Gemini function-calling — every tool call and tool result below is real, not simulated.")

STEP_ICONS = {
    "input": "📥",
    "model_reasoning": "🧠",
    "tool_call": "🔧",
    "tool_result": "📄",
    "final_decision": "✅",
    "validation_warning": "⚠️",
    "warning": "⚠️",
}


def render_trace(trace):
    st.subheader("Reasoning trace")
    for i, step in enumerate(trace):
        icon = STEP_ICONS.get(step["step"], "•")
        label = f"{icon} Step {i+1}: {step['step']}" + (f" ({step.get('tool')})" if step.get("tool") else "")
        with st.expander(label, expanded=(step["step"] in ("tool_call", "final_decision"))):
            if step["step"] == "tool_call":
                st.write("**Arguments:**")
                st.json(step["arguments"])
            elif step["step"] == "tool_result":
                st.write("**Result:**")
                st.json(step["result"])
            elif step["step"] == "final_decision":
                st.json(step["content"])
            else:
                st.write(step.get("content"))


def render_decision_card(decision):
    st.subheader("Decision")
    cols = st.columns(4)
    cols[0].metric("Category", decision.get("category"))
    cols[1].metric("Priority", decision.get("priority"))
    cols[2].metric("Next tool", decision.get("next_tool"))
    cols[3].metric("Confidence", f"{decision.get('confidence', 0):.2f}")
    st.write("**Why:**", decision.get("why"))
    with st.expander("Full reasoning text"):
        st.write(decision.get("reasoning"))


tab_live, tab_saved = st.tabs(["Run a new ticket", "Browse saved examples"])

with tab_live:
    ticket_text = st.text_area("Ticket text", height=120, placeholder="Paste a complaint/request/ticket here...")
    customer_name = st.text_input("Customer name (optional)")
    plan = st.selectbox("Plan (optional)", ["", "free", "trial", "pro", "team", "enterprise"])

    if st.button("Run triage", type="primary", disabled=not ticket_text.strip()):
        if not os.environ.get("GEMINI_API_KEY"):
            st.error("GEMINI_API_KEY not set. Add it to your .env file.")
        else:
            with st.spinner("Agent is reasoning and calling tools..."):
                agent = TriageAgent()
                metadata = {}
                if customer_name:
                    metadata["customer_name"] = customer_name
                if plan:
                    metadata["plan"] = plan
                decision, trace = agent.run(ticket_text, metadata or None)
            render_decision_card(decision)
            render_trace(trace)

with tab_saved:
    outputs_dir = Path("examples/outputs")
    files = sorted(outputs_dir.glob("ex-*.json")) if outputs_dir.exists() else []
    if not files:
        st.info("No saved examples yet. Run `python -m examples.run_examples` first.")
    else:
        chosen = st.selectbox("Pick an example", [f.stem for f in files])
        with open(outputs_dir / f"{chosen}.json", encoding="utf-8") as f:
            data = json.load(f)
        st.write("**Input:**", data["input"])
        render_decision_card(data["decision"])
        render_trace(data["trace"])
