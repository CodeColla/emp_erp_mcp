"""
Excel → employees importer. This is how real HR data enters the system
(replacing populate.py, which stays for dev fixtures only).

Workflow (safety first — HR signs off on the dry-run report before committing):
  1. python -m api.importers.employees --make-template roster.xlsx
  2. HR fills the sheet (one row per employee)
  3. python -m api.importers.employees roster.xlsx            # dry-run: report only
  4. python -m api.importers.employees roster.xlsx --commit   # writes to DB

Validations: required fields, date parsing, email format, duplicates
(in-file AND against the DB), unknown department/designation/office names,
unresolvable or circular manager references. Errors block --commit; warnings
don't. Managers may reference emp_codes defined in the same file (two-pass
insert: employees first, manager links second).
"""

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Dict, List, Optional

from openpyxl import Workbook, load_workbook

from api.database import SessionLocal
from api.models import Department, Designation, Employee, Office

REQUIRED = [
    "emp_code", "first_name", "last_name", "gender", "date_of_birth",
    "office_email", "date_joined", "department", "designation", "office",
]
OPTIONAL = [
    "manager_emp_code", "employment_type", "employment_status",
    "personal_email", "phone_personal", "city", "state", "pincode",
    "present_address", "blood_group", "marital_status",
]
COLUMNS = REQUIRED + OPTIONAL

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
EMPLOYMENT_TYPES = {"Full-Time", "Part-Time", "Contract", "Intern"}
EMPLOYMENT_STATUSES = {"Active", "Probation", "On-Leave", "Resigned", "Terminated"}

EXAMPLE_ROW = [
    "EMP2001", "Asha", "Verma", "Female", "1992-04-18",
    "asha.verma@company.in", "2024-06-01", "Human Resources", "HR Manager",
    "Pune", "", "Full-Time", "Active", "asha.v@gmail.com", "9812345678",
    "Pune", "Maharashtra", "411001", "12 MG Road", "B+", "Married",
]


@dataclass
class Row:
    line: int  # Excel row number (1-based, headers on row 1)
    data: Dict[str, Optional[str]]
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def make_template(path: str) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "employees"
    ws.append(COLUMNS)
    ws.append(EXAMPLE_ROW)
    for cell in ws[1]:
        cell.font = cell.font.copy(bold=True)
    wb.save(path)
    print(f"Template written to {path}")
    print(f"Required columns: {', '.join(REQUIRED)}")
    print("Delete the example row before importing. Dates: YYYY-MM-DD.")


def _cell_str(value) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
    s = str(value).strip()
    return s or None


def _parse_date(value: str, field_name: str, row: Row) -> Optional[date]:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        row.errors.append(f"{field_name}: '{value}' is not a valid YYYY-MM-DD date")
        return None


def load_rows(path: str) -> List[Row]:
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    header = [(_cell_str(c) or "").lower() for c in next(ws.iter_rows(min_row=1, max_row=1, values_only=True))]
    missing_cols = [c for c in REQUIRED if c not in header]
    if missing_cols:
        sys.exit(f"Sheet is missing required columns: {', '.join(missing_cols)}\n"
                 f"Generate a fresh template with --make-template.")

    rows: List[Row] = []
    for i, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        data = {header[j]: _cell_str(values[j]) if j < len(values) else None for j in range(len(header))}
        if not any(data.values()):
            continue  # skip fully blank rows
        rows.append(Row(line=i, data=data))
    return rows


