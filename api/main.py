from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.auth import decode_token, get_current_user
from api.config import settings
from api.database import Base, engine, set_current_org
from api import models  # noqa: F401 — ensure all models are registered
from api.routers import (
    ai, analytics, attendance, auth, dashboard, departments, designations,
    documents, employees, facilities, leaves, offices, onboarding, org_admin,
    payroll, reports, statutory, teams,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.database_url.startswith("sqlite"):
        # SQLite is used ONLY by the test suite. Postgres schema is managed
        # exclusively by Alembic migrations.
        Base.metadata.create_all(engine)
    if settings.jwt_secret == "dev-only-insecure-secret-change-me":
        print(
            "\n  WARNING: JWT_SECRET is the insecure dev default. "
            "Set a real secret in .env before putting any real data here.\n"
        )
    yield


class TenantContextMiddleware:
    """Raw ASGI middleware: set the request's org context from the bearer token
    BEFORE the route runs. Must be raw ASGI (not BaseHTTPMiddleware) so the
    ContextVar set here propagates into sync endpoints dispatched to the
    threadpool — that propagation drives tenant isolation (api/models.py)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        set_current_org(None)
        headers = dict(scope.get("headers") or [])
        auth = headers.get(b"authorization", b"").decode()
        if auth.lower().startswith("bearer "):
            try:
                set_current_org(decode_token(auth[7:]).get("org_id"))
            except Exception:
                set_current_org(None)
        await self.app(scope, receive, send)


app = FastAPI(
    title="TechCorp ERP API",
    description="Employee Management ERP backend",
    version="1.0.0",
    lifespan=lifespan,
)

# Order matters: CORS added last = outermost. Tenant context runs inside CORS
# but outside routing, in the request's own task.
app.add_middleware(TenantContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Auth router stays open (login must be reachable); everything else is
# default-deny: no valid token, no data. Role checks layer on top inside
# each router.
app.include_router(auth.router, prefix="/api")

_PROTECTED = [
    offices, departments, designations, employees, teams, payroll,
    attendance, leaves, dashboard, reports, analytics, ai, statutory,
    documents, onboarding, facilities, org_admin,
]
for module in _PROTECTED:
    app.include_router(
        module.router, prefix="/api", dependencies=[Depends(get_current_user)]
    )


@app.get("/")
def root():
    return {"status": "ok", "service": "TechCorp ERP API", "version": "1.0.0"}
