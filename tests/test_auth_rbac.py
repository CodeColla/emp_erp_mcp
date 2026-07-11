"""RBAC denial matrix — the Phase-0 acceptance test: an employee-role login
must provably be unable to read anyone's compensation or PII."""


def test_multi_role_user_passes_all_held_roles(client, seed, db):
    """A user holding several roles satisfies checks for each; /me returns them."""
    from api.auth import hash_password
    from api.models import User

    u = User(email="multi@t.in", password_hash=hash_password("pw12345678"),
             role="hr", roles=["hr", "facilities"])
    db.add(u)
    db.commit()
    token = client.post("/api/auth/login", data={"username": "multi@t.in", "password": "pw12345678"}).json()
    assert set(token["roles"]) == {"hr", "facilities"}
    hdr = {"Authorization": f"Bearer {token['access_token']}"}
    me = client.get("/api/auth/me", headers=hdr).json()
    assert set(me["roles"]) == {"hr", "facilities"}
    # holds hr → can reach an hr-gated surface
    assert client.get("/api/documents/queue", headers=hdr).status_code == 200


def test_unauthenticated_is_denied_everywhere(client):
    for path in [
        "/api/employees/", "/api/payroll/", "/api/analytics/salary",
        "/api/reports/payroll?month=1&year=2026", "/api/statutory/1",
        "/api/ai/threads", "/api/auth/audit-logs",
    ]:
        assert client.get(path).status_code == 401, path


def test_wrong_password_rejected_and_audited(client, seed, db, tokens):
    r = client.post("/api/auth/login", data={"username": "hr@t.in", "password": "wrong"})
    assert r.status_code == 401
    r = client.get("/api/auth/audit-logs?action=login_failed", headers=tokens["admin"])
    assert r.status_code == 200
    assert any(log["entity_id"] == "hr@t.in" for log in r.json())


def test_employee_denied_compensation_surfaces(client, seed, tokens):
    emp1 = seed["emp1"].id
    denied = [
        ("GET", "/api/payroll/"),
        ("GET", "/api/analytics/salary"),
        ("GET", "/api/analytics/top-earners"),
        ("GET", "/api/analytics/employee-compensation?emp_code=T001"),
        ("GET", "/api/analytics/payroll-trend"),
        ("GET", "/api/reports/payroll?month=1&year=2026"),
        ("GET", f"/api/employees/{emp1}/payroll"),
        ("GET", f"/api/employees/{emp1}/salary-structure"),
        ("GET", f"/api/statutory/{emp1}"),
        ("GET", "/api/auth/audit-logs"),
        ("POST", "/api/payroll/generate"),
        ("POST", "/api/employees/"),
        ("PUT", f"/api/employees/{emp1}"),
        ("DELETE", f"/api/employees/{emp1}"),
        ("POST", "/api/offices/"),
        ("PATCH", "/api/leaves/applications/1/approve"),
    ]
    for method, path in denied:
        r = client.request(method, path, headers=tokens["employee"], json={})
        assert r.status_code == 403, f"{method} {path} → {r.status_code} (expected 403)"


def test_employee_allowed_directory_reads(client, seed, tokens):
    for path in ["/api/employees/", "/api/departments/", "/api/teams/", "/api/leaves/types"]:
        r = client.get(path, headers=tokens["employee"])
        assert r.status_code == 200, f"{path} → {r.status_code}"


def test_payroll_roles_can_read_compensation(client, seed, tokens):
    emp1 = seed["emp1"].id
    for role in ("hr", "payroll_admin", "admin"):
        r = client.get(f"/api/employees/{emp1}/salary-structure", headers=tokens[role])
        assert r.status_code == 200, f"{role} → {r.status_code}"


def test_sensitive_read_is_audited(client, seed, tokens):
    emp1 = seed["emp1"].id
    client.get(f"/api/employees/{emp1}/salary-structure", headers=tokens["hr"])
    r = client.get(
        "/api/auth/audit-logs?entity_type=salary_structure&action=read_sensitive",
        headers=tokens["admin"],
    )
    assert any(log["entity_id"] == str(emp1) and log["actor_email"] == "hr@t.in" for log in r.json())


def test_chat_threads_are_owner_scoped(client, seed, tokens):
    r = client.post("/api/ai/threads", headers=tokens["hr"])
    assert r.status_code == 201
    thread_id = r.json()["id"]
    # another user cannot see, rename, or delete it
    assert client.get(f"/api/ai/threads/{thread_id}", headers=tokens["employee"]).status_code == 404
    assert client.delete(f"/api/ai/threads/{thread_id}", headers=tokens["employee"]).status_code == 404
    # owner can
    assert client.get(f"/api/ai/threads/{thread_id}", headers=tokens["hr"]).status_code == 200
    listed = client.get("/api/ai/threads", headers=tokens["employee"]).json()
    assert all(t["id"] != thread_id for t in listed)
