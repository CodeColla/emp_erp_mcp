from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.auth import require_roles
from api.database import get_db
from api.models import Designation
from api.schemas.designation import DesignationCreate, DesignationUpdate, DesignationResponse

router = APIRouter(prefix="/designations", tags=["designations"])


@router.get("/", response_model=List[DesignationResponse])
def list_designations(
    level_band: Optional[str] = None,
    dept_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    q = db.query(Designation).filter(Designation.is_active == True)
    if level_band:
        q = q.filter(Designation.level_band == level_band)
    if dept_id:
        q = q.filter(Designation.department_id == dept_id)
    return q.order_by(Designation.level_band, Designation.title).all()


@router.get("/{desig_id}", response_model=DesignationResponse)
def get_designation(desig_id: int, db: Session = Depends(get_db)):
    d = db.get(Designation, desig_id)
    if not d:
        raise HTTPException(status_code=404, detail="Designation not found")
    return d


@router.post("/", response_model=DesignationResponse, status_code=201, dependencies=[Depends(require_roles("hr"))])
def create_designation(payload: DesignationCreate, db: Session = Depends(get_db)):
    d = Designation(**payload.model_dump())
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


@router.put("/{desig_id}", response_model=DesignationResponse, dependencies=[Depends(require_roles("hr"))])
def update_designation(desig_id: int, payload: DesignationUpdate, db: Session = Depends(get_db)):
    d = db.get(Designation, desig_id)
    if not d:
        raise HTTPException(status_code=404, detail="Designation not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(d, k, v)
    db.commit()
    db.refresh(d)
    return d


@router.delete("/{desig_id}", status_code=204, dependencies=[Depends(require_roles("hr"))])
def delete_designation(desig_id: int, db: Session = Depends(get_db)):
    d = db.get(Designation, desig_id)
    if not d:
        raise HTTPException(status_code=404, detail="Designation not found")
    d.is_active = False
    db.commit()
