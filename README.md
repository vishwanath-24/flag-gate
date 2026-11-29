# 🛡️ FlagGate — Policy-Gated AI Feature Flag Co-Pilot for Flagsmith

![Tests: pytest passing](https://img.shields.io/badge/Tests-pytest%20passing-22C55E?logo=pytest&logoColor=white) ![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![Flagsmith v2](https://img.shields.io/badge/Flagsmith-Versioning%20v2-6366F1) ![MCP Ready](https://img.shields.io/badge/MCP-Stdio%20Server-10B981) ![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

## 🎥 Watch the 2.5-Minute Live Demo
▶️ **[Watch FlagGate Live Demo on YouTube (2:33)](https://youtube.com/shorts/d6hVbGW-edU?si=WSsKRgmR6R1dKZqw)** — *Shows Safe Dev Auto-Execution, 85/100 Critical Risk Production Block, 10% Canary Auto-Downgrade, Live Storefront Switching, and Sub-2s Emergency Rollback against Flagsmith Production.*


**Toggle Wars Hackathon Submission — Track 02: AI Agents & Feature Flags**

FlagGate is a **Human-in-the-Loop (HITL) AI Experimentation & Feature Flag Co-Pilot** built directly on Flagsmith's Admin REST API (with full **Flagsmith Feature Versioning v2** support). Instead of giving autonomous AI agents unchecked "god-mode" write access to live Production flags, FlagGate compiles natural-language commands into validated Flagsmith payloads, runs a deterministic **Pre-Flight Blast-Radius & Risk Firewall**, and enforces human approval—or one-click **Canary Auto-Downgrade**—before mutating live state.

---

## 🚨 The Problem
Giving an LLM an Admin API key for feature flags creates severe operational risk: a single hallucinated environment target or aggressive rollout percentage can trigger an immediate Production outage.

## ✅ How FlagGate Solves It
1. **Natural-Language Experiment Compiler:** Translates plain-English engineering prompts (e.g., *"Roll out `new_checkout_ui` to 50% of Production users"*) into structured Flagsmith actions using Gemini (`gemini-2.0-flash`) with a deterministic rule-engine fallback.
2. **Pre-Flight Risk & Policy Firewall:** Inspects live Flagsmith environment state before execution and calculates a **0–100 Blast Radius Score** across four active policies:
   * **Policy 01 — Prod Gate (+45 pts):** Blocks unapproved mutations targeting `Production`.
   * **Policy 02 — Blast Radius (+30 pts):** Flags rollouts exceeding the `20%` safe canary threshold.
   * **Policy 03 — Live Conflict & Auto-Provisioning (+15 / +25 pts):** Warns before overwriting active flags or creating missing flags.
   * **Policy 04 — Sub-2s Kill-Switch:** Provides a top-level **`EMERGENCY ROLLBACK`** button with an immutable audit trail.
3. **Human-in-the-Loop Diff & Canary Remediation:** Displays a side-by-side `before` / `proposed_after` JSON diff with three one-click actions: **`Approve & Execute`**, **`Downgrade to 10% Canary`**, or **`Reject`**.
4. **Flagsmith Feature Versioning v2 Integration:** Executes transactional draft-patch-publish releases (`POST /versions/ -> PATCH /featurestates/ -> POST /publish/`) directly against Flagsmith's Production environment.

---

## 🏗️ System Architecture

```text
Natural Language Prompt
        │
        ▼
┌───────────────────────────┐
│  Intent Compiler & Parser │  (Gemini 2.0 Flash + Deterministic Fallback)
└───────────────┬───────────┘
                │
                ▼
┌───────────────────────────┐      ┌──────────────────────────────┐
│ Pre-Flight Risk Firewall  │◄────►│ Live Flagsmith State Inspect │
└───────────────┬───────────┘      └──────────────────────────────┘
                │
       ┌────────┴────────┐
  [LOW RISK]       [HIGH / CRITICAL]
  (Dev <=20%)      (Prod or >20%)
       │                 │
       ▼                 ▼
 Auto-Execute    Human Approval Diff UI
                 ├─ Approve & Execute
                 ├─ Downgrade to 10% Canary
                 └─ Reject
                         │
                         ▼
         Flagsmith Versioning v2 API
        (Create Draft → Patch → Publish)
                         │
                         ▼
         Immutable Policy Audit Log + 1-Click Kill-Switch
```

---

## 🚀 Quickstart

1. **Clone & install dependencies:**
   ```bash
   git clone https://github.com/vishwanath-24/flag-gate.git
   cd flag-gate
   pip install -r requirements.txt
   ```
2. **Configure environment variables (`.env`):**
   ```env
   FLAGSMITH_API_TOKEN=your_flagsmith_admin_api_token
   FLAGSMITH_PROJECT_ID=56552
   # Optional: GEMINI_API_KEY=your_gemini_key
   ```
3. **Run the server:**
   ```bash
   python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```
4. Open `http://localhost:8000` in your browser.

---

## 🤖 MCP Server Integration (Claude Code, Cursor & Kiro)

FlagGate includes a built-in **Model Context Protocol (MCP)** stdio server (`mcp_server.py`) so AI coding agents can propose Flagsmith changes without bypassing human approval:

```json
{
  "mcpServers": {
    "flaggate": {
      "command": "python",
      "args": ["mcp_server.py"]
    }
  }
}
```

## 📂 Repository Structure

| File | Description |
| :--- | :--- |
| `main.py` | FastAPI backend, approval state machine, live Flagsmith status & rollback endpoints |
| `risk_engine.py` | Natural-language intent compiler, CLI command preview & 0–100 blast-radius firewall |
| `flagsmith_client.py` | Flagsmith Admin REST API & Feature Versioning v2 (`draft → patch → publish`) client |
| `mcp_server.py` | Model Context Protocol (MCP) stdio tool wrapper for AI coding agents |
| `static/index.html` | Self-contained dark-mode security console & live end-user storefront simulator |
| `test_flag_gate.py` | Automated `pytest` suite validating all 4 safety policies |
