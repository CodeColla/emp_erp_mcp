from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class DepartmentBase(BaseModel):
    name: str
    code: str
    description: Optional[str] = None
    is_active: bool = True


class DepartmentCreate(DepartmentBase):
    head_id: Optional[int] = None
    parent_dept_id: Optional[int] = None


class DepartmentUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None
    head_id: Optional[int] = None
    parent_dept_id: Optional[int] = None
    is_active: Optional[bool] = None


class DepartmentHeadSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    emp_code: str
    first_name: str
    last_name: str


class DepartmentResponse(DepartmentBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    head_id: Optional[int] = None
    parent_dept_id: Optional[int] = None
    created_at: datetime
    headcount: Optional[int] = None
    head: Optional[DepartmentHeadSummary] = None
