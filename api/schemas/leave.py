from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class LeaveTypeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str
    days_per_year: int
    is_paid: bool
    requires_approval: bool
    carry_forward: bool
    max_carry_forward: int


class LeaveBalanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int
    leave_type_id: int
    year: int
    allocated: float
    used: float
    pending: float
    balance: float
    leave_type: Optional[LeaveTypeResponse] = None


class LeaveApplicationCreate(BaseModel):
    employee_id: int
    leave_type_id: int
    start_date: date
    end_date: date
    num_days: float
    reason: Optional[str] = None


class LeaveApplicationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int
    leave_type_id: int
    start_date: date
    end_date: date
    num_days: float
    reason: Optional[str] = None
    status: str
    approved_by_id: Optional[int] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    leave_type: Optional[LeaveTypeResponse] = None


class LeaveApproveRequest(BaseModel):
    pass


class LeaveRejectRequest(BaseModel):
    rejection_reason: str
