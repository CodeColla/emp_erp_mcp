"""
Shared AI tool spec — single source of truth for BOTH:
  • the chat backend (api/routers/ai.py) — builds OpenAI-format tools
  • the MCP server (mcp/server.py) — registers the same tools

Standalone module: ONLY stdlib + httpx (no api.* imports), so the MCP venv
(Python 3.12) can import it without SQLAlchemy/FastAPI.

Each tool is a thin pass-through to one read-only API endpoint that already
returns final-shaped JSON.
"""

import os
from typing import Optional
import httpx

API_BASE = os.environ.get("ERP_API_BASE", "http://localhost:5005/api")

# Each spec:
#   name, description, label (status text shown in chat while running),
#   parameters  -> JSON schema (OpenAI function-calling format)
#   path        -> endpoint path; may contain no placeholders (all use query params)
#   query_map   -> optional {arg_name: query_param_name} renames
#   defaults    -> optional {query_param: value} always sent
TOOL_SPECS = [
    {
        "name": "get_org_overview",
        "description": "Company-wide counts: total & active employees, departments, teams, offices, new joiners this month, on probation, resigned this year, and full-time/contract/intern split. Use for any high-level 'how many' question about the whole org.",
        "label": "Fetching org overview…",
        "path": "/analytics/org-overview",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_headcount",
        "description": "Active employee headcount grouped by a dimension. group_by one of: dept, office, designation, level, gender, employment_type. Use for 'headcount by X', 'which department/office is largest/smallest', gender ratio, employment-type breakdown.",
        "label": "Counting headcount…",
        "path": "/reports/headcount",
        "parameters": {
            "type": "object",
            "properties": {
                "group_by": {"type": "string", "enum": ["dept", "office", "designation", "level", "gender", "employment_type"], "description": "Dimension to group by"},
            },
            "required": ["group_by"],
        },
    },
    {
        "name": "get_salary_analytics",
        "description": "Average/median/min/max/total annual CTC, optionally grouped by department, office, level, or designation. Use for 'average salary in X', 'compare salary between depts', 'avg salary by level', 'which designation pays most'. Filter with department/office/level (by name).",
        "label": "Crunching salary numbers…",
        "path": "/analytics/salary",
        "parameters": {
            "type": "object",
            "properties": {
                "group_by": {"type": "string", "enum": ["none", "department", "office", "level", "designation"]},
                "department": {"type": "string", "description": "Filter to a department by name, e.g. 'Software'"},
                "office": {"type": "string", "description": "Filter to an office/city by name"},
                "level": {"type": "string", "description": "Filter to a level band e.g. 'L5'"},
            },
            "required": [],
        },
    },
    {
        "name": "get_top_earners",
        "description": "Ranked list of highest earners. by='ctc' ranks by current annual CTC; by='net_pay' ranks by total net pay over a period (set year, optionally month). Filter by department/office/level (names). Use for 'who is highest paid', 'top N earners', 'who got paid the most in <dept> last year' (use by=net_pay, year=2025).",
        "label": "Ranking top earners…",
        "path": "/analytics/top-earners",
        "parameters": {
            "type": "object",
            "properties": {
                "by": {"type": "string", "enum": ["ctc", "net_pay"], "description": "ctc = current salary; net_pay = summed paid amount over a period"},
                "year": {"type": "integer", "description": "Year for net_pay ranking, e.g. 2025 (payroll data: 2025-2026)"},
                "month": {"type": "integer", "description": "Optional month 1-12 for net_pay ranking"},
                "department": {"type": "string"},
                "office": {"type": "string"},
                "level": {"type": "string"},
                "limit": {"type": "integer", "description": "How many to return (default 10)"},
            },
            "required": [],
        },
    },
    {
        "name": "get_employee_compensation",
        "description": "Full compensation for ONE employee: annual CTC, monthly salary breakup (basic, HRA, allowances, PF, TDS), and recent monthly payroll. Look up by emp_code (e.g. EMP0042) or name. Use for 'what is X's salary/CTC', 'salary breakup for X', 'X's net pay'.",
        "label": "Looking up compensation…",
        "path": "/analytics/employee-compensation",
        "parameters": {
            "type": "object",
            "properties": {
                "emp_code": {"type": "string", "description": "e.g. EMP0042"},
                "name": {"type": "string", "description": "Full or partial name"},
            },
            "required": [],
        },
    },
    {
        "name": "get_payroll_report",
        "description": "Payroll summary for a month/year: total gross, total deductions, total net pay, total TDS, and the top 5 earners that month. Optionally filter by department name. Use for 'payroll summary for May 2026', 'total payroll cost', 'total TDS in <month>'.",
        "label": "Loading payroll report…",
        "path": "/reports/payroll",
        "query_map": {},
        "defaults": {"top_n": 5, "include_rows": "false"},
        "parameters": {
            "type": "object",
            "properties": {
                "month": {"type": "integer", "description": "Month 1-12"},
                "year": {"type": "integer", "description": "Year e.g. 2026"},
                "department": {"type": "string", "description": "Optional department name"},
            },
            "required": ["month", "year"],
        },
    },
    {
        "name": "get_payroll_trend",
        "description": "Total gross/net/deductions per month for the last N months of payroll data. Use for 'how has payroll changed over time', 'payroll trend'.",
        "label": "Building payroll trend…",
        "path": "/analytics/payroll-trend",
        "parameters": {
            "type": "object",
            "properties": {"months": {"type": "integer", "description": "Number of recent months (default 6)"}},
            "required": [],
        },
    },
    {
        "name": "get_attendance_report",
        "description": "Attendance summary for a month/year: average attendance %, per-employee present/absent/WFH. Optionally filter by department name or a single employee_id. Attendance data exists for 2026 (Jan-Jun). Use for 'attendance summary', 'company attendance %', 'WFH count'.",
        "label": "Loading attendance report…",
        "path": "/reports/attendance",
        "parameters": {
            "type": "object",
            "properties": {
                "month": {"type": "integer", "description": "Month 1-12"},
                "year": {"type": "integer", "description": "Year (use 2026)"},
                "department": {"type": "string", "description": "Optional department name"},
            },
            "required": ["month", "year"],
        },
    },
    {
        "name": "get_attendance_ranking",
        "description": "Rank employees (or departments) by an attendance metric for a month/year. by=absent|attendance_pct|wfh|present; order=top|bottom; set group_by=department for best/worst departments. Use for 'who had most absences', 'top 5 by attendance', 'best/worst attendance department'.",
        "label": "Ranking attendance…",
        "path": "/analytics/attendance-ranking",
        "parameters": {
            "type": "object",
            "properties": {
                "month": {"type": "integer"},
                "year": {"type": "integer"},
                "by": {"type": "string", "enum": ["absent", "attendance_pct", "wfh", "present"]},
                "order": {"type": "string", "enum": ["top", "bottom"]},
                "group_by": {"type": "string", "enum": ["employee", "department"]},
                "department": {"type": "string"},
                "limit": {"type": "integer"},
            },
            "required": ["month", "year"],
        },
    },
    {
        "name": "get_leave_summary",
        "description": "Leave analytics. scope: 'pending' (pending approvals by dept), 'top-takers' (who took most leave), 'by-department' (leave days per dept), 'on-leave' (who is on leave today), 'balance' (leave balance for an emp_code). Use for any leave question.",
        "label": "Summarizing leave data…",
        "path": "/analytics/leave-summary",
        "parameters": {
            "type": "object",
            "properties": {
                "scope": {"type": "string", "enum": ["pending", "top-takers", "by-department", "on-leave", "balance"]},
                "year": {"type": "integer"},
                "department": {"type": "string"},
                "emp_code": {"type": "string", "description": "Required for scope=balance"},
                "limit": {"type": "integer"},
            },
            "required": ["scope"],
        },
    },
    {
        "name": "get_team_summary",
        "description": "All teams with department, product type (Software/Hardware/Cross-Functional), member count, and team lead. Use for 'list teams', 'largest team', 'teams with no lead', 'software vs hardware teams', 'who leads team X', 'teams in <department>'.",
        "label": "Fetching teams…",
        "path": "/teams/",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_department_details",
        "description": "Details for ONE department (by name or id): head, headcount, description, teams. Use for 'who heads Finance', 'how big is HR', 'show IT department'.",
        "label": "Fetching department details…",
        "path": "/analytics/department",
        "parameters": {
            "type": "object",
            "properties": {"department": {"type": "string", "description": "Department name e.g. 'Finance'"}},
            "required": ["department"],
        },
    },
    {
        "name": "get_department_heads",
        "description": "List ALL departments with their head and headcount. Use for 'list all department heads', 'which department is biggest'.",
        "label": "Listing department heads…",
        "path": "/analytics/department-heads",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "find_employee",
        "description": "Look up ONE employee profile by emp_code or name: department, designation, level, office, manager, direct-report count, status. Use for 'find X', 'who is X's manager', 'how many report to X'.",
        "label": "Looking up employee…",
        "path": "/analytics/employee",
        "parameters": {
            "type": "object",
            "properties": {
                "emp_code": {"type": "string"},
                "name": {"type": "string"},
            },
            "required": [],
        },
    },
    {
        "name": "search_employees",
        "description": "Filtered list of employees. Filter by department, office, designation, level (L1-L10), status, employment_type, joined_year, or manager (emp_code/name). sort=name|tenure|recent. Use for 'list employees in Pune', 'all VPs' (level L9), 'C-suite' (level L10), 'who joined in 2020', 'newest hires' (sort=recent), 'longest tenured' (sort=tenure), 'managers in <dept>'.",
        "label": "Searching employees…",
        "path": "/analytics/employee-search",
        "parameters": {
            "type": "object",
            "properties": {
                "department": {"type": "string"},
                "office": {"type": "string"},
                "designation": {"type": "string"},
                "level": {"type": "string", "description": "Level band e.g. L9 for VPs, L10 for C-suite"},
                "status": {"type": "string"},
                "employment_type": {"type": "string"},
                "joined_year": {"type": "integer"},
                "manager": {"type": "string", "description": "Manager emp_code or name"},
                "sort": {"type": "string", "enum": ["name", "tenure", "recent"]},
                "limit": {"type": "integer"},
            },
            "required": [],
        },
    },
    {
        "name": "get_skills_analytics",
        "description": "Skills & certifications. mode='top' (most common skills), 'who-has' (employees with a skill), 'count' (how many have a skill), 'certs-expiring' (certifications expiring soon). Provide skill name for who-has/count. Use for 'how many know Python', 'top skills', 'who has AWS cert'.",
        "label": "Analyzing skills…",
        "path": "/analytics/skills",
        "parameters": {
            "type": "object",
            "properties": {
                "mode": {"type": "string", "enum": ["top", "who-has", "count", "certs-expiring"]},
                "skill": {"type": "string", "description": "Skill name, e.g. 'Python', 'AWS'"},
                "department": {"type": "string"},
                "days": {"type": "integer", "description": "Window for certs-expiring (default 90)"},
                "limit": {"type": "integer"},
            },
            "required": ["mode"],
        },
    },
    {
        "name": "get_demographics",
        "description": "Workforce demographics. metric='age' (avg/distribution/oldest/youngest), 'tenure' (avg + longest-tenured), 'marital', 'blood-group', 'anniversaries' (work anniversaries this month), 'attrition' (left this year). Use for 'average age', 'oldest employee', 'work anniversaries', 'attrition'.",
        "label": "Computing demographics…",
        "path": "/analytics/demographics",
        "parameters": {
            "type": "object",
            "properties": {
                "metric": {"type": "string", "enum": ["age", "tenure", "marital", "blood-group", "anniversaries", "attrition"]},
                "limit": {"type": "integer"},
            },
            "required": ["metric"],
        },
    },
]

