"""
Small Streamlit UI: paste a ticket, run it live through the agent, and see
the reasoning trace rendered as a tree (nested expanders, one per step),
plus the final structured decision as a card.

Run with: streamlit run app.py
"""
import json
import os
from datetime import datetime
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from src.agent import TriageAgent
from src import schema

st.set_page_config(
    page_title="Triage Agent",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --------------------------------------------------------------------------
# Styling
# --------------------------------------------------------------------------

PRIORITY_COLORS = {
    "P0": ("#ef4444", "#fef2f2"),
    "P1": ("#f97316", "#fff7ed"),
    "P2": ("#eab308", "#fefce8"),
    "P3": ("#22c55e", "#f0fdf4"),
    "URGENT": ("#ef4444", "#fef2f2"),
    "HIGH": ("#f97316", "#fff7ed"),
    "MEDIUM": ("#eab308", "#fefce8"),
    "LOW": ("#22c55e", "#f0fdf4"),
}
DEFAULT_PRIORITY_COLOR = ("#6366f1", "#eef2ff")

STEP_STYLES = {
    "input": {"icon": "📥", "color": "#6366f1", "label": "Input"},
    "model_reasoning": {"icon": "🧠", "color": "#8b5cf6", "label": "Reasoning"},
    "tool_call": {"icon": "🔧", "color": "#0ea5e9", "label": "Tool call"},
    "tool_result": {"icon": "📄", "color": "#14b8a6", "label": "Tool result"},
    "final_decision": {"icon": "✅", "color": "#22c55e", "label": "Final decision"},
    "validation_warning": {"icon": "⚠️", "color": "#f59e0b", "label": "Validation warning"},
    "warning": {"icon": "⚠️", "color": "#f59e0b", "label": "Warning"},
}
DEFAULT_STEP_STYLE = {"icon": "•", "color": "#94a3b8", "label": "Step"}

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

html, body, [class*="css"]  {
    font-family: 'Inter', -apple-system, sans-serif;
}

/* Hide default chrome we don't want */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}

/* Header */
.app-hero {
    background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 55%, #db2777 100%);
    border-radius: 18px;
    padding: 28px 32px;
    margin-bottom: 24px;
    color: white;
    box-shadow: 0 10px 30px -10px rgba(79, 70, 229, 0.5);
}
.app-hero h1 {
    margin: 0;
    font-size: 1.9rem;
    font-weight: 800;
    letter-spacing: -0.02em;
}
.app-hero p {
    margin: 6px 0 0 0;
    opacity: 0.9;
    font-size: 0.95rem;
}
.live-dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #4ade80;
    margin-right: 6px;
    box-shadow: 0 0 0 0 rgba(74, 222, 128, 0.7);
    animation: pulse 1.8s infinite;
}
@keyframes pulse {
    0% { box-shadow: 0 0 0 0 rgba(74, 222, 128, 0.6); }
    70% { box-shadow: 0 0 0 8px rgba(74, 222, 128, 0); }
    100% { box-shadow: 0 0 0 0 rgba(74, 222, 128, 0); }
}

/* Decision card */
.decision-card {
    border: 1px solid #e5e7eb;
    border-radius: 16px;
    padding: 22px 24px;
    background: white;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04);
    margin-bottom: 20px;
}
.decision-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 14px;
    margin-bottom: 16px;
}
.decision-tile {
    border-radius: 12px;
    padding: 14px 16px;
    background: #f8fafc;
    border: 1px solid #eef1f5;
}
.decision-tile .tile-label {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #64748b;
    font-weight: 600;
    margin-bottom: 6px;
}
.decision-tile .tile-value {
    font-size: 1.15rem;
    font-weight: 700;
    color: #0f172a;
}
.priority-badge {
    display: inline-block;
    padding: 3px 12px;
    border-radius: 999px;
    font-weight: 700;
    font-size: 0.95rem;
}
.confidence-bar-track {
    width: 100%;
    height: 8px;
    background: #e2e8f0;
    border-radius: 999px;
    overflow: hidden;
    margin-top: 8px;
}
.confidence-bar-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #6366f1, #22c55e);
}
.why-box {
    background: #f8fafc;
    border-left: 4px solid #6366f1;
    border-radius: 8px;
    padding: 12px 16px;
    font-size: 0.95rem;
    color: #1e293b;
}

