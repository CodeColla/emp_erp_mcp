from fastapi.testclient import TestClient
from api.main import app


def test_signup_org_leave_bootstrap():
    c = TestClient(app)
    r = c.post("/api/auth/signup", json={
        "email": "founder-refute@newco.test", "password": "password12345",
        "organization": {"name": "NewCo Refute"},
    })
    print("signup", r.status_code, r.json() if r.status_code < 500 else r.text)
    tok = r.json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}

    types = c.get("/api/leaves/types", headers=h)
    print("GET /leaves/types ->", types.status_code, types.json())

    # Try every plausible way to create a leave type
    for method, path in [("post", "/api/leaves/types"), ("post", "/api/leaves/leave-types"),
                         ("post", "/api/org/leave-types"), ("post", "/api/leaves/types/")]:
        rr = getattr(c, method)(path, headers=h, json={"code": "CL", "name": "Casual", "days_per_year": 12})
        print(method.upper(), path, "->", rr.status_code)

    # What routes exist mentioning leave/type?
    paths = sorted(r.path for r in app.routes if hasattr(r, "path"))
    print("ROUTES:", [p for p in paths if "leave" in p or "type" in p])

    # settings surface
    s = c.get("/api/org/settings", headers=h)
    print("GET /org/settings ->", s.status_code, s.json())
    u = c.put("/api/org/settings", headers=h, json={"weekend_days": [4, 5], "leave_backdate_limit_days": 7})
    print("PUT /org/settings ->", u.status_code, u.json())

    # apply a leave with a bogus type id
    a = c.post("/api/leaves/applications", headers=h, json={
        "employee_id": 1, "leave_type_id": 1, "from_date": "2026-08-03",
        "to_date": "2026-08-04", "reason": "x",
    })
    print("POST /leaves/applications ->", a.status_code, a.json())
