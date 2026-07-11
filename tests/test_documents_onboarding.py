"""Document vault + onboarding: upload validation, verification workflow,
RBAC boundaries, and checklist auto-completion."""

import pytest

import api.routers.documents as documents_module

FAKE_PDF = b"%PDF-1.4 fake payload for tests"
FAKE_PNG = b"\x89PNG\r\n\x1a\n fake"
NOT_A_DOC = b"MZ this is an exe header"


class FakeStorage:
    """In-memory stand-in for MinIO so tests need no running object store."""

    def __init__(self):
        self.objects = {}

    def put(self, key, fileobj, content_type):
        self.objects[key] = fileobj.read()

    def presigned_url(self, key, download_filename, inline=False):
        assert key in self.objects
        return f"https://fake-storage/{key}?sig=test&inline={inline}"

    def delete(self, key):
        self.objects.pop(key, None)


@pytest.fixture(autouse=True)
def fake_storage(monkeypatch):
    store = FakeStorage()
    monkeypatch.setattr(documents_module, "get_storage", lambda: store)
    return store


@pytest.fixture(scope="module")
def onboarding_setup(client, seed, tokens):
    """Default template + a fresh employee created through the API (which
    auto-spawns their checklist)."""
    r = client.post("/api/onboarding/templates", headers=tokens["hr"], json={
        "name": "Standard Joining",
        "is_default": True,
        "items": [
            {"title": "Collect Aadhaar", "required_doc_type": "aadhaar", "sort_order": 1},
            {"title": "Collect PAN", "required_doc_type": "pan", "sort_order": 2},
            {"title": "Create email account", "assignee_role": "hr", "sort_order": 3},
        ],
    })
    assert r.status_code == 201, r.text

    r = client.post("/api/employees/", headers=tokens["hr"], json={
        "emp_code": "T100", "first_name": "New", "last_name": "Joiner",
        "gender": "Male", "date_of_birth": "1998-05-05",
        "office_email": "t100@test.in", "date_joined": "2026-07-01",
        "department_id": seed["dept"].id, "designation_id": seed["desig"].id,
        "office_id": seed["office"].id,
    })
    assert r.status_code == 201, r.text
    emp_id = r.json()["id"]

    r = client.get(f"/api/onboarding/checklists/{emp_id}", headers=tokens["hr"])
    assert r.status_code == 200, "checklist should auto-spawn on employee creation"
    return {"emp_id": emp_id, "checklist": r.json()}


def _upload(client, headers, emp_id, doc_type="aadhaar", content=FAKE_PDF, filename="scan.pdf"):
    return client.post(
        f"/api/documents/{emp_id}/upload",
        headers=headers,
        files={"file": (filename, content, "application/pdf")},
        data={"doc_type": doc_type},
    )


def test_checklist_autospawns_with_template_tasks(onboarding_setup):
    tasks = onboarding_setup["checklist"]["tasks"]
    assert [t["title"] for t in tasks] == ["Collect Aadhaar", "Collect PAN", "Create email account"]
    assert all(t["status"] == "Pending" for t in tasks)


def test_upload_validations(client, tokens, onboarding_setup):
    emp_id = onboarding_setup["emp_id"]
    assert _upload(client, tokens["hr"], emp_id, doc_type="horoscope").status_code == 422
    assert _upload(client, tokens["hr"], emp_id, content=NOT_A_DOC).status_code == 422
    assert _upload(client, tokens["hr"], emp_id, content=b"").status_code == 422
    big = b"%PDF-" + b"0" * (11 * 1024 * 1024)
    assert _upload(client, tokens["hr"], emp_id, content=big).status_code == 422


def test_upload_stores_and_autocompletes_task(client, tokens, onboarding_setup, fake_storage):
    emp_id = onboarding_setup["emp_id"]
    r = _upload(client, tokens["hr"], emp_id, doc_type="aadhaar")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "Pending"
    assert body["mime_type"] == "application/pdf"
    assert len(fake_storage.objects) == 1  # object actually landed in storage

    checklist = client.get(f"/api/onboarding/checklists/{emp_id}", headers=tokens["hr"]).json()
    by_title = {t["title"]: t["status"] for t in checklist["tasks"]}
    assert by_title["Collect Aadhaar"] == "Done"  # auto-completed by the upload
    assert by_title["Collect PAN"] == "Pending"


