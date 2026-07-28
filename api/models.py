from datetime import datetime, date
from typing import Optional, List
from sqlalchemy import (
    Integer, String, Boolean, Date, DateTime, Numeric, Text, JSON,
    ForeignKey, UniqueConstraint, Index, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship, Mapped, mapped_column, declared_attr
from api.database import Base
from api.crypto import EncryptedString

# JSON that upgrades to JSONB on Postgres (queryable/indexable), plain JSON on SQLite.
PortableJSON = JSON().with_variant(JSONB(), "postgresql")


# ─────────────────────────────────────────────────────────────────────────────
# Multi-tenancy — every business row belongs to exactly one Organization.
# Isolation is enforced globally in api/database.py (read filter + write stamp),
# so models only need to declare that they are org-scoped via this mixin.
# ─────────────────────────────────────────────────────────────────────────────

class OrgScoped:
    """Mixin marking a model as tenant-scoped. Adds an indexed org_id FK."""

    @declared_attr
    def org_id(cls) -> Mapped[int]:
        return mapped_column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    legal_name: Mapped[Optional[str]] = mapped_column(String(250))
    gstin: Mapped[Optional[str]] = mapped_column(String(15))
    pan: Mapped[Optional[str]] = mapped_column(String(10))
    cin: Mapped[Optional[str]] = mapped_column(String(21))
    address: Mapped[Optional[str]] = mapped_column(Text)
    city: Mapped[Optional[str]] = mapped_column(String(100))
    state: Mapped[Optional[str]] = mapped_column(String(100))
    pincode: Mapped[Optional[str]] = mapped_column(String(10))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    # ── Per-organization settings (Administration → Settings) ────────────────
    # Localization
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="INR")
    timezone: Mapped[str] = mapped_column(String(50), nullable=False, default="Asia/Kolkata")
    fiscal_year_start_month: Mapped[int] = mapped_column(Integer, nullable=False, default=4)  # Apr–Mar
    # Security / compliance posture
    mask_pii_by_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    require_2fa: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    audit_retention_years: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    # Document vault policy
    doc_expiry_alert_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    # Leave policy: which weekdays are non-working (Mon=0 … Sun=6), and how far
    # back an employee may self-apply (HR is never limited).
    weekend_days: Mapped[list] = mapped_column(PortableJSON, nullable=False, default=lambda: [5, 6])
    leave_backdate_limit_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)


