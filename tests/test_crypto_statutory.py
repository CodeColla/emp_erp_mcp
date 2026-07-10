"""PII encryption: plaintext must never reach the database file."""

import sqlite3

from api.config import settings
from api.crypto import blind_index, decrypt_value, encrypt_value


def test_encrypt_roundtrip():
    ct = encrypt_value("123412341234")
    assert ct.startswith("enc:v1:")
    assert "123412341234" not in ct
    assert decrypt_value(ct) == "123412341234"


def test_encrypt_is_nondeterministic_but_index_is_stable():
    assert encrypt_value("ABCDE1234F") != encrypt_value("ABCDE1234F")  # fresh nonce each time
    assert blind_index("ABCDE1234F") == blind_index("ABCDE1234F")
    assert blind_index("ABCDE1234F") != blind_index("ABCDE1234G")


def test_statutory_upsert_validates_and_encrypts_at_rest(client, seed, tokens):
    emp1 = seed["emp1"].id

    # invalid formats rejected
    r = client.put(f"/api/statutory/{emp1}", headers=tokens["hr"],
                   json={"aadhaar_number": "12345"})
    assert r.status_code == 422
    r = client.put(f"/api/statutory/{emp1}", headers=tokens["hr"],
                   json={"pan_number": "INVALID"})
    assert r.status_code == 422

    # valid write → masked response
    r = client.put(f"/api/statutory/{emp1}", headers=tokens["hr"], json={
        "aadhaar_number": "9876 5432 1098",  # spaces are normalized away
        "pan_number": "abcde1234f",          # case is normalized
    })
    assert r.status_code == 200
    body = r.json()
    assert body["aadhaar_last4"] == "1098"
    assert body["pan_last4"] == "234F"
    assert "aadhaar_number" not in body  # masked view never carries full numbers

    # raw DB file must hold ciphertext only
    db_path = settings.database_url.replace("sqlite:///", "")
    con = sqlite3.connect(db_path)
    stored = con.execute(
        "SELECT aadhaar_number FROM employee_statutory_profiles WHERE employee_id=?", (emp1,)
    ).fetchone()[0]
    con.close()
    assert stored.startswith("enc:v1:")
    assert "987654321098" not in stored

    # reveal returns plaintext to payroll roles and is audit-logged
    r = client.get(f"/api/statutory/{emp1}?reveal=true", headers=tokens["payroll_admin"])
    assert r.status_code == 200
    assert r.json()["aadhaar_number"] == "987654321098"
    logs = client.get(
        "/api/auth/audit-logs?entity_type=statutory_profile&action=read_sensitive",
        headers=tokens["admin"],
    ).json()
    assert any(log["actor_email"] == "pay@t.in" for log in logs)
