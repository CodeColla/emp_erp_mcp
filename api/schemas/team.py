from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict


class TeamBase(BaseModel):
    name: str
    code: str
    description: Optional[str] = None
    department_id: int
    product_type: str
    team_lead_id: Optional[int] = None
    is_active: bool = True


class TeamCreate(TeamBase):
    pass


class TeamUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    product_type: Optional[str] = None
    team_lead_id: Optional[int] = None
    is_active: Optional[bool] = None


class TeamMemberBase(BaseModel):
    employee_id: int
    role: str = "Member"
    joined_date: date


class TeamMemberCreate(TeamMemberBase):
    pass


class EmployeeMini(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    emp_code: str
    first_name: str
    last_name: str
    office_email: str


class TeamMemberResponse(TeamMemberBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    team_id: int
    left_date: Optional[date] = None
    employee: Optional[EmployeeMini] = None


class DeptMini(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    code: str


class TeamResponse(TeamBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    member_count: Optional[int] = None
    department: Optional[DeptMini] = None
    team_lead: Optional[EmployeeMini] = None
    members: Optional[List[TeamMemberResponse]] = None
