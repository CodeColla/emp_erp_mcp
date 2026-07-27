"""
Authentication, multi-tenant context & role-based access control.

- Hand-rolled JWT. The token carries the user id AND the active organization.
- A user's roles and data-scope are per-organization (OrgMembership); switching
  org re-issues a token for that org. get_current_user re-reads the membership
  from the DB each request (so role/scope/deactivation changes take effect at
  once) and sets the request's org context (api.database.current_org), which
  drives tenant isolation on every query.
- super_admin (org owner) passes every role check within its org.

CLI (repo root, api venv):
  python -m api.auth create-user --org-id 1 --email hr@x.in --password s3cret --roles hr,facilities
  python -m api.auth mint-service-token --name mcp --org-id 1 --role hr --days 365
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import List, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from api.config import settings
from api.database import get_db, set_current_org
from api.models import ROLES, SUPERUSER_ROLES, Employee, OrgMembership, User

_hasher = PasswordHasher()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


# ── Passwords & tokens ───────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return _hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, plain)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def _encode(payload: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {**payload, "iat": now, "exp": now + timedelta(hours=settings.jwt_expiry_hours)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user: User, org_id: Optional[int]) -> str:
    return _encode({"sub": str(user.id), "email": user.email, "org_id": org_id, "type": "access"})


def create_service_token(name: str, role: str, org_id: int, days: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": f"service:{name}", "email": f"{name}@service.local", "org_id": org_id,
         "roles": [role], "type": "service", "iat": now, "exp": now + timedelta(days=days)},
        settings.jwt_secret, algorithm=settings.jwt_algorithm,
    )


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


# ── Principal & dependencies ─────────────────────────────────────────────────

@dataclass
class Principal:
    id: Optional[int]
    email: str
    org_id: Optional[int]        # active organization
    role: str                    # primary role in the active org (roles[0])
    employee_id: Optional[int]
    roles: List[str] = field(default_factory=list)
    is_org_wide: bool = True
    scope_office_ids: List[int] = field(default_factory=list)
    is_service: bool = False

    def has_role(self, *roles: str) -> bool:
        if any(r in self.roles for r in SUPERUSER_ROLES):
            return True
        return any(r in self.roles for r in roles)

    @property
    def office_scoped(self) -> bool:
        """True if this caller is limited to specific offices (superusers never are)."""
        if self.has_role(*SUPERUSER_ROLES):
            return False
        return not self.is_org_wide


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail,
                         headers={"WWW-Authenticate": "Bearer"})


def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Principal:
    if not token:
        raise _unauthorized()
    try:
        claims = decode_token(token)
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Token expired")
    except jwt.InvalidTokenError:
        raise _unauthorized("Invalid token")

    org_id = claims.get("org_id")
    sub = str(claims.get("sub", ""))

    if sub.startswith("service:"):
        set_current_org(org_id)
        roles = claims.get("roles") or ["employee"]
        return Principal(id=None, email=claims.get("email", sub), org_id=org_id,
                         role=roles[0], employee_id=None, roles=roles, is_service=True)

    user = db.get(User, int(sub)) if sub.isdigit() else None
    if not user or not user.is_active:
        raise _unauthorized("Account is disabled or missing")

    membership = None
    if org_id is not None:
        membership = (
            db.query(OrgMembership)
            .filter(OrgMembership.user_id == user.id, OrgMembership.org_id == org_id,
                    OrgMembership.is_active.is_(True))
            .first()
        )
        if not membership:
            raise _unauthorized("No access to this organization")

    # Set tenant context BEFORE the endpoint body runs any query.
    set_current_org(org_id)

    roles = (membership.roles if membership and membership.roles else ["employee"])
    return Principal(
        id=user.id, email=user.email, org_id=org_id, role=roles[0],
        employee_id=user.employee_id, roles=roles,
        is_org_wide=membership.is_org_wide if membership else True,
        scope_office_ids=list(membership.scope_office_ids) if membership else [],
    )


def require_roles(*roles: str):
    def _check(principal: Principal = Depends(get_current_user)) -> Principal:
        if not principal.has_role(*roles):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return principal
    return _check


def ensure_self_or_roles(principal: Principal, employee_id: int, *roles: str) -> None:
    if principal.employee_id == employee_id or principal.has_role(*roles):
        return
    raise HTTPException(status_code=403, detail="Insufficient permissions")


def apply_office_scope(query, principal: Principal, office_id_column):
    """Restrict a query to the caller's scoped offices (no-op for org-wide/superusers)."""
    if principal.office_scoped and principal.scope_office_ids:
        return query.filter(office_id_column.in_(principal.scope_office_ids))
    return query


