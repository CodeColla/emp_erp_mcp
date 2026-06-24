from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.database import Base, engine
from api import models  # noqa: F401 — ensure all models are registered before create_all
from api.routers import (
    offices, departments, designations, employees,
    teams, payroll, attendance, leaves, dashboard, reports, ai, analytics,
)

app = FastAPI(
    title="TechCorp ERP API",
    description="Employee Management ERP backend",
    version="1.0.0",
)


@app.on_event("startup")
def on_startup():
    # Non-destructive: creates only missing tables (e.g. chat_threads,
    # chat_messages) and leaves seeded ERP tables untouched.
    Base.metadata.create_all(engine)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(offices.router, prefix="/api")
app.include_router(departments.router, prefix="/api")
app.include_router(designations.router, prefix="/api")
app.include_router(employees.router, prefix="/api")
app.include_router(teams.router, prefix="/api")
app.include_router(payroll.router, prefix="/api")
app.include_router(attendance.router, prefix="/api")
app.include_router(leaves.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(ai.router, prefix="/api")


@app.get("/")
def root():
    return {"status": "ok", "service": "TechCorp ERP API", "version": "1.0.0"}
