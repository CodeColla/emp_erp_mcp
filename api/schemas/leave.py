from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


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
    is_active: bool = True
    counts_calendar_days: bool = False
    half_day_allowed: bool = True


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
    """num_days is deliberately NOT accepted — the server computes it from the
    date range, the org's weekend and the employee's office holidays."""
    leave_type_id: int
    start_date: date
    end_date: date
    reason: Optional[str] = None
    is_half_day: bool = False
    # HR may file on someone's behalf; employees may only file for themselves.
    employee_id: Optional[int] = None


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
    is_half_day: bool = False
    approved_by_id: Optional[int] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    cancelled_at: Optional[datetime] = None
    cancellation_reason: Optional[str] = None
    created_at: datetime
    leave_type: Optional[LeaveTypeResponse] = None
    # Joined for HR/manager queues so the UI needn't fetch each employee.
    emp_code: Optional[str] = None
    employee_name: Optional[str] = None


class LeaveApproveRequest(BaseModel):
    note: Optional[str] = None


class LeaveRejectRequest(BaseModel):
    rejection_reason: str = Field(min_length=1)


class LeaveCancelRequest(BaseModel):
    cancellation_reason: Optional[str] = None


class LeavePreviewRequest(BaseModel):
    leave_type_id: int
    start_date: date
    end_date: date
    is_half_day: bool = False
    employee_id: Optional[int] = None


class LeavePreviewResponse(BaseModel):
    num_days: float
    working_days: float
    holidays: List[str]
    weekend_days_excluded: int
    balance_available: Optional[float] = None
    balance_after: Optional[float] = None
    is_paid: bool
    sufficient: bool
    message: Optional[str] = None


class HolidayResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    holiday_date: date
    name: str
    office_id: Optional[int] = None
    office_name: Optional[str] = None
    is_optional: bool


class HolidayCreate(BaseModel):
    holiday_date: date
    name: str = Field(min_length=2, max_length=150)
    office_id: Optional[int] = None
    is_optional: bool = False
