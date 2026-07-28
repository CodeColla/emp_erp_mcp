"""Leave engine: day counting, balance reconciliation, authorization.

The invariant these tests defend: for every balance row, at every moment,
    allocated == used + pending + available
and no request may consume days the employee does not have.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from api.auth import hash_password
from api.database import set_current_org
from api.models import (
    Employee, Holiday, LeaveApplication, LeaveBalance, LeaveType, OrgMembership, User,
)

PW = "pw12345678"


# ── fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def leave_setup(db, seed):
    """A reporting line (manager -> employee), a peer, leave types and balances.

    Roles: employee logs in as `staff@t.in` (reports to `boss@t.in`);
    `peer@t.in` is unrelated; `hr@t.in` (from the seed) is HR.
    """
    org_id = seed["org_id"]
    set_current_org(org_id)

    def make_emp(code, email, office_id, manager_id=None):
        e = Employee(
            emp_code=code, first_name=code, last_name="Tester", gender="Male",
            date_of_birth=date(1990, 1, 1), office_email=email,
            date_joined=date(2020, 1, 1), department_id=seed["dept_id"],
            designation_id=seed["desig_id"], office_id=office_id, manager_id=manager_id,
        )
        db.add(e)
        db.flush()
        return e

    def make_login(email, emp_id, roles):
        u = User(email=email, password_hash=hash_password(PW), role=roles[0],
                 roles=roles, employee_id=emp_id)
        db.add(u)
        db.flush()
        db.add(OrgMembership(user_id=u.id, org_id=org_id, roles=roles))
        return u

    boss = make_emp("LBOSS", "lboss@test.in", seed["office_id"])
    staff = make_emp("LSTAFF", "lstaff@test.in", seed["office_id"], manager_id=boss.id)
    peer = make_emp("LPEER", "lpeer@test.in", seed["office_id"])

    make_login("boss@t.in", boss.id, ["employee"])
    make_login("staff@t.in", staff.id, ["employee"])
    make_login("peer@t.in", peer.id, ["employee"])

    # Paid type needing approval, an auto-approved type, and unpaid LOP.
    earned = LeaveType(code="LEL", name="Test Earned", days_per_year=10, is_paid=True,
                       requires_approval=True)
    sick = LeaveType(code="LSL", name="Test Sick", days_per_year=6, is_paid=True,
                     requires_approval=False)          # auto-approves
    lop = LeaveType(code="LLOP", name="Test LOP", days_per_year=0, is_paid=False,
                    requires_approval=True)            # unpaid, unlimited
    db.add_all([earned, sick, lop])
    db.flush()

    year = date.today().year
    for emp in (staff, peer, boss):
        for lt, alloc in ((earned, 10), (sick, 6)):
            db.add(LeaveBalance(employee_id=emp.id, leave_type_id=lt.id, year=year,
                                allocated=alloc, used=0, pending=0, balance=alloc))
    # A company holiday inside the window the tests apply for.
    db.add(Holiday(holiday_date=date(year, 3, 5), name="Test Holiday", office_id=None))
    db.commit()

    return {
        "boss_id": boss.id, "staff_id": staff.id, "peer_id": peer.id,
        "earned_id": earned.id, "sick_id": sick.id, "lop_id": lop.id, "year": year,
    }


def _login(client, email):
    r = client.post("/api/auth/login", data={"username": email, "password": PW})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def staff_h(client, leave_setup):
    return _login(client, "staff@t.in")


@pytest.fixture
def boss_h(client, leave_setup):
    return _login(client, "boss@t.in")


@pytest.fixture
def peer_h(client, leave_setup):
    return _login(client, "peer@t.in")


@pytest.fixture
def hr_h(client, leave_setup):
    return _login(client, "hr@t.in")


def _balance(client, headers, leave_type_id, year):
    rows = client.get(f"/api/leaves/balances?year={year}", headers=headers).json()
    row = next(r for r in rows if r["leave_type_id"] == leave_type_id)
    return row


def _assert_invariant(row):
    assert Decimal(str(row["allocated"])) == (
        Decimal(str(row["used"])) + Decimal(str(row["pending"])) + Decimal(str(row["balance"]))
    ), f"balance row broke the invariant: {row}"


def _next_weekday(d, weekday=0):
    """Next date on `weekday` (0=Mon) strictly after d — keeps ranges off weekends."""
    ahead = (weekday - d.weekday()) % 7 or 7
    return d + timedelta(days=ahead)


# ── day counting ─────────────────────────────────────────────────────────────

def test_preview_excludes_weekend_and_holiday(client, staff_h, leave_setup):
    """Mon-Fri spanning a holiday costs 4 days, not 5; the weekend is free."""
    year = leave_setup["year"]
    monday = date(year, 3, 2)
    while monday.weekday() != 0:                      # anchor on a real Monday
        monday += timedelta(days=1)
    friday = monday + timedelta(days=4)

    r = client.post("/api/leaves/preview", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"],
        "start_date": monday.isoformat(), "end_date": friday.isoformat(),
    })
    assert r.status_code == 200, r.text
    body = r.json()
    holiday_in_range = date(year, 3, 5)
    expected = 5 - (1 if monday <= holiday_in_range <= friday else 0)
    assert body["num_days"] == expected
    assert body["weekend_days_excluded"] == 0          # Mon-Fri has no weekend

    # A range that is only the weekend must cost nothing.
    sat = monday + timedelta(days=5)
    r2 = client.post("/api/leaves/preview", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"],
        "start_date": sat.isoformat(), "end_date": (sat + timedelta(days=1)).isoformat(),
    })
    assert r2.json()["num_days"] == 0


def test_weekend_only_request_is_rejected(client, staff_h, leave_setup):
    sat = _next_weekday(date.today(), 5)
    r = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"],
        "start_date": sat.isoformat(), "end_date": (sat + timedelta(days=1)).isoformat(),
    })
    assert r.status_code == 422
    assert "no working days" in r.json()["detail"].lower()


def test_server_computes_days_and_ignores_client_claims(client, staff_h, leave_setup):
    """num_days is not accepted from the client — the server derives it."""
    mon = _next_weekday(date.today() + timedelta(days=30), 0)
    r = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"],
        "start_date": mon.isoformat(), "end_date": (mon + timedelta(days=2)).isoformat(),
        "num_days": 0.5,                              # forged: must be ignored
    })
    assert r.status_code == 201, r.text
    assert r.json()["num_days"] == 3.0
    client.patch(f"/api/leaves/applications/{r.json()['id']}/cancel", headers=staff_h)


# ── balance lifecycle ────────────────────────────────────────────────────────

def test_apply_reserves_then_approval_settles(client, staff_h, boss_h, leave_setup):
    year, lt = leave_setup["year"], leave_setup["earned_id"]
    before = _balance(client, staff_h, lt, year)
    _assert_invariant(before)

    mon = _next_weekday(date.today() + timedelta(days=60), 0)
    created = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": lt, "start_date": mon.isoformat(),
        "end_date": (mon + timedelta(days=1)).isoformat(), "reason": "test",
    })
    assert created.status_code == 201, created.text
    app_id, days = created.json()["id"], Decimal(str(created.json()["num_days"]))
    assert days == 2

    # Pending reserves the days: available drops, used unchanged.
    mid = _balance(client, staff_h, lt, year)
    _assert_invariant(mid)
    assert Decimal(str(mid["pending"])) == Decimal(str(before["pending"])) + days
    assert Decimal(str(mid["used"])) == Decimal(str(before["used"]))
    assert Decimal(str(mid["balance"])) == Decimal(str(before["balance"])) - days

    # Manager approves: pending -> used, available unchanged from the reservation.
    r = client.patch(f"/api/leaves/applications/{app_id}/approve", headers=boss_h)
    assert r.status_code == 200, r.text
    after = _balance(client, staff_h, lt, year)
    _assert_invariant(after)
    assert Decimal(str(after["pending"])) == Decimal(str(before["pending"]))
    assert Decimal(str(after["used"])) == Decimal(str(before["used"])) + days
    assert Decimal(str(after["balance"])) == Decimal(str(before["balance"])) - days

    # Cancelling an APPROVED leave returns the days.
    r = client.patch(f"/api/leaves/applications/{app_id}/cancel", headers=staff_h)
    assert r.status_code == 200, r.text
    final = _balance(client, staff_h, lt, year)
    _assert_invariant(final)
    assert Decimal(str(final["used"])) == Decimal(str(before["used"]))
    assert Decimal(str(final["balance"])) == Decimal(str(before["balance"]))


def test_rejection_releases_the_reservation(client, staff_h, boss_h, leave_setup):
    year, lt = leave_setup["year"], leave_setup["earned_id"]
    before = _balance(client, staff_h, lt, year)

    mon = _next_weekday(date.today() + timedelta(days=90), 0)
    app_id = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": lt, "start_date": mon.isoformat(), "end_date": mon.isoformat(),
    }).json()["id"]

    r = client.patch(f"/api/leaves/applications/{app_id}/reject", headers=boss_h,
                     json={"rejection_reason": "team coverage"})
    assert r.status_code == 200, r.text
    after = _balance(client, staff_h, lt, year)
    _assert_invariant(after)
    assert Decimal(str(after["balance"])) == Decimal(str(before["balance"]))
    assert Decimal(str(after["pending"])) == Decimal(str(before["pending"]))


def test_auto_approved_type_skips_pending(client, staff_h, leave_setup):
    """A type with requires_approval=false lands Approved and debits `used` directly."""
    year, lt = leave_setup["year"], leave_setup["sick_id"]
    before = _balance(client, staff_h, lt, year)

    mon = _next_weekday(date.today() + timedelta(days=120), 0)
    created = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": lt, "start_date": mon.isoformat(), "end_date": mon.isoformat(),
    })
    assert created.status_code == 201, created.text
    assert created.json()["status"] == "Approved"

    after = _balance(client, staff_h, lt, year)
    _assert_invariant(after)
    assert Decimal(str(after["used"])) == Decimal(str(before["used"])) + 1
    assert Decimal(str(after["pending"])) == Decimal(str(before["pending"]))


def test_insufficient_balance_is_blocked(client, staff_h, leave_setup):
    """Requesting more paid leave than available must fail, and change nothing."""
    year, lt = leave_setup["year"], leave_setup["earned_id"]
    before = _balance(client, staff_h, lt, year)

    mon = _next_weekday(date.today() + timedelta(days=150), 0)
    r = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": lt, "start_date": mon.isoformat(),
        "end_date": (mon + timedelta(days=27)).isoformat(),   # ~20 working days > 10
    })
    assert r.status_code == 422
    assert "insufficient" in r.json()["detail"].lower()
    assert _balance(client, staff_h, lt, year) == before      # untouched


def test_unpaid_leave_is_not_balance_limited(client, staff_h, boss_h, leave_setup):
    """LOP has no entitlement, so a long unpaid request is still allowed."""
    mon = _next_weekday(date.today() + timedelta(days=200), 0)
    r = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["lop_id"], "start_date": mon.isoformat(),
        "end_date": (mon + timedelta(days=13)).isoformat(),
    })
    assert r.status_code == 201, r.text
    assert r.json()["num_days"] >= 10
    client.patch(f"/api/leaves/applications/{r.json()['id']}/cancel", headers=staff_h)


# ── overlap ──────────────────────────────────────────────────────────────────

def test_overlapping_request_is_refused(client, staff_h, leave_setup):
    mon = _next_weekday(date.today() + timedelta(days=240), 0)
    first = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"], "start_date": mon.isoformat(),
        "end_date": (mon + timedelta(days=2)).isoformat(),
    })
    assert first.status_code == 201, first.text

    clash = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"],
        "start_date": (mon + timedelta(days=1)).isoformat(),
        "end_date": (mon + timedelta(days=3)).isoformat(),
    })
    assert clash.status_code == 409
    assert "overlap" in clash.json()["detail"].lower()

    # After cancelling the first, the same dates become available again.
    client.patch(f"/api/leaves/applications/{first.json()['id']}/cancel", headers=staff_h)
    retry = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"],
        "start_date": (mon + timedelta(days=1)).isoformat(),
        "end_date": (mon + timedelta(days=3)).isoformat(),
    })
    assert retry.status_code == 201, retry.text
    client.patch(f"/api/leaves/applications/{retry.json()['id']}/cancel", headers=staff_h)


# ── half day ─────────────────────────────────────────────────────────────────

def test_half_day_costs_half_and_must_be_single_date(client, staff_h, leave_setup):
    mon = _next_weekday(date.today() + timedelta(days=270), 0)
    ok = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"], "start_date": mon.isoformat(),
        "end_date": mon.isoformat(), "is_half_day": True,
    })
    assert ok.status_code == 201, ok.text
    assert ok.json()["num_days"] == 0.5
    client.patch(f"/api/leaves/applications/{ok.json()['id']}/cancel", headers=staff_h)

    spanning = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"], "start_date": mon.isoformat(),
        "end_date": (mon + timedelta(days=1)).isoformat(), "is_half_day": True,
    })
    assert spanning.status_code == 422


# ── authorization ────────────────────────────────────────────────────────────

def test_cannot_apply_on_behalf_of_another_employee(client, staff_h, leave_setup):
    """The old endpoint let anyone file leave for any employee_id."""
    mon = _next_weekday(date.today() + timedelta(days=300), 0)
    r = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"], "start_date": mon.isoformat(),
        "end_date": mon.isoformat(), "employee_id": leave_setup["peer_id"],
    })
    assert r.status_code == 403


def test_hr_may_file_on_behalf(client, hr_h, staff_h, leave_setup):
    mon = _next_weekday(date.today() + timedelta(days=330), 0)
    r = client.post("/api/leaves/applications", headers=hr_h, json={
        "leave_type_id": leave_setup["earned_id"], "start_date": mon.isoformat(),
        "end_date": mon.isoformat(), "employee_id": leave_setup["staff_id"],
    })
    assert r.status_code == 201, r.text
    assert r.json()["employee_id"] == leave_setup["staff_id"]
    client.patch(f"/api/leaves/applications/{r.json()['id']}/cancel", headers=staff_h)


def test_only_manager_or_hr_can_decide(client, staff_h, peer_h, boss_h, hr_h, leave_setup):
    mon = _next_weekday(date.today() + timedelta(days=360), 0)
    app_id = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"], "start_date": mon.isoformat(),
        "end_date": mon.isoformat(),
    }).json()["id"]

    # An unrelated colleague cannot even see it, let alone decide it.
    assert client.patch(f"/api/leaves/applications/{app_id}/approve", headers=peer_h).status_code == 404
    # The applicant cannot approve their own request.
    assert client.patch(f"/api/leaves/applications/{app_id}/approve", headers=staff_h).status_code == 403
    # The reporting manager can.
    assert client.patch(f"/api/leaves/applications/{app_id}/approve", headers=boss_h).status_code == 200
    client.patch(f"/api/leaves/applications/{app_id}/cancel", headers=hr_h)


def test_cannot_cancel_someone_elses_request(client, staff_h, peer_h, leave_setup):
    mon = _next_weekday(date.today() + timedelta(days=400), 0)
    app_id = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"], "start_date": mon.isoformat(),
        "end_date": mon.isoformat(),
    }).json()["id"]
    # The old endpoint had no ownership check at all.
    assert client.patch(f"/api/leaves/applications/{app_id}/cancel", headers=peer_h).status_code == 404
    assert client.patch(f"/api/leaves/applications/{app_id}/cancel", headers=staff_h).status_code == 200


def test_approvals_inbox_shows_only_own_reports(client, staff_h, boss_h, peer_h, leave_setup):
    mon = _next_weekday(date.today() + timedelta(days=430), 0)
    app_id = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"], "start_date": mon.isoformat(),
        "end_date": mon.isoformat(),
    }).json()["id"]

    boss_inbox = {a["id"] for a in client.get("/api/leaves/approvals", headers=boss_h).json()}
    peer_inbox = {a["id"] for a in client.get("/api/leaves/approvals", headers=peer_h).json()}
    assert app_id in boss_inbox
    assert app_id not in peer_inbox
    # The queue carries the employee name so the UI needn't fetch each one.
    row = next(a for a in client.get("/api/leaves/approvals", headers=boss_h).json() if a["id"] == app_id)
    assert row["employee_name"] and row["emp_code"]
    client.patch(f"/api/leaves/applications/{app_id}/cancel", headers=staff_h)


def test_decided_requests_cannot_be_decided_again(client, staff_h, boss_h, leave_setup):
    mon = _next_weekday(date.today() + timedelta(days=460), 0)
    app_id = client.post("/api/leaves/applications", headers=staff_h, json={
        "leave_type_id": leave_setup["earned_id"], "start_date": mon.isoformat(),
        "end_date": mon.isoformat(),
    }).json()["id"]
    assert client.patch(f"/api/leaves/applications/{app_id}/approve", headers=boss_h).status_code == 200
    # Re-approving or rejecting an approved request must not double-count balance.
    assert client.patch(f"/api/leaves/applications/{app_id}/approve", headers=boss_h).status_code == 400
    assert client.patch(f"/api/leaves/applications/{app_id}/reject", headers=boss_h,
                        json={"rejection_reason": "x"}).status_code == 400
    client.patch(f"/api/leaves/applications/{app_id}/cancel", headers=staff_h)


def test_backdating_beyond_limit_blocked_for_employee_allowed_for_hr(client, staff_h, hr_h, leave_setup):
    old = date.today() - timedelta(days=120)
    while old.weekday() > 4:
        old -= timedelta(days=1)
    payload = {"leave_type_id": leave_setup["earned_id"],
               "start_date": old.isoformat(), "end_date": old.isoformat()}

    assert client.post("/api/leaves/applications", headers=staff_h, json=payload).status_code == 422
    hr_payload = {**payload, "employee_id": leave_setup["staff_id"]}
    r = client.post("/api/leaves/applications", headers=hr_h, json=hr_payload)
    assert r.status_code == 201, r.text
    client.patch(f"/api/leaves/applications/{r.json()['id']}/cancel", headers=hr_h)


# ── holidays ─────────────────────────────────────────────────────────────────

def test_holiday_calendar_is_readable_and_hr_managed(client, staff_h, hr_h, leave_setup):
    year = leave_setup["year"]
    assert any(h["name"] == "Test Holiday"
               for h in client.get(f"/api/leaves/holidays?year={year}", headers=staff_h).json())

    # Employees cannot add holidays; HR can.
    new = {"holiday_date": date(year, 12, 24).isoformat(), "name": "Company Day"}
    assert client.post("/api/leaves/holidays", headers=staff_h, json=new).status_code == 403
    created = client.post("/api/leaves/holidays", headers=hr_h, json=new)
    assert created.status_code == 201, created.text
    # Duplicates in the same scope are refused.
    assert client.post("/api/leaves/holidays", headers=hr_h, json=new).status_code == 409
    assert client.delete(f"/api/leaves/holidays/{created.json()['id']}", headers=hr_h).status_code == 204
