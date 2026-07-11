"""
Authentication & role-based access control.

Design (locked in the Phase-0 plan):
  - Hand-rolled JWT — internal single-tenant tool; no self-registration, no
    OAuth dance. Swappable for Google Workspace OIDC later without touching
    routers (same Principal contract).
  - Roles: admin | hr | payroll_admin | employee. "admin" passes every role
    check. Manager rights are DERIVED from Employee.manager_id (Phase 2), not
    a role.
  - Service tokens (for the MCP server) are JWTs with sub="service:<name>" and
    no DB row; they carry a role like any user.

CLI (run from repo root with the api venv):
  python -m api.auth create-user --email hr@corp.in --password s3cret --role hr [--emp-code EMP0001]
  python -m api.auth mint-service-token --name mcp --role hr --days 365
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
from api.database import get_db
from api.models import ROLES, Employee, User

_hasher = PasswordHasher()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


# ─────────────────────────────────────────────────────────────────────────────
# Passwords & tokens
# ─────────────────────────────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return _hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, plain)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    roles = user.role_list
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": roles[0],  # primary, for back-compat
        "roles": roles,
        "employee_id": user.employee_id,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(hours=settings.jwt_expiry_hours),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_service_token(name: str, role: str, days: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": f"service:{name}",
        "email": f"{name}@service.local",
        "role": role,
        "roles": [role],
        "employee_id": None,
        "type": "service",
        "iat": now,
        "exp": now + timedelta(days=days),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


# ─────────────────────────────────────────────────────────────────────────────
# Request principal & dependencies
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Principal:
    """The authenticated caller — a human user or a service account."""

    id: Optional[int]  # users.id; None for service tokens
    email: str
    role: str  # primary role (roles[0]) — kept for display/back-compat
    employee_id: Optional[int]
    is_service: bool = False
    roles: List[str] = field(default_factory=list)

    def __post_init__(self):
        if not self.roles:
            self.roles = [self.role]

    def has_role(self, *roles: str) -> bool:
        return "admin" in self.roles or any(r in self.roles for r in roles)


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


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

    sub = str(claims.get("sub", ""))
    if sub.startswith("service:"):
        roles = claims.get("roles") or [claims.get("role", "employee")]
        return Principal(
            id=None,
            email=claims.get("email", sub),
            role=roles[0],
            employee_id=None,
            is_service=True,
            roles=roles,
        )

    # Human tokens are re-checked against the DB so deactivation/role changes
    # take effect immediately, not at token expiry.
    user = db.get(User, int(sub)) if sub.isdigit() else None
    if not user or not user.is_active:
        raise _unauthorized("Account is disabled or missing")
    roles = user.role_list
    return Principal(
        id=user.id, email=user.email, role=roles[0],
        employee_id=user.employee_id, roles=roles,
    )


def require_roles(*roles: str):
    """Dependency factory: 403 unless the caller has one of `roles` (admin
    always passes)."""

    def _check(principal: Principal = Depends(get_current_user)) -> Principal:
        if not principal.has_role(*roles):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return principal

    return _check


def ensure_self_or_roles(principal: Principal, employee_id: int, *roles: str) -> None:
    """In-endpoint guard: allow if the caller IS this employee, or holds a role.
    (Self-service endpoints — used from Phase 1 onward.)"""
    if principal.employee_id == employee_id or principal.has_role(*roles):
        return
    raise HTTPException(status_code=403, detail="Insufficient permissions")


# ─────────────────────────────────────────────────────────────────────────────
# CLI — user management & service tokens
# ─────────────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse
    import getpass

    from api.database import SessionLocal

    parser = argparse.ArgumentParser(prog="python -m api.auth")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_user = sub.add_parser("create-user", help="Create a login account")
    p_user.add_argument("--email", required=True)
    p_user.add_argument("--password", help="Omit to be prompted securely")
    p_user.add_argument("--role", choices=ROLES, help="Single role (shorthand for --roles X)")
    p_user.add_argument("--roles", help="Comma-separated roles, e.g. hr,facilities")
    p_user.add_argument("--emp-code", help="Link to an employee by emp_code (e.g. EMP0042)")

    p_svc = sub.add_parser("mint-service-token", help="Long-lived JWT for services (MCP)")
    p_svc.add_argument("--name", required=True)
    p_svc.add_argument("--role", choices=ROLES, default="hr")
    p_svc.add_argument("--days", type=int, default=365)

    args = parser.parse_args()

    if args.cmd == "create-user":
        roles = ([r.strip() for r in args.roles.split(",") if r.strip()]
                 if args.roles else [args.role or "employee"])
        bad = [r for r in roles if r not in ROLES]
        if bad:
            raise SystemExit(f"Unknown role(s) {bad}; valid: {list(ROLES)}")
        password = args.password or getpass.getpass("Password: ")
        if len(password) < 8:
            raise SystemExit("Password must be at least 8 characters")
        db = SessionLocal()
        try:
            if db.query(User).filter(User.email == args.email).first():
                raise SystemExit(f"User {args.email} already exists")
            employee_id = None
            if args.emp_code:
                emp = db.query(Employee).filter(Employee.emp_code == args.emp_code).first()
                if not emp:
                    raise SystemExit(f"No employee with emp_code {args.emp_code}")
                employee_id = emp.id
            user = User(
                email=args.email,
                password_hash=hash_password(password),
                role=roles[0],
                roles=roles,
                employee_id=employee_id,
            )
            db.add(user)
            db.commit()
            print(f"Created user {args.email} (roles={roles}, employee_id={employee_id})")
        finally:
            db.close()

    elif args.cmd == "mint-service-token":
        token = create_service_token(args.name, args.role, args.days)
        print(token)


if __name__ == "__main__":
    _cli()
