"""
Facilities / Admin workspace — maintenance tickets, asset register, vendors &
AMCs, premises. Gated to the `facilities` role (admin passes too).
"""

from datetime import date, datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.audit import log_action
from api.auth import Principal, apply_office_scope, get_current_user, require_roles
from api.database import get_db
from api.models import (
    Asset, AssetAssignment, Employee, MaintenanceTicket, Office, Vendor,
)

router = APIRouter(
    prefix="/facilities",
    tags=["facilities"],
    dependencies=[Depends(require_roles("facilities"))],
)

OPEN_STATUSES = ["New", "Assigned", "In Progress"]
TICKET_FLOW = ["New", "Assigned", "In Progress", "Resolved", "Closed"]


# ── Dashboard ────────────────────────────────────────────────────────────────

@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db),
              principal: Principal = Depends(get_current_user)):
    today = date.today()
    tickets = apply_office_scope(db.query(MaintenanceTicket), principal, MaintenanceTicket.office_id).all()
    open_tickets = [t for t in tickets if t.status in OPEN_STATUSES]
    overdue = [t for t in open_tickets if t.due_date and t.due_date < today]

    def count_by(attr_values, items):
        return [{"label": v, "value": sum(1 for i in items if getattr(i, attr_values) == v)} for v in set(getattr(i, attr_values) for i in items)]

    priority_order = ["Urgent", "High", "Medium", "Low"]
    by_priority = [{"label": p, "value": sum(1 for t in open_tickets if t.priority == p)} for p in priority_order]

    assets = db.query(Asset).all()
    status_order = ["Available", "Assigned", "Repair", "Retired"]
    assets_by_status = [{"label": s, "value": sum(1 for a in assets if a.status == s)} for s in status_order]

    amc_soon = (
        db.query(Vendor)
        .filter(Vendor.amc_end.isnot(None), Vendor.amc_end <= today + timedelta(days=30),
                Vendor.amc_end >= today, Vendor.is_active.is_(True))
        .order_by(Vendor.amc_end).all()
    )

    return {
        "open_tickets": len(open_tickets),
        "overdue_tickets": len(overdue),
        "tickets_by_priority": by_priority,
        "assets_total": len(assets),
        "assets_by_status": assets_by_status,
        "amc_expiring": [
            {"vendor": v.name, "category": v.category, "amc_end": v.amc_end.isoformat()}
            for v in amc_soon
        ],
    }


# ── Assets ───────────────────────────────────────────────────────────────────

class AssetOut(BaseModel):
    id: int
    asset_code: str
    asset_type: str
    brand: Optional[str]
    model: Optional[str]
    serial_number: Optional[str]
    status: str
    warranty_till: Optional[date]
    assigned_to: Optional[str] = None
    assigned_emp_id: Optional[int] = None


class AssetCreate(BaseModel):
    asset_type: str
    brand: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    warranty_till: Optional[date] = None


def _asset_out(a: Asset) -> AssetOut:
    cur = a.current_assignment
    who = cur.employee if cur else None
    return AssetOut(
        id=a.id, asset_code=a.asset_code, asset_type=a.asset_type, brand=a.brand,
        model=a.model, serial_number=a.serial_number, status=a.status,
        warranty_till=a.warranty_till,
        assigned_to=f"{who.first_name} {who.last_name}" if who else None,
        assigned_emp_id=who.id if who else None,
    )


@router.get("/assets", response_model=List[AssetOut])
def list_assets(
    status: Optional[str] = None, asset_type: Optional[str] = None,
    q: Optional[str] = None, limit: int = 200, db: Session = Depends(get_db),
):
    query = db.query(Asset)
    if status:
        query = query.filter(Asset.status == status)
    if asset_type:
        query = query.filter(Asset.asset_type == asset_type)
    if q:
        term = f"%{q}%"
        query = query.filter(Asset.asset_code.ilike(term) | Asset.serial_number.ilike(term))
    return [_asset_out(a) for a in query.order_by(Asset.asset_code).limit(limit).all()]


@router.post("/assets", response_model=AssetOut, status_code=201)
def create_asset(payload: AssetCreate, request: Request, db: Session = Depends(get_db),
                 principal: Principal = Depends(get_current_user)):
    n = db.query(func.count(Asset.id)).scalar() or 0
    asset = Asset(asset_code=f"ASST{n + 1:04d}", status="Available", **payload.model_dump())
    db.add(asset)
    db.flush()
    log_action(db, principal, "create", "asset", asset.id, after={"code": asset.asset_code}, request=request)
    db.commit()
    db.refresh(asset)
    return _asset_out(asset)


