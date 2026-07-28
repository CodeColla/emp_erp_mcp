"""
Leave engine — day counting, balance lifecycle, and approver authorization.

Design rules this module enforces (the old router violated all of them):
  • The SERVER computes leave days. A client-supplied count is a forged pay
    deduction, so `num_days` is always recomputed here.
  • Weekends (per-org config) and holidays (per-office) never consume leave,
    unless the leave type counts calendar days (e.g. maternity).
  • Balance is RESERVED at apply (`pending`), SETTLED at approve (`pending` →
    `used`), and RELEASED on reject/cancel — so allocated = used + pending +
    balance holds at every step.
  • Unpaid leave (is_paid=False, e.g. LOP) is never balance-limited; it flows to
    payroll as loss of pay instead.
  • Approval authority comes from the reporting line (any manager above the
    employee) or HR — never from the request body, and never self-approval.

All arithmetic uses Decimal: these columns are Numeric and feed payroll.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Sequence

from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from api.models import (
    Employee, Holiday, LeaveApplication, LeaveBalance, LeaveType, Organization,
)

HALF = Decimal("0.5")
ZERO = Decimal("0")
OPEN_STATUSES = ("Pending", "Approved")
DEFAULT_WEEKEND = [5, 6]  # Sat, Sun


def _dec(value) -> Decimal:
    """Numeric columns come back as Decimal; floats from JSON must not poison the math."""
    return value if isinstance(value, Decimal) else Decimal(str(value or 0))


# ── Calendar ─────────────────────────────────────────────────────────────────

def weekend_days(db: Session, org_id: Optional[int]) -> List[int]:
    org = db.get(Organization, org_id) if org_id else None
    days = list(org.weekend_days) if org and org.weekend_days else DEFAULT_WEEKEND
    return [int(d) for d in days]


def holiday_dates(db: Session, office_id: Optional[int], start: date, end: date) -> set:
    """Mandatory holiday dates applying to this office (org-wide + office-specific).
    Optional/restricted holidays are excluded — they are informational only."""
    q = (
        db.query(Holiday.holiday_date)
        .filter(Holiday.holiday_date >= start, Holiday.holiday_date <= end,
                Holiday.is_optional.is_(False))
        .filter(or_(Holiday.office_id.is_(None), Holiday.office_id == office_id))
    )
    return {row[0] for row in q.all()}


def count_leave_days(
    db: Session, employee: Employee, leave_type: LeaveType,
    start: date, end: date, is_half_day: bool = False,
) -> Decimal:
    """Authoritative leave-day count for a request."""
    if end < start:
        raise HTTPException(status_code=422, detail="end_date cannot be before start_date")

    if is_half_day:
        if start != end:
            raise HTTPException(status_code=422, detail="A half day must start and end on the same date")
        if not leave_type.half_day_allowed:
            raise HTTPException(status_code=422, detail=f"{leave_type.name} cannot be taken as a half day")

    if leave_type.counts_calendar_days:
        # Statutory block leave (maternity) consumes every calendar day.
        return Decimal((end - start).days + 1)

    weekend = set(weekend_days(db, employee.org_id))
    holidays = holiday_dates(db, employee.office_id, start, end)

    days = ZERO
    cursor = start
    while cursor <= end:
        if cursor.weekday() not in weekend and cursor not in holidays:
            days += Decimal(1)
        cursor += timedelta(days=1)

    if is_half_day:
        # The single date must itself be a working day.
        return HALF if days > ZERO else ZERO
    return days


# ── Overlap ──────────────────────────────────────────────────────────────────

def find_overlap(
    db: Session, employee_id: int, start: date, end: date, exclude_id: Optional[int] = None,
) -> Optional[LeaveApplication]:
    """An employee cannot hold two live requests covering the same date."""
    q = (
        db.query(LeaveApplication)
        .filter(LeaveApplication.employee_id == employee_id,
                LeaveApplication.status.in_(OPEN_STATUSES),
                LeaveApplication.start_date <= end,
                LeaveApplication.end_date >= start)
    )
    if exclude_id:
        q = q.filter(LeaveApplication.id != exclude_id)
    return q.first()


# ── Balance lifecycle ────────────────────────────────────────────────────────

def get_balance(
    db: Session, employee_id: int, leave_type_id: int, year: int, lock: bool = False,
) -> Optional[LeaveBalance]:
    q = db.query(LeaveBalance).filter(
        LeaveBalance.employee_id == employee_id,
        LeaveBalance.leave_type_id == leave_type_id,
        LeaveBalance.year == year,
    )
    if lock:
        # Serializes concurrent applications against the same balance on
        # Postgres (no-op on SQLite, which the test suite uses).
        q = q.with_for_update()
    return q.first()


def ensure_balance(
    db: Session, employee: Employee, leave_type: LeaveType, year: int, lock: bool = False,
) -> Optional[LeaveBalance]:
    """Balance row for (employee, type, year), creating it at the type's standard
    entitlement if HR hasn't allocated that year yet — otherwise applying for
    leave in a future leave year would wrongly look like a zero balance.
    Unpaid/zero-entitlement types never get a row."""
    bal = get_balance(db, employee.id, leave_type.id, year, lock=lock)
    if bal is not None or not leave_type.is_paid or leave_type.days_per_year <= 0:
        return bal
    allocated = Decimal(leave_type.days_per_year)
    bal = LeaveBalance(
        employee_id=employee.id, leave_type_id=leave_type.id, year=year,
        allocated=allocated, used=ZERO, pending=ZERO, balance=allocated,
    )
    db.add(bal)
    db.flush()  # org_id is stamped by the tenancy event listener
    return bal


def _recompute_available(bal: LeaveBalance) -> None:
    """balance (available) is always allocated - used - pending."""
    bal.balance = _dec(bal.allocated) - _dec(bal.used) - _dec(bal.pending)


def reserve(bal: LeaveBalance, days: Decimal) -> None:
    bal.pending = _dec(bal.pending) + days
    _recompute_available(bal)


def settle_approved(bal: LeaveBalance, days: Decimal) -> None:
    """pending → used, without changing the total consumed."""
    bal.pending = max(ZERO, _dec(bal.pending) - days)
    bal.used = _dec(bal.used) + days
    _recompute_available(bal)


def release_pending(bal: LeaveBalance, days: Decimal) -> None:
    bal.pending = max(ZERO, _dec(bal.pending) - days)
    _recompute_available(bal)


def release_used(bal: LeaveBalance, days: Decimal) -> None:
    """Cancelling an already-approved leave returns the days to available."""
    bal.used = max(ZERO, _dec(bal.used) - days)
    _recompute_available(bal)


def check_sufficient(bal: Optional[LeaveBalance], leave_type: LeaveType, days: Decimal) -> None:
    """Unpaid leave is unlimited; paid leave must have the days available."""
    if not leave_type.is_paid:
        return
    available = _dec(bal.balance) if bal else ZERO
    if days > available:
        raise HTTPException(
            status_code=422,
            detail=f"Insufficient {leave_type.name} balance: {days} day(s) requested, "
                   f"{available} available",
        )


# ── Authorization ────────────────────────────────────────────────────────────

def manager_chain_ids(db: Session, employee_id: int, max_depth: int = 10) -> List[int]:
    """Employee ids up the reporting line (direct manager first). Depth-capped so
    a cyclic manager_id can never loop forever."""
    chain: List[int] = []
    seen = {employee_id}
    current = db.get(Employee, employee_id)
    while current and current.manager_id and len(chain) < max_depth:
        if current.manager_id in seen:
            break  # data is cyclic — stop rather than spin
        chain.append(current.manager_id)
        seen.add(current.manager_id)
        current = db.get(Employee, current.manager_id)
    return chain


def can_decide(db: Session, principal, application: LeaveApplication) -> bool:
    """HR/super-admin may decide anything. Otherwise the caller must be somewhere
    above the applicant in the reporting line. Nobody may decide their own."""
    if principal.employee_id == application.employee_id:
        return False  # no self-approval, even for HR
    if principal.has_role("hr"):
        return True
    if principal.employee_id is None:
        return False
    return principal.employee_id in manager_chain_ids(db, application.employee_id)


def assert_can_decide(db: Session, principal, application: LeaveApplication) -> None:
    if not can_decide(db, principal, application):
        if principal.employee_id == application.employee_id:
            raise HTTPException(status_code=403, detail="You cannot approve or reject your own leave")
        raise HTTPException(
            status_code=403,
            detail="Only this employee's reporting manager or HR can decide this request",
        )


# ── Windows ──────────────────────────────────────────────────────────────────

def assert_within_application_window(db: Session, principal, org_id: Optional[int], start: date) -> None:
    """Employees cannot back-date beyond the org's limit; HR can correct history."""
    if principal.has_role("hr"):
        return
    org = db.get(Organization, org_id) if org_id else None
    limit = org.leave_backdate_limit_days if org else 30
    if start < date.today() - timedelta(days=limit):
        raise HTTPException(
            status_code=422,
            detail=f"Leave cannot be applied more than {limit} days in the past — ask HR to record it",
        )