class OrgMembership(Base):
    """A user's membership of one organization: their role(s) and data scope
    THERE. The same user may be super_admin in one org and hr in another.
    Not OrgScoped — it is the mapping that defines scoping."""

    __tablename__ = "org_memberships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    org_id: Mapped[int] = mapped_column(Integer, ForeignKey("organizations.id"), nullable=False)
    roles: Mapped[list] = mapped_column(PortableJSON, nullable=False, default=list)
    # Office/location scope: org-wide, or limited to scope_office_ids.
    is_org_wide: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    scope_office_ids: Mapped[list] = mapped_column(PortableJSON, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    organization: Mapped["Organization"] = relationship("Organization")

    __table_args__ = (UniqueConstraint("user_id", "org_id", name="uq_membership_user_org"),)


class Office(OrgScoped, Base):
    __tablename__ = "offices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    country: Mapped[str] = mapped_column(String(100), nullable=False, default="India")
    address: Mapped[Optional[str]] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(String(50), nullable=False, default="Asia/Kolkata")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    employees: Mapped[List["Employee"]] = relationship("Employee", back_populates="office")


class Department(OrgScoped, Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    head_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("employees.id", use_alter=True, name="fk_dept_head"), nullable=True
    )
    parent_dept_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("departments.id"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    head: Mapped[Optional["Employee"]] = relationship(
        "Employee", foreign_keys=[head_id], back_populates="headed_department"
    )
    employees: Mapped[List["Employee"]] = relationship(
        "Employee", foreign_keys="Employee.department_id", back_populates="department"
    )
    teams: Mapped[List["Team"]] = relationship("Team", back_populates="department")
    designations: Mapped[List["Designation"]] = relationship("Designation", back_populates="department")


class Designation(OrgScoped, Base):
    __tablename__ = "designations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    level_band: Mapped[str] = mapped_column(String(5), nullable=False)
    department_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("departments.id"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    department: Mapped[Optional["Department"]] = relationship("Department", back_populates="designations")
    employees: Mapped[List["Employee"]] = relationship("Employee", back_populates="designation")


class Employee(OrgScoped, Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    emp_code: Mapped[str] = mapped_column(String(20), nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    middle_name: Mapped[Optional[str]] = mapped_column(String(100))
    gender: Mapped[str] = mapped_column(String(20), nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    personal_email: Mapped[Optional[str]] = mapped_column(String(200))
    office_email: Mapped[str] = mapped_column(String(200), nullable=False)
    phone_personal: Mapped[Optional[str]] = mapped_column(String(20))
    phone_office: Mapped[Optional[str]] = mapped_column(String(20))
    emergency_contact_name: Mapped[Optional[str]] = mapped_column(String(150))
    emergency_contact_phone: Mapped[Optional[str]] = mapped_column(String(20))
    emergency_contact_rel: Mapped[Optional[str]] = mapped_column(String(50))
    present_address: Mapped[Optional[str]] = mapped_column(Text)
    permanent_address: Mapped[Optional[str]] = mapped_column(Text)
    city: Mapped[Optional[str]] = mapped_column(String(100))
    state: Mapped[Optional[str]] = mapped_column(String(100))
    pincode: Mapped[Optional[str]] = mapped_column(String(10))
    nationality: Mapped[str] = mapped_column(String(50), nullable=False, default="Indian")
    photo_url: Mapped[Optional[str]] = mapped_column(String(500))
    blood_group: Mapped[Optional[str]] = mapped_column(String(5))
    marital_status: Mapped[Optional[str]] = mapped_column(String(20))
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False)
    designation_id: Mapped[int] = mapped_column(Integer, ForeignKey("designations.id"), nullable=False)
    office_id: Mapped[int] = mapped_column(Integer, ForeignKey("offices.id"), nullable=False)
    manager_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("employees.id"), nullable=True)
    employment_status: Mapped[str] = mapped_column(String(30), nullable=False, default="Active")
    employment_type: Mapped[str] = mapped_column(String(30), nullable=False, default="Full-Time")
    date_joined: Mapped[date] = mapped_column(Date, nullable=False)
    probation_end_date: Mapped[Optional[date]] = mapped_column(Date)
    confirmation_date: Mapped[Optional[date]] = mapped_column(Date)
    exit_date: Mapped[Optional[date]] = mapped_column(Date)
    exit_reason: Mapped[Optional[str]] = mapped_column(Text)
    linkedin_url: Mapped[Optional[str]] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now(), onupdate=func.now())

    department: Mapped["Department"] = relationship(
        "Department", foreign_keys=[department_id], back_populates="employees"
    )
    designation: Mapped["Designation"] = relationship("Designation", back_populates="employees")
    office: Mapped["Office"] = relationship("Office", back_populates="employees")
    manager: Mapped[Optional["Employee"]] = relationship(
        "Employee", foreign_keys=[manager_id], remote_side="Employee.id", back_populates="direct_reports"
    )
    direct_reports: Mapped[List["Employee"]] = relationship(
        "Employee", foreign_keys=[manager_id], back_populates="manager"
    )
    headed_department: Mapped[Optional["Department"]] = relationship(
        "Department", foreign_keys="Department.head_id", back_populates="head"
    )
    team_memberships: Mapped[List["TeamMember"]] = relationship("TeamMember", back_populates="employee")
    salary_structure: Mapped[Optional["SalaryStructure"]] = relationship("SalaryStructure", back_populates="employee", uselist=False)
    payroll_records: Mapped[List["PayrollRecord"]] = relationship("PayrollRecord", back_populates="employee")
    attendance_records: Mapped[List["AttendanceRecord"]] = relationship("AttendanceRecord", back_populates="employee")
    leave_balances: Mapped[List["LeaveBalance"]] = relationship("LeaveBalance", back_populates="employee")
    leave_applications: Mapped[List["LeaveApplication"]] = relationship(
        "LeaveApplication", foreign_keys="LeaveApplication.employee_id", back_populates="employee"
    )
    employee_skills: Mapped[List["EmployeeSkill"]] = relationship("EmployeeSkill", back_populates="employee")
    certifications: Mapped[List["Certification"]] = relationship("Certification", back_populates="employee")
    project_assignments: Mapped[List["ProjectAssignment"]] = relationship("ProjectAssignment", back_populates="employee")
    asset_assignments: Mapped[List["AssetAssignment"]] = relationship("AssetAssignment", back_populates="employee")
    documents: Mapped[List["Document"]] = relationship("Document", back_populates="employee")

    __table_args__ = (
        # Natural keys are unique PER ORGANIZATION (two orgs may both use EMP0001).
        UniqueConstraint("org_id", "emp_code", name="uq_emp_org_code"),
        UniqueConstraint("org_id", "office_email", name="uq_emp_org_email"),
        Index("ix_emp_dept", "department_id"),
        Index("ix_emp_office", "office_id"),
        Index("ix_emp_manager", "manager_id"),
        Index("ix_emp_status", "employment_status"),
    )


class Team(OrgScoped, Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False)
    product_type: Mapped[str] = mapped_column(String(30), nullable=False)
    team_lead_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("employees.id"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    department: Mapped["Department"] = relationship("Department", back_populates="teams")
    team_lead: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[team_lead_id])
    members: Mapped[List["TeamMember"]] = relationship("TeamMember", back_populates="team")


class TeamMember(OrgScoped, Base):
    __tablename__ = "team_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_id: Mapped[int] = mapped_column(Integer, ForeignKey("teams.id"), nullable=False)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False, default="Member")
    joined_date: Mapped[date] = mapped_column(Date, nullable=False)
    left_date: Mapped[Optional[date]] = mapped_column(Date)

    team: Mapped["Team"] = relationship("Team", back_populates="members")
    employee: Mapped["Employee"] = relationship("Employee", back_populates="team_memberships")

    __table_args__ = (UniqueConstraint("team_id", "employee_id", name="uq_team_employee"),)


class SalaryStructure(OrgScoped, Base):
    __tablename__ = "salary_structures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Not unique per employee: effective-dated rows form a revision history.
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    ctc_annual: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    basic_monthly: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    hra_monthly: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    special_allowance: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    travel_allowance: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    medical_allowance: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    lta_monthly: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    pf_employee: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    pf_employer: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    professional_tax: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False, default=200)
    tds_monthly: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    gratuity_monthly: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    gross_monthly: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    net_monthly: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now(), onupdate=func.now())

    employee: Mapped["Employee"] = relationship("Employee", back_populates="salary_structure")


class PayrollRun(OrgScoped, Base):
    """A monthly payroll cycle. Records belong to a run; a finalized run is
    immutable (Draft → Review → Finalized → Paid)."""

    __tablename__ = "payroll_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    payroll_month: Mapped[int] = mapped_column(Integer, nullable=False)
    payroll_year: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Draft")  # Draft|Review|Finalized|Paid
    employee_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_gross: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False, default=0)
    total_deductions: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False, default=0)
    total_net: Mapped[float] = mapped_column(Numeric(16, 2), nullable=False, default=0)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    finalized_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    finalized_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    records: Mapped[List["PayrollRecord"]] = relationship("PayrollRecord", back_populates="run")

    __table_args__ = (UniqueConstraint("payroll_month", "payroll_year", name="uq_payroll_run_period"),)


