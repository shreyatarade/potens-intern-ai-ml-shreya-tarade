# AI Support Ticket Triage Agent using Google Gemini Function Calling

## Overview

The **AI Support Ticket Triage Agent** is an intelligent support ticket classification system built using **Google Gemini's Function Calling API**. It automatically analyzes customer support tickets and produces a structured decision by using real tool calling instead of relying only on keyword matching.

The agent first understands the customer's issue, decides whether additional information is needed, calls the appropriate tools, and finally returns a structured response containing:

```json
{
  "category": "",
  "priority": "",
  "next_tool": "",
  "confidence": "",
  "reasoning": "",
  "why": ""
}
```

This project demonstrates how Large Language Models can interact with external tools to make better and more reliable decisions.

---

# Features

- Automatic support ticket classification
- Google Gemini Function Calling
- Knowledge Base search
- Similar ticket retrieval
- Customer acknowledgment generation
- Human escalation for sensitive or low-confidence tickets
- Complete reasoning trace for every decision
- Interactive Streamlit web application

---

# Problem Statement

Customer support teams receive hundreds of tickets every day. Manually reading and categorizing each ticket takes time and can delay responses.

This project automates the first step of the support process by:

- Understanding the customer's issue
- Identifying the ticket category
- Assigning the correct priority
- Deciding the next action
- Explaining the reasoning behind every decision

---

# Ticket Categories

The agent classifies every ticket into one of the following categories:

| Category | Description |
|----------|-------------|
| bug_report | Product bugs or application crashes |
| billing_issue | Payment, invoice or refund related issues |
| account_access | Login problems, password reset, account lockout |
| security_abuse | Security incidents, phishing or unauthorized access |
| feature_request | Requests for new features or improvements |
| general_inquiry | General questions or customer feedback |

---

# Priority Levels

### P0 (Critical)

Used for issues that require immediate attention.

Examples:

- Security breach
- Data loss
- Complete service outage

---

### P1 (High)

Used when a customer cannot continue using an important feature.

Examples:

- Login failure
- Billing problems
- Core application crashes

---

### P2 (Normal)

Used for non-critical requests.

Examples:

- Feature requests
- General questions
- Minor bugs
- Feedback

---

# Available Tools

The AI agent can call the following tools while processing a ticket.

## 1. Knowledge Base Lookup

```python
knowledge_base_lookup(query)
```

Searches the local knowledge base to find known issues, FAQs and possible resolutions.

---

## 2. Similar Ticket Search

```python
similar_ticket_search(query)
```

Searches previously resolved tickets to find similar issues and their solutions.

---

## 3. Draft Acknowledgment

```python
draft_acknowledgment(customer_name, category, priority, summary)
```

Creates a customer acknowledgment message with an estimated response time based on the ticket priority.

---

## 4. Escalate to Human

```python
escalate_to_human(reason, confidence)
```

Escalates sensitive or low-confidence tickets to a human support agent.

---

# How the Agent Works

```
Customer Ticket
       │
       ▼
Google Gemini
(Function Calling)
       │
       ▼
Chooses Required Tool(s)
       │
       ▼
Knowledge Base
Past Tickets
Acknowledgment
Human Escalation
       │
       ▼
Receives Tool Results
       │
       ▼
Final Decision
```

The final decision includes:

- Category
- Priority
- Next Tool
- Confidence Score
- Reasoning
- Plain-English Explanation

---

# Project Structure

```
potens-intern-ai-ml-shreya-tarade
│
├── app.py
├── README.md
├── requirements.txt
│
├── data
│   ├── knowledge_base.json
│   └── past_tickets.json
│
├── examples
│   ├── inputs.json
│   ├── run_examples.py
│   ├── compare_baseline.py
│   └── outputs
│       ├── ex-01.json
│       ├── ex-02.json
│       ├── ...
│       └── ex-12.json
│
└── src
    ├── agent.py
    ├── baseline.py
    ├── schema.py
    └── tools.py
```

---

# Installation

## Clone the repository

```bash
git clone <repository-url>
cd potens-intern-ai-ml-shreya-tarade
```

---

## Create a virtual environment

```bash
python -m venv .venv
```

---

## Activate the virtual environment

### Windows PowerShell

```powershell
.venv\Scripts\Activate.ps1
```

---

## Install dependencies

```bash
pip install -r requirements.txt
```

---

## Create a `.env` file

Create a file named `.env` in the project root.

```env
GEMINI_API_KEY=YOUR_API_KEY
```

You can generate a free API key from **Google AI Studio**.

---

# Requirements

The project uses the following Python packages.

```txt
google-genai>=1.30.0
streamlit>=1.35.0
python-dotenv>=1.0.0
```

---

# Running the Project

## Run all sample tickets

```bash
python -m examples.run_examples
```

This processes all sample tickets and stores the outputs inside:

```
examples/outputs/
```

Each output file contains:

- Input ticket
- Metadata
- Final decision
- Tool calls
- Tool results
- Complete reasoning trace

---

## Launch the Streamlit Application

```bash
streamlit run app.py
```

The web interface allows users to enter a support ticket and view the AI agent's complete reasoning process.

---

## Compare with Baseline Model

```bash
python -m examples.compare_baseline
```

This compares the tool-calling agent with a baseline classifier that performs classification without using any tools.

> Note: On the free Gemini API tier, this script may occasionally hit rate limits and require retrying later.

---

# Sample Dataset

The project contains **12 sample customer support tickets** covering different scenarios, including:

- Application crashes
- Billing issues
- Login problems
- Security incidents
- Feature requests
- Product feedback
- General inquiries

Each example has its corresponding output stored in:

```
examples/outputs/
```

---

# Design Decisions

Some important design choices made during development:

- Google Gemini Function Calling is used instead of manually selecting tools.
- The knowledge base and previous tickets are stored in JSON files for simplicity.
- Validation rules are centralized in `schema.py`.
- Human escalation is implemented as a separate tool.
- Every decision includes a complete reasoning trace to improve transparency and debugging.

---

# Current Limitations

- Knowledge base search uses keyword matching.
- Similar ticket search is based on word overlap instead of semantic search.
- Escalations are stored in a log file instead of a database.
- Internet connection is required to access the Gemini API.
- The baseline comparison may occasionally be affected by Gemini free-tier rate limits.

---

# Future Improvements

- Add embedding-based semantic search.
- Store resolved tickets automatically to improve future retrieval.
- Retry automatically when invalid JSON is generated.
- Replace JSON files with a database.
- Add authentication and multi-user support.
- Improve search using vector databases.

---

# Technologies Used

- Python
- Google Gemini API (gemini-2.0-flash)
- Google GenAI SDK
- Streamlit
- Python Dotenv
- JSON
- Git
- GitHub

---

# Author

**Shreya Tarade**

B.Tech Information Technology  
Vishwakarma Institute of Technology, Pune