# ── Reporting helpers ────────────────────────────────────────────────────────

def approved_unpaid_days(db: Session, employee_ids: Sequence[int], year: int, month: int) -> dict:
    """Approved UNPAID leave days per employee overlapping the given month — the
    bridge from leave into payroll loss-of-pay."""
    if not employee_ids:
        return {}
    first = date(year, month, 1)
    last = date(year + (month == 12), (month % 12) + 1, 1) - timedelta(days=1)

    rows = (
        db.query(LeaveApplication, LeaveType, Employee)
        .join(LeaveType, LeaveApplication.leave_type_id == LeaveType.id)
        .join(Employee, LeaveApplication.employee_id == Employee.id)
        .filter(LeaveApplication.employee_id.in_(employee_ids),
                LeaveApplication.status == "Approved",
                LeaveType.is_paid.is_(False),
                LeaveApplication.start_date <= last,
                LeaveApplication.end_date >= first)
        .all()
    )

    out: dict = {}
    for app, ltype, emp in rows:
        # Only the portion of the leave that falls inside this month counts.
        seg_start = max(app.start_date, first)
        seg_end = min(app.end_date, last)
        days = count_leave_days(db, emp, ltype, seg_start, seg_end,
                                is_half_day=bool(app.is_half_day) and seg_start == seg_end)
        out[emp.id] = _dec(out.get(emp.id, ZERO)) + days
    return out
