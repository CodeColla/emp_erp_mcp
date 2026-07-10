"""
Employee statutory identifiers (Aadhaar / PAN / UAN / PF / ESI / bank).

Numbers are encrypted at rest (api/crypto.py). Two read shapes:
  - masked (default): last-4 digits only — safe for general HR screens
  - full (?reveal=true): decrypted, payroll roles only, audit-logged as a
    sensitive read (DPDP requirement: "who saw whose identifiers")
"""

import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session

from api.audit import log_action
from api.auth import Principal, require_roles
from api.crypto import blind_index
from api.database import get_db
from api.models import Employee, EmployeeStatutoryProfile

router = APIRouter(prefix="/statutory", tags=["statutory"])

_PATTERNS = {
    "aadhaar_number": (re.compile(r"^\d{12}$"), "Aadhaar must be exactly 12 digits"),
    "pan_number": (re.compile(r"^[A-Z]{5}\d{4}[A-Z]$"), "PAN must match AAAAA9999A"),
    "uan_number": (re.compile(r"^\d{12}$"), "UAN must be exactly 12 digits"),
    "bank_ifsc": (re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$"), "IFSC must match AAAA0XXXXXX"),
}


class StatutoryUpsert(BaseModel):
    aadhaar_number: Optional[str] = None
    pan_number: Optional[str] = None
    uan_number: Optional[str] = None
    pf_number: Optional[str] = None
    esi_number: Optional[str] = None
    bank_account_number: Optional[str] = None
    bank_ifsc: Optional[str] = None
    name_as_per_bank: Optional[str] = None

    @field_validator("aadhaar_number", "pan_number", "uan_number", "bank_account_number", "bank_ifsc", mode="before")
    @classmethod
    def _normalize(cls, v):
        if v is None:
            return v
        return re.sub(r"\s+", "", str(v)).upper()

    @field_validator("aadhaar_number", "pan_number", "uan_number", "bank_ifsc")
    @classmethod
    def _validate_format(cls, v, info):
        if v is None:
            return v
        pattern, msg = _PATTERNS[info.field_name]
        if not pattern.match(v):
            raise ValueError(msg)
        return v


class StatutoryMasked(BaseModel):
    employee_id: int
    aadhaar_last4: Optional[str]
    pan_last4: Optional[str]
    bank_account_last4: Optional[str]
    bank_ifsc: Optional[str]
    name_as_per_bank: Optional[str]
    has_uan: bool
    has_pf: bool
    has_esi: bool


class StatutoryFull(StatutoryMasked):
    aadhaar_number: Optional[str]
    pan_number: Optional[str]
    uan_number: Optional[str]
    pf_number: Optional[str]
    esi_number: Optional[str]
    bank_account_number: Optional[str]


def _masked(p: EmployeeStatutoryProfile) -> StatutoryMasked:
    return StatutoryMasked(
        employee_id=p.employee_id,
        aadhaar_last4=p.aadhaar_last4,
        pan_last4=p.pan_last4,
        bank_account_last4=p.bank_account_last4,
        bank_ifsc=p.bank_ifsc,
        name_as_per_bank=p.name_as_per_bank,
        has_uan=p.uan_number is not None,
        has_pf=p.pf_number is not None,
        has_esi=p.esi_number is not None,
    )


@router.get("/{emp_id}")
def get_statutory_profile(
    emp_id: int,
    request: Request,
    reveal: bool = Query(False, description="Return decrypted numbers (payroll roles; audit-logged)"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("hr", "payroll_admin")),
):
    profile = (
        db.query(EmployeeStatutoryProfile)
        .filter(EmployeeStatutoryProfile.employee_id == emp_id)
        .first()
    )
    if not profile:
        raise HTTPException(status_code=404, detail="No statutory profile for this employee")

    if not reveal:
        return _masked(profile)

    log_action(
        db, principal, "read_sensitive", "statutory_profile", emp_id,
        after={"fields": "full_reveal"}, request=request, commit=True,
    )
    return StatutoryFull(
        **_masked(profile).model_dump(),
        aadhaar_number=profile.aadhaar_number,
        pan_number=profile.pan_number,
        uan_number=profile.uan_number,
        pf_number=profile.pf_number,
        esi_number=profile.esi_number,
        bank_account_number=profile.bank_account_number,
    )


@router.put("/{emp_id}", response_model=StatutoryMasked)
def upsert_statutory_profile(
    emp_id: int,
    payload: StatutoryUpsert,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("hr")),
):
    if not db.get(Employee, emp_id):
        raise HTTPException(status_code=404, detail="Employee not found")

    profile = (
        db.query(EmployeeStatutoryProfile)
        .filter(EmployeeStatutoryProfile.employee_id == emp_id)
        .first()
    )
    if not profile:
        profile = EmployeeStatutoryProfile(employee_id=emp_id)
        db.add(profile)

    changed = []
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if value is None:
            continue
        setattr(profile, field, value)
        changed.append(field)
        if field == "aadhaar_number":
            profile.aadhaar_last4 = value[-4:]
            profile.aadhaar_index = blind_index(value)
        elif field == "pan_number":
            profile.pan_last4 = value[-4:]
            profile.pan_index = blind_index(value)
        elif field == "bank_account_number":
            profile.bank_account_last4 = value[-4:]

    log_action(
        db, principal, "update", "statutory_profile", emp_id,
        after={"fields_changed": changed}, request=request,
    )
    db.commit()
    db.refresh(profile)
    return _masked(profile)
