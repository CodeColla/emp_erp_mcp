<div align="center">

# 🏢 TechCorp ERP + AI Assistant

### A full-stack Employee Management ERP with an agentic AI chatbot, built around the Model Context Protocol (MCP)

[![Python](https://img.shields.io/badge/Python-3.9%20%7C%203.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=white)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![MCP](https://img.shields.io/badge/MCP-fastmcp-5A45FF)](https://github.com/jlowin/fastmcp)
[![Gemini](https://img.shields.io/badge/LLM-Gemini%202.5%20Pro-4285F4?logo=googlegemini&logoColor=white)](https://ai.google.dev/)

*An end-to-end reference project for learning Agentic AI + MCP on top of a real-world style business app.*

</div>

---

## 📖 Overview

**TechCorp ERP** is a demo Employee Management system for a large (synthetic) organization — **2,000+ employees**, 14 departments, 25 teams, and 8 offices across India, Singapore & Australia. On top of the classic ERP UI sits an **AI assistant** that answers natural-language questions about the workforce by calling **read-only analytics tools** — the same tools are also exposed over an **MCP server** for external clients (Claude Desktop, IDEs, etc.).

> 💡 This started as a "hello world" for MCP / Agentic AI and grew into a complete, runnable app. The data is 100% synthetic.

### What you can ask the assistant

> *"Who got paid the most in Software Development last year?"*
> *"Compare the average CTC of Hardware vs Software."*
> *"Show me the top 10 earners as a table."*
> *"Who had the most absences in May 2026?"*
> *"How many employees know Python?"* · *"Who are the VPs?"* · *"What's EMP0001's salary breakup?"*

The assistant picks the right tool, queries the live database, and replies in streaming Markdown (tables, bold, lists) — just like ChatGPT/Claude.

---

## ✨ Features

### 🗂️ ERP Web App
- **Dashboard** — KPI cards, headcount-by-department & gender charts, new joiners, upcoming birthdays, today's attendance
- **Employees** — searchable/filterable directory + full profile (employment, salary, attendance, leave, skills, projects, assets, documents)
- **Departments** — heads, headcount, drill-down to teams & people
- **Teams** — leads, members, product type (Software/Hardware)
- **Reports** — Attendance & Payroll, filterable by month/department
- Full **CRUD** REST API for all core entities

### 🤖 AI Assistant
- **17 read-only analytics tools** covering rankings, superlatives, comparisons, individual lookups, filtered lists, skills & demographics
- **Persistent chat** — ChatGPT-style conversation threads (sidebar, rename, delete) stored in SQLite
- **Streaming Markdown** responses with live "tool running…" status chips
- Powered by **Google Gemini 2.5 Pro**, with automatic fallback to **Gemini 2.5 Flash** when rate-limited

### 🔌 MCP Server
- The same analytics tools exposed over **MCP (SSE transport)** via [fastmcp](https://github.com/jlowin/fastmcp)
- **Single source of truth** — chat tools and MCP tools are generated from one shared spec ([`ai_tools.py`](ai_tools.py)), so they can never drift apart

---

## 🏗️ Architecture

```
                         ┌──────────────────────────────┐
                         │      React UI  (port 3001)    │
                         │  Dashboard · Employees · Chat │
                         └───────────────┬──────────────┘
                                         │ REST + SSE (streaming chat)
                                         ▼
        ┌────────────────────────────────────────────────────────┐
        │                FastAPI backend  (port 5005)              │
        │  CRUD routers · analytics router · /ai chat (Gemini)     │
        └───────┬───────────────────────────────────┬────────────┘
                │                                     │
                ▼                                     ▼
        ┌───────────────┐                 ┌────────────────────────┐
        │  SQLite (db/)  │                 │  Google Gemini API     │
        │  ~2k employees │                 │  2.5 Pro → Flash       │
        └───────────────┘                 └────────────────────────┘
                ▲
                │  same analytics tools (shared spec: ai_tools.py)
                ▼
        ┌────────────────────────────────────────────────────────┐
        │        MCP server  (port 5006/sse)  — fastmcp           │
        │   17 tools for Claude Desktop / IDEs / other MCP hosts  │
        └────────────────────────────────────────────────────────┘
```

---

## 🧰 Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python · FastAPI · SQLAlchemy 2.0 · Pydantic v2 · Uvicorn |
| **Database** | SQLite 3 (single file, seeded from JSON) |
| **Frontend** | React + TypeScript · Vite · TailwindCSS · Radix UI · TanStack Query · Recharts · react-markdown |
| **AI / LLM** | Google Gemini (2.5 Pro + Flash) via `generateContent` function calling |
| **MCP** | fastmcp (SSE transport) |

---

## 📁 Project Structure

```
emp_erp_mcp/
├── api/                  # FastAPI backend (Python 3.9 venv)
│   ├── main.py           # app + router registration + startup hooks
│   ├── database.py       # SQLAlchemy engine / session
│   ├── models.py         # ORM models (employees, payroll, chat threads, …)
│   ├── llm.py            # Gemini adapter (function calling + fallback)
│   ├── routers/          # CRUD + dashboard + reports + analytics + ai (chat)
│   └── schemas/          # Pydantic schemas
├── webui/                # React + TypeScript frontend (Vite)
│   └── src/{pages,components,hooks,lib,types}
├── mcp/                  # MCP server (Python 3.12 venv)
│   └── server.py         # registers shared tools over SSE
├── ai_tools.py           # ⭐ shared tool spec — single source for chat + MCP
├── populate.py           # seeds the SQLite DB from populate.json
├── populate.json         # synthetic seed data
├── setup.sh              # one-time setup (venvs, deps, seed, .env)
├── start.sh              # run all services with live logs
└── .env.example          # copy to .env and add your Gemini key
```

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.9+** (and **Python 3.12** for the MCP server — `brew install python@3.12`)
- **Node.js 18+**
- A **free Google Gemini API key** → [aistudio.google.com/apikey](https://aistudio.google.com/apikey)

### 1. Clone & set up
```bash
git clone https://github.com/CodeColla/emp_erp_mcp.git
cd emp_erp_mcp
bash setup.sh          # creates venvs, installs deps, seeds the DB, creates .env
```

### 2. Add your Gemini key
```bash
# edit .env and set:
GEMINI_API_KEY=your_key_here
```

### 3. Run everything
```bash
bash start.sh
```

| Service | URL |
|---|---|
| 🖥️  Web UI | http://localhost:3001 |
| ⚙️  API | http://localhost:5005 |
| 📚 API Docs (Swagger) | http://localhost:5005/docs |
| 🔌 MCP Server | http://localhost:5006/sse |

`start.sh` clears stale ports, starts all three services, and streams color-coded logs. Press `Ctrl+C` to stop everything.

---

## 🤖 The AI Assistant in Detail

The chat is an **agentic loop**: your message → Gemini decides which tool(s) to call → the backend runs read-only queries → results go back to Gemini → it streams a Markdown answer.

### The 17 tools

| Category | Tools |
|---|---|
| **Org & headcount** | `get_org_overview`, `get_headcount` |
| **Compensation** | `get_salary_analytics`, `get_top_earners`, `get_employee_compensation`, `get_payroll_report`, `get_payroll_trend` |
| **Attendance** | `get_attendance_report`, `get_attendance_ranking` |
| **Leave** | `get_leave_summary` |
| **Org structure** | `get_team_summary`, `get_department_details`, `get_department_heads` |
| **People** | `find_employee`, `search_employees` |
| **Skills & demographics** | `get_skills_analytics`, `get_demographics` |

All tools are **read-only** (no add/edit/delete) and defined once in [`ai_tools.py`](ai_tools.py).

### Using the MCP server with an MCP client
Point any MCP client (e.g. Claude Desktop) at the SSE endpoint while the stack is running:
```
http://localhost:5006/sse
```

---

## ⚙️ Configuration

All config lives in `.env` (git-ignored — **never commit it**):

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | — | **Required.** Your Gemini API key |
| `GEMINI_MODEL` | `gemini-2.5-pro` | Primary model (best quality) |
| `GEMINI_FALLBACK_MODEL` | `gemini-2.5-flash` | Used automatically when Pro is rate-limited/overloaded |

> ⚠️ **Free-tier note:** Gemini's free tier has **per-model** quotas — Pro is small (~50 req/day), Flash is large (~1,500/day). The backend retries with backoff and **auto-falls back to Flash**, so the chat keeps working even if Pro is throttled.

---

## 📊 Seed Data

`populate.py` builds a realistic org from `populate.json`:

| Entity | Count |
|---|---|
| Employees | ~2,030 |
| Departments | 14 |
| Teams | 25 |
| Offices | 8 (India · Singapore · Australia) |
| Payroll records | ~23,000 (2025–2026) |
| Attendance records | ~240,000 (2026) |

Re-seed anytime with `python populate.py`.

---

## 🗺️ Roadmap

- [x] ERP CRUD app + dashboards & reports
- [x] Persistent AI chat with streaming Markdown
- [x] 17 analytics tools (rankings, comparisons, lookups)
- [x] Shared spec for chat + MCP parity
- [ ] Authentication & role-based access
- [ ] Write/mutation tools (with guardrails)
- [ ] Projects & assets analytics tools
- [ ] Charts rendered inline in chat

---

## ⚠️ Disclaimer

This is an **educational / demo project**. All employee data is **synthetic** (randomly generated). There is no authentication — do not deploy as-is or use with real PII.

---

<div align="center">

Built as a hands-on exploration of **Agentic AI + MCP** on a realistic business application.

</div>
