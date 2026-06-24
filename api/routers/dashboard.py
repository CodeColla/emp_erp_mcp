from datetime import date, timedelta
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, text, extract

from api.database import get_db
from api.models import Employee, Department, Team, Office, AttendanceRecord
from api.schemas.dashboard import (
    DashboardStats, HeadcountItem, GenderRatioItem,
    NewJoinerItem, BirthdayItem, AttendanceTodayItem, EmploymentTypeSplitItem,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
def stats(db: Session = Depends(get_db)):
    today = date.today()
    total_emp = db.query(func.count(Employee.id)).scalar() or 0
    active_emp = db.query(func.count(Employee.id)).filter(Employee.employment_status == "Active").scalar() or 0
    total_dept = db.query(func.count(Department.id)).filter(Department.is_active == True).scalar() or 0
    total_teams = db.query(func.count(Team.id)).filter(Team.is_active == True).scalar() or 0
    total_offices = db.query(func.count(Office.id)).filter(Office.is_active == True).scalar() or 0
    new_joiners = (
        db.query(func.count(Employee.id))
        .filter(
            extract("month", Employee.date_joined) == today.month,
            extract("year", Employee.date_joined) == today.year,
        )
        .scalar() or 0
    )
    return DashboardStats(
        total_employees=total_emp,
        active_employees=active_emp,
        total_departments=total_dept,
        total_teams=total_teams,
        total_offices=total_offices,
        new_joiners_this_month=new_joiners,
    )


@router.get("/headcount-by-dept", response_model=List[HeadcountItem])
def headcount_by_dept(db: Session = Depends(get_db)):
    rows = (
        db.query(Department.name, func.count(Employee.id).label("cnt"))
        .join(Employee, Employee.department_id == Department.id)
        .filter(Employee.employment_status == "Active")
        .group_by(Department.name)
        .order_by(func.count(Employee.id).desc())
        .all()
    )
    return [HeadcountItem(name=r[0], count=r[1]) for r in rows]


@router.get("/gender-ratio", response_model=List[GenderRatioItem])
def gender_ratio(db: Session = Depends(get_db)):
    rows = (
        db.query(Employee.gender, func.count(Employee.id).label("cnt"))
        .filter(Employee.employment_status == "Active")
        .group_by(Employee.gender)
        .all()
    )
    return [GenderRatioItem(gender=r[0], count=r[1]) for r in rows]


@router.get("/new-joiners", response_model=List[NewJoinerItem])
def new_joiners(db: Session = Depends(get_db)):
    today = date.today()
    emps = (
        db.query(Employee)
        .filter(
            extract("month", Employee.date_joined) == today.month,
            extract("year", Employee.date_joined) == today.year,
        )
        .order_by(Employee.date_joined.desc())
        .limit(20)
        .all()
    )
    return [
        NewJoinerItem(
            id=e.id,
            emp_code=e.emp_code,
            first_name=e.first_name,
            last_name=e.last_name,
            date_joined=str(e.date_joined),
            department_name=e.department.name if e.department else "",
            designation_title=e.designation.title if e.designation else "",
        )
        for e in emps
    ]


@router.get("/upcoming-birthdays", response_model=List[BirthdayItem])
def upcoming_birthdays(db: Session = Depends(get_db)):
    today = date.today()
    # SQLite: compare strftime('%m-%d', date_of_birth) over a 7-day window
    upcoming = []
    for delta in range(0, 8):
        target = today + timedelta(days=delta)
        mm_dd = target.strftime("%m-%d")
        emps = (
            db.query(Employee)
            .filter(
                func.strftime("%m-%d", Employee.date_of_birth) == mm_dd,
                Employee.employment_status == "Active",
            )
            .all()
        )
        for e in emps:
            upcoming.append(BirthdayItem(
                id=e.id,
                emp_code=e.emp_code,
                first_name=e.first_name,
                last_name=e.last_name,
                date_of_birth=str(e.date_of_birth),
                department_name=e.department.name if e.department else "",
            ))
    return upcoming[:20]


@router.get("/attendance-today", response_model=List[AttendanceTodayItem])
def attendance_today(db: Session = Depends(get_db)):
    today = date.today()
    rows = (
        db.query(AttendanceRecord.status, func.count(AttendanceRecord.id).label("cnt"))
        .filter(AttendanceRecord.attendance_date == today)
        .group_by(AttendanceRecord.status)
        .all()
    )
    return [AttendanceTodayItem(status=r[0], count=r[1]) for r in rows]


@router.get("/headcount-by-office", response_model=List[HeadcountItem])
def headcount_by_office(db: Session = Depends(get_db)):
    rows = (
        db.query(Office.name, func.count(Employee.id).label("cnt"))
        .join(Employee, Employee.office_id == Office.id)
        .filter(Employee.employment_status == "Active")
        .group_by(Office.name)
        .order_by(func.count(Employee.id).desc())
        .all()
    )
    return [HeadcountItem(name=r[0], count=r[1]) for r in rows]


@router.get("/employment-type-split", response_model=List[EmploymentTypeSplitItem])
def employment_type_split(db: Session = Depends(get_db)):
    rows = (
        db.query(Employee.employment_type, func.count(Employee.id).label("cnt"))
        .filter(Employee.employment_status == "Active")
        .group_by(Employee.employment_type)
        .all()
    )
    return [EmploymentTypeSplitItem(employment_type=r[0], count=r[1]) for r in rows]
