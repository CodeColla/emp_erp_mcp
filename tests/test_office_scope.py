"""Office/location scope: a membership limited to specific offices must never
see people (or their payroll/leave/attendance/documents) from other offices."""

from datetime import date

import pytest

from api.auth import hash_password
from api.database import set_current_org
from api.models import (
    AttendanceRecord, Employee, LeaveApplication, LeaveBalance, LeaveType,
    Office, OrgMembership, PayrollRecord, SalaryStructure, User,
)


@pytest.fixture(scope="module")
def two_office_setup(db, seed):
    """Add a second office with its own employee + records, and a user scoped
    to the ORIGINAL office only."""
    org_id = seed["org_id"]
    set_current_org(org_id)

    other_office = Office(name="Hyderabad Office", city="Hyderabad")
    db.add(other_office)
    db.flush()

    outsider = Employee(
        emp_code="HYD001", first_name="Hyd", last_name="Person", gender="Male",
        date_of_birth=date(1991, 3, 3), office_email="hyd1@test.in",
        date_joined=date(2022, 1, 1), department_id=seed["dept_id"],
        designation_id=seed["desig_id"], office_id=other_office.id,
    )
    db.add(outsider)
    db.flush()

    ltype = db.query(LeaveType).first()
    if not ltype:
        ltype = LeaveType(code="CL", name="Casual", days_per_year=12)
        db.add(ltype)
        db.flush()

    # Matching records for one in-scope and one out-of-scope employee, so every
    # scoped count should come out strictly lower than the org-wide count.
    for emp_id in (seed["emp1_id"], outsider.id):
        db.add(AttendanceRecord(employee_id=emp_id, attendance_date=date(2026, 6, 1), status="Present"))
        db.add(LeaveBalance(employee_id=emp_id, leave_type_id=ltype.id, year=2026,
                            allocated=12, used=0, pending=0, balance=12))
        db.add(LeaveApplication(employee_id=emp_id, leave_type_id=ltype.id,
                                start_date=date(2026, 6, 10), end_date=date(2026, 6, 11),
                                num_days=2, status="Pending"))
        db.add(PayrollRecord(
            employee_id=emp_id, payroll_month=6, payroll_year=2026, days_in_month=30,
            days_worked=30, basic_paid=50000, hra_paid=20000, gross_earnings=100000,
            pf_deduction=1800, total_deductions=1800, net_pay=98200,
        ))
    # emp1 already has a salary structure from the seed fixture; give the
    # out-of-scope employee one too.
    db.add(SalaryStructure(
        employee_id=outsider.id, effective_from=date(2024, 4, 1), ctc_annual=900000,
        basic_monthly=30000, hra_monthly=12000, pf_employee=1800, pf_employer=1800,
        gross_monthly=75000, net_monthly=70000,
    ))

    scoped = User(email="scoped@t.in", password_hash=hash_password("pw12345678"),
                  role="hr", roles=["hr"])
    db.add(scoped)
    db.flush()
    db.add(OrgMembership(user_id=scoped.id, org_id=org_id, roles=["hr"],
                         is_org_wide=False, scope_office_ids=[seed["office_id"]]))
    db.commit()
    return {"other_office_id": other_office.id, "outsider_id": outsider.id}


def _login(client, email, password="pw12345678"):
    """Fresh token per test — sharing cached tokens across tests made results
    depend on execution order."""
    r = client.post("/api/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def scoped_headers(client, two_office_setup):
    return _login(client, "scoped@t.in")


@pytest.fixture
def orgwide_headers(client, seed):
    return _login(client, "hr@t.in")


def test_me_reports_the_scope(client, scoped_headers, seed):
    me = client.get("/api/auth/me", headers=scoped_headers).json()
    assert me["is_org_wide"] is False
    assert me["scope_office_ids"] == [seed["office_id"]]


def test_employee_list_excludes_other_offices(client, scoped_headers, orgwide_headers, two_office_setup):
    r = client.get("/api/employees/", headers=scoped_headers)
    assert r.status_code == 200, f"{r.status_code}: {r.text[:300]}"
    scoped = r.json()
    codes = {e["emp_code"] for e in scoped["data"]}
    assert "HYD001" not in codes
    assert "T001" in codes
    # an org-wide HR still sees everyone
    all_codes = {e["emp_code"] for e in client.get("/api/employees/", headers=orgwide_headers).json()["data"]}
    assert {"T001", "HYD001"} <= all_codes


def test_employee_detail_outside_scope_is_404(client, scoped_headers, two_office_setup):
    r = client.get(f"/api/employees/{two_office_setup['outsider_id']}", headers=scoped_headers)
    assert r.status_code == 404


def test_aggregates_respect_scope(client, scoped_headers, orgwide_headers, two_office_setup):
    """Dashboards/analytics must not count people outside the caller's offices."""
    scoped_total = client.get("/api/analytics/org-overview", headers=scoped_headers).json()["total_employees"]
    org_total = client.get("/api/analytics/org-overview", headers=orgwide_headers).json()["total_employees"]
    # The org has at least the one out-of-scope employee the fixture created.
    assert scoped_total == org_total - 1


@pytest.mark.parametrize("path", ["/api/attendance/", "/api/leaves/applications", "/api/payroll/"])
def test_child_tables_exclude_out_of_scope_employee(client, scoped_headers, orgwide_headers,
                                                    two_office_setup, seed, path):
    """Identity-based (order-independent): rows for the Hyderabad employee must
    never appear for a Pune-scoped caller, while their own office's rows do."""
    outsider_id = two_office_setup["outsider_id"]

    def rows(headers):
        r = client.get(f"{path}?limit=500", headers=headers)
        assert r.status_code == 200, f"{path} -> {r.status_code}: {r.text[:300]}"
        return {row["employee_id"] for row in r.json()["data"]}

    scoped_ids = rows(scoped_headers)
    org_ids = rows(orgwide_headers)
    assert outsider_id not in scoped_ids, f"{path} leaked the out-of-scope employee"
    assert outsider_id in org_ids, f"{path} fixture data missing for org-wide check"
    assert seed["emp1_id"] in scoped_ids, f"{path} hid an in-scope employee"


def test_leave_balances_and_salary_exclude_out_of_scope_employee(client, scoped_headers,
                                                                 orgwide_headers, two_office_setup):
    outsider_id = two_office_setup["outsider_id"]

    bal = client.get("/api/leaves/balances", headers=scoped_headers).json()
    assert all(b["employee_id"] != outsider_id for b in bal)

    scoped_sal = client.get("/api/payroll/salary-structures", headers=scoped_headers).json()
    org_sal = client.get("/api/payroll/salary-structures", headers=orgwide_headers).json()
    assert all(s["employee_id"] != outsider_id for s in scoped_sal)
    assert any(s["employee_id"] == outsider_id for s in org_sal)
