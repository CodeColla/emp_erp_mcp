from datetime import date
from typing import Optional, List
from pydantic import BaseModel


class AttendanceReportRow(BaseModel):
    employee_id: int
    emp_code: str
    employee_name: str
    department: str
    present: int
    absent: int
    wfh: int
    half_day: int
    on_leave: int
    total_working_days: int
    attendance_pct: float


class AttendanceReportResponse(BaseModel):
    month: int
    year: int
    department_id: Optional[int] = None
    rows: List[AttendanceReportRow]
    total_employees: int
    avg_attendance_pct: float


class PayrollReportRow(BaseModel):
    employee_id: int
    emp_code: str
    employee_name: str
    department: str
    designation: str
    gross_earnings: float
    total_deductions: float
    net_pay: float
    payment_status: str


class PayrollReportResponse(BaseModel):
    month: int
    year: int
    department_id: Optional[int] = None
    rows: List[PayrollReportRow]
    top_earners: Optional[List[PayrollReportRow]] = None
    total_gross: float
    total_deductions: float
    total_net: float
    total_tds: Optional[float] = None
    total_employees: int


class HeadcountReportRow(BaseModel):
    group: str
    count: int
    percentage: float


class HeadcountReportResponse(BaseModel):
    as_of_date: date
    group_by: str
    rows: List[HeadcountReportRow]
    total: int