class PayrollRecord(OrgScoped, Base):
    __tablename__ = "payroll_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("payroll_runs.id"), nullable=True, index=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    payroll_month: Mapped[int] = mapped_column(Integer, nullable=False)
    payroll_year: Mapped[int] = mapped_column(Integer, nullable=False)
    days_in_month: Mapped[int] = mapped_column(Integer, nullable=False)
    days_worked: Mapped[int] = mapped_column(Integer, nullable=False)
    days_absent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    days_leave: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    days_wfh: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    basic_paid: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    hra_paid: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    special_allowance: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    travel_allowance: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    medical_allowance: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    lta_paid: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    gross_earnings: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    pf_deduction: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    professional_tax: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False, default=200)
    tds_deduction: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    other_deductions: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    total_deductions: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    net_pay: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Pending")
    payment_date: Mapped[Optional[date]] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    employee: Mapped["Employee"] = relationship("Employee", back_populates="payroll_records")
    run: Mapped[Optional["PayrollRun"]] = relationship("PayrollRun", back_populates="records")

    __table_args__ = (
        UniqueConstraint("employee_id", "payroll_month", "payroll_year", name="uq_payroll_emp_month"),
        Index("ix_payroll_month_year", "payroll_month", "payroll_year"),
    )


class AttendanceRecord(OrgScoped, Base):
    __tablename__ = "attendance_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    check_in: Mapped[Optional[str]] = mapped_column(String(10))
    check_out: Mapped[Optional[str]] = mapped_column(String(10))
    hours_worked: Mapped[Optional[float]] = mapped_column(Numeric(5, 2))
    notes: Mapped[Optional[str]] = mapped_column(Text)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="attendance_records")

    __table_args__ = (
        UniqueConstraint("employee_id", "attendance_date", name="uq_attendance_emp_date"),
        Index("ix_attendance_date", "attendance_date"),
        Index("ix_attendance_emp_date", "employee_id", "attendance_date"),
    )


