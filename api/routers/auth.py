from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from api.audit import log_action
from api.auth import (
    Principal, create_access_token, get_current_user, require_roles, verify_password,
)
from api.database import get_db
from api.models import AuditLog, User

router = APIRouter(prefix="/auth", tags=["auth"])


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str
    role: str
    roles: List[str]
    employee_id: Optional[int] = None


class MeResponse(BaseModel):
    id: Optional[int]
    email: str
    role: str
    roles: List[str]
    employee_id: Optional[int]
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


@router.post("/login", response_model=TokenResponse)
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == form.username).first()
    if not user or not verify_password(form.password, user.password_hash):
        log_action(
            db, None, "login_failed", "user", form.username, request=request, commit=True,
        )
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    user.last_login = datetime.now(timezone.utc)
    roles = user.role_list
    principal = Principal(
        id=user.id, email=user.email, role=roles[0],
        employee_id=user.employee_id, roles=roles,
    )
    log_action(db, principal, "login", "user", user.id, request=request)
    db.commit()

    return TokenResponse(
        access_token=create_access_token(user),
        email=user.email,
        role=roles[0],
        roles=roles,
        employee_id=user.employee_id,
    )


@router.get("/me", response_model=MeResponse)
def me(principal: Principal = Depends(get_current_user)):
    return MeResponse(
        id=principal.id,
        email=principal.email,
        role=principal.role,
        roles=principal.roles,
        employee_id=principal.employee_id,
        is_service=principal.is_service,
    )


@router.get("/audit-logs", response_model=List[AuditLogOut])
def audit_logs(
    entity_type: Optional[str] = None,
    action: Optional[str] = None,
    limit: int = Query(100, le=1000),
    offset: int = 0,
    db: Session = Depends(get_db),
    _: Principal = Depends(require_roles("admin")),
):
    q = db.query(AuditLog)
    if entity_type:
        q = q.filter(AuditLog.entity_type == entity_type)
    if action:
        q = q.filter(AuditLog.action == action)
    return q.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit).all()