def scoped_employee_ids(principal: Principal):
    """Subquery of employee ids the caller may see, or None if unrestricted.

    Employee itself is filtered globally (api/models.py), but child tables
    (attendance, leave, documents, payroll…) don't join Employee, so they must
    filter explicitly: `.filter(Model.employee_id.in_(subq))`."""
    if not principal.office_scoped:
        return None
    from sqlalchemy import select
    return select(Employee.id).where(Employee.office_id.in_(principal.scope_office_ids or [-1]))


def apply_employee_scope(query, principal: Principal, employee_id_column):
    """Restrict a child-table query to employees within the caller's offices."""
    subq = scoped_employee_ids(principal)
    return query.filter(employee_id_column.in_(subq)) if subq is not None else query


# ── CLI ──────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse
    import getpass
    from api.database import SessionLocal, org_context
    from api.models import Organization

    parser = argparse.ArgumentParser(prog="python -m api.auth")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("create-user", help="Create a login + org membership")
    p.add_argument("--org-id", type=int, required=True)
    p.add_argument("--email", required=True)
    p.add_argument("--password")
    p.add_argument("--roles", help="Comma-separated, e.g. hr,facilities", default="employee")
    p.add_argument("--emp-code")

    p2 = sub.add_parser("mint-service-token")
    p2.add_argument("--name", required=True)
    p2.add_argument("--org-id", type=int, required=True)
    p2.add_argument("--role", choices=ROLES, default="hr")
    p2.add_argument("--days", type=int, default=365)

    args = parser.parse_args()
    db = SessionLocal()
    try:
        if args.cmd == "create-user":
            roles = [r.strip() for r in args.roles.split(",") if r.strip()]
            bad = [r for r in roles if r not in ROLES]
            if bad:
                raise SystemExit(f"Unknown role(s) {bad}; valid: {list(ROLES)}")
            if not db.get(Organization, args.org_id):
                raise SystemExit(f"No organization {args.org_id}")
            pw = args.password or getpass.getpass("Password: ")
            if len(pw) < 8:
                raise SystemExit("Password must be at least 8 characters")
            user = db.query(User).filter(User.email == args.email).first()
            if not user:
                emp_id = None
                if args.emp_code:
                    with org_context(args.org_id):
                        emp = db.query(Employee).filter(Employee.emp_code == args.emp_code).first()
                    if not emp:
                        raise SystemExit(f"No employee {args.emp_code} in org {args.org_id}")
                    emp_id = emp.id
                user = User(email=args.email, password_hash=hash_password(pw),
                            role=roles[0], roles=roles, employee_id=emp_id)
                db.add(user)
                db.flush()
            if db.query(OrgMembership).filter_by(user_id=user.id, org_id=args.org_id).first():
                raise SystemExit("User already a member of this org")
            db.add(OrgMembership(user_id=user.id, org_id=args.org_id, roles=roles))
            db.commit()
            print(f"User {args.email} → org {args.org_id} roles={roles}")

        elif args.cmd == "mint-service-token":
            print(create_service_token(args.name, args.role, args.org_id, args.days))
    finally:
        db.close()


if __name__ == "__main__":
    _cli()