class Holiday(OrgScoped, Base):
    """A non-working day. office_id NULL = applies to the whole organization;
    set it to make a holiday state/office-specific (e.g. Kannada Rajyotsava for
    Bengaluru only). Optional/restricted holidays are listed but do NOT reduce
    the working-day count."""

    __tablename__ = "holidays"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    office_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("offices.id"), nullable=True)
    is_optional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    office: Mapped[Optional["Office"]] = relationship("Office")

    __table_args__ = (
        UniqueConstraint("org_id", "office_id", "holiday_date", "name", name="uq_holiday_scope_date"),
        Index("ix_holiday_date", "holiday_date"),
    )


class LeaveType(OrgScoped, Base):
    __tablename__ = "leave_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(10), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    days_per_year: Mapped[int] = mapped_column(Integer, nullable=False)
    is_paid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    carry_forward: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_carry_forward: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Whole calendar days (maternity) vs working days only (casual/earned).
    counts_calendar_days: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    half_day_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    balances: Mapped[List["LeaveBalance"]] = relationship("LeaveBalance", back_populates="leave_type")
    applications: Mapped[List["LeaveApplication"]] = relationship("LeaveApplication", back_populates="leave_type")

    # Leave codes are unique per organization (the multi-tenancy migration
    # dropped the old global unique and never replaced it).
    __table_args__ = (UniqueConstraint("org_id", "code", name="uq_leave_type_org_code"),)


class LeaveBalance(OrgScoped, Base):
    __tablename__ = "leave_balances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    leave_type_id: Mapped[int] = mapped_column(Integer, ForeignKey("leave_types.id"), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    allocated: Mapped[float] = mapped_column(Numeric(5, 1), nullable=False)
    used: Mapped[float] = mapped_column(Numeric(5, 1), nullable=False, default=0)
    pending: Mapped[float] = mapped_column(Numeric(5, 1), nullable=False, default=0)
    balance: Mapped[float] = mapped_column(Numeric(5, 1), nullable=False)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="leave_balances")
    leave_type: Mapped["LeaveType"] = relationship("LeaveType", back_populates="balances")

    __table_args__ = (UniqueConstraint("employee_id", "leave_type_id", "year", name="uq_leave_balance"),)


