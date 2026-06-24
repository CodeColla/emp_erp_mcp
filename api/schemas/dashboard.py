from typing import List, Optional
from pydantic import BaseModel


class DashboardStats(BaseModel):
    total_employees: int
    active_employees: int
    total_departments: int
    total_teams: int
    total_offices: int
    new_joiners_this_month: int


class HeadcountItem(BaseModel):
    name: str
    count: int


class GenderRatioItem(BaseModel):
    gender: str
    count: int


class NewJoinerItem(BaseModel):
    id: int
    emp_code: str
    first_name: str
    last_name: str
    date_joined: str
    department_name: str
    designation_title: str


class BirthdayItem(BaseModel):
    id: int
    emp_code: str
    first_name: str
    last_name: str
    date_of_birth: str
    department_name: str


class AttendanceTodayItem(BaseModel):
    status: str
    count: int


class EmploymentTypeSplitItem(BaseModel):
    employment_type: str
    count: int
