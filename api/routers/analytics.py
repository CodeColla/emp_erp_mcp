"""
Read-only analytics endpoints powering the AI chat / MCP tools.
Covers rankings, superlatives, comparisons, individual lookups, and filtered lists.

Salary basis: SalaryStructure.ctc_annual (current). Period pay: PayrollRecord.net_pay.
Data ranges in seed: payroll 2025-01..2026-12, attendance 2026-01..2026-06.
"""

from datetime import date, datetime, timedelta
from typing import Optional, List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, extract, or_, case

from api.auth import require_roles
from api.database import get_db
from api.models import (
    Employee, SalaryStructure, PayrollRecord, AttendanceRecord,
    LeaveApplication, LeaveBalance, LeaveType,
    EmployeeSkill, Skill, Certification,
    Department, Designation, Office, Team,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])

ACTIVE = ["Active", "On-Leave", "Probation"]


# ─────────────────────────── org overview ───────────────────────────

@router.get("/org-overview")
def org_overview(db: Session = Depends(get_db)):
    """Company-wide counts: total/active employees, departments, teams, offices,
    new joiners this month, employment-type split, probation, attrition this year."""
    today = date.today()
    total = db.query(func.count(Employee.id)).scalar()
    active = db.query(func.count(Employee.id)).filter(Employee.employment_status.in_(ACTIVE)).scalar()
    probation = db.query(func.count(Employee.id)).filter(Employee.employment_status == "Probation").scalar()
    new_joiners = db.query(func.count(Employee.id)).filter(
        extract("month", Employee.date_joined) == today.month,
        extract("year", Employee.date_joined) == today.year,
    ).scalar()
    resigned_this_year = db.query(func.count(Employee.id)).filter(
        Employee.employment_status.in_(["Resigned", "Terminated"]),
        extract("year", Employee.exit_date) == today.year,
    ).scalar()
    type_rows = db.query(Employee.employment_type, func.count(Employee.id)).filter(
        Employee.employment_status.in_(ACTIVE)
    ).group_by(Employee.employment_type).all()
    return {
        "total_employees": total,
        "active_employees": active,
        "on_probation": probation,
        "new_joiners_this_month": new_joiners,
        "resigned_this_year": resigned_this_year,
        "total_departments": db.query(func.count(Department.id)).filter(Department.is_active == True).scalar(),
        "total_teams": db.query(func.count(Team.id)).filter(Team.is_active == True).scalar(),
        "total_offices": db.query(func.count(Office.id)).filter(Office.is_active == True).scalar(),
        "employment_type_split": {t: c for t, c in type_rows},
    }


# ─────────────────────────── single department ───────────────────────────

@router.get("/department")
def department_detail(department: str, db: Session = Depends(get_db)):
    """Details for one department (by name or id): head, headcount, teams."""
    d = _resolve_department(db, department)
    if not d:
        return {"error": f"No department matching '{department}'"}
    head = db.get(Employee, d.head_id) if d.head_id else None
    headcount = db.query(func.count(Employee.id)).filter(
        Employee.department_id == d.id, Employee.employment_status.in_(ACTIVE)
    ).scalar()
    teams = db.query(Team).filter(Team.department_id == d.id, Team.is_active == True).all()
    parent = db.get(Department, d.parent_dept_id) if d.parent_dept_id else None
    return {
        "department": d.name, "code": d.code, "description": d.description,
        "head": _full_name(head) if head else "Vacant",
        "head_emp_code": head.emp_code if head else None,
        "headcount": headcount,
        "parent_department": parent.name if parent else None,
        "team_count": len(teams),
        "teams": [t.name for t in teams],
    }


# ─────────────────────────── single employee profile ───────────────────────────

