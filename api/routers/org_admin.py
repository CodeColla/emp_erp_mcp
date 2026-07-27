"""
Organization administration — user/role/scope management and org profile.
Super-admin only. All operations are confined to the caller's active org.
"""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from api.audit import log_action
from api.auth import Principal, hash_password, require_roles
from api.database import get_db
from api.models import ROLES, Organization, OrgMembership, User

router = APIRouter(prefix="/org", tags=["org-admin"])

ASSIGNABLE_ROLES = [r for r in ROLES if r != "admin"]  # legacy alias hidden from UI


# ── Users & memberships ──────────────────────────────────────────────────────

class MemberOut(BaseModel):
    user_id: int
    email: str
    roles: List[str]
    is_org_wide: bool
    scope_office_ids: List[int]
    is_active: bool
    last_login: Optional[datetime]


class MemberCreate(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=8)
    roles: List[str]
    is_org_wide: bool = True
    scope_office_ids: List[int] = []


class MemberUpdate(BaseModel):
    roles: Optional[List[str]] = None
    is_org_wide: Optional[bool] = None
    scope_office_ids: Optional[List[int]] = None
    is_active: Optional[bool] = None


def _validate_roles(roles: List[str]) -> None:
    bad = [r for r in roles if r not in ASSIGNABLE_ROLES]
    if bad or not roles:
        raise HTTPException(status_code=422, detail=f"roles must be a non-empty subset of {ASSIGNABLE_ROLES}")


@router.get("/members", response_model=List[MemberOut])
def list_members(db: Session = Depends(get_db), principal: Principal = Depends(require_roles("super_admin"))):
    rows = (
        db.query(OrgMembership, User)
        .join(User, OrgMembership.user_id == User.id)
        .filter(OrgMembership.org_id == principal.org_id)
        .order_by(User.email)
        .all()
    )
    return [
        MemberOut(
            user_id=u.id, email=u.email, roles=m.roles or [], is_org_wide=m.is_org_wide,
            scope_office_ids=m.scope_office_ids or [], is_active=(m.is_active and u.is_active),
            last_login=u.last_login,
        )
        for m, u in rows
    ]


@router.post("/members", response_model=MemberOut, status_code=201)
def add_member(payload: MemberCreate, request: Request, db: Session = Depends(get_db),
               principal: Principal = Depends(require_roles("super_admin"))):
    _validate_roles(payload.roles)
    user = db.query(User).filter(User.email == payload.email).first()
    if not user:
        user = User(email=payload.email, password_hash=hash_password(payload.password),
                    role=payload.roles[0], roles=payload.roles)
        db.add(user)
        db.flush()
    if db.query(OrgMembership).filter_by(user_id=user.id, org_id=principal.org_id).first():
        raise HTTPException(status_code=409, detail="This user is already a member of the organization")
    m = OrgMembership(
        user_id=user.id, org_id=principal.org_id, roles=payload.roles,
        is_org_wide=payload.is_org_wide,
        scope_office_ids=[] if payload.is_org_wide else payload.scope_office_ids,
    )
    db.add(m)
    log_action(db, principal, "create", "org_member", user.id,
               after={"email": user.email, "roles": payload.roles}, request=request)
    db.commit()
    return MemberOut(user_id=user.id, email=user.email, roles=m.roles, is_org_wide=m.is_org_wide,
                     scope_office_ids=m.scope_office_ids, is_active=True, last_login=user.last_login)


@router.patch("/members/{user_id}", response_model=MemberOut)
def update_member(user_id: int, payload: MemberUpdate, request: Request, db: Session = Depends(get_db),
                  principal: Principal = Depends(require_roles("super_admin"))):
    m = db.query(OrgMembership).filter_by(user_id=user_id, org_id=principal.org_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Member not found")
    if user_id == principal.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own membership")
    data = payload.model_dump(exclude_unset=True)
    if "roles" in data:
        _validate_roles(data["roles"])
        m.roles = data["roles"]
    if "is_org_wide" in data:
        m.is_org_wide = data["is_org_wide"]
        if m.is_org_wide:
            m.scope_office_ids = []
    if "scope_office_ids" in data and not m.is_org_wide:
        m.scope_office_ids = data["scope_office_ids"]
    if "is_active" in data:
        m.is_active = data["is_active"]
    u = db.get(User, user_id)
    log_action(db, principal, "update", "org_member", user_id, after=data, request=request)
    db.commit()
    return MemberOut(user_id=u.id, email=u.email, roles=m.roles, is_org_wide=m.is_org_wide,
                     scope_office_ids=m.scope_office_ids, is_active=(m.is_active and u.is_active),
                     last_login=u.last_login)


# ── Organization profile ─────────────────────────────────────────────────────

class OrgOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    legal_name: Optional[str]
    gstin: Optional[str]
    pan: Optional[str]
    cin: Optional[str]
    address: Optional[str]
    city: Optional[str]
    state: Optional[str]
    pincode: Optional[str]


class OrgUpdate(BaseModel):
    name: Optional[str] = None
    legal_name: Optional[str] = None
    gstin: Optional[str] = None
    pan: Optional[str] = None
    cin: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None


@router.get("/profile", response_model=OrgOut)
def get_profile(db: Session = Depends(get_db), principal: Principal = Depends(require_roles("hr", "payroll_admin", "facilities"))):
    org = db.get(Organization, principal.org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org


@router.put("/profile", response_model=OrgOut)
def update_profile(payload: OrgUpdate, request: Request, db: Session = Depends(get_db),
                   principal: Principal = Depends(require_roles("super_admin"))):
    org = db.get(Organization, principal.org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(org, k, v)
    log_action(db, principal, "update", "organization", org.id, request=request)
    db.commit()
    db.refresh(org)
    return org


# ── Settings (per organization) ──────────────────────────────────────────────

class SettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    currency: str
    timezone: str
    fiscal_year_start_month: int
    mask_pii_by_default: bool
    require_2fa: bool
    audit_retention_years: int
    doc_expiry_alert_days: int


class SettingsUpdate(BaseModel):
    currency: Optional[str] = None
    timezone: Optional[str] = None
    fiscal_year_start_month: Optional[int] = Field(default=None, ge=1, le=12)
    mask_pii_by_default: Optional[bool] = None
    require_2fa: Optional[bool] = None
    audit_retention_years: Optional[int] = Field(default=None, ge=1, le=25)
    doc_expiry_alert_days: Optional[int] = Field(default=None, ge=1, le=365)


@router.get("/settings", response_model=SettingsOut)
def get_settings(db: Session = Depends(get_db),
                 principal: Principal = Depends(require_roles("hr", "payroll_admin", "facilities"))):
    org = db.get(Organization, principal.org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org


@router.put("/settings", response_model=SettingsOut)
def update_settings(payload: SettingsUpdate, request: Request, db: Session = Depends(get_db),
                    principal: Principal = Depends(require_roles("super_admin"))):
    org = db.get(Organization, principal.org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    changes = payload.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(org, k, v)
    log_action(db, principal, "update", "org_settings", org.id, after=changes, request=request)
    db.commit()
    db.refresh(org)
    return org