/* Trace timeline */
.trace-item {
    border-left: 3px solid var(--step-color, #94a3b8);
    padding-left: 16px;
    margin-bottom: 4px;
    position: relative;
}
.trace-item::before {
    content: '';
    position: absolute;
    left: -7px;
    top: 6px;
    width: 11px;
    height: 11px;
    border-radius: 50%;
    background: var(--step-color, #94a3b8);
    border: 2px solid white;
    box-shadow: 0 0 0 1px var(--step-color, #94a3b8);
}
.trace-badge {
    display: inline-block;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    padding: 2px 9px;
    border-radius: 999px;
    color: white;
    background: var(--step-color, #94a3b8);
    margin-right: 8px;
}

code, .stJson {
    font-family: 'JetBrains Mono', monospace !important;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: #0f172a;
}
section[data-testid="stSidebar"] * {
    color: #e2e8f0 !important;
}
section[data-testid="stSidebar"] .stTextInput input,
section[data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] {
    background: #1e293b;
}
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def priority_colors(priority: str):
    key = str(priority).upper().strip()
    return PRIORITY_COLORS.get(key, DEFAULT_PRIORITY_COLOR)


def render_hero():
    st.markdown(
        """
        <div class="app-hero">
            <h1>🩺 Triage Agent</h1>
            <p><span class="live-dot"></span>Real Gemini function-calling — every tool call and tool result below is real, not simulated.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_decision_card(decision: dict):
    st.subheader("Decision")

    category = decision.get("category", "—")
    priority = decision.get("priority", "—")
    next_tool = decision.get("next_tool", "—")
    confidence = float(decision.get("confidence", 0) or 0)
    border, bg = priority_colors(priority)

    confidence_pct = max(0, min(100, round(confidence * 100)))

    st.markdown(
        f"""
        <div class="decision-card">
            <div class="decision-grid">
                <div class="decision-tile">
                    <div class="tile-label">Category</div>
                    <div class="tile-value">{category}</div>
                </div>
                <div class="decision-tile" style="background:{bg}; border-color:{border}33;">
                    <div class="tile-label">Priority</div>
                    <div class="tile-value">
                        <span class="priority-badge" style="background:{border}22; color:{border};">{priority}</span>
                    </div>
                </div>
                <div class="decision-tile">
                    <div class="tile-label">Next tool</div>
                    <div class="tile-value">🔧 {next_tool}</div>
                </div>
                <div class="decision-tile">
                    <div class="tile-label">Confidence</div>
                    <div class="tile-value">{confidence:.2f}</div>
                    <div class="confidence-bar-track">
                        <div class="confidence-bar-fill" style="width:{confidence_pct}%;"></div>
                    </div>
                </div>
            </div>
            <div class="tile-label" style="margin-bottom:6px;">Why</div>
            <div class="why-box">{decision.get("why", "—")}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    reasoning = decision.get("reasoning")
    if reasoning:
        with st.expander("📝 Full reasoning text"):
            st.write(reasoning)


def render_trace(trace: list):
    st.subheader("Reasoning trace")
    st.caption(f"{len(trace)} step{'s' if len(trace) != 1 else ''} recorded")

    for i, step in enumerate(trace):
        style = STEP_STYLES.get(step["step"], DEFAULT_STEP_STYLE)
        tool_suffix = f" · `{step.get('tool')}`" if step.get("tool") else ""

        st.markdown(
            f"""
            <div class="trace-item" style="--step-color:{style['color']}">
                <span class="trace-badge" style="--step-color:{style['color']}">
                    {style['icon']} {style['label']}
                </span>
                <span style="color:#64748b; font-size:0.85rem;">Step {i+1}{tool_suffix}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        default_open = step["step"] in ("tool_call", "final_decision")
        with st.expander("Details", expanded=default_open):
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


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------

render_hero()

with st.sidebar:
    st.markdown("### ⚙️ Session")
    if os.environ.get("GEMINI_API_KEY"):
        st.success("GEMINI_API_KEY loaded")
    else:
        st.error("GEMINI_API_KEY missing")
    st.markdown("---")
    st.markdown("### 📊 Quick stats")
    outputs_dir = Path("examples/outputs")
    saved_count = len(list(outputs_dir.glob("ex-*.json"))) if outputs_dir.exists() else 0
    st.metric("Saved examples", saved_count)
    st.markdown("---")
    st.caption(f"Session started {datetime.now().strftime('%H:%M:%S')}")

tab_live, tab_saved = st.tabs(["🚀 Run a new ticket", "📁 Browse saved examples"])

with tab_live:
    col_form, col_spacer = st.columns([2, 1])
    with col_form:
        ticket_text = st.text_area(
            "Ticket text",
            height=140,
            placeholder="Paste a complaint/request/ticket here...",
        )
        c1, c2 = st.columns(2)
        with c1:
            customer_name = st.text_input("Customer name (optional)")
        with c2:
            plan = st.selectbox("Plan (optional)", ["", "free", "trial", "pro", "team", "enterprise"])

        run_clicked = st.button("▶ Run triage", type="primary", disabled=not ticket_text.strip())

    if run_clicked:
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

            st.divider()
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
        with st.expander("📥 Input ticket", expanded=True):
            st.write(data["input"])
        st.divider()
        render_decision_card(data["decision"])
        render_trace(data["trace"])