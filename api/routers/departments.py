from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from api.auth import require_roles
from api.database import get_db
from api.models import Department, Employee, Team
from api.schemas.department import DepartmentCreate, DepartmentUpdate, DepartmentResponse
from api.schemas.common import PaginatedResponse
from api.schemas.employee import EmployeeListItem
from api.schemas.team import TeamResponse

router = APIRouter(prefix="/departments", tags=["departments"])


def _enrich(dept: Department, db: Session) -> DepartmentResponse:
    count = db.query(func.count(Employee.id)).filter(Employee.department_id == dept.id).scalar() or 0
    resp = DepartmentResponse.model_validate(dept)
    resp.headcount = count
    return resp


@router.get("/", response_model=List[DepartmentResponse])
def list_departments(db: Session = Depends(get_db)):
    depts = (
        db.query(Department)
        .options(joinedload(Department.head))
        .filter(Department.is_active == True)
        .order_by(Department.name)
        .all()
    )
    return [_enrich(d, db) for d in depts]


@router.get("/{dept_id}", response_model=DepartmentResponse)
def get_department(dept_id: int, db: Session = Depends(get_db)):
    dept = db.query(Department).options(joinedload(Department.head)).filter(Department.id == dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    return _enrich(dept, db)


@router.post("/", response_model=DepartmentResponse, status_code=201, dependencies=[Depends(require_roles("hr"))])
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db)):
    dept = Department(**payload.model_dump())
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return _enrich(dept, db)


@router.put("/{dept_id}", response_model=DepartmentResponse, dependencies=[Depends(require_roles("hr"))])
def update_department(dept_id: int, payload: DepartmentUpdate, db: Session = Depends(get_db)):
    dept = db.get(Department, dept_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(dept, k, v)
    db.commit()
    db.refresh(dept)
    return _enrich(dept, db)


@router.delete("/{dept_id}", status_code=204, dependencies=[Depends(require_roles("hr"))])
def delete_department(dept_id: int, db: Session = Depends(get_db)):
    dept = db.get(Department, dept_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    dept.is_active = False
    db.commit()


@router.get("/{dept_id}/employees", response_model=PaginatedResponse[EmployeeListItem])
def dept_employees(dept_id: int, page: int = 1, limit: int = 20, status: Optional[str] = None, db: Session = Depends(get_db)):
    dept = db.get(Department, dept_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    q = db.query(Employee).filter(Employee.department_id == dept_id)
    if status:
        q = q.filter(Employee.employment_status == status)
    total = q.count()
    emps = q.offset((page - 1) * limit).limit(limit).all()
    return PaginatedResponse(data=[EmployeeListItem.model_validate(e) for e in emps], total=total, page=page, limit=limit)


@router.get("/{dept_id}/teams", response_model=List[TeamResponse])
def dept_teams(dept_id: int, db: Session = Depends(get_db)):
    dept = db.get(Department, dept_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    teams = db.query(Team).filter(Team.department_id == dept_id, Team.is_active == True).all()
    result = []
    for t in teams:
        resp = TeamResponse.model_validate(t)
        resp.member_count = len([m for m in t.members if m.left_date is None])
        result.append(resp)
    return result
