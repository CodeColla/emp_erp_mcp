"""RBAC denial matrix — the Phase-0 acceptance test: an employee-role login
must provably be unable to read anyone's compensation or PII."""


def test_multi_role_membership_passes_all_held_roles(client, seed, db):
    """A membership with several roles satisfies checks for each; /me returns them."""
    from api.auth import hash_password
    from api.models import OrgMembership, User

    u = User(email="multi@t.in", password_hash=hash_password("pw12345678"),
             role="hr", roles=["hr", "facilities"])
    db.add(u)
    db.flush()
    db.add(OrgMembership(user_id=u.id, org_id=seed["org"].id, roles=["hr", "facilities"]))
    db.commit()
    token = client.post("/api/auth/login", data={"username": "multi@t.in", "password": "pw12345678"}).json()
    assert set(token["roles"]) == {"hr", "facilities"}
    hdr = {"Authorization": f"Bearer {token['access_token']}"}
    me = client.get("/api/auth/me", headers=hdr).json()
    assert set(me["roles"]) == {"hr", "facilities"}
    # holds hr → can reach an hr-gated surface
    assert client.get("/api/documents/queue", headers=hdr).status_code == 200


def test_tenant_isolation_hides_other_orgs(client, seed, db):
    """A user in a different org sees none of this org's employees."""
    from api.auth import hash_password
    from api.models import Organization, OrgMembership, User

    other = Organization(name="Other Org")
    db.add(other)
    db.flush()
    u = User(email="other@t.in", password_hash=hash_password("pw12345678"),
             role="super_admin", roles=["super_admin"])
    db.add(u)
    db.flush()
    db.add(OrgMembership(user_id=u.id, org_id=other.id, roles=["super_admin"]))
    db.commit()
    token = client.post("/api/auth/login", data={"username": "other@t.in", "password": "pw12345678"}).json()
    hdr = {"Authorization": f"Bearer {token['access_token']}"}
    listing = client.get("/api/employees/", headers=hdr).json()
    assert listing["total"] == 0  # cannot see seed org's employees


def test_unauthenticated_is_denied_everywhere(client):
    for path in [
        "/api/employees/", "/api/payroll/", "/api/analytics/salary",
        "/api/reports/payroll?month=1&year=2026", "/api/statutory/1",
        "/api/ai/threads", "/api/auth/audit-logs",
    ]:
        assert client.get(path).status_code == 401, path


def test_wrong_password_rejected_and_logins_audited(client, seed, db, tokens):
    # wrong password is rejected
    assert client.post("/api/auth/login", data={"username": "hr@t.in", "password": "wrong"}).status_code == 401
    # Log in here so the assertion doesn't depend on another test having done it.
    assert client.post("/api/auth/login", data={"username": "hr@t.in", "password": "pw12345678"}).status_code == 200
    # successful logins ARE org-scoped audit entries (login_failed has no org,
    # so by design it does not appear in an organization's audit view)
    r = client.get("/api/auth/audit-logs?action=login", headers=tokens["admin"])
    assert r.status_code == 200, r.text
    assert any(log["action"] == "login" for log in r.json())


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
    ]
    for method, path in denied:
        r = client.request(method, path, headers=tokens["employee"], json={})
        assert r.status_code == 403, f"{method} {path} → {r.status_code} (expected 403)"

    # Leave decisions are denied by non-disclosure: an employee gets 404 rather
    # than 403 so the endpoint never confirms that someone else's request exists.
    r = client.patch("/api/leaves/applications/1/approve", headers=tokens["employee"], json={})
    assert r.status_code in (403, 404), f"leave approve → {r.status_code}"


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