@router.get("/assets/{asset_id}")
def asset_detail(asset_id: int, db: Session = Depends(get_db)):
    a = db.get(Asset, asset_id)
    if not a:
        raise HTTPException(status_code=404, detail="Asset not found")
    history = []
    for asg in sorted(a.assignments, key=lambda x: x.assigned_date, reverse=True):
        history.append({
            "employee": f"{asg.employee.first_name} {asg.employee.last_name}",
            "emp_code": asg.employee.emp_code,
            "assigned_date": asg.assigned_date.isoformat(),
            "returned_date": asg.returned_date.isoformat() if asg.returned_date else None,
        })
    return {**_asset_out(a).model_dump(), "history": history}


class AssignRequest(BaseModel):
    employee_id: int


@router.post("/assets/{asset_id}/assign", response_model=AssetOut)
def assign_asset(asset_id: int, payload: AssignRequest, request: Request,
                 db: Session = Depends(get_db), principal: Principal = Depends(get_current_user)):
    a = db.get(Asset, asset_id)
    if not a:
        raise HTTPException(status_code=404, detail="Asset not found")
    if a.status == "Assigned":
        raise HTTPException(status_code=400, detail="Asset is already assigned — return it first")
    if not db.get(Employee, payload.employee_id):
        raise HTTPException(status_code=404, detail="Employee not found")
    db.add(AssetAssignment(asset_id=a.id, employee_id=payload.employee_id, assigned_date=date.today()))
    a.status = "Assigned"
    log_action(db, principal, "update", "asset", a.id,
               after={"action": "assign", "employee_id": payload.employee_id}, request=request)
    db.commit()
    db.refresh(a)
    return _asset_out(a)


@router.post("/assets/{asset_id}/return", response_model=AssetOut)
def return_asset(asset_id: int, request: Request, db: Session = Depends(get_db),
                 principal: Principal = Depends(get_current_user)):
    a = db.get(Asset, asset_id)
    if not a:
        raise HTTPException(status_code=404, detail="Asset not found")
    cur = a.current_assignment
    if not cur:
        raise HTTPException(status_code=400, detail="Asset is not currently assigned")
    cur.returned_date = date.today()
    a.status = "Available"
    log_action(db, principal, "update", "asset", a.id, after={"action": "return"}, request=request)
    db.commit()
    db.refresh(a)
    return _asset_out(a)


# ── Vendors & AMCs ───────────────────────────────────────────────────────────

class VendorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    category: str
    contact_person: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    amc_start: Optional[date]
    amc_end: Optional[date]
    amc_value: Optional[float]
    is_active: bool


class VendorCreate(BaseModel):
    name: str
    category: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    amc_start: Optional[date] = None
    amc_end: Optional[date] = None
    amc_value: Optional[float] = None


@router.get("/vendors", response_model=List[VendorOut])
def list_vendors(db: Session = Depends(get_db)):
    return db.query(Vendor).order_by(Vendor.name).all()


@router.post("/vendors", response_model=VendorOut, status_code=201)
def create_vendor(payload: VendorCreate, request: Request, db: Session = Depends(get_db),
                  principal: Principal = Depends(get_current_user)):
    v = Vendor(**payload.model_dump())
    db.add(v)
    db.flush()
    log_action(db, principal, "create", "vendor", v.id, after={"name": v.name}, request=request)
    db.commit()
    db.refresh(v)
    return v


class RenewRequest(BaseModel):
    amc_end: date
    amc_value: Optional[float] = None


@router.post("/vendors/{vendor_id}/renew", response_model=VendorOut)
def renew_vendor(vendor_id: int, payload: RenewRequest, request: Request,
                 db: Session = Depends(get_db), principal: Principal = Depends(get_current_user)):
    v = db.get(Vendor, vendor_id)
    if not v:
        raise HTTPException(status_code=404, detail="Vendor not found")
    v.amc_start = v.amc_end or date.today()
    v.amc_end = payload.amc_end
    if payload.amc_value is not None:
        v.amc_value = payload.amc_value
    log_action(db, principal, "update", "vendor", v.id, after={"action": "renew", "amc_end": str(payload.amc_end)}, request=request)
    db.commit()
    db.refresh(v)
    return v


# ── Maintenance tickets ──────────────────────────────────────────────────────