class LeaveApplication(OrgScoped, Base):
    __tablename__ = "leave_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    leave_type_id: Mapped[int] = mapped_column(Integer, ForeignKey("leave_types.id"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    num_days: Mapped[float] = mapped_column(Numeric(4, 1), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Pending")
    approved_by_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("employees.id"), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    # Half-day applies to single-date requests (num_days = 0.5).
    is_half_day: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    applied_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text)

    employee: Mapped["Employee"] = relationship(
        "Employee", foreign_keys=[employee_id], back_populates="leave_applications"
    )
    leave_type: Mapped["LeaveType"] = relationship("LeaveType", back_populates="applications")
    approved_by: Mapped[Optional["Employee"]] = relationship("Employee", foreign_keys=[approved_by_id])

    __table_args__ = (
        Index("ix_leave_app_emp", "employee_id"),
        Index("ix_leave_app_status", "status"),
    )


class Skill(OrgScoped, Base):
    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)

    employee_skills: Mapped[List["EmployeeSkill"]] = relationship("EmployeeSkill", back_populates="skill")


class EmployeeSkill(OrgScoped, Base):
    __tablename__ = "employee_skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    skill_id: Mapped[int] = mapped_column(Integer, ForeignKey("skills.id"), nullable=False)
    proficiency: Mapped[str] = mapped_column(String(20), nullable=False, default="Intermediate")
    years_exp: Mapped[float] = mapped_column(Numeric(4, 1), nullable=False, default=0)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="employee_skills")
    skill: Mapped["Skill"] = relationship("Skill", back_populates="employee_skills")

    __table_args__ = (UniqueConstraint("employee_id", "skill_id", name="uq_emp_skill"),)


class Certification(OrgScoped, Base):
    __tablename__ = "certifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    issuing_org: Mapped[str] = mapped_column(String(200), nullable=False)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date)
    credential_id: Mapped[Optional[str]] = mapped_column(String(100))
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="certifications")


class Project(OrgScoped, Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    department_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("departments.id"), nullable=True)
    client_name: Mapped[Optional[str]] = mapped_column(String(200))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Active")
    project_type: Mapped[str] = mapped_column(String(30), nullable=False)
    budget: Mapped[Optional[float]] = mapped_column(Numeric(16, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    department: Mapped[Optional["Department"]] = relationship("Department")
    assignments: Mapped[List["ProjectAssignment"]] = relationship("ProjectAssignment", back_populates="project")


class ProjectAssignment(OrgScoped, Base):
    __tablename__ = "project_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(Integer, ForeignKey("projects.id"), nullable=False)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    allocation_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date)
    is_billable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    project: Mapped["Project"] = relationship("Project", back_populates="assignments")
    employee: Mapped["Employee"] = relationship("Employee", back_populates="project_assignments")

    __table_args__ = (UniqueConstraint("project_id", "employee_id", name="uq_project_employee"),)


class Asset(OrgScoped, Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asset_code: Mapped[str] = mapped_column(String(20), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(50), nullable=False)
    brand: Mapped[Optional[str]] = mapped_column(String(100))
    model: Mapped[Optional[str]] = mapped_column(String(100))
    serial_number: Mapped[Optional[str]] = mapped_column(String(100))
    purchase_date: Mapped[Optional[date]] = mapped_column(Date)
    warranty_till: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Available")  # Available|Assigned|Repair|Retired

    assignments: Mapped[List["AssetAssignment"]] = relationship("AssetAssignment", back_populates="asset")

    @property
    def current_assignment(self) -> Optional["AssetAssignment"]:
        return next((a for a in self.assignments if a.returned_date is None), None)


class AssetAssignment(OrgScoped, Base):
    __tablename__ = "asset_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asset_id: Mapped[int] = mapped_column(Integer, ForeignKey("assets.id"), nullable=False)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    assigned_date: Mapped[date] = mapped_column(Date, nullable=False)
    returned_date: Mapped[Optional[date]] = mapped_column(Date)
    condition_at_assign: Mapped[Optional[str]] = mapped_column(String(20))
    notes: Mapped[Optional[str]] = mapped_column(Text)

    asset: Mapped["Asset"] = relationship("Asset", back_populates="assignments")
    employee: Mapped["Employee"] = relationship("Employee", back_populates="asset_assignments")


# ─────────────────────────────────────────────────────────────────────────────
# Facilities / Admin domain (maintenance, vendors, AMCs)
# ─────────────────────────────────────────────────────────────────────────────

class Vendor(OrgScoped, Base):
    """A facilities vendor/supplier, with an optional AMC (annual maintenance
    contract) whose renewal date drives expiry alerts."""

    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # HVAC, Housekeeping, IT, Security, Pantry…
    contact_person: Mapped[Optional[str]] = mapped_column(String(150))
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    email: Mapped[Optional[str]] = mapped_column(String(200))
    amc_start: Mapped[Optional[date]] = mapped_column(Date)
    amc_end: Mapped[Optional[date]] = mapped_column(Date)  # renewal date
    amc_value: Mapped[Optional[float]] = mapped_column(Numeric(14, 2))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    tickets: Mapped[List["MaintenanceTicket"]] = relationship("MaintenanceTicket", back_populates="vendor")


class MaintenanceTicket(OrgScoped, Base):
    """A facilities maintenance request, tracked across a kanban workflow."""

    __tablename__ = "maintenance_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_code: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # Electrical, Plumbing, HVAC, IT, Furniture…
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="Medium")  # Low|Medium|High|Urgent
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="New")  # New|Assigned|In Progress|Resolved|Closed
    office_id: Mapped[int] = mapped_column(Integer, ForeignKey("offices.id"), nullable=False)
    raised_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    vendor_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("vendors.id"), nullable=True)
    cost: Mapped[Optional[float]] = mapped_column(Numeric(12, 2))
    due_date: Mapped[Optional[date]] = mapped_column(Date)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now(), onupdate=func.now())

    office: Mapped["Office"] = relationship("Office")
    vendor: Mapped[Optional["Vendor"]] = relationship("Vendor", back_populates="tickets")

    __table_args__ = (
        Index("ix_ticket_status", "status"),
        Index("ix_ticket_office", "office_id"),
    )


