"""Scratch: does the LeavePage 'On leave today' KPI window (limit=200,
created_at DESC) drop an older-but-currently-active approved leave?"""

from datetime import date, datetime, timedelta

from api.database import set_current_org
from api.models import LeaveApplication, LeaveType


def test_kpi_window(db, client, seed, tokens):
    org_id = seed["org_id"]
    set_current_org(org_id)
    year = date.today().year
    today = date.today()

    lt = LeaveType(code="KPI", name="KPI Type", days_per_year=10, is_paid=True,
                   requires_approval=True)
    db.add(lt)
    db.flush()

    emp1 = seed["emp1_id"]
    emp2 = seed["emp2_id"]

    # 1) Filed in February, covers today -> should count towards the KPI.
    db.add(LeaveApplication(
        employee_id=emp1, leave_type_id=lt.id,
        start_date=today, end_date=today + timedelta(days=2),
        num_days=3, status="Approved", created_at=datetime(year, 2, 1, 9, 0),
    ))

    # 2) 210 approved applications filed later in the year, none covering today.
    for i in range(210):
        d = date(year, 1, 1) + timedelta(days=(i % 20))  # January, well before today
        db.add(LeaveApplication(
            employee_id=emp2, leave_type_id=lt.id,
            start_date=d, end_date=d,
            num_days=1, status="Approved",
            created_at=datetime(year, 6, 1, 0, 0) + timedelta(minutes=i),
        ))
    db.commit()

    r = client.get("/api/leaves/applications",
                   params={"status": "Approved", "year": year, "limit": 200, "page": 1},
                   headers=tokens["hr"])
    assert r.status_code == 200, r.text
    body = r.json()
    iso = today.isoformat()
    on_leave_today = [a for a in body["data"]
                      if a["start_date"] <= iso <= a["end_date"]]
    print("TOTAL reported by server:", body["total"])
    print("rows returned:", len(body["data"]))
    print("KPI would show:", len(on_leave_today))

    truth = (db.query(LeaveApplication)
             .filter(LeaveApplication.status == "Approved",
                     LeaveApplication.start_date <= today,
                     LeaveApplication.end_date >= today).count())
    print("DB truth on leave today:", truth)
    assert truth == 1
    assert len(on_leave_today) == 1, "KPI undercounts: active leave outside newest-200 window"