def test_employee_rbac_on_documents(client, seed, tokens, onboarding_setup):
    emp_id = onboarding_setup["emp_id"]
    own_id = seed["emp2"].id  # the employee-role login is linked to emp2

    # cannot touch someone else's documents
    assert _upload(client, tokens["employee"], emp_id).status_code == 403
    assert client.get(f"/api/documents/employee/{emp_id}", headers=tokens["employee"]).status_code == 403
    # no HR queue, no verify
    assert client.get("/api/documents/queue", headers=tokens["employee"]).status_code == 403

    # CAN manage their own
    r = _upload(client, tokens["employee"], own_id, doc_type="pan", content=FAKE_PNG, filename="pan.png")
    assert r.status_code == 201
    doc_id = r.json()["id"]
    assert client.patch(f"/api/documents/{doc_id}/verify", headers=tokens["employee"]).status_code == 403
    r = client.get(f"/api/documents/{doc_id}/download", headers=tokens["employee"])
    assert r.status_code == 200 and r.json()["url"].startswith("https://fake-storage/")
    # owner may withdraw while still pending
    assert client.delete(f"/api/documents/{doc_id}", headers=tokens["employee"]).status_code == 204


def test_verify_and_reject_workflow(client, tokens, onboarding_setup):
    emp_id = onboarding_setup["emp_id"]

    doc_id = _upload(client, tokens["hr"], emp_id, doc_type="pan").json()["id"]
    queue_ids = [d["id"] for d in client.get("/api/documents/queue", headers=tokens["hr"]).json()]
    assert doc_id in queue_ids

    r = client.patch(f"/api/documents/{doc_id}/verify", headers=tokens["hr"])
    assert r.status_code == 200 and r.json()["status"] == "Verified"
    assert client.patch(f"/api/documents/{doc_id}/verify", headers=tokens["hr"]).status_code == 400

    rej_id = _upload(client, tokens["hr"], emp_id, doc_type="photo", content=FAKE_PNG).json()["id"]
    r = client.patch(f"/api/documents/{rej_id}/reject", headers=tokens["hr"],
                     json={"reason": "Blurry scan"})
    assert r.status_code == 200
    assert r.json()["status"] == "Rejected"
    assert r.json()["rejection_reason"] == "Blurry scan"


def test_task_completion_rbac(client, seed, tokens, onboarding_setup):
    checklist = client.get(
        f"/api/onboarding/checklists/{onboarding_setup['emp_id']}", headers=tokens["hr"]
    ).json()
    hr_task = next(t for t in checklist["tasks"] if t["title"] == "Create email account")
    # employee-role user may not complete an hr-assigned task on another's checklist
    assert client.patch(f"/api/onboarding/tasks/{hr_task['id']}/complete",
                        headers=tokens["employee"]).status_code == 403
    r = client.patch(f"/api/onboarding/tasks/{hr_task['id']}/complete", headers=tokens["hr"])
    assert r.status_code == 200 and r.json()["status"] == "Done"


def test_checklist_closes_when_all_tasks_resolved(client, tokens, onboarding_setup):
    emp_id = onboarding_setup["emp_id"]
    checklist = client.get(f"/api/onboarding/checklists/{emp_id}", headers=tokens["hr"]).json()
    for t in checklist["tasks"]:
        if t["status"] == "Pending":
            client.patch(f"/api/onboarding/tasks/{t['id']}/skip", headers=tokens["hr"])
    final = client.get(f"/api/onboarding/checklists/{emp_id}", headers=tokens["hr"]).json()
    assert final["completed_at"] is not None
    overview = client.get("/api/onboarding/overview", headers=tokens["hr"]).json()
    assert all(c["employee_id"] != emp_id for c in overview)  # left the open board
