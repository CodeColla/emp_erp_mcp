import calendar
from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from api.audit import log_action
from api.auth import Principal, apply_employee_scope, get_current_user, require_roles
from api.database import get_db
from api.models import (
    PayrollRecord, PayrollRun, Employee, SalaryStructure, EmployeeStatutoryProfile,
)
from api.schemas.payroll import PayrollResponse, PayrollGenerateRequest
from api.schemas.common import PaginatedResponse
from api.services.payroll_service import advance_run, generate_run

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
    principal: Principal = Depends(get_current_user),
):
    q = apply_employee_scope(db.query(PayrollRecord), principal, PayrollRecord.employee_id)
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


@router.get("/{record_id:int}", response_model=PayrollResponse)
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


@router.patch("/{record_id:int}/mark-paid", response_model=PayrollResponse)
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


# ─────────────────────────────────────────────────────────────────────────────
# Payroll runs — the Draft → Review → Finalized → Paid monthly cycle
# ─────────────────────────────────────────────────────────────────────────────

class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    payroll_month: int
    payroll_year: int
    status: str
    employee_count: int
    total_gross: float
    total_deductions: float
    total_net: float
    finalized_at: Optional[datetime]
    paid_at: Optional[datetime]
    created_at: datetime


class RunRow(BaseModel):
    employee_id: int
    emp_code: str
    employee_name: str
    days_worked: int
    days_absent: int
    gross_earnings: float
    total_deductions: float
    net_pay: float
    payment_status: str


class RunDetail(RunOut):
    rows: List[RunRow]


@router.get("/runs", response_model=List[RunOut])
def list_runs(db: Session = Depends(get_db)):
    return (
        db.query(PayrollRun)
        .order_by(PayrollRun.payroll_year.desc(), PayrollRun.payroll_month.desc())
        .all()
    )


@router.post("/runs", response_model=RunOut, status_code=201)
def create_run(
    payload: PayrollGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    run = generate_run(db, payload.month, payload.year, principal.id)
    log_action(db, principal, "create", "payroll_run", run.id,
               after={"period": f"{payload.year}-{payload.month:02d}", "employees": run.employee_count},
               request=request)
    db.commit()
    db.refresh(run)
    return run


@router.get("/runs/{run_id}", response_model=RunDetail)
def get_run(run_id: int, db: Session = Depends(get_db),
            principal: Principal = Depends(get_current_user)):
    run = db.get(PayrollRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    rows = (
        db.query(PayrollRecord, Employee.emp_code, Employee.first_name, Employee.last_name)
        .join(Employee, PayrollRecord.employee_id == Employee.id)
        .filter(PayrollRecord.run_id == run_id)
    )
    rows = apply_employee_scope(rows, principal, PayrollRecord.employee_id) \
        .order_by(Employee.emp_code).all()
    return RunDetail(
        **RunOut.model_validate(run).model_dump(),
        rows=[
            RunRow(
                employee_id=rec.employee_id, emp_code=code,
                employee_name=f"{first} {last}",
                days_worked=rec.days_worked, days_absent=rec.days_absent,
                gross_earnings=float(rec.gross_earnings),
                total_deductions=float(rec.total_deductions),
                net_pay=float(rec.net_pay), payment_status=rec.payment_status,
            )
            for rec, code, first, last in rows
        ],
    )


@router.post("/runs/{run_id}/advance", response_model=RunOut)
def advance(
    run_id: int,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    run = db.get(PayrollRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    before = run.status
    new_status = advance_run(db, run, principal.id)
    log_action(db, principal, "update", "payroll_run", run.id,
               before={"status": before}, after={"status": new_status}, request=request)
    db.commit()
    db.refresh(run)
    return run


# ─────────────────────────────────────────────────────────────────────────────
# Salary structures (revision-aware) + statutory register
# ─────────────────────────────────────────────────────────────────────────────

class SalaryRow(BaseModel):
    employee_id: int
    emp_code: str
    employee_name: str
    department: Optional[str]
    ctc_annual: float
    gross_monthly: float
    net_monthly: float
    effective_from: date


@router.get("/salary-structures", response_model=List[SalaryRow])
def salary_structures(db: Session = Depends(get_db),
                      principal: Principal = Depends(get_current_user)):
    # Latest structure per employee (revision-aware): max effective_from.
    latest = (
        db.query(SalaryStructure.employee_id, func.max(SalaryStructure.effective_from).label("eff"))
        .group_by(SalaryStructure.employee_id).subquery()
    )
    rows = (
        db.query(SalaryStructure, Employee)
        .join(latest, (SalaryStructure.employee_id == latest.c.employee_id)
              & (SalaryStructure.effective_from == latest.c.eff))
        .join(Employee, SalaryStructure.employee_id == Employee.id)
        .options(joinedload(SalaryStructure.employee))
    )
    rows = apply_employee_scope(rows, principal, SalaryStructure.employee_id)
    rows = rows.order_by(SalaryStructure.ctc_annual.desc()).all()
    return [
        SalaryRow(
            employee_id=emp.id, emp_code=emp.emp_code,
            employee_name=f"{emp.first_name} {emp.last_name}",
            department=emp.department.name if emp.department else None,
            ctc_annual=float(ss.ctc_annual), gross_monthly=float(ss.gross_monthly),
            net_monthly=float(ss.net_monthly), effective_from=ss.effective_from,
        )
        for ss, emp in rows
    ]


class StatutoryRow(BaseModel):
    employee_id: int
    emp_code: str
    employee_name: str
    pan_last4: Optional[str]
    aadhaar_last4: Optional[str]
    bank_account_last4: Optional[str]
    bank_ifsc: Optional[str]
    has_uan: bool


@router.get("/statutory-register", response_model=List[StatutoryRow])
def statutory_register(db: Session = Depends(get_db),
                       principal: Principal = Depends(get_current_user)):
    q = (
        db.query(Employee, EmployeeStatutoryProfile)
        .join(EmployeeStatutoryProfile, EmployeeStatutoryProfile.employee_id == Employee.id)
    )
    rows = apply_employee_scope(q, principal, EmployeeStatutoryProfile.employee_id) \
        .order_by(Employee.emp_code).all()
    return [
        StatutoryRow(
            employee_id=emp.id, emp_code=emp.emp_code,
            employee_name=f"{emp.first_name} {emp.last_name}",
            pan_last4=p.pan_last4, aadhaar_last4=p.aadhaar_last4,
            bank_account_last4=p.bank_account_last4, bank_ifsc=p.bank_ifsc,
            has_uan=p.uan_number is not None,
        )
        for emp, p in rows
    ]