class Document(OrgScoped, Base):
    """Employee document vault entry. The file itself lives in object storage
    (api/storage.py) under `storage_key`; it is only reachable through a
    short-lived presigned URL issued after an RBAC check."""

    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(50), nullable=False)
    doc_number: Mapped[Optional[str]] = mapped_column(String(50))
    file_path: Mapped[Optional[str]] = mapped_column(String(500))  # legacy (pre-vault rows)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    expiry_date: Mapped[Optional[date]] = mapped_column(Date)

    # Vault fields (Phase 1)
    storage_key: Mapped[Optional[str]] = mapped_column(String(500), unique=True)
    original_filename: Mapped[Optional[str]] = mapped_column(String(300))
    mime_type: Mapped[Optional[str]] = mapped_column(String(100))
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Pending")  # Pending|Verified|Rejected
    uploaded_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    verified_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="documents")

    @property
    def has_file(self) -> bool:
        """False for legacy metadata-only rows — nothing to download/preview."""
        return self.storage_key is not None

    __table_args__ = (
        Index("ix_documents_emp", "employee_id"),
        Index("ix_documents_status", "status"),
        Index("ix_documents_expiry", "expiry_date"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# Onboarding checklists (Phase 1)
# ─────────────────────────────────────────────────────────────────────────────

class OnboardingTemplate(OrgScoped, Base):
    """Reusable checklist blueprint. The template flagged is_default is
    instantiated automatically whenever a new employee is created."""

    __tablename__ = "onboarding_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    items: Mapped[List["OnboardingTemplateItem"]] = relationship(
        "OnboardingTemplateItem", back_populates="template",
        cascade="all, delete-orphan", order_by="OnboardingTemplateItem.sort_order",
    )


class OnboardingTemplateItem(OrgScoped, Base):
    __tablename__ = "onboarding_template_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    template_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("onboarding_templates.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    # When set, uploading a document of this doc_type auto-completes the task.
    required_doc_type: Mapped[Optional[str]] = mapped_column(String(50))
    assignee_role: Mapped[str] = mapped_column(String(20), nullable=False, default="employee")  # employee|hr
    due_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)  # from checklist creation
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    template: Mapped["OnboardingTemplate"] = relationship("OnboardingTemplate", back_populates="items")


