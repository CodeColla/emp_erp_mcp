from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from api.audit import log_action
from api.auth import (
    Principal, create_access_token, get_current_user, hash_password,
    require_roles, verify_password,
)
from api.database import get_db
from api.models import AuditLog, Organization, OrgMembership, User

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Schemas ──────────────────────────────────────────────────────────────────

class OrgSummary(BaseModel):
    id: int
    name: str
    roles: List[str]


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str
    org_id: Optional[int]
    org_name: Optional[str]
    role: str
    roles: List[str]
    employee_id: Optional[int] = None
    organizations: List[OrgSummary] = []


class OrgCreate(BaseModel):
    name: str = Field(min_length=2)
    legal_name: Optional[str] = None
    gstin: Optional[str] = None
    pan: Optional[str] = None
    cin: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None


class SignupRequest(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=8)
    organization: OrgCreate


class SwitchOrgRequest(BaseModel):
    org_id: int


class MeResponse(BaseModel):
    id: Optional[int]
    email: str
    org_id: Optional[int]
    org_name: Optional[str]
    role: str
    roles: List[str]
    employee_id: Optional[int]
    is_org_wide: bool
    scope_office_ids: List[int]
    organizations: List[OrgSummary]
    is_service: bool


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    actor_email: Optional[str]
    action: str
    entity_type: str
    entity_id: Optional[str]
    before: Optional[dict]
    after: Optional[dict]
    ip_address: Optional[str]
    created_at: datetime


# ── Helpers ──────────────────────────────────────────────────────────────────

def _orgs_for(db: Session, user_id: int) -> List[OrgSummary]:
    rows = (
        db.query(OrgMembership, Organization)
        .join(Organization, OrgMembership.org_id == Organization.id)
        .filter(OrgMembership.user_id == user_id, OrgMembership.is_active.is_(True))
        # Stable order: the default active org on login must not vary run to run.
        .order_by(OrgMembership.created_at.asc(), Organization.id.asc())
        .all()
    )
    return [OrgSummary(id=o.id, name=o.name, roles=m.roles or []) for m, o in rows]


def _token_response(db: Session, user: User, org_id: Optional[int]) -> TokenResponse:
    orgs = _orgs_for(db, user.id)
    active = next((o for o in orgs if o.id == org_id), None)
    return TokenResponse(
        access_token=create_access_token(user, org_id),
        email=user.email,
        org_id=org_id,
        org_name=active.name if active else None,
        role=(active.roles[0] if active and active.roles else "employee"),
        roles=(active.roles if active else []),
        employee_id=user.employee_id,
        organizations=orgs,
    )


# ── Public: signup ───────────────────────────────────────────────────────────

@router.post("/signup", response_model=TokenResponse, status_code=201)
def signup(payload: SignupRequest, request: Request, db: Session = Depends(get_db)):
    """Create a new organization and its first Super Admin, in one step."""
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    org = Organization(**payload.organization.model_dump())
    db.add(org)
    db.flush()

    user = User(email=payload.email, password_hash=hash_password(payload.password),
                role="super_admin", roles=["super_admin"])
    db.add(user)
    db.flush()

    db.add(OrgMembership(user_id=user.id, org_id=org.id, roles=["super_admin"], is_org_wide=True))
    db.flush()

    principal = Principal(id=user.id, email=user.email, org_id=org.id, role="super_admin",
                          employee_id=None, roles=["super_admin"])
    log_action(db, principal, "create", "organization", org.id, after={"name": org.name}, request=request)
    log_action(db, principal, "signup", "user", user.id, request=request)
    db.commit()
    return _token_response(db, user, org.id)


# ── Login / me / org switching ───────────────────────────────────────────────

@router.post("/login", response_model=TokenResponse)
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form.username).first()
    if not user or not verify_password(form.password, user.password_hash):
        log_action(db, None, "login_failed", "user", form.username, request=request, commit=True)
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    orgs = _orgs_for(db, user.id)
    active_org = orgs[0].id if orgs else None
    user.last_login = datetime.now(timezone.utc)
    principal = Principal(id=user.id, email=user.email, org_id=active_org,
                          role=(orgs[0].roles[0] if orgs and orgs[0].roles else "employee"),
                          employee_id=user.employee_id, roles=(orgs[0].roles if orgs else []))
    log_action(db, principal, "login", "user", user.id, request=request)
    db.commit()
    return _token_response(db, user, active_org)


@router.post("/switch-org", response_model=TokenResponse)
def switch_org(payload: SwitchOrgRequest, db: Session = Depends(get_db),
               principal: Principal = Depends(get_current_user)):
    membership = (
        db.query(OrgMembership)
        .filter(OrgMembership.user_id == principal.id, OrgMembership.org_id == payload.org_id,
                OrgMembership.is_active.is_(True))
        .first()
    )
    if not membership:
        raise HTTPException(status_code=403, detail="You are not a member of that organization")
    user = db.get(User, principal.id)
    return _token_response(db, user, payload.org_id)


@router.get("/me", response_model=MeResponse)
def me(db: Session = Depends(get_db), principal: Principal = Depends(get_current_user)):
    org = db.get(Organization, principal.org_id) if principal.org_id else None
    return MeResponse(
        id=principal.id, email=principal.email, org_id=principal.org_id,
        org_name=org.name if org else None, role=principal.role, roles=principal.roles,
        employee_id=principal.employee_id, is_org_wide=principal.is_org_wide,
        scope_office_ids=principal.scope_office_ids,
        organizations=_orgs_for(db, principal.id) if principal.id else [],
        is_service=principal.is_service,
    )


@router.get("/audit-logs", response_model=List[AuditLogOut])
def audit_logs(
    entity_type: Optional[str] = None, action: Optional[str] = None,
    limit: int = Query(100, le=1000), offset: int = 0,
    db: Session = Depends(get_db), principal: Principal = Depends(require_roles("super_admin")),
):
    # Org-scoped: only this organization's audit trail.
    q = db.query(AuditLog).filter(AuditLog.org_id == principal.org_id)
    if entity_type:
        q = q.filter(AuditLog.entity_type == entity_type)
    if action:
        q = q.filter(AuditLog.action == action)
    return q.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit).all()
