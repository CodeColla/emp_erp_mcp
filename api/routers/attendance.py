from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import extract, func

from api.auth import Principal, apply_employee_scope, get_current_user, require_roles
from api.database import get_db
from api.models import AttendanceRecord, Employee
from api.schemas.attendance import (
    AttendanceResponse, AttendanceBulkRequest, AttendanceUpdate,
    AttendanceSummaryResponse, AttendanceSummaryItem,
)
from api.schemas.common import PaginatedResponse

router = APIRouter(prefix="/attendance", tags=["attendance"])


@router.get("/", response_model=PaginatedResponse[AttendanceResponse])
def list_attendance(
    employee_id: Optional[int] = None,
    month: Optional[int] = None,
    year: Optional[int] = None,
    dept_id: Optional[int] = None,
    status: Optional[str] = None,
    page: int = 1,
    limit: int = 50,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    q = apply_employee_scope(db.query(AttendanceRecord), principal, AttendanceRecord.employee_id)
    if employee_id:
        q = q.filter(AttendanceRecord.employee_id == employee_id)
    if month:
        q = q.filter(extract("month", AttendanceRecord.attendance_date) == month)
    if year:
        q = q.filter(extract("year", AttendanceRecord.attendance_date) == year)
    if dept_id:
        q = q.join(Employee).filter(Employee.department_id == dept_id)
    if status:
        q = q.filter(AttendanceRecord.status == status)
    total = q.count()
    records = q.order_by(AttendanceRecord.attendance_date.desc()).offset((page - 1) * limit).limit(limit).all()
    return PaginatedResponse(
        data=[AttendanceResponse.model_validate(r) for r in records],
        total=total, page=page, limit=limit,
    )


@router.get("/summary", response_model=AttendanceSummaryResponse)
def attendance_summary(
    month: int,
    year: int,
    dept_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    q = db.query(AttendanceRecord.status, func.count(AttendanceRecord.id).label("cnt"))
    q = q.filter(
        extract("month", AttendanceRecord.attendance_date) == month,
        extract("year", AttendanceRecord.attendance_date) == year,
    )
    if dept_id:
        q = q.join(Employee).filter(Employee.department_id == dept_id)
    rows = q.group_by(AttendanceRecord.status).all()

    total = sum(r.cnt for r in rows)
    avg_q = db.query(func.avg(AttendanceRecord.hours_worked)).filter(
        extract("month", AttendanceRecord.attendance_date) == month,
        extract("year", AttendanceRecord.attendance_date) == year,
        AttendanceRecord.hours_worked != None,
    )
    avg_hours = avg_q.scalar()

    return AttendanceSummaryResponse(
        month=month, year=year, department_id=dept_id,
        summary=[AttendanceSummaryItem(status=r.status, count=r.cnt) for r in rows],
        total_records=total,
        avg_hours_worked=round(float(avg_hours), 2) if avg_hours else None,
    )


@router.post("/bulk", status_code=201)
def bulk_attendance(
    payload: AttendanceBulkRequest,
    db: Session = Depends(get_db),
    _: object = Depends(require_roles("hr")),
):
    rows = [r.model_dump() for r in payload.records]
    db.execute(AttendanceRecord.__table__.insert(), rows)
    db.commit()
    return {"inserted": len(rows)}


@router.patch("/{record_id}", response_model=AttendanceResponse)
def update_attendance(
    record_id: int,
    payload: AttendanceUpdate,
    db: Session = Depends(get_db),
    _: object = Depends(require_roles("hr")),
):
    r = db.get(AttendanceRecord, record_id)
    if not r:
        raise HTTPException(status_code=404, detail="Record not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(r, k, v)
    db.commit()
    db.refresh(r)
    return AttendanceResponse.model_validate(r)