class OnboardingChecklist(OrgScoped, Base):
    __tablename__ = "onboarding_checklists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, unique=True
    )
    template_id: Mapped[int] = mapped_column(Integer, ForeignKey("onboarding_templates.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    employee: Mapped["Employee"] = relationship("Employee")
    template: Mapped["OnboardingTemplate"] = relationship("OnboardingTemplate")
    tasks: Mapped[List["OnboardingTask"]] = relationship(
        "OnboardingTask", back_populates="checklist",
        cascade="all, delete-orphan", order_by="OnboardingTask.sort_order",
    )


class OnboardingTask(OrgScoped, Base):
    __tablename__ = "onboarding_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    checklist_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("onboarding_checklists.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    required_doc_type: Mapped[Optional[str]] = mapped_column(String(50))
    assignee_role: Mapped[str] = mapped_column(String(20), nullable=False, default="employee")
    due_date: Mapped[Optional[date]] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Pending")  # Pending|Done|Skipped
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    checklist: Mapped["OnboardingChecklist"] = relationship("OnboardingChecklist", back_populates="tasks")

    __table_args__ = (Index("ix_onb_task_checklist", "checklist_id"),)


# ─────────────────────────────────────────────────────────────────────────────
# Auth, audit & statutory PII (Phase 0 — production hardening)
# ─────────────────────────────────────────────────────────────────────────────

# super_admin = organization owner (passes every check within the org, manages
# users). hr / payroll_admin / facilities are operational teams → UI workspaces.
# employee = self-service. "admin" kept as a legacy alias for super_admin.
ROLES = ("super_admin", "admin", "hr", "payroll_admin", "facilities", "employee")
SUPERUSER_ROLES = ("super_admin", "admin")


class User(Base):
    """Login identity. Separate from Employee so service accounts and HR staff
    without an employee record are possible, and so auth can later swap to
    OIDC without touching the org model. Manager rights are derived from
    Employee.manager_id, not stored as a role.

    A user may hold several roles (e.g. HR + Facilities) — `roles` is the source
    of truth; `role` is kept as the primary/display role for backward-compat and
    is mirrored to roles[0]."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(300), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="employee")
    roles: Mapped[list] = mapped_column(PortableJSON, nullable=False, default=list)
    employee_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=True, unique=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=func.now(), onupdate=func.now()
    )

    employee: Mapped[Optional["Employee"]] = relationship("Employee")

    @property
    def role_list(self) -> list:
        """Effective roles — falls back to the single `role` for rows created
        before multi-role (or via the single-role path)."""
        return list(self.roles) if self.roles else [self.role]


class AuditLog(Base):
    """Immutable trail of every mutation and every sensitive read (compensation,
    statutory PII). Reads matter for DPDP — 'who looked at whose salary' must be
    answerable."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("organizations.id"), nullable=True, index=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    actor_email: Mapped[Optional[str]] = mapped_column(String(200))  # denormalized: survives user deletion
    action: Mapped[str] = mapped_column(String(50), nullable=False)  # create|update|delete|read_sensitive|login|login_failed
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(50))
    before: Mapped[Optional[dict]] = mapped_column(PortableJSON)
    after: Mapped[Optional[dict]] = mapped_column(PortableJSON)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    __table_args__ = (
        Index("ix_audit_entity", "entity_type", "entity_id"),
        Index("ix_audit_actor", "actor_user_id"),
        Index("ix_audit_created", "created_at"),
    )


class EmployeeStatutoryProfile(OrgScoped, Base):
    """Indian statutory identifiers — every number is AES-256-GCM encrypted at
    the column level; *_last4 exist for display, *_index for exact-match lookup
    (HMAC blind index). IFSC stays plaintext (public branch identifier)."""

    __tablename__ = "employee_statutory_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, unique=True
    )

    aadhaar_number: Mapped[Optional[str]] = mapped_column(EncryptedString())
    aadhaar_last4: Mapped[Optional[str]] = mapped_column(String(4))
    aadhaar_index: Mapped[Optional[str]] = mapped_column(String(64), unique=True)

    pan_number: Mapped[Optional[str]] = mapped_column(EncryptedString())
    pan_last4: Mapped[Optional[str]] = mapped_column(String(4))
    pan_index: Mapped[Optional[str]] = mapped_column(String(64), unique=True)

    uan_number: Mapped[Optional[str]] = mapped_column(EncryptedString())
    pf_number: Mapped[Optional[str]] = mapped_column(EncryptedString())
    esi_number: Mapped[Optional[str]] = mapped_column(EncryptedString())

    bank_account_number: Mapped[Optional[str]] = mapped_column(EncryptedString())
    bank_account_last4: Mapped[Optional[str]] = mapped_column(String(4))
    bank_ifsc: Mapped[Optional[str]] = mapped_column(String(11))
    name_as_per_bank: Mapped[Optional[str]] = mapped_column(String(200))

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=func.now(), onupdate=func.now()
    )

    employee: Mapped["Employee"] = relationship("Employee")