@router.get("/employee")
def employee_profile(
    emp_code: Optional[str] = None,
    name: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """One employee's profile incl. manager and direct-report count."""
    q = db.query(Employee)
    if emp_code:
        q = q.filter(Employee.emp_code.ilike(emp_code))
    elif name:
        q = q.filter(or_(
            (Employee.first_name + " " + Employee.last_name).ilike(f"%{name}%"),
            Employee.first_name.ilike(f"%{name}%"), Employee.last_name.ilike(f"%{name}%"),
        ))
    else:
        return {"error": "Provide emp_code or name"}
    matches = q.limit(5).all()
    if not matches:
        return {"error": f"No employee matching '{emp_code or name}'"}
    if len(matches) > 1 and not emp_code:
        return {"matches": [{"emp_code": e.emp_code, "name": _full_name(e)} for e in matches]}
    e = matches[0]
    mgr = db.get(Employee, e.manager_id) if e.manager_id else None
    dept = db.get(Department, e.department_id)
    desig = db.get(Designation, e.designation_id)
    office = db.get(Office, e.office_id)
    reports = db.query(func.count(Employee.id)).filter(
        Employee.manager_id == e.id, Employee.employment_status.in_(ACTIVE)
    ).scalar()
    return {
        "emp_code": e.emp_code, "name": _full_name(e),
        "department": dept.name if dept else None,
        "designation": desig.title if desig else None,
        "level_band": desig.level_band if desig else None,
        "office": office.name if office else None,
        "manager": _full_name(mgr) if mgr else None,
        "manager_emp_code": mgr.emp_code if mgr else None,
        "direct_reports": reports,
        "employment_status": e.employment_status,
        "employment_type": e.employment_type,
        "date_joined": str(e.date_joined),
        "gender": e.gender,
        "email": e.office_email,
    }


# ─────────────────────────── helpers ───────────────────────────

def _full_name(e: Employee) -> str:
    return f"{e.first_name} {e.last_name}"


def _resolve_department(db: Session, value) -> Optional[Department]:
    if value is None:
        return None
    if isinstance(value, int) or (isinstance(value, str) and value.isdigit()):
        return db.get(Department, int(value))
    matches = db.query(Department).filter(Department.name.ilike(f"%{value}%")).all()
    return matches[0] if matches else None


def _resolve_office(db: Session, value) -> Optional[Office]:
    if value is None:
        return None
    if isinstance(value, int) or (isinstance(value, str) and value.isdigit()):
        return db.get(Office, int(value))
    matches = db.query(Office).filter(
        or_(Office.name.ilike(f"%{value}%"), Office.city.ilike(f"%{value}%"))
    ).all()
    return matches[0] if matches else None


def _median(vals: List[float]) -> float:
    s = sorted(vals)
    n = len(s)
    if n == 0:
        return 0.0
    mid = n // 2
    return float(s[mid]) if n % 2 else round((s[mid - 1] + s[mid]) / 2, 2)


def _stats(vals: List[float]) -> dict:
    vals = [float(v) for v in vals if v is not None]
    if not vals:
        return {"count": 0, "avg": 0, "median": 0, "min": 0, "max": 0, "total": 0}
    return {
        "count": len(vals),
        "avg": round(sum(vals) / len(vals), 2),
        "median": _median(vals),
        "min": round(min(vals), 2),
        "max": round(max(vals), 2),
        "total": round(sum(vals), 2),
    }


# ─────────────────────────── salary analytics ───────────────────────────

@router.get("/salary", dependencies=[Depends(require_roles("hr", "payroll_admin"))])
def salary_analytics(
    group_by: str = "none",   # none | department | office | level | designation
    department: Optional[str] = None,
    office: Optional[str] = None,
    level: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Avg/median/min/max/total CTC, optionally grouped. CTC is annual INR."""
    q = (
        db.query(
            Employee.id, Department.name.label("dept"), Office.name.label("office"),
            Designation.level_band.label("level"), Designation.title.label("designation"),
            SalaryStructure.ctc_annual.label("ctc"),
        )
        .join(SalaryStructure, SalaryStructure.employee_id == Employee.id)
        .join(Department, Department.id == Employee.department_id)
        .join(Office, Office.id == Employee.office_id)
        .join(Designation, Designation.id == Employee.designation_id)
        .filter(Employee.employment_status.in_(ACTIVE))
    )
    dep = _resolve_department(db, department)
    if department and dep:
        q = q.filter(Employee.department_id == dep.id)
    off = _resolve_office(db, office)
    if office and off:
        q = q.filter(Employee.office_id == off.id)
    if level:
        q = q.filter(Designation.level_band == level.upper())

    rows = q.all()
    if not rows:
        return {"basis": "annual CTC (INR)", "filters_applied": {"department": department, "office": office, "level": level}, "groups": [], "overall": _stats([])}

    keymap = {"department": "dept", "office": "office", "level": "level", "designation": "designation"}
    overall = _stats([r.ctc for r in rows])

    if group_by in keymap:
        attr = keymap[group_by]
        buckets: dict = {}
        for r in rows:
            buckets.setdefault(getattr(r, attr), []).append(r.ctc)
        groups = [{"group": k, **_stats(v)} for k, v in buckets.items()]
        groups.sort(key=lambda g: g["avg"], reverse=True)
        return {"basis": "annual CTC (INR)", "group_by": group_by, "groups": groups, "overall": overall}

    return {"basis": "annual CTC (INR)", "group_by": "none", "overall": overall}


# ─────────────────────────── top earners ───────────────────────────

@router.get("/top-earners", dependencies=[Depends(require_roles("hr", "payroll_admin"))])
def top_earners(
    by: str = "ctc",          # ctc | net_pay
    year: Optional[int] = None,
    month: Optional[int] = None,
    department: Optional[str] = None,
    office: Optional[str] = None,
    level: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_db),
):
    """Ranked highest earners. by=ctc → current annual CTC; by=net_pay → summed net pay over a period (year/month)."""
    limit = max(1, min(limit, 50))
    dep = _resolve_department(db, department)
    off = _resolve_office(db, office)

    if by == "net_pay":
        if not year:
            year = 2025  # most recent complete year in seed
        amt = func.sum(PayrollRecord.net_pay).label("amt")
        q = (
            db.query(
                Employee.emp_code, Employee.first_name, Employee.last_name,
                Department.name.label("dept"), Designation.title.label("desig"),
                Office.name.label("office"), amt,
            )
            .join(PayrollRecord, PayrollRecord.employee_id == Employee.id)
            .join(Department, Department.id == Employee.department_id)
            .join(Designation, Designation.id == Employee.designation_id)
            .join(Office, Office.id == Employee.office_id)
            .filter(PayrollRecord.payroll_year == year)
        )
        if month:
            q = q.filter(PayrollRecord.payroll_month == month)
        period_desc = f"net pay in {year}" + (f"-{month:02d}" if month else "")
        unit = "INR (sum of net pay)"
    else:
        amt = SalaryStructure.ctc_annual.label("amt")
        q = (
            db.query(
                Employee.emp_code, Employee.first_name, Employee.last_name,
                Department.name.label("dept"), Designation.title.label("desig"),
                Office.name.label("office"), amt,
            )
            .join(SalaryStructure, SalaryStructure.employee_id == Employee.id)
            .join(Department, Department.id == Employee.department_id)
            .join(Designation, Designation.id == Employee.designation_id)
            .join(Office, Office.id == Employee.office_id)
            .filter(Employee.employment_status.in_(ACTIVE))
        )
        period_desc = "current annual CTC"
        unit = "INR (annual CTC)"

    if department and dep:
        q = q.filter(Employee.department_id == dep.id)
    if office and off:
        q = q.filter(Employee.office_id == off.id)
    if level:
        q = q.filter(Designation.level_band == level.upper())

    if by == "net_pay":
        q = q.group_by(Employee.id, Employee.emp_code, Employee.first_name,
                       Employee.last_name, Department.name, Designation.title, Office.name)
    q = q.order_by(amt.desc()).limit(limit)

    rows = q.all()
    return {
        "ranking_by": period_desc,
        "unit": unit,
        "department": dep.name if dep else department,
        "count": len(rows),
        "results": [
            {
                "rank": i + 1,
                "emp_code": r.emp_code,
                "name": f"{r.first_name} {r.last_name}",
                "department": r.dept,
                "designation": r.desig,
                "office": r.office,
                "amount": round(float(r.amt), 2),
            }
            for i, r in enumerate(rows)
        ],
    }


# ─────────────────────────── individual compensation ───────────────────────────

@router.get("/employee-compensation", dependencies=[Depends(require_roles("hr", "payroll_admin"))])
def employee_compensation(
    emp_code: Optional[str] = None,
    name: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """Full compensation for one employee: CTC, salary breakup, recent payroll."""
    q = db.query(Employee)
    if emp_code:
        q = q.filter(Employee.emp_code.ilike(emp_code))
    elif name:
        q = q.filter(or_(
            (Employee.first_name + " " + Employee.last_name).ilike(f"%{name}%"),
            Employee.first_name.ilike(f"%{name}%"),
            Employee.last_name.ilike(f"%{name}%"),
        ))
    else:
        return {"error": "Provide emp_code or name"}

    emp = q.first()
    if not emp:
        return {"error": f"No employee found for {emp_code or name}"}

    ss = db.query(SalaryStructure).filter(SalaryStructure.employee_id == emp.id).first()
    desig = db.get(Designation, emp.designation_id)
    dept = db.get(Department, emp.department_id)

    payrolls = (
        db.query(PayrollRecord)
        .filter(PayrollRecord.employee_id == emp.id)
        .order_by(PayrollRecord.payroll_year.desc(), PayrollRecord.payroll_month.desc())
        .limit(6).all()
    )

    out = {
        "emp_code": emp.emp_code,
        "name": _full_name(emp),
        "department": dept.name if dept else None,
        "designation": desig.title if desig else None,
        "level_band": desig.level_band if desig else None,
    }
    if ss:
        out["compensation"] = {
            "ctc_annual": float(ss.ctc_annual),
            "gross_monthly": float(ss.gross_monthly),
            "net_monthly": float(ss.net_monthly),
            "breakup_monthly": {
                "basic": float(ss.basic_monthly),
                "hra": float(ss.hra_monthly),
                "special_allowance": float(ss.special_allowance),
                "travel_allowance": float(ss.travel_allowance),
                "medical_allowance": float(ss.medical_allowance),
                "lta": float(ss.lta_monthly),
                "pf_employee": float(ss.pf_employee),
                "professional_tax": float(ss.professional_tax),
                "tds": float(ss.tds_monthly),
            },
        }
    else:
        out["compensation"] = None

    out["recent_payroll"] = [
        {
            "month": p.payroll_month, "year": p.payroll_year,
            "gross_earnings": float(p.gross_earnings),
            "total_deductions": float(p.total_deductions),
            "net_pay": float(p.net_pay),
            "payment_status": p.payment_status,
        }
        for p in payrolls
    ]
    return out


# ─────────────────────────── payroll trend ───────────────────────────

@router.get("/payroll-trend", dependencies=[Depends(require_roles("hr", "payroll_admin"))])
def payroll_trend(months: int = 6, db: Session = Depends(get_db)):
    """Total gross/net/deductions per month for the last N months present in the data."""
    months = max(1, min(months, 24))
    periods = (
        db.query(PayrollRecord.payroll_year, PayrollRecord.payroll_month)
        .distinct()
        .order_by(PayrollRecord.payroll_year.desc(), PayrollRecord.payroll_month.desc())
        .limit(months).all()
    )
    periods = list(reversed(periods))  # chronological
    trend = []
    for yr, mo in periods:
        agg = (
            db.query(
                func.sum(PayrollRecord.gross_earnings),
                func.sum(PayrollRecord.total_deductions),
                func.sum(PayrollRecord.net_pay),
                func.count(PayrollRecord.id),
            )
            .filter(PayrollRecord.payroll_year == yr, PayrollRecord.payroll_month == mo)
            .first()
        )
        trend.append({
            "year": yr, "month": mo,
            "total_gross": round(float(agg[0] or 0), 2),
            "total_deductions": round(float(agg[1] or 0), 2),
            "total_net": round(float(agg[2] or 0), 2),
            "employee_count": agg[3] or 0,
        })
    return {"months": len(trend), "trend": trend}


# ─────────────────────────── attendance ranking ───────────────────────────

@router.get("/attendance-ranking")
def attendance_ranking(
    month: int,
    year: int,
    by: str = "absent",        # absent | attendance_pct | wfh | present
    order: str = "top",         # top | bottom
    group_by: str = "employee",  # employee | department
    department: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_db),
):
    """Rank employees (or departments) by an attendance metric for a month/year."""
    limit = max(1, min(limit, 50))
    dep = _resolve_department(db, department)

    # Conditional sums per status (mirrors reports.py idiom)
    q = (
        db.query(
            Employee.id, Employee.emp_code,
            (Employee.first_name + " " + Employee.last_name).label("name"),
            Department.name.label("dept"),
            func.sum(case((AttendanceRecord.status == "Present", 1), else_=0)).label("present"),
            func.sum(case((AttendanceRecord.status == "Absent", 1), else_=0)).label("absent"),
            func.sum(case((AttendanceRecord.status == "WFH", 1), else_=0)).label("wfh"),
            func.count(AttendanceRecord.id).label("total"),
        )
        .join(AttendanceRecord, AttendanceRecord.employee_id == Employee.id)
        .join(Department, Department.id == Employee.department_id)
        .filter(
            extract("month", AttendanceRecord.attendance_date) == month,
            extract("year", AttendanceRecord.attendance_date) == year,
        )
    )
    if department and dep:
        q = q.filter(Employee.department_id == dep.id)
    q = q.group_by(Employee.id, Employee.emp_code, Employee.first_name, Employee.last_name, Department.name)
    rows = q.all()

    if not rows:
        return {"month": month, "year": year, "results": [], "note": "No attendance data for that period (seed has 2026-01..2026-06)."}

    def pct(r):
        t = r.total or 1
        return round((r.present + r.wfh * 0.5) / t * 100, 1)

    emp_rows = [{
        "emp_code": r.emp_code, "name": r.name, "department": r.dept,
        "present": r.present or 0, "absent": r.absent or 0, "wfh": r.wfh or 0,
        "working_days": r.total or 0, "attendance_pct": pct(r),
    } for r in rows]

    if group_by == "department":
        buckets: dict = {}
        for r in emp_rows:
            buckets.setdefault(r["department"], []).append(r["attendance_pct"])
        dept_rows = [{"department": k, "avg_attendance_pct": round(sum(v) / len(v), 1), "employees": len(v)} for k, v in buckets.items()]
        dept_rows.sort(key=lambda x: x["avg_attendance_pct"], reverse=(order == "top"))
        return {"month": month, "year": year, "group_by": "department", "results": dept_rows[:limit]}

    key = {"absent": "absent", "attendance_pct": "attendance_pct", "wfh": "wfh", "present": "present"}.get(by, "absent")
    emp_rows.sort(key=lambda x: x[key], reverse=(order == "top"))
    return {"month": month, "year": year, "ranking_by": key, "order": order, "results": emp_rows[:limit]}


# ─────────────────────────── leave summary ───────────────────────────

@router.get("/leave-summary")
def leave_summary(
    scope: str = "pending",   # pending | top-takers | by-department | on-leave | balance
    year: Optional[int] = None,
    department: Optional[str] = None,
    emp_code: Optional[str] = None,
    limit: int = 10,
    db: Session = Depends(get_db),
):
    year = year or date.today().year
    dep = _resolve_department(db, department)
    limit = max(1, min(limit, 50))

    if scope == "pending":
        q = db.query(Department.name, func.count(LeaveApplication.id)).join(
            Employee, Employee.id == LeaveApplication.employee_id
        ).join(Department, Department.id == Employee.department_id).filter(
            LeaveApplication.status == "Pending"
        )
        if department and dep:
            q = q.filter(Employee.department_id == dep.id)
        rows = q.group_by(Department.name).all()
        total = sum(r[1] for r in rows)
        return {"scope": "pending", "total_pending": total,
                "by_department": [{"department": r[0], "pending": r[1]} for r in sorted(rows, key=lambda x: x[1], reverse=True)]}

    if scope == "top-takers":
        q = (
            db.query(
                Employee.emp_code, (Employee.first_name + " " + Employee.last_name).label("name"),
                Department.name.label("dept"), func.sum(LeaveApplication.num_days).label("days"),
            )
            .join(LeaveApplication, LeaveApplication.employee_id == Employee.id)
            .join(Department, Department.id == Employee.department_id)
            .filter(LeaveApplication.status == "Approved",
                    extract("year", LeaveApplication.start_date) == year)
        )
        if department and dep:
            q = q.filter(Employee.department_id == dep.id)
        rows = q.group_by(Employee.id, Employee.emp_code, Employee.first_name, Employee.last_name, Department.name).order_by(func.sum(LeaveApplication.num_days).desc()).limit(limit).all()
        return {"scope": "top-takers", "year": year,
                "results": [{"emp_code": r.emp_code, "name": r.name, "department": r.dept, "leave_days": float(r.days or 0)} for r in rows]}

    if scope == "by-department":
        rows = (
            db.query(Department.name, LeaveType.name, func.sum(LeaveApplication.num_days))
            .join(Employee, Employee.id == LeaveApplication.employee_id)
            .join(Department, Department.id == Employee.department_id)
            .join(LeaveType, LeaveType.id == LeaveApplication.leave_type_id)
            .filter(LeaveApplication.status == "Approved", extract("year", LeaveApplication.start_date) == year)
            .group_by(Department.name, LeaveType.name).all()
        )
        agg: dict = {}
        for dname, ltype, days in rows:
            agg.setdefault(dname, {"department": dname, "total_days": 0, "by_type": {}})
            agg[dname]["total_days"] += float(days or 0)
            agg[dname]["by_type"][ltype] = float(days or 0)
        result = sorted(agg.values(), key=lambda x: x["total_days"], reverse=True)
        return {"scope": "by-department", "year": year, "results": result}

    if scope == "on-leave":
        today = date.today()
        q = (
            db.query(Employee.emp_code, (Employee.first_name + " " + Employee.last_name).label("name"),
                     Department.name.label("dept"), LeaveType.name.label("ltype"),
                     LeaveApplication.start_date, LeaveApplication.end_date)
            .join(LeaveApplication, LeaveApplication.employee_id == Employee.id)
            .join(Department, Department.id == Employee.department_id)
            .join(LeaveType, LeaveType.id == LeaveApplication.leave_type_id)
            .filter(LeaveApplication.status == "Approved",
                    LeaveApplication.start_date <= today, LeaveApplication.end_date >= today)
        )
        rows = q.limit(limit).all()
        return {"scope": "on-leave", "as_of": today.isoformat(), "count": len(rows),
                "results": [{"emp_code": r.emp_code, "name": r.name, "department": r.dept,
                             "leave_type": r.ltype, "from": str(r.start_date), "to": str(r.end_date)} for r in rows]}

    if scope == "balance":
        if not emp_code:
            return {"error": "Provide emp_code for balance scope"}
        emp = db.query(Employee).filter(Employee.emp_code.ilike(emp_code)).first()
        if not emp:
            return {"error": f"No employee {emp_code}"}
        rows = (
            db.query(LeaveType.name, LeaveBalance.allocated, LeaveBalance.used, LeaveBalance.pending, LeaveBalance.balance)
            .join(LeaveType, LeaveType.id == LeaveBalance.leave_type_id)
            .filter(LeaveBalance.employee_id == emp.id, LeaveBalance.year == year).all()
        )
        return {"scope": "balance", "emp_code": emp.emp_code, "name": _full_name(emp), "year": year,
                "balances": [{"leave_type": r[0], "allocated": float(r[1]), "used": float(r[2]),
                              "pending": float(r[3]), "balance": float(r[4])} for r in rows]}

    return {"error": f"Unknown scope '{scope}'"}


# ─────────────────────────── department heads ───────────────────────────

@router.get("/department-heads")
def department_heads(db: Session = Depends(get_db)):
    """All departments with their head and active headcount."""
    depts = db.query(Department).filter(Department.is_active == True).all()
    out = []
    for d in depts:
        head = db.get(Employee, d.head_id) if d.head_id else None
        headcount = db.query(func.count(Employee.id)).filter(
            Employee.department_id == d.id, Employee.employment_status.in_(ACTIVE)
        ).scalar()
        out.append({
            "department": d.name, "code": d.code,
            "head": _full_name(head) if head else "Vacant",
            "head_emp_code": head.emp_code if head else None,
            "headcount": headcount,
        })
    out.sort(key=lambda x: x["headcount"], reverse=True)
    return {"departments": out}


# ─────────────────────────── employee search ───────────────────────────

@router.get("/employee-search")
def employee_search(
    department: Optional[str] = None,
    office: Optional[str] = None,
    designation: Optional[str] = None,
    level: Optional[str] = None,
    status: Optional[str] = None,
    employment_type: Optional[str] = None,
    joined_year: Optional[int] = None,
    manager: Optional[str] = None,        # emp_code or name of manager
    sort: str = "name",                    # name | tenure | recent
    limit: int = 25,
    db: Session = Depends(get_db),
):
    """Filtered employee list. Resolves department/office/manager by name or id."""
    limit = max(1, min(limit, 100))
    q = (
        db.query(Employee, Department, Designation, Office)
        .join(Department, Department.id == Employee.department_id)
        .join(Designation, Designation.id == Employee.designation_id)
        .join(Office, Office.id == Employee.office_id)
    )
    dep = _resolve_department(db, department)
    if department and dep:
        q = q.filter(Employee.department_id == dep.id)
    off = _resolve_office(db, office)
    if office and off:
        q = q.filter(Employee.office_id == off.id)
    if designation:
        q = q.filter(Designation.title.ilike(f"%{designation}%"))
    if level:
        q = q.filter(Designation.level_band == level.upper())
    if status:
        q = q.filter(Employee.employment_status == status)
    else:
        q = q.filter(Employee.employment_status.in_(ACTIVE))
    if employment_type:
        q = q.filter(Employee.employment_type.ilike(f"%{employment_type}%"))
    if joined_year:
        q = q.filter(extract("year", Employee.date_joined) == joined_year)
    if manager:
        mgr = db.query(Employee).filter(
            or_(Employee.emp_code.ilike(manager),
                (Employee.first_name + " " + Employee.last_name).ilike(f"%{manager}%"))
        ).first()
        if mgr:
            q = q.filter(Employee.manager_id == mgr.id)

    total = q.count()
    if sort == "tenure":
        q = q.order_by(Employee.date_joined.asc())     # earliest joiners = most tenured
    elif sort == "recent":
        q = q.order_by(Employee.date_joined.desc())
    else:
        q = q.order_by(Employee.first_name)

    rows = q.limit(limit).all()
    return {
        "total_matching": total,
        "returned": len(rows),
        "filters": {k: v for k, v in {
            "department": dep.name if dep else department, "office": off.name if off else office,
            "designation": designation, "level": level, "status": status,
            "employment_type": employment_type, "joined_year": joined_year, "manager": manager,
        }.items() if v},
        "results": [
            {
                "emp_code": e.emp_code, "name": _full_name(e),
                "department": d.name, "designation": des.title, "level": des.level_band,
                "office": o.name, "status": e.employment_status,
                "date_joined": str(e.date_joined),
            }
            for (e, d, des, o) in rows
        ],
    }


# ─────────────────────────── skills & certs ───────────────────────────

@router.get("/skills")
def skills_analytics(
    mode: str = "top",         # top | who-has | count | certs-expiring
    skill: Optional[str] = None,
    department: Optional[str] = None,
    days: int = 90,
    limit: int = 15,
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 50))
    dep = _resolve_department(db, department)

    if mode == "top":
        rows = (
            db.query(Skill.name, Skill.category, func.count(EmployeeSkill.id).label("cnt"))
            .join(EmployeeSkill, EmployeeSkill.skill_id == Skill.id)
            .group_by(Skill.name, Skill.category)
            .order_by(func.count(EmployeeSkill.id).desc()).limit(limit).all()
        )
        return {"mode": "top", "results": [{"skill": r[0], "category": r[1], "employee_count": r[2]} for r in rows]}

    if mode in ("who-has", "count"):
        if not skill:
            return {"error": "Provide skill name"}
        q = (
            db.query(Employee.emp_code, (Employee.first_name + " " + Employee.last_name).label("name"),
                     Department.name.label("dept"), EmployeeSkill.proficiency, EmployeeSkill.years_exp)
            .join(EmployeeSkill, EmployeeSkill.employee_id == Employee.id)
            .join(Skill, Skill.id == EmployeeSkill.skill_id)
            .join(Department, Department.id == Employee.department_id)
            .filter(Skill.name.ilike(f"%{skill}%"), Employee.employment_status.in_(ACTIVE))
        )
        if department and dep:
            q = q.filter(Employee.department_id == dep.id)
        total = q.count()
        if mode == "count":
            return {"mode": "count", "skill": skill, "department": dep.name if dep else department, "employee_count": total}
        rows = q.order_by(EmployeeSkill.years_exp.desc()).limit(limit).all()
        return {"mode": "who-has", "skill": skill, "total": total,
                "results": [{"emp_code": r.emp_code, "name": r.name, "department": r.dept,
                             "proficiency": r.proficiency, "years_exp": float(r.years_exp)} for r in rows]}

    if mode == "certs-expiring":
        cutoff = date.today() + timedelta(days=days)
        rows = (
            db.query(Employee.emp_code, (Employee.first_name + " " + Employee.last_name).label("name"),
                     Certification.name, Certification.issuing_org, Certification.expiry_date)
            .join(Certification, Certification.employee_id == Employee.id)
            .filter(Certification.expiry_date != None, Certification.expiry_date <= cutoff,
                    Certification.expiry_date >= date.today())
            .order_by(Certification.expiry_date.asc()).limit(limit).all()
        )
        return {"mode": "certs-expiring", "within_days": days,
                "results": [{"emp_code": r.emp_code, "name": r.name, "certification": r[2],
                             "issuer": r.issuing_org, "expires": str(r.expiry_date)} for r in rows]}

    return {"error": f"Unknown mode '{mode}'"}


# ─────────────────────────── demographics ───────────────────────────

@router.get("/demographics")
def demographics(metric: str = "age", limit: int = 10, db: Session = Depends(get_db)):
    today = date.today()
    emps = db.query(Employee).filter(Employee.employment_status.in_(ACTIVE)).all()

    if metric == "age":
        ages = [(today - e.date_of_birth).days / 365.25 for e in emps if e.date_of_birth]
        buckets = {"<25": 0, "25-34": 0, "35-44": 0, "45-54": 0, "55+": 0}
        for a in ages:
            if a < 25: buckets["<25"] += 1
            elif a < 35: buckets["25-34"] += 1
            elif a < 45: buckets["35-44"] += 1
            elif a < 55: buckets["45-54"] += 1
            else: buckets["55+"] += 1
        oldest = min(emps, key=lambda e: e.date_of_birth)
        youngest = max(emps, key=lambda e: e.date_of_birth)
        return {"metric": "age", "average_age": round(sum(ages) / len(ages), 1) if ages else 0,
                "distribution": buckets,
                "oldest": {"name": _full_name(oldest), "emp_code": oldest.emp_code, "dob": str(oldest.date_of_birth)},
                "youngest": {"name": _full_name(youngest), "emp_code": youngest.emp_code, "dob": str(youngest.date_of_birth)}}

    if metric == "tenure":
        with_years = sorted(emps, key=lambda e: e.date_joined)  # earliest = longest
        tenures = [(today - e.date_joined).days / 365.25 for e in emps]
        return {"metric": "tenure", "average_tenure_years": round(sum(tenures) / len(tenures), 1) if tenures else 0,
                "longest_tenured": [{"name": _full_name(e), "emp_code": e.emp_code,
                                     "date_joined": str(e.date_joined),
                                     "years": round((today - e.date_joined).days / 365.25, 1)} for e in with_years[:limit]]}

    if metric == "marital":
        counts: dict = {}
        for e in emps:
            counts[e.marital_status or "Unknown"] = counts.get(e.marital_status or "Unknown", 0) + 1
        return {"metric": "marital", "distribution": counts}

    if metric == "blood-group":
        counts: dict = {}
        for e in emps:
            counts[e.blood_group or "Unknown"] = counts.get(e.blood_group or "Unknown", 0) + 1
        return {"metric": "blood-group", "distribution": counts}

    if metric == "anniversaries":
        this_month = [e for e in emps if e.date_joined and e.date_joined.month == today.month and e.date_joined.year < today.year]
        this_month.sort(key=lambda e: e.date_joined.day)
        return {"metric": "anniversaries", "month": today.strftime("%B"), "count": len(this_month),
                "results": [{"name": _full_name(e), "emp_code": e.emp_code, "date_joined": str(e.date_joined),
                             "years": today.year - e.date_joined.year} for e in this_month[:limit]]}

    if metric == "attrition":
        left = db.query(Employee).filter(
            Employee.employment_status.in_(["Resigned", "Terminated"]),
            extract("year", Employee.exit_date) == today.year,
        ).all()
        return {"metric": "attrition", "year": today.year, "employees_left": len(left)}

    return {"error": f"Unknown metric '{metric}'"}
