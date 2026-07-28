"""
Leave endpoints.

Authorization model:
  • Employees act on their own leave only (apply, preview, cancel own).
  • Decisions (approve/reject) require the applicant's reporting manager or HR,
    resolved from the auth token — never from the request body — and nobody may
    decide their own request.
  • HR may file/cancel on an employee's behalf and correct back-dated leave.
  • Every list is office-scope filtered, so a location-scoped HR only sees their
    own offices' people (api/auth.py::apply_employee_scope).

Day counts and balance movements live in api/services/leave_service.py; this
module is routing, authorization and audit only.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from api.audit import log_action
from api.auth import (
    Principal, apply_employee_scope, apply_office_scope, ensure_self_or_roles,
    get_current_user, require_roles,
)
from api.database import get_db
from api.models import Employee, Holiday, LeaveApplication, LeaveBalance, LeaveType, Office
from api.schemas.common import PaginatedResponse
from api.schemas.leave import (
    HolidayCreate, HolidayResponse, LeaveApplicationCreate, LeaveApplicationResponse,
    LeaveApproveRequest, LeaveBalanceResponse, LeaveCancelRequest, LeavePreviewRequest,
    LeavePreviewResponse, LeaveRejectRequest, LeaveTypeResponse,
)
from api.services import leave_service as svc

router = APIRouter(prefix="/leaves", tags=["leaves"])


# ── helpers ──────────────────────────────────────────────────────────────────

def _resolve_subject(db: Session, principal: Principal, employee_id: Optional[int]) -> Employee:
    """Who the request is for. Employees may only ever act on themselves;
    HR may name any employee in their scope."""
    target_id = employee_id or principal.employee_id
    if target_id is None:
        raise HTTPException(status_code=400,
                            detail="Your login is not linked to an employee record")
    if target_id != principal.employee_id and not principal.has_role("hr"):
        raise HTTPException(status_code=403, detail="You can only apply for your own leave")
    emp = db.get(Employee, target_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    # Office scope: a location-scoped HR cannot act outside their offices.
    if principal.office_scoped and emp.office_id not in principal.scope_office_ids:
        raise HTTPException(status_code=404, detail="Employee not found")
    return emp


def _out(app: LeaveApplication, emp: Optional[Employee] = None) -> LeaveApplicationResponse:
    resp = LeaveApplicationResponse.model_validate(app)
    who = emp or app.employee
    if who:
        resp.emp_code = who.emp_code
        resp.employee_name = f"{who.first_name} {who.last_name}"
    return resp


def _visible_application(db: Session, app_id: int, principal: Principal) -> LeaveApplication:
    """Load an application the caller is allowed to see: their own, or (HR /
    manager) one inside their scope."""
    app = (
        db.query(LeaveApplication)
        .options(joinedload(LeaveApplication.leave_type), joinedload(LeaveApplication.employee))
        .filter(LeaveApplication.id == app_id)
        .first()
    )
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    if app.employee_id == principal.employee_id:
        return app
    if principal.has_role("hr") or (
        principal.employee_id and principal.employee_id in svc.manager_chain_ids(db, app.employee_id)
    ):
        if principal.office_scoped and app.employee.office_id not in principal.scope_office_ids:
            raise HTTPException(status_code=404, detail="Application not found")
        return app
    raise HTTPException(status_code=404, detail="Application not found")


def _balance_for(db: Session, app: LeaveApplication, lock: bool = False) -> Optional[LeaveBalance]:
    # Balance year follows the start date (leave spanning a year boundary is
    # charged to the year it begins in).
    return svc.get_balance(db, app.employee_id, app.leave_type_id, app.start_date.year, lock=lock)


# ── reference data ───────────────────────────────────────────────────────────

@router.get("/types", response_model=List[LeaveTypeResponse])
def list_leave_types(include_inactive: bool = False, db: Session = Depends(get_db)):
    q = db.query(LeaveType)
    if not include_inactive:
        q = q.filter(LeaveType.is_active.is_(True))
    return q.order_by(LeaveType.code).all()


@router.get("/balances", response_model=List[LeaveBalanceResponse])
def leave_balances(
    employee_id: Optional[int] = None, year: Optional[int] = None,
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user),
):
    q = apply_employee_scope(
        db.query(LeaveBalance).options(joinedload(LeaveBalance.leave_type)),
        principal, LeaveBalance.employee_id)
    # Employees see only their own balances, whatever they ask for.
    if not principal.has_role("hr", "payroll_admin"):
        if principal.employee_id is None:
            return []
        q = q.filter(LeaveBalance.employee_id == principal.employee_id)
    elif employee_id:
        q = q.filter(LeaveBalance.employee_id == employee_id)
    if year:
        q = q.filter(LeaveBalance.year == year)
    return [LeaveBalanceResponse.model_validate(b) for b in q.all()]


# ── applications ─────────────────────────────────────────────────────────────

@router.get("/applications", response_model=PaginatedResponse[LeaveApplicationResponse])
def list_applications(
    employee_id: Optional[int] = None, status: Optional[str] = None,
    year: Optional[int] = None, dept_id: Optional[int] = None,
    page: int = 1, limit: int = 20,
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user),
):
    q = (
        db.query(LeaveApplication)
        .options(joinedload(LeaveApplication.leave_type), joinedload(LeaveApplication.employee))
    )
    q = apply_employee_scope(q, principal, LeaveApplication.employee_id)
    if not principal.has_role("hr", "payroll_admin"):
        # A manager sees their reporting line; everyone else only themselves.
        visible = [principal.employee_id] if principal.employee_id else [-1]
        if principal.employee_id:
            reports = db.query(Employee.id).filter(Employee.manager_id == principal.employee_id).all()
            visible += [r[0] for r in reports]
        q = q.filter(LeaveApplication.employee_id.in_(visible))
    elif employee_id:
        q = q.filter(LeaveApplication.employee_id == employee_id)
    if status:
        q = q.filter(LeaveApplication.status == status)
    if year:
        from sqlalchemy import extract
        q = q.filter(extract("year", LeaveApplication.start_date) == year)
    if dept_id:
        q = q.join(Employee, LeaveApplication.employee_id == Employee.id) \
             .filter(Employee.department_id == dept_id)

    total = q.count()
    apps = (q.order_by(LeaveApplication.created_at.desc())
             .offset((page - 1) * limit).limit(limit).all())
    return PaginatedResponse(data=[_out(a) for a in apps], total=total, page=page, limit=limit)


@router.get("/approvals", response_model=List[LeaveApplicationResponse])
def pending_approvals(
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user),
):
    """The caller's approval inbox: pending requests they are authorised to decide.
    Managers see their reporting line; HR sees the whole (scoped) organization."""
    q = (
        db.query(LeaveApplication)
        .options(joinedload(LeaveApplication.leave_type), joinedload(LeaveApplication.employee))
        .filter(LeaveApplication.status == "Pending")
    )
    q = apply_employee_scope(q, principal, LeaveApplication.employee_id)
    if not principal.has_role("hr"):
        if principal.employee_id is None:
            return []
        reports = db.query(Employee.id).filter(Employee.manager_id == principal.employee_id).all()
        report_ids = [r[0] for r in reports] or [-1]
        q = q.filter(LeaveApplication.employee_id.in_(report_ids))
    else:
        # HR still cannot decide their own request; keep it out of the inbox.
        if principal.employee_id:
            q = q.filter(LeaveApplication.employee_id != principal.employee_id)
    return [_out(a) for a in q.order_by(LeaveApplication.start_date.asc()).all()]


@router.get("/applications/{app_id}", response_model=LeaveApplicationResponse)
def get_application(app_id: int, db: Session = Depends(get_db),
                    principal: Principal = Depends(get_current_user)):
    return _out(_visible_application(db, app_id, principal))


@router.post("/preview", response_model=LeavePreviewResponse)
def preview_application(
    payload: LeavePreviewRequest, db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    """Server-authoritative day count for the apply form — so the UI never has
    to (and never gets to) compute what will be deducted."""
    emp = _resolve_subject(db, principal, payload.employee_id)
    ltype = db.get(LeaveType, payload.leave_type_id)
    if not ltype:
        raise HTTPException(status_code=404, detail="Leave type not found")

    days = svc.count_leave_days(db, emp, ltype, payload.start_date, payload.end_date,
                                payload.is_half_day)
    holidays = sorted(svc.holiday_dates(db, emp.office_id, payload.start_date, payload.end_date))
    weekend = set(svc.weekend_days(db, emp.org_id))
    weekend_count = sum(
        1 for i in range((payload.end_date - payload.start_date).days + 1)
        if (payload.start_date + timedelta(days=i)).weekday() in weekend
    )

    bal = svc.get_balance(db, emp.id, ltype.id, payload.start_date.year)
    available = float(bal.balance) if bal else 0.0
    sufficient = (not ltype.is_paid) or Decimal(str(days)) <= (bal.balance if bal else Decimal(0))
    msg = None
    if days == 0:
        msg = "That range contains no working days — pick different dates."
    elif not sufficient:
        msg = f"Only {available} day(s) of {ltype.name} available."

    return LeavePreviewResponse(
        num_days=float(days), working_days=float(days),
        holidays=[f"{d.isoformat()}" for d in holidays],
        weekend_days_excluded=weekend_count,
        balance_available=None if not ltype.is_paid else available,
        balance_after=None if not ltype.is_paid else available - float(days),
        is_paid=ltype.is_paid, sufficient=sufficient, message=msg,
    )


@router.post("/applications", response_model=LeaveApplicationResponse, status_code=201)
def create_application(
    payload: LeaveApplicationCreate, request: Request,
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user),
):
    emp = _resolve_subject(db, principal, payload.employee_id)
    ltype = db.get(LeaveType, payload.leave_type_id)
    if not ltype or not ltype.is_active:
        raise HTTPException(status_code=404, detail="Leave type not found")

    svc.assert_within_application_window(db, principal, emp.org_id, payload.start_date)

    days = svc.count_leave_days(db, emp, ltype, payload.start_date, payload.end_date,
                                payload.is_half_day)
    if days <= 0:
        raise HTTPException(status_code=422,
                            detail="The selected range has no working days (weekend/holiday only)")

    clash = svc.find_overlap(db, emp.id, payload.start_date, payload.end_date)
    if clash:
        raise HTTPException(
            status_code=409,
            detail=f"Overlaps an existing {clash.status.lower()} request "
                   f"({clash.start_date} to {clash.end_date})",
        )

    # Lock the balance row so two concurrent applications cannot both pass the
    # sufficiency check against the same days (Postgres; no-op on SQLite).
    # ensure_balance grants the standard entitlement if this leave year has not
    # been allocated yet, so applying for next year's leave works.
    bal = svc.ensure_balance(db, emp, ltype, payload.start_date.year, lock=True)
    svc.check_sufficient(bal, ltype, days)

    auto_approve = not ltype.requires_approval
    app = LeaveApplication(
        employee_id=emp.id, leave_type_id=ltype.id,
        start_date=payload.start_date, end_date=payload.end_date,
        num_days=days, reason=payload.reason, is_half_day=payload.is_half_day,
        status="Approved" if auto_approve else "Pending",
        applied_by_user_id=principal.id,
    )
    if auto_approve:
        app.approved_at = datetime.now()
        if bal:
            svc.settle_approved(bal, days)
    elif bal:
        svc.reserve(bal, days)

    db.add(app)
    db.flush()
    log_action(db, principal, "create", "leave_application", app.id,
               after={"employee_id": emp.id, "type": ltype.code, "days": str(days),
                      "status": app.status}, request=request)
    db.commit()
    db.refresh(app)
    return _out(app, emp)


@router.patch("/applications/{app_id}/approve", response_model=LeaveApplicationResponse)
def approve_application(
    app_id: int, request: Request, payload: LeaveApproveRequest = LeaveApproveRequest(),
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user),
):
    app = _visible_application(db, app_id, principal)
    svc.assert_can_decide(db, principal, app)
    if app.status != "Pending":
        raise HTTPException(status_code=400,
                            detail=f"Only pending requests can be approved (this one is {app.status})")

    bal = _balance_for(db, app, lock=True)
    if bal:
        svc.settle_approved(bal, svc._dec(app.num_days))
    app.status = "Approved"
    app.approved_by_id = principal.employee_id
    app.approved_at = datetime.now()
    log_action(db, principal, "update", "leave_application", app.id,
               before={"status": "Pending"}, after={"status": "Approved"}, request=request)
    db.commit()
    db.refresh(app)
    return _out(app)


@router.patch("/applications/{app_id}/reject", response_model=LeaveApplicationResponse)
def reject_application(
    app_id: int, payload: LeaveRejectRequest, request: Request,
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user),
):
    app = _visible_application(db, app_id, principal)
    svc.assert_can_decide(db, principal, app)
    if app.status != "Pending":
        raise HTTPException(status_code=400,
                            detail=f"Only pending requests can be rejected (this one is {app.status})")

    bal = _balance_for(db, app, lock=True)
    if bal:
        svc.release_pending(bal, svc._dec(app.num_days))  # reserved days go back
    app.status = "Rejected"
    app.rejection_reason = payload.rejection_reason
    app.approved_by_id = principal.employee_id
    app.approved_at = datetime.now()
    log_action(db, principal, "update", "leave_application", app.id,
               before={"status": "Pending"}, after={"status": "Rejected"}, request=request)
    db.commit()
    db.refresh(app)
    return _out(app)


@router.patch("/applications/{app_id}/cancel", response_model=LeaveApplicationResponse)
def cancel_application(
    app_id: int, request: Request, payload: LeaveCancelRequest = LeaveCancelRequest(),
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user),
):
    """The applicant may withdraw their own request; HR may cancel anyone's.
    Cancelling returns the days to the balance."""
    app = _visible_application(db, app_id, principal)
    if app.employee_id != principal.employee_id and not principal.has_role("hr"):
        raise HTTPException(status_code=403, detail="Only the applicant or HR can cancel this request")
    if app.status not in ("Pending", "Approved"):
        raise HTTPException(status_code=400,
                            detail=f"A {app.status.lower()} request cannot be cancelled")

    bal = _balance_for(db, app, lock=True)
    if bal:
        days = svc._dec(app.num_days)
        if app.status == "Pending":
            svc.release_pending(bal, days)
        else:
            svc.release_used(bal, days)
    before = app.status
    app.status = "Cancelled"
    app.cancelled_at = datetime.now()
    app.cancellation_reason = payload.cancellation_reason
    log_action(db, principal, "update", "leave_application", app.id,
               before={"status": before}, after={"status": "Cancelled"}, request=request)
    db.commit()
    db.refresh(app)
    return _out(app)


# ── holiday calendar ─────────────────────────────────────────────────────────

@router.get("/holidays", response_model=List[HolidayResponse])
def list_holidays(
    year: Optional[int] = None, office_id: Optional[int] = None,
    db: Session = Depends(get_db), principal: Principal = Depends(get_current_user),
):
    """Everyone may read the calendar (they need it to plan leave). An employee
    sees org-wide holidays plus their own office's."""
    q = db.query(Holiday).options(joinedload(Holiday.office))
    if year:
        q = q.filter(Holiday.holiday_date >= date(year, 1, 1),
                     Holiday.holiday_date <= date(year, 12, 31))
    if office_id:
        q = q.filter(or_(Holiday.office_id.is_(None), Holiday.office_id == office_id))
    elif not principal.has_role("hr", "payroll_admin", "facilities"):
        emp = db.get(Employee, principal.employee_id) if principal.employee_id else None
        if emp:
            q = q.filter(or_(Holiday.office_id.is_(None), Holiday.office_id == emp.office_id))
    else:
        q = apply_office_scope(q, principal, Holiday.office_id)

    return [
        HolidayResponse(
            id=h.id, holiday_date=h.holiday_date, name=h.name, office_id=h.office_id,
            office_name=h.office.name if h.office else None, is_optional=h.is_optional,
        )
        for h in q.order_by(Holiday.holiday_date).all()
    ]


