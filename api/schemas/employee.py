from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, EmailStr


class EmployeeBase(BaseModel):
    emp_code: str
    first_name: str
    last_name: str
    middle_name: Optional[str] = None
    gender: str
    date_of_birth: date
    personal_email: Optional[str] = None
    office_email: str
    phone_personal: Optional[str] = None
    phone_office: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    emergency_contact_rel: Optional[str] = None
    present_address: Optional[str] = None
    permanent_address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    nationality: str = "Indian"
    blood_group: Optional[str] = None
    marital_status: Optional[str] = None
    department_id: int
    designation_id: int
    office_id: int
    manager_id: Optional[int] = None
    employment_status: str = "Active"
    employment_type: str = "Full-Time"
    date_joined: date
    probation_end_date: Optional[date] = None
    confirmation_date: Optional[date] = None
    exit_date: Optional[date] = None
    exit_reason: Optional[str] = None
    linkedin_url: Optional[str] = None


class EmployeeCreate(EmployeeBase):
    pass


class EmployeeUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    middle_name: Optional[str] = None
    gender: Optional[str] = None
    date_of_birth: Optional[date] = None
    personal_email: Optional[str] = None
    office_email: Optional[str] = None
    phone_personal: Optional[str] = None
    phone_office: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    emergency_contact_rel: Optional[str] = None
    present_address: Optional[str] = None
    permanent_address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    blood_group: Optional[str] = None
    marital_status: Optional[str] = None
    department_id: Optional[int] = None
    designation_id: Optional[int] = None
    office_id: Optional[int] = None
    manager_id: Optional[int] = None
    employment_status: Optional[str] = None
    employment_type: Optional[str] = None
    exit_date: Optional[date] = None
    exit_reason: Optional[str] = None
    linkedin_url: Optional[str] = None


class DeptMinimal(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    code: str


class DesigMinimal(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    level_band: str


class OfficeMinimal(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    city: str
    country: str


class ManagerMinimal(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    emp_code: str
    first_name: str
    last_name: str


class EmployeeResponse(EmployeeBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime
    department: Optional[DeptMinimal] = None
    designation: Optional[DesigMinimal] = None
    office: Optional[OfficeMinimal] = None
    manager: Optional[ManagerMinimal] = None


class EmployeeListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    emp_code: str
    first_name: str
    last_name: str
    gender: str
    office_email: str
    employment_status: str
    employment_type: str
    date_joined: date
    department: Optional[DeptMinimal] = None
    designation: Optional[DesigMinimal] = None
    office: Optional[OfficeMinimal] = None