class ConsentRecord(OrgScoped, Base):
    """DPDP consent trail: what processing purpose each employee agreed to, when,
    and whether it was withdrawn."""

    __tablename__ = "consent_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    purpose: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g. payroll_processing, document_storage
    given_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    withdrawn_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    notes: Mapped[Optional[str]] = mapped_column(Text)

    employee: Mapped["Employee"] = relationship("Employee")

    __table_args__ = (Index("ix_consent_emp", "employee_id"),)


# ─────────────────────────────────────────────────────────────────────────────
# AI Chat persistence (ChatGPT/Claude-style threads + messages)
# ─────────────────────────────────────────────────────────────────────────────

class ChatThread(OrgScoped, Base):
    __tablename__ = "chat_threads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # Nullable only for pre-auth legacy rows; every new thread gets an owner.
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="New Chat")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=func.now(), onupdate=func.now()
    )

    messages: Mapped[List["ChatMessage"]] = relationship(
        "ChatMessage",
        back_populates="thread",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at",
    )


class ChatMessage(OrgScoped, Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    thread_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("chat_threads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # "user" | "assistant"
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tools_used: Mapped[Optional[str]] = mapped_column(String(300))  # comma-separated tool names
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=func.now())

    thread: Mapped["ChatThread"] = relationship("ChatThread", back_populates="messages")


# ─────────────────────────────────────────────────────────────────────────────
# Tenant-isolation engine — wired once, applies to every ORM query/insert.
#   • do_orm_execute: adds `org_id == current_org` to SELECTs on OrgScoped models
#   • before_flush:   stamps org_id on new OrgScoped rows from the request's org
# Bulk Core inserts (db.execute(insert(), rows)) bypass these — the seeder sets
# org_id explicitly. When no org context is set (CLI/seed/public routes), no
# filter is applied.
# ─────────────────────────────────────────────────────────────────────────────
from sqlalchemy import event as _event  # noqa: E402
from sqlalchemy.orm import Session as _Session, with_loader_criteria as _wlc  # noqa: E402
from api.database import current_office_scope as _office_scope  # noqa: E402
from api.database import current_org as _current_org  # noqa: E402


@_event.listens_for(_Session, "do_orm_execute")
def _tenant_read_filter(state):
    if not state.is_select:
        return
    if state.execution_options.get("skip_org_filter"):
        return
    org_id = _current_org.get()
    if org_id is not None:
        state.statement = state.statement.options(
            _wlc(OrgScoped, lambda cls: cls.org_id == org_id, include_aliases=True)
        )
    # Office scope: restrict the people a location-scoped user can see. Applies
    # to Employee everywhere it appears, so headcounts/analytics/dashboards
    # respect the scope without per-endpoint code.
    offices = _office_scope.get()
    if offices is not None:
        state.statement = state.statement.options(
            _wlc(Employee, lambda cls: cls.office_id.in_(offices), include_aliases=True)
        )


@_event.listens_for(_Session, "before_flush")
def _tenant_write_stamp(session, flush_context, instances):
    org_id = _current_org.get()
    if org_id is None:
        return
    for obj in session.new:
        if isinstance(obj, OrgScoped) and getattr(obj, "org_id", None) is None:
            obj.org_id = org_id
