"""Importer validation: the dry-run report must block bad data from ever
reaching the database."""

from api.importers.employees import Row, validate


def _row(line, **overrides):
    base = {
        "emp_code": f"IMP{line:03d}", "first_name": "A", "last_name": "B",
        "gender": "Male", "date_of_birth": "1990-01-01",
        "office_email": f"imp{line}@test.in", "date_joined": "2024-01-01",
        "department": "Test Dept", "designation": "Engineer",
        "office": "Test Office", "manager_emp_code": None,
        "employment_type": None, "employment_status": None,
    }
    base.update(overrides)
    return Row(line=line, data=base)


def test_valid_rows_pass(db, seed):
    rows = [_row(2), _row(3, manager_emp_code="IMP002")]
    validate(rows, db)
    assert all(not r.errors for r in rows)


def test_catches_duplicates_bad_email_unknown_names(db, seed):
    rows = [
        _row(2, emp_code="T001"),                     # already in DB
        _row(3, office_email="not-an-email"),
        _row(4, department="Nonexistent Dept"),
        _row(5, emp_code="DUP1"), _row(6, emp_code="DUP1"),  # in-file dup
        _row(7, date_of_birth="31-12-1990"),          # wrong date format
        _row(8, manager_emp_code="GHOST999"),         # unresolvable manager
        _row(9, employment_type="Freelancer"),        # bad enum
    ]
    validate(rows, db)
    assert any("already exists" in e for e in rows[0].errors)
    assert any("not a valid email" in e for e in rows[1].errors)
    assert any("not found" in e for e in rows[2].errors)
    assert any("duplicated in file" in e for e in rows[4].errors)
    assert any("not a valid YYYY-MM-DD" in e for e in rows[5].errors)
    assert any("not found in database or this file" in e for e in rows[6].errors)
    assert any("employment_type" in e for e in rows[7].errors)


def test_catches_circular_managers(db, seed):
    rows = [
        _row(2, emp_code="C1", manager_emp_code="C2"),
        _row(3, emp_code="C2", manager_emp_code="C1"),
        _row(4, emp_code="C3", manager_emp_code="C3"),
    ]
    validate(rows, db)
    assert any("circular" in e for e in rows[0].errors)
    assert any("own manager" in e for e in rows[2].errors)
