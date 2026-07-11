from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.auth import get_current_user
from api.config import settings
from api.database import Base, engine
from api import models  # noqa: F401 — ensure all models are registered
from api.routers import (
    ai, analytics, attendance, auth, dashboard, departments, designations,
    documents, employees, facilities, leaves, offices, onboarding, payroll,
    reports, statutory, teams,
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


app = FastAPI(
    title="TechCorp ERP API",
    description="Employee Management ERP backend",
    version="1.0.0",
    lifespan=lifespan,
)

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
    documents, onboarding, facilities,
]
for module in _PROTECTED:
    app.include_router(
        module.router, prefix="/api", dependencies=[Depends(get_current_user)]
    )


@app.get("/")
def root():
    return {"status": "ok", "service": "TechCorp ERP API", "version": "1.0.0"}
