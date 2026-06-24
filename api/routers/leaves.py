from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from api.database import get_db
from api.models import LeaveType, LeaveBalance, LeaveApplication, Employee
from api.schemas.leave import (
    LeaveTypeResponse, LeaveBalanceResponse, LeaveApplicationCreate,
    LeaveApplicationResponse, LeaveRejectRequest,
)
from api.schemas.common import PaginatedResponse

router = APIRouter(prefix="/leaves", tags=["leaves"])


@router.get("/types", response_model=List[LeaveTypeResponse])
def list_leave_types(db: Session = Depends(get_db)):
    return db.query(LeaveType).all()


@router.get("/balances", response_model=List[LeaveBalanceResponse])
def leave_balances(employee_id: Optional[int] = None, year: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(LeaveBalance).options(joinedload(LeaveBalance.leave_type))
    if employee_id:
        q = q.filter(LeaveBalance.employee_id == employee_id)
    if year:
        q = q.filter(LeaveBalance.year == year)
    return [LeaveBalanceResponse.model_validate(b) for b in q.all()]


@router.get("/applications", response_model=PaginatedResponse[LeaveApplicationResponse])
def list_applications(
    employee_id: Optional[int] = None,
    status: Optional[str] = None,
    year: Optional[int] = None,
    dept_id: Optional[int] = None,
    page: int = 1,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    q = db.query(LeaveApplication).options(joinedload(LeaveApplication.leave_type))
    if employee_id:
        q = q.filter(LeaveApplication.employee_id == employee_id)
    if status:
        q = q.filter(LeaveApplication.status == status)
    if year:
        from sqlalchemy import extract
        q = q.filter(extract("year", LeaveApplication.start_date) == year)
    if dept_id:
        q = q.join(Employee).filter(Employee.department_id == dept_id)
    total = q.count()
    apps = q.order_by(LeaveApplication.created_at.desc()).offset((page - 1) * limit).limit(limit).all()
    return PaginatedResponse(
        data=[LeaveApplicationResponse.model_validate(a) for a in apps],
        total=total, page=page, limit=limit,
    )


@router.get("/applications/{app_id}", response_model=LeaveApplicationResponse)
def get_application(app_id: int, db: Session = Depends(get_db)):
    app = db.query(LeaveApplication).options(joinedload(LeaveApplication.leave_type)).filter(LeaveApplication.id == app_id).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    return LeaveApplicationResponse.model_validate(app)


@router.post("/applications", response_model=LeaveApplicationResponse, status_code=201)
def create_application(payload: LeaveApplicationCreate, db: Session = Depends(get_db)):
    emp = db.get(Employee, payload.employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    app = LeaveApplication(**payload.model_dump())
    db.add(app)
    db.commit()
    db.refresh(app)
    return LeaveApplicationResponse.model_validate(app)


@router.patch("/applications/{app_id}/approve", response_model=LeaveApplicationResponse)
def approve_application(app_id: int, approver_id: int, db: Session = Depends(get_db)):
    app = db.get(LeaveApplication, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    if app.status != "Pending":
        raise HTTPException(status_code=400, detail="Only pending applications can be approved")
    app.status = "Approved"
    app.approved_by_id = approver_id
    app.approved_at = datetime.now()
    db.commit()
    db.refresh(app)
    return LeaveApplicationResponse.model_validate(app)


@router.patch("/applications/{app_id}/reject", response_model=LeaveApplicationResponse)
def reject_application(app_id: int, payload: LeaveRejectRequest, approver_id: int, db: Session = Depends(get_db)):
    app = db.get(LeaveApplication, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    app.status = "Rejected"
    app.rejection_reason = payload.rejection_reason
    app.approved_at = datetime.now()
    db.commit()
    db.refresh(app)
    return LeaveApplicationResponse.model_validate(app)


@router.patch("/applications/{app_id}/cancel", response_model=LeaveApplicationResponse)
def cancel_application(app_id: int, db: Session = Depends(get_db)):
    app = db.get(LeaveApplication, app_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    if app.status not in ("Pending", "Approved"):
        raise HTTPException(status_code=400, detail="Cannot cancel this application")
    app.status = "Cancelled"
    db.commit()
    db.refresh(app)
    return LeaveApplicationResponse.model_validate(app)
