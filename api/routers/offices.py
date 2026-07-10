from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, select

from api.auth import require_roles
from api.database import get_db
from api.models import Office, Employee
from api.schemas.office import OfficeCreate, OfficeUpdate, OfficeResponse
from api.schemas.common import PaginatedResponse
from api.schemas.employee import EmployeeListItem

router = APIRouter(prefix="/offices", tags=["offices"])


def _with_headcount(office: Office, db: Session) -> OfficeResponse:
    count = db.query(func.count(Employee.id)).filter(Employee.office_id == office.id).scalar() or 0
    resp = OfficeResponse.model_validate(office)
    resp.headcount = count
    return resp


@router.get("/", response_model=List[OfficeResponse])
def list_offices(db: Session = Depends(get_db)):
    offices = db.query(Office).filter(Office.is_active == True).order_by(Office.name).all()
    return [_with_headcount(o, db) for o in offices]


@router.get("/{office_id}", response_model=OfficeResponse)
def get_office(office_id: int, db: Session = Depends(get_db)):
    office = db.get(Office, office_id)
    if not office:
        raise HTTPException(status_code=404, detail="Office not found")
    return _with_headcount(office, db)


@router.post("/", response_model=OfficeResponse, status_code=201, dependencies=[Depends(require_roles("hr"))])
def create_office(payload: OfficeCreate, db: Session = Depends(get_db)):
    office = Office(**payload.model_dump())
    db.add(office)
    db.commit()
    db.refresh(office)
    return _with_headcount(office, db)


@router.put("/{office_id}", response_model=OfficeResponse, dependencies=[Depends(require_roles("hr"))])
def update_office(office_id: int, payload: OfficeUpdate, db: Session = Depends(get_db)):
    office = db.get(Office, office_id)
    if not office:
        raise HTTPException(status_code=404, detail="Office not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(office, k, v)
    db.commit()
    db.refresh(office)
    return _with_headcount(office, db)


@router.delete("/{office_id}", status_code=204, dependencies=[Depends(require_roles("hr"))])
def delete_office(office_id: int, db: Session = Depends(get_db)):
    office = db.get(Office, office_id)
    if not office:
        raise HTTPException(status_code=404, detail="Office not found")
    office.is_active = False
    db.commit()


@router.get("/{office_id}/employees", response_model=PaginatedResponse[EmployeeListItem])
def office_employees(office_id: int, page: int = 1, limit: int = 20, db: Session = Depends(get_db)):
    office = db.get(Office, office_id)
    if not office:
        raise HTTPException(status_code=404, detail="Office not found")
    q = db.query(Employee).filter(Employee.office_id == office_id)
    total = q.count()
    emps = q.offset((page - 1) * limit).limit(limit).all()
    return PaginatedResponse(data=[EmployeeListItem.model_validate(e) for e in emps], total=total, page=page, limit=limit)