def validate(rows: List[Row], db) -> None:
    departments = {d.name.lower(): d.id for d in db.query(Department).all()}
    designations = {d.title.lower(): d.id for d in db.query(Designation).all()}
    offices = {o.name.lower(): o.id for o in db.query(Office).all()}
    db_emp_codes = {code for (code,) in db.query(Employee.emp_code).all()}
    db_emails = {e.lower() for (e,) in db.query(Employee.office_email).all()}

    seen_codes: Dict[str, int] = {}
    seen_emails: Dict[str, int] = {}
    file_codes = {r.data.get("emp_code") for r in rows if r.data.get("emp_code")}

    for row in rows:
        d = row.data
        for col in REQUIRED:
            if not d.get(col):
                row.errors.append(f"{col} is required")
        code, email = d.get("emp_code"), (d.get("office_email") or "").lower()

        if code:
            if code in db_emp_codes:
                row.errors.append(f"emp_code {code} already exists in the database")
            if code in seen_codes:
                row.errors.append(f"emp_code {code} duplicated in file (also row {seen_codes[code]})")
            seen_codes[code] = row.line

        if email:
            if not EMAIL_RE.match(email):
                row.errors.append(f"office_email '{email}' is not a valid email")
            if email in db_emails:
                row.errors.append(f"office_email {email} already exists in the database")
            if email in seen_emails:
                row.errors.append(f"office_email {email} duplicated in file (also row {seen_emails[email]})")
            seen_emails[email] = row.line

        for col, lookup in (("department", departments), ("designation", designations), ("office", offices)):
            name = d.get(col)
            if name and name.lower() not in lookup:
                row.errors.append(f"{col} '{name}' not found — create it first or fix the spelling")

        dob = _parse_date(d["date_of_birth"], "date_of_birth", row) if d.get("date_of_birth") else None
        doj = _parse_date(d["date_joined"], "date_joined", row) if d.get("date_joined") else None
        if dob:
            age = (date.today() - dob).days / 365.25
            if not 16 <= age <= 80:
                row.warnings.append(f"date_of_birth implies age {age:.0f} — double-check")
        if doj and doj > date.today():
            row.warnings.append(f"date_joined {doj} is in the future")

        etype = d.get("employment_type")
        if etype and etype not in EMPLOYMENT_TYPES:
            row.errors.append(f"employment_type '{etype}' must be one of {sorted(EMPLOYMENT_TYPES)}")
        estatus = d.get("employment_status")
        if estatus and estatus not in EMPLOYMENT_STATUSES:
            row.errors.append(f"employment_status '{estatus}' must be one of {sorted(EMPLOYMENT_STATUSES)}")

        mgr = d.get("manager_emp_code")
        if mgr and mgr not in db_emp_codes and mgr not in file_codes:
            row.errors.append(f"manager_emp_code {mgr} not found in database or this file")
        if mgr and mgr == code:
            row.errors.append("employee cannot be their own manager")

    # Circular manager chains among file rows (A→B→A)
    graph = {r.data.get("emp_code"): r.data.get("manager_emp_code") for r in rows if r.data.get("emp_code")}
    by_code = {r.data.get("emp_code"): r for r in rows if r.data.get("emp_code")}
    for start in graph:
        seen, node = set(), start
        while node in graph and graph[node]:
            if node in seen:
                by_code[start].errors.append(f"circular manager chain involving {node}")
                break
            seen.add(node)
            node = graph[node]


def report(rows: List[Row]) -> int:
    n_err = sum(1 for r in rows if r.errors)
    n_warn = sum(1 for r in rows if r.warnings and not r.errors)
    print(f"\n{'='*64}\nImport validation report — {len(rows)} data rows")
    print(f"  OK: {len(rows) - n_err}   errors: {n_err}   warnings-only: {n_warn}\n{'='*64}")
    for r in rows:
        for e in r.errors:
            print(f"  row {r.line}  ERROR    {e}")
        for w in r.warnings:
            print(f"  row {r.line}  warning  {w}")
    return n_err


def commit(rows: List[Row], db) -> int:
    departments = {d.name.lower(): d.id for d in db.query(Department).all()}
    designations = {d.title.lower(): d.id for d in db.query(Designation).all()}
    offices = {o.name.lower(): o.id for o in db.query(Office).all()}

    # Pass 1 — create employees (no manager links yet)
    created: Dict[str, Employee] = {}
    for r in rows:
        d = r.data
        emp = Employee(
            emp_code=d["emp_code"],
            first_name=d["first_name"],
            last_name=d["last_name"],
            gender=d["gender"],
            date_of_birth=datetime.strptime(d["date_of_birth"], "%Y-%m-%d").date(),
            office_email=d["office_email"].lower(),
            personal_email=(d.get("personal_email") or None),
            phone_personal=d.get("phone_personal"),
            date_joined=datetime.strptime(d["date_joined"], "%Y-%m-%d").date(),
            department_id=departments[d["department"].lower()],
            designation_id=designations[d["designation"].lower()],
            office_id=offices[d["office"].lower()],
            employment_type=d.get("employment_type") or "Full-Time",
            employment_status=d.get("employment_status") or "Active",
            city=d.get("city"),
            state=d.get("state"),
            pincode=d.get("pincode"),
            present_address=d.get("present_address"),
            blood_group=d.get("blood_group"),
            marital_status=d.get("marital_status"),
        )
        db.add(emp)
        created[emp.emp_code] = emp
    db.flush()

    # Pass 2 — manager links (may point at rows created above or existing DB rows)
    for r in rows:
        mgr_code = r.data.get("manager_emp_code")
        if not mgr_code:
            continue
        mgr = created.get(mgr_code) or db.query(Employee).filter(Employee.emp_code == mgr_code).first()
        created[r.data["emp_code"]].manager_id = mgr.id

    db.commit()
    return len(created)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m api.importers.employees")
    parser.add_argument("file", nargs="?", help="Excel file to import")
    parser.add_argument("--commit", action="store_true",
                        help="Write to the database (default is dry-run report only)")
    parser.add_argument("--make-template", metavar="OUT.xlsx",
                        help="Write an empty import template and exit")
    args = parser.parse_args()

    if args.make_template:
        make_template(args.make_template)
        return
    if not args.file:
        parser.error("provide an Excel file, or --make-template OUT.xlsx")

    rows = load_rows(args.file)
    if not rows:
        sys.exit("No data rows found in the sheet.")

    db = SessionLocal()
    try:
        validate(rows, db)
        n_err = report(rows)
        if not args.commit:
            print("\nDry-run only — nothing written. Re-run with --commit to import.")
            return
        if n_err:
            sys.exit(f"\nRefusing to import: {n_err} row(s) have errors. Fix them and re-run.")
        n = commit(rows, db)
        print(f"\nImported {n} employees.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