class TicketOut(BaseModel):
    id: int
    ticket_code: str
    title: str
    category: str
    priority: str
    status: str
    office_id: int
    office_name: str
    vendor_id: Optional[int]
    vendor_name: Optional[str]
    cost: Optional[float]
    due_date: Optional[date]
    created_at: datetime


class TicketCreate(BaseModel):
    title: str
    description: Optional[str] = None
    category: str
    priority: str = "Medium"
    office_id: int
    due_date: Optional[date] = None


def _ticket_out(t: MaintenanceTicket) -> TicketOut:
    return TicketOut(
        id=t.id, ticket_code=t.ticket_code, title=t.title, category=t.category,
        priority=t.priority, status=t.status, office_id=t.office_id,
        office_name=t.office.name if t.office else "—",
        vendor_id=t.vendor_id, vendor_name=t.vendor.name if t.vendor else None,
        cost=float(t.cost) if t.cost is not None else None,
        due_date=t.due_date, created_at=t.created_at,
    )


@router.get("/maintenance", response_model=List[TicketOut])
def list_tickets(status: Optional[str] = None, office_id: Optional[int] = None,
                 db: Session = Depends(get_db),
                 principal: Principal = Depends(get_current_user)):
    q = apply_office_scope(db.query(MaintenanceTicket), principal, MaintenanceTicket.office_id)
    if status:
        q = q.filter(MaintenanceTicket.status == status)
    if office_id:
        q = q.filter(MaintenanceTicket.office_id == office_id)
    return [_ticket_out(t) for t in q.order_by(MaintenanceTicket.created_at.desc()).all()]


@router.post("/maintenance", response_model=TicketOut, status_code=201)
def create_ticket(payload: TicketCreate, request: Request, db: Session = Depends(get_db),
                  principal: Principal = Depends(get_current_user)):
    if not db.get(Office, payload.office_id):
        raise HTTPException(status_code=404, detail="Office not found")
    if principal.office_scoped and payload.office_id not in principal.scope_office_ids:
        raise HTTPException(status_code=403, detail="You cannot raise tickets for that office")
    n = db.query(func.count(MaintenanceTicket.id)).scalar() or 0
    t = MaintenanceTicket(ticket_code=f"MNT{n + 1:04d}", raised_by_user_id=principal.id, **payload.model_dump())
    db.add(t)
    db.flush()
    log_action(db, principal, "create", "maintenance_ticket", t.id, after={"code": t.ticket_code}, request=request)
    db.commit()
    db.refresh(t)
    return _ticket_out(t)


class TransitionRequest(BaseModel):
    status: str
    vendor_id: Optional[int] = None
    cost: Optional[float] = None


@router.post("/maintenance/{ticket_id}/transition", response_model=TicketOut)
def transition_ticket(ticket_id: int, payload: TransitionRequest, request: Request,
                      db: Session = Depends(get_db), principal: Principal = Depends(get_current_user)):
    t = db.get(MaintenanceTicket, ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if payload.status not in TICKET_FLOW:
        raise HTTPException(status_code=422, detail=f"status must be one of {TICKET_FLOW}")
    before = t.status
    t.status = payload.status
    if payload.vendor_id is not None:
        t.vendor_id = payload.vendor_id
    if payload.cost is not None:
        t.cost = payload.cost
    if payload.status == "Resolved" and not t.resolved_at:
        t.resolved_at = datetime.now()
    log_action(db, principal, "update", "maintenance_ticket", t.id,
               before={"status": before}, after={"status": payload.status}, request=request)
    db.commit()
    db.refresh(t)
    return _ticket_out(t)


# ── Premises & seating ───────────────────────────────────────────────────────

@router.get("/premises")
def premises(db: Session = Depends(get_db),
             principal: Principal = Depends(get_current_user)):
    offices = apply_office_scope(
        db.query(Office).filter(Office.is_active.is_(True)), principal, Office.id).all()
    out = []
    for o in offices:
        headcount = db.query(func.count(Employee.id)).filter(
            Employee.office_id == o.id,
            Employee.employment_status.in_(["Active", "Probation", "On-Leave"]),
        ).scalar() or 0
        capacity = max(headcount + 10, int(headcount * 1.15) + 5)  # nominal seating capacity
        out.append({
            "office_id": o.id, "name": o.name, "city": o.city,
            "headcount": headcount, "capacity": capacity,
            "utilization": round(headcount / capacity * 100) if capacity else 0,
        })
    return sorted(out, key=lambda x: x["headcount"], reverse=True)