@router.post("/holidays", response_model=HolidayResponse, status_code=201)
def create_holiday(
    payload: HolidayCreate, request: Request, db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("hr")),
):
    if payload.office_id is not None:
        office = db.get(Office, payload.office_id)
        if not office:
            raise HTTPException(status_code=404, detail="Office not found")
        if principal.office_scoped and payload.office_id not in principal.scope_office_ids:
            raise HTTPException(status_code=403, detail="You cannot manage holidays for that office")
    elif principal.office_scoped:
        raise HTTPException(status_code=403,
                            detail="Only org-wide HR can add a holiday for all offices")

    exists = db.query(Holiday).filter(
        Holiday.holiday_date == payload.holiday_date,
        Holiday.name == payload.name,
        Holiday.office_id.is_(None) if payload.office_id is None
        else Holiday.office_id == payload.office_id,
    ).first()
    if exists:
        raise HTTPException(status_code=409, detail="That holiday already exists for this scope")

    h = Holiday(**payload.model_dump())
    db.add(h)
    db.flush()
    log_action(db, principal, "create", "holiday", h.id,
               after={"date": str(h.holiday_date), "name": h.name, "office_id": h.office_id},
               request=request)
    db.commit()
    db.refresh(h)
    return HolidayResponse(
        id=h.id, holiday_date=h.holiday_date, name=h.name, office_id=h.office_id,
        office_name=h.office.name if h.office else None, is_optional=h.is_optional,
    )


@router.delete("/holidays/{holiday_id}", status_code=204)
def delete_holiday(
    holiday_id: int, request: Request, db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("hr")),
):
    h = db.get(Holiday, holiday_id)
    if not h:
        raise HTTPException(status_code=404, detail="Holiday not found")
    if principal.office_scoped and h.office_id not in principal.scope_office_ids:
        raise HTTPException(status_code=403, detail="You cannot manage holidays for that office")
    log_action(db, principal, "delete", "holiday", h.id,
               before={"date": str(h.holiday_date), "name": h.name}, request=request)
    db.delete(h)
    db.commit()
