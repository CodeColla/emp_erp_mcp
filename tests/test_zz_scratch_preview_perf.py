import time
from datetime import date

from tests.test_leave import _login, PW, leave_setup  # noqa


def test_preview_huge_range_timing(client, leave_setup):
    h = _login(client, "staff@t.in")
    year = leave_setup["year"]

    # Baseline: normal 1-week range
    t0 = time.perf_counter()
    r = client.post("/api/leaves/preview", headers=h, json={
        "leave_type_id": leave_setup["earned_id"],
        "start_date": f"{year}-03-02", "end_date": f"{year}-03-06",
    })
    t_norm = time.perf_counter() - t0
    print(f"\nNORMAL  status={r.status_code} t={t_norm*1000:.1f}ms")

    # The claimed intermediate keystroke values from typing the year "2026"
    for y in ("0002", "0020", "0202", "2026"):
        t0 = time.perf_counter()
        r = client.post("/api/leaves/preview", headers=h, json={
            "leave_type_id": leave_setup["earned_id"],
            "start_date": f"{y}-08-05", "end_date": f"{year}-08-10",
        })
        dt = time.perf_counter() - t0
        body = r.json()
        nd = body.get("num_days") if r.status_code == 200 else body
        print(f"START={y}-08-05 status={r.status_code} t={dt*1000:.1f}ms num_days={nd}")

    # And the apply endpoint with the same bogus start
    t0 = time.perf_counter()
    r = client.post("/api/leaves/applications", headers=h, json={
        "leave_type_id": leave_setup["earned_id"],
        "start_date": "0002-08-05", "end_date": f"{year}-08-10",
    })
    print(f"APPLY status={r.status_code} t={(time.perf_counter()-t0)*1000:.1f}ms {r.json()}")
