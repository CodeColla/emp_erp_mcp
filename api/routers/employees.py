from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import or_

from api.database import get_db
from api.models import (
    Employee, AttendanceRecord, PayrollRecord, LeaveApplication,
    EmployeeSkill, Skill, Certification, AssetAssignment, Asset, Document,
    ProjectAssignment, Project,
)
from api.schemas.employee import EmployeeCreate, EmployeeUpdate, EmployeeResponse, EmployeeListItem
from api.schemas.common import PaginatedResponse
from api.schemas.attendance import AttendanceResponse
from api.schemas.payroll import PayrollResponse, SalaryStructureResponse
from api.schemas.leave import LeaveApplicationResponse

router = APIRouter(prefix="/employees", tags=["employees"])


def _load_employee(emp_id: int, db: Session) -> Employee:
    emp = (
        db.query(Employee)
        .options(
            joinedload(Employee.department),
            joinedload(Employee.designation),
            joinedload(Employee.office),
            joinedload(Employee.manager),
        )
        .filter(Employee.id == emp_id)
        .first()
    )
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    return emp


@router.get("/", response_model=PaginatedResponse[EmployeeListItem])
def list_employees(
    page: int = 1,
    limit: int = 20,
    dept_id: Optional[int] = None,
    office_id: Optional[int] = None,
    designation_id: Optional[int] = None,
    status: Optional[str] = None,
    gender: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = (
        db.query(Employee)
        .options(
            joinedload(Employee.department),
            joinedload(Employee.designation),
            joinedload(Employee.office),
        )
    )
    if dept_id:
        q = q.filter(Employee.department_id == dept_id)
    if office_id:
        q = q.filter(Employee.office_id == office_id)
    if designation_id:
        q = q.filter(Employee.designation_id == designation_id)
    if status:
        q = q.filter(Employee.employment_status == status)
    if gender:
        q = q.filter(Employee.gender == gender)
    if search:
        term = f"%{search}%"
        q = q.filter(
            or_(
                Employee.first_name.ilike(term),
                Employee.last_name.ilike(term),
                Employee.emp_code.ilike(term),
                Employee.office_email.ilike(term),
            )
        )
    total = q.count()
    emps = q.order_by(Employee.emp_code).offset((page - 1) * limit).limit(limit).all()
    return PaginatedResponse(
        data=[EmployeeListItem.model_validate(e) for e in emps],
        total=total, page=page, limit=limit,
    )


@router.get("/{emp_id}", response_model=EmployeeResponse)
def get_employee(emp_id: int, db: Session = Depends(get_db)):
    return EmployeeResponse.model_validate(_load_employee(emp_id, db))


@router.post("/", response_model=EmployeeResponse, status_code=201)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db)):
    emp = Employee(**payload.model_dump())
    db.add(emp)
    db.commit()
    db.refresh(emp)
    return EmployeeResponse.model_validate(_load_employee(emp.id, db))


@router.put("/{emp_id}", response_model=EmployeeResponse)
def update_employee(emp_id: int, payload: EmployeeUpdate, db: Session = Depends(get_db)):
    emp = db.get(Employee, emp_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(emp, k, v)
    db.commit()
    return EmployeeResponse.model_validate(_load_employee(emp_id, db))


@router.patch("/{emp_id}", response_model=EmployeeResponse)
def patch_employee(emp_id: int, payload: EmployeeUpdate, db: Session = Depends(get_db)):
    return update_employee(emp_id, payload, db)


@router.delete("/{emp_id}", status_code=204)
def delete_employee(emp_id: int, db: Session = Depends(get_db)):
    emp = db.get(Employee, emp_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    emp.employment_status = "Resigned"
    db.commit()


@router.get("/{emp_id}/attendance", response_model=List[AttendanceResponse])
def employee_attendance(
    emp_id: int,
    month: Optional[int] = None,
    year: Optional[int] = None,
    db: Session = Depends(get_db),
):
    emp = db.get(Employee, emp_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    q = db.query(AttendanceRecord).filter(AttendanceRecord.employee_id == emp_id)
    if month:
        from sqlalchemy import extract
        q = q.filter(extract("month", AttendanceRecord.attendance_date) == month)
    if year:
        from sqlalchemy import extract
        q = q.filter(extract("year", AttendanceRecord.attendance_date) == year)
    records = q.order_by(AttendanceRecord.attendance_date.desc()).limit(200).all()
    return [AttendanceResponse.model_validate(r) for r in records]


@router.get("/{emp_id}/payroll", response_model=List[PayrollResponse])
def employee_payroll(emp_id: int, db: Session = Depends(get_db)):
    emp = db.get(Employee, emp_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    records = (
        db.query(PayrollRecord)
        .filter(PayrollRecord.employee_id == emp_id)
        .order_by(PayrollRecord.payroll_year.desc(), PayrollRecord.payroll_month.desc())
        .all()
    )
    return [PayrollResponse.model_validate(r) for r in records]


@router.get("/{emp_id}/salary-structure", response_model=Optional[SalaryStructureResponse])
def employee_salary(emp_id: int, db: Session = Depends(get_db)):
    emp = _load_employee(emp_id, db)
    if not emp.salary_structure:
        raise HTTPException(status_code=404, detail="No salary structure found")
    return SalaryStructureResponse.model_validate(emp.salary_structure)


@router.get("/{emp_id}/leaves", response_model=List[LeaveApplicationResponse])
def employee_leaves(emp_id: int, db: Session = Depends(get_db)):
    emp = db.get(Employee, emp_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    apps = (
        db.query(LeaveApplication)
        .filter(LeaveApplication.employee_id == emp_id)
        .order_by(LeaveApplication.created_at.desc())
        .all()
    )
    return [LeaveApplicationResponse.model_validate(a) for a in apps]
