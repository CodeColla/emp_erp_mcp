"""
Test fixtures. Environment is pinned BEFORE any api import — api.config caches
a settings singleton at import time, so ordering here is load-bearing.
"""

import base64
import os
import tempfile

_TMPDIR = tempfile.mkdtemp(prefix="erp-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMPDIR}/test.db"
os.environ["JWT_SECRET"] = "test-only-secret-padded-to-a-safe-hmac-length!!"
os.environ["PII_ENC_KEY"] = base64.b64encode(b"0" * 32).decode()
os.environ["PII_INDEX_KEY"] = base64.b64encode(b"1" * 32).decode()

from datetime import date

import pytest
from fastapi.testclient import TestClient

from api.auth import hash_password
from api.database import Base, SessionLocal, engine, set_current_org
from api.main import app
from api.models import (
    Department, Designation, Employee, Office, Organization, OrgMembership,
    SalaryStructure, User,
)

Base.metadata.create_all(engine)

# WAL lets the fixture session and the app's per-request sessions read/write
# concurrently instead of blocking each other (the app uses separate connections).
with engine.connect() as _c:
    _c.exec_driver_sql("PRAGMA journal_mode=WAL")


@pytest.fixture(scope="session")
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture(autouse=True)
def _isolate_session_view(db):
    """The shared fixture session must not hold an open transaction across API
    calls: a stale snapshot made tests see (or miss) rows depending on order.
    Reset before and after every test so reads are fresh and writes commit clean."""
    db.rollback()
    db.expire_all()
    yield
    db.rollback()


@pytest.fixture(scope="session")
def seed(db):
    """One organization, one office/dept/designation, two employees, one salary,
    and a user + membership per role. Sets tenant context so ORM inserts stamp
    org_id (the same mechanism the app uses at request time)."""
    org = Organization(name="Test Org")
    db.add(org)
    db.flush()
    set_current_org(org.id)  # stamp all org-scoped inserts below

    office = Office(name="Test Office", city="Pune")
    dept = Department(name="Test Dept", code="TST")
    desig = Designation(title="Engineer", level_band="L3")
    db.add_all([office, dept, desig])
    db.flush()

    emp1 = Employee(
        emp_code="T001", first_name="Test", last_name="One", gender="Male",
        date_of_birth=date(1990, 1, 1), office_email="t1@test.in",
        date_joined=date(2020, 1, 1), department_id=dept.id,
        designation_id=desig.id, office_id=office.id,
    )
    emp2 = Employee(
        emp_code="T002", first_name="Test", last_name="Two", gender="Female",
        date_of_birth=date(1992, 1, 1), office_email="t2@test.in",
        date_joined=date(2021, 1, 1), department_id=dept.id,
        designation_id=desig.id, office_id=office.id,
    )
    db.add_all([emp1, emp2])
    db.flush()
    db.add(SalaryStructure(
        employee_id=emp1.id, effective_from=date(2024, 4, 1), ctc_annual=1200000,
        basic_monthly=50000, hra_monthly=20000, pf_employee=1800,
        pf_employer=1800, gross_monthly=100000, net_monthly=90000,
    ))

    users = {}
    for key, email, roles, emp_id in [
        ("admin", "admin@t.in", ["super_admin"], None),
        ("hr", "hr@t.in", ["hr"], None),
        ("payroll_admin", "pay@t.in", ["payroll_admin"], None),
        ("employee", "emp@t.in", ["employee"], emp2.id),
    ]:
        u = User(email=email, password_hash=hash_password("pw12345678"),
                 role=roles[0], roles=roles, employee_id=emp_id)
        db.add(u)
        db.flush()
        db.add(OrgMembership(user_id=u.id, org_id=org.id, roles=roles))
        users[key] = u
    db.commit()
    # Capture ids eagerly: tests must not lazily refresh ORM objects across
    # API calls that commit (stale-object refreshes made assertions flaky).
    return {"org": org, "office": office, "dept": dept, "desig": desig,
            "emp1": emp1, "emp2": emp2, "users": users,
            "org_id": org.id, "office_id": office.id, "dept_id": dept.id,
            "desig_id": desig.id, "emp1_id": emp1.id, "emp2_id": emp2.id}


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


@pytest.fixture(scope="session")
def tokens(client, seed):
    """Login every role once; return {role: bearer_header_dict}."""
    out = {}
    for role, email in [
        ("admin", "admin@t.in"), ("hr", "hr@t.in"),
        ("payroll_admin", "pay@t.in"), ("employee", "emp@t.in"),
    ]:
        r = client.post("/api/auth/login", data={"username": email, "password": "pw12345678"})
        assert r.status_code == 200, r.text
        out[role] = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return out
