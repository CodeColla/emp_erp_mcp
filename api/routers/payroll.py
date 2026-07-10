import calendar
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from api.audit import log_action
from api.auth import Principal, get_current_user, require_roles
from api.database import get_db
from api.models import PayrollRecord, Employee, SalaryStructure
from api.schemas.payroll import PayrollResponse, PayrollGenerateRequest
from api.schemas.common import PaginatedResponse

# Every payroll endpoint is compensation data — payroll roles only.
router = APIRouter(
    prefix="/payroll",
    tags=["payroll"],
    dependencies=[Depends(require_roles("hr", "payroll_admin"))],
)


@router.get("/", response_model=PaginatedResponse[PayrollResponse])
def list_payroll(
    employee_id: Optional[int] = None,
    month: Optional[int] = None,
    year: Optional[int] = None,
    dept_id: Optional[int] = None,
    page: int = 1,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    q = db.query(PayrollRecord)
    if employee_id:
        q = q.filter(PayrollRecord.employee_id == employee_id)
    if month:
        q = q.filter(PayrollRecord.payroll_month == month)
    if year:
        q = q.filter(PayrollRecord.payroll_year == year)
    if dept_id:
        q = q.join(Employee).filter(Employee.department_id == dept_id)
    total = q.count()
    records = (
        q.order_by(PayrollRecord.payroll_year.desc(), PayrollRecord.payroll_month.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return PaginatedResponse(
        data=[PayrollResponse.model_validate(r) for r in records],
        total=total, page=page, limit=limit,
    )


@router.get("/{record_id}", response_model=PayrollResponse)
def get_payroll_record(record_id: int, db: Session = Depends(get_db)):
    r = db.get(PayrollRecord, record_id)
    if not r:
        raise HTTPException(status_code=404, detail="Record not found")
    return PayrollResponse.model_validate(r)


@router.post("/generate", status_code=201)
def generate_payroll(
    payload: PayrollGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    existing = db.query(PayrollRecord).filter(
        PayrollRecord.payroll_month == payload.month,
        PayrollRecord.payroll_year == payload.year,
    )
    if payload.department_id:
        existing = existing.join(Employee).filter(Employee.department_id == payload.department_id)
    if existing.count() > 0:
        raise HTTPException(status_code=400, detail="Payroll already generated for this period")

    emp_q = db.query(Employee).filter(Employee.employment_status == "Active")
    if payload.department_id:
        emp_q = emp_q.filter(Employee.department_id == payload.department_id)
    employees = emp_q.all()

    days_in = calendar.monthrange(payload.year, payload.month)[1]
    sal_map = {ss.employee_id: ss for ss in db.query(SalaryStructure).all()}
    rows = []
    for emp in employees:
        ss = sal_map.get(emp.id)
        if not ss:
            continue
        g = float(ss.gross_monthly)
        rows.append({
            "employee_id": emp.id,
            "payroll_month": payload.month,
            "payroll_year": payload.year,
            "days_in_month": days_in,
            "days_worked": days_in,
            "days_absent": 0,
            "days_leave": 0,
            "days_wfh": 0,
            "basic_paid": float(ss.basic_monthly),
            "hra_paid": float(ss.hra_monthly),
            "special_allowance": float(ss.special_allowance),
            "travel_allowance": float(ss.travel_allowance),
            "medical_allowance": float(ss.medical_allowance),
            "lta_paid": float(ss.lta_monthly),
            "gross_earnings": g,
            "pf_deduction": float(ss.pf_employee),
            "professional_tax": float(ss.professional_tax),
            "tds_deduction": float(ss.tds_monthly),
            "other_deductions": 0,
            "total_deductions": float(ss.pf_employee) + float(ss.professional_tax) + float(ss.tds_monthly),
            "net_pay": float(ss.net_monthly),
            "payment_status": "Pending",
        })
    db.execute(PayrollRecord.__table__.insert(), rows)
    log_action(
        db, principal, "create", "payroll_run",
        f"{payload.year}-{payload.month:02d}",
        after={"generated": len(rows), "department_id": payload.department_id},
        request=request,
    )
    db.commit()
    return {"generated": len(rows), "month": payload.month, "year": payload.year}


@router.patch("/{record_id}/mark-paid", response_model=PayrollResponse)
def mark_paid(
    record_id: int,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    r = db.get(PayrollRecord, record_id)
    if not r:
        raise HTTPException(status_code=404, detail="Record not found")
    r.payment_status = "Paid"
    r.payment_date = date.today()
    log_action(
        db, principal, "update", "payroll_record", record_id,
        before={"payment_status": "Pending"}, after={"payment_status": "Paid"},
        request=request,
    )
    db.commit()
    db.refresh(r)
    return PayrollResponse.model_validate(r)
