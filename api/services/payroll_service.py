"""Payroll run generation + state machine.

A run pulls each active employee's current salary structure, derives LOP from
recorded attendance for the month, prorates earnings, and writes PayrollRecord
rows tied to the run. Totals are rolled up onto the run header.
"""

import calendar
from datetime import date, datetime
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import extract, func
from sqlalchemy.orm import Session

from api.models import (
    AttendanceRecord, Employee, PayrollRecord, PayrollRun, SalaryStructure,
)

# Allowed status transitions for a run.
_NEXT = {"Draft": "Review", "Review": "Finalized", "Finalized": "Paid"}


def _current_structure(db: Session, employee_id: int, as_of: date) -> Optional[SalaryStructure]:
    """Latest salary structure effective on/before `as_of` (revision-aware)."""
    return (
        db.query(SalaryStructure)
        .filter(SalaryStructure.employee_id == employee_id,
                SalaryStructure.effective_from <= as_of)
        .order_by(SalaryStructure.effective_from.desc())
        .first()
    )


def generate_run(db: Session, month: int, year: int, created_by: Optional[int]) -> PayrollRun:
    if db.query(PayrollRun).filter_by(payroll_month=month, payroll_year=year).first():
        raise HTTPException(status_code=409, detail="A payroll run already exists for this period")

    days_in = calendar.monthrange(year, month)[1]
    as_of = date(year, month, days_in)

    # Absent-day counts per employee for the month (LOP source).
    absent_rows = (
        db.query(AttendanceRecord.employee_id, func.count().label("absent"))
        .filter(extract("month", AttendanceRecord.attendance_date) == month,
                extract("year", AttendanceRecord.attendance_date) == year,
                AttendanceRecord.status == "Absent")
        .group_by(AttendanceRecord.employee_id)
        .all()
    )
    absent_by_emp = {emp_id: n for emp_id, n in absent_rows}

    # Approved UNPAID leave (e.g. Loss of Pay) is also loss of pay — without this
    # an approved LOP request silently paid the employee in full.
    from api.services.leave_service import approved_unpaid_days
    active_ids = [
        e_id for (e_id,) in db.query(Employee.id).filter(
            Employee.employment_status.in_(["Active", "Probation", "On-Leave"])
        ).all()
    ]
    unpaid_leave_by_emp = approved_unpaid_days(db, active_ids, year, month)

    run = PayrollRun(payroll_month=month, payroll_year=year, status="Draft", created_by_user_id=created_by)
    db.add(run)
    db.flush()

    employees = db.query(Employee).filter(Employee.employment_status.in_(["Active", "Probation", "On-Leave"])).all()
    tot_gross = tot_ded = tot_net = 0.0
    count = 0
    for emp in employees:
        ss = _current_structure(db, emp.id, as_of)
        if not ss:
            continue
        # LOP = unrecorded absence + approved unpaid leave. Rounded up to whole
        # days because PayrollRecord.days_absent is an Integer column, so a
        # half-day of unpaid leave must not silently vanish.
        import math
        unpaid_leave = float(unpaid_leave_by_emp.get(emp.id, 0) or 0)
        lop_days = min(absent_by_emp.get(emp.id, 0) + math.ceil(unpaid_leave), days_in)
        worked = days_in - lop_days
        factor = worked / days_in if days_in else 1.0

        def pr(v):  # prorate an amount by attendance factor
            return round(float(v) * factor, 2)

        basic = pr(ss.basic_monthly)
        hra = pr(ss.hra_monthly)
        special = pr(ss.special_allowance)
        travel = pr(ss.travel_allowance)
        medical = pr(ss.medical_allowance)
        lta = pr(ss.lta_monthly)
        gross = round(basic + hra + special + travel + medical + lta, 2)
        pf = float(ss.pf_employee)
        pt = float(ss.professional_tax)
        tds = float(ss.tds_monthly)
        deductions = round(pf + pt + tds, 2)
        net = round(gross - deductions, 2)

        db.add(PayrollRecord(
            run_id=run.id, employee_id=emp.id, payroll_month=month, payroll_year=year,
            days_in_month=days_in, days_worked=worked, days_absent=lop_days, days_leave=0, days_wfh=0,
            basic_paid=basic, hra_paid=hra, special_allowance=special, travel_allowance=travel,
            medical_allowance=medical, lta_paid=lta, gross_earnings=gross,
            pf_deduction=pf, professional_tax=pt, tds_deduction=tds, other_deductions=0,
            total_deductions=deductions, net_pay=net, payment_status="Pending",
        ))
        tot_gross += gross
        tot_ded += deductions
        tot_net += net
        count += 1

    run.employee_count = count
    run.total_gross = round(tot_gross, 2)
    run.total_deductions = round(tot_ded, 2)
    run.total_net = round(tot_net, 2)
    db.flush()
    return run


def advance_run(db: Session, run: PayrollRun, actor_id: Optional[int]) -> str:
    """Move the run to its next state; returns the new status."""
    nxt = _NEXT.get(run.status)
    if not nxt:
        raise HTTPException(status_code=400, detail=f"A {run.status} run cannot be advanced")
    run.status = nxt
    if nxt == "Finalized":
        run.finalized_by_user_id = actor_id
        run.finalized_at = datetime.now()
    elif nxt == "Paid":
        run.paid_at = datetime.now()
        today = date.today()
        for rec in run.records:
            rec.payment_status = "Paid"
            rec.payment_date = today
    return nxt
