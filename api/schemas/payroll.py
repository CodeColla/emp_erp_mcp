from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class SalaryStructureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int
    effective_from: date
    ctc_annual: float
    basic_monthly: float
    hra_monthly: float
    special_allowance: float
    travel_allowance: float
    medical_allowance: float
    lta_monthly: float
    pf_employee: float
    pf_employer: float
    professional_tax: float
    tds_monthly: float
    gratuity_monthly: float
    gross_monthly: float
    net_monthly: float
    updated_at: datetime


class PayrollResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int
    payroll_month: int
    payroll_year: int
    days_in_month: int
    days_worked: int
    days_absent: int
    days_leave: int
    days_wfh: int
    basic_paid: float
    hra_paid: float
    special_allowance: float
    travel_allowance: float
    medical_allowance: float
    lta_paid: float
    gross_earnings: float
    pf_deduction: float
    professional_tax: float
    tds_deduction: float
    other_deductions: float
    total_deductions: float
    net_pay: float
    payment_status: str
    payment_date: Optional[date] = None


class PayrollGenerateRequest(BaseModel):
    month: int
    year: int
    department_id: Optional[int] = None
