from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, extract, case

from api.auth import require_roles
from api.database import get_db
from api.models import AttendanceRecord, PayrollRecord, Employee, Department, Designation, Office
from api.schemas.reports import (
    AttendanceReportResponse, AttendanceReportRow,
    PayrollReportResponse, PayrollReportRow,
    HeadcountReportResponse, HeadcountReportRow,
)

router = APIRouter(prefix="/reports", tags=["reports"])


def _resolve_dept_id(db: Session, dept_id: Optional[int], department: Optional[str]) -> Optional[int]:
    """Allow filtering by numeric id OR department name (case-insensitive contains)."""
    if dept_id:
        return dept_id
    if department:
        d = db.query(Department).filter(Department.name.ilike(f"%{department}%")).first()
        return d.id if d else -1  # -1 => no match, yields empty result
    return None


@router.get("/attendance", response_model=AttendanceReportResponse)
def attendance_report(
    month: int,
    year: int,
    dept_id: Optional[int] = None,
    department: Optional[str] = None,
    employee_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    dept_id = _resolve_dept_id(db, dept_id, department)
    # aggregate per employee
    q = (
        db.query(
            Employee.id,
            Employee.emp_code,
            (Employee.first_name + " " + Employee.last_name).label("name"),
            Department.name.label("dept_name"),
            func.sum(case((AttendanceRecord.status == "Present", 1), else_=0)).label("present"),
            func.sum(case((AttendanceRecord.status == "Absent", 1), else_=0)).label("absent"),
            func.sum(case((AttendanceRecord.status == "WFH", 1), else_=0)).label("wfh"),
            func.sum(case((AttendanceRecord.status == "Half-Day", 1), else_=0)).label("half_day"),
            func.sum(case((AttendanceRecord.status == "On-Leave", 1), else_=0)).label("on_leave"),
            func.count(AttendanceRecord.id).label("total"),
        )
        .join(AttendanceRecord, AttendanceRecord.employee_id == Employee.id)
        .join(Department, Department.id == Employee.department_id)
        .filter(
            extract("month", AttendanceRecord.attendance_date) == month,
            extract("year", AttendanceRecord.attendance_date) == year,
        )
    )
    if dept_id:
        q = q.filter(Employee.department_id == dept_id)
    if employee_id:
        q = q.filter(Employee.id == employee_id)
    rows_raw = q.group_by(Employee.id, Employee.emp_code, Employee.first_name, Employee.last_name, Department.name).all()

    rows = []
    for r in rows_raw:
        total = r.total or 1
        pct = round((r.present + r.wfh * 0.5) / total * 100, 1)
        rows.append(AttendanceReportRow(
            employee_id=r.id, emp_code=r.emp_code, employee_name=r.name,
            department=r.dept_name,
            present=r.present or 0, absent=r.absent or 0,
            wfh=r.wfh or 0, half_day=r.half_day or 0, on_leave=r.on_leave or 0,
            total_working_days=total, attendance_pct=pct,
        ))

    avg_pct = round(sum(r.attendance_pct for r in rows) / len(rows), 1) if rows else 0
    return AttendanceReportResponse(
        month=month, year=year, department_id=dept_id,
        rows=rows, total_employees=len(rows), avg_attendance_pct=avg_pct,
    )


@router.get("/payroll", response_model=PayrollReportResponse, dependencies=[Depends(require_roles("hr", "payroll_admin"))])
def payroll_report(
    month: int,
    year: int,
    dept_id: Optional[int] = None,
    department: Optional[str] = None,
    top_n: int = 0,
    include_rows: bool = True,
    db: Session = Depends(get_db),
):
    dept_id = _resolve_dept_id(db, dept_id, department)
    q = (
        db.query(
            Employee.id,
            Employee.emp_code,
            (Employee.first_name + " " + Employee.last_name).label("name"),
            Department.name.label("dept_name"),
            Designation.title.label("desig_title"),
            PayrollRecord.gross_earnings,
            PayrollRecord.total_deductions,
            PayrollRecord.tds_deduction,
            PayrollRecord.net_pay,
            PayrollRecord.payment_status,
        )
        .join(PayrollRecord, PayrollRecord.employee_id == Employee.id)
        .join(Department, Department.id == Employee.department_id)
        .join(Designation, Designation.id == Employee.designation_id)
        .filter(
            PayrollRecord.payroll_month == month,
            PayrollRecord.payroll_year == year,
        )
    )
    if dept_id:
        q = q.filter(Employee.department_id == dept_id)
    rows_raw = q.all()

    rows = [
        PayrollReportRow(
            employee_id=r.id, emp_code=r.emp_code, employee_name=r.name,
            department=r.dept_name, designation=r.desig_title,
            gross_earnings=float(r.gross_earnings),
            total_deductions=float(r.total_deductions),
            net_pay=float(r.net_pay),
            payment_status=r.payment_status,
        )
        for r in rows_raw
    ]
    total_gross = sum(r.gross_earnings for r in rows)
    total_ded = sum(r.total_deductions for r in rows)
    total_net = sum(r.net_pay for r in rows)
    total_tds = sum(float(r.tds_deduction) for r in rows_raw)

    top_earners = None
    if top_n > 0:
        top_earners = sorted(rows, key=lambda r: r.net_pay, reverse=True)[:top_n]

    return PayrollReportResponse(
        month=month, year=year, department_id=dept_id,
        rows=rows if include_rows else [],
        top_earners=top_earners,
        total_gross=round(total_gross, 2),
        total_deductions=round(total_ded, 2),
        total_net=round(total_net, 2),
        total_tds=round(total_tds, 2),
        total_employees=len(rows),
    )


@router.get("/headcount", response_model=HeadcountReportResponse)
def headcount_report(
    as_of_date: Optional[date] = None,
    group_by: str = "dept",
    db: Session = Depends(get_db),
):
    if not as_of_date:
        as_of_date = date.today()

    q_base = db.query(Employee).filter(
        Employee.date_joined <= as_of_date,
        Employee.employment_status.in_(["Active", "On-Leave", "Probation"]),
    )

    if group_by == "dept":
        rows_raw = (
            q_base.with_entities(Department.name, func.count(Employee.id))
            .join(Department).group_by(Department.name).all()
        )
    elif group_by == "office":
        rows_raw = (
            q_base.with_entities(Office.name, func.count(Employee.id))
            .join(Office).group_by(Office.name).all()
        )
    elif group_by == "designation":
        rows_raw = (
            q_base.with_entities(Designation.title, func.count(Employee.id))
            .join(Designation).group_by(Designation.title).all()
        )
    elif group_by == "gender":
        rows_raw = (
            q_base.with_entities(Employee.gender, func.count(Employee.id))
            .group_by(Employee.gender).all()
        )
    elif group_by == "employment_type":
        rows_raw = (
            q_base.with_entities(Employee.employment_type, func.count(Employee.id))
            .group_by(Employee.employment_type).all()
        )
    else:  # level
        rows_raw = (
            q_base.with_entities(Designation.level_band, func.count(Employee.id))
            .join(Designation).group_by(Designation.level_band).all()
        )

    total = sum(r[1] for r in rows_raw)
    rows = [
        HeadcountReportRow(group=r[0], count=r[1], percentage=round(r[1] / total * 100, 1))
        for r in rows_raw
    ] if total > 0 else []

    return HeadcountReportResponse(as_of_date=as_of_date, group_by=group_by, rows=rows, total=total)