_SPEC_BY_NAME = {s["name"]: s for s in TOOL_SPECS}


def openai_tools() -> list[dict]:
    """Return tools in OpenAI/Ollama/Gemini-compatible function-calling format."""
    return [
        {"type": "function", "function": {
            "name": s["name"], "description": s["description"], "parameters": s["parameters"],
        }}
        for s in TOOL_SPECS
    ]


def tool_labels() -> dict:
    return {s["name"]: s.get("label", f"Running {s['name']}…") for s in TOOL_SPECS}


async def call_tool(name: str, args: dict, auth_token: Optional[str] = None) -> dict:
    """Generic dispatcher: map args → query params and GET the backing endpoint.

    The API enforces auth/RBAC, so every call carries a bearer token:
      - chat passes the requesting user's own JWT (tools inherit the caller's
        permissions — a user can never see more via chat than via the API)
      - the MCP server relies on ERP_API_TOKEN (a service JWT minted with
        `python -m api.auth mint-service-token`)
    """
    spec = _SPEC_BY_NAME.get(name)
    if not spec:
        return {"error": f"Unknown tool: {name}"}

    query_map = spec.get("query_map", {})
    params = dict(spec.get("defaults", {}))
    for k, v in (args or {}).items():
        if v is None:
            continue
        params[query_map.get(k, k)] = v

    token = auth_token or os.environ.get("ERP_API_TOKEN", "")
    headers = {"Authorization": f"Bearer {token}"} if token else {}

    url = f"{API_BASE}{spec['path']}"
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(url, params=params, headers=headers)
            r.raise_for_status()
            return r.json()
    except httpx.HTTPStatusError as e:
        if e.response.status_code in (401, 403):
            return {"error": f"Not permitted: your role does not allow '{name}'"}
        return {"error": f"API {e.response.status_code} for {name}", "detail": e.response.text[:200]}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
