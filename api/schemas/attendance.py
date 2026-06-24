from datetime import date
from typing import Optional, List
from pydantic import BaseModel, ConfigDict


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int
    attendance_date: date
    status: str
    check_in: Optional[str] = None
    check_out: Optional[str] = None
    hours_worked: Optional[float] = None
    notes: Optional[str] = None


class AttendanceBulkItem(BaseModel):
    employee_id: int
    attendance_date: date
    status: str
    check_in: Optional[str] = None
    check_out: Optional[str] = None
    hours_worked: Optional[float] = None
    notes: Optional[str] = None


class AttendanceBulkRequest(BaseModel):
    records: List[AttendanceBulkItem]


class AttendanceUpdate(BaseModel):
    status: Optional[str] = None
    check_in: Optional[str] = None
    check_out: Optional[str] = None
    hours_worked: Optional[float] = None
    notes: Optional[str] = None


class AttendanceSummaryItem(BaseModel):
    status: str
    count: int


class AttendanceSummaryResponse(BaseModel):
    month: int
    year: int
    department_id: Optional[int] = None
    summary: List[AttendanceSummaryItem]
    total_records: int
    avg_hours_worked: Optional[float] = None
