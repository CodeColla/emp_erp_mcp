"""
Onboarding checklists — templates (HR-managed blueprints) and per-employee
checklists whose document tasks auto-complete on upload (see documents router).
"""

from datetime import date, datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session, joinedload

from api.audit import log_action
from api.auth import (
    Principal, apply_employee_scope, ensure_self_or_roles, get_current_user, require_roles,
)
from api.database import get_db
from api.models import (
    Employee, OnboardingChecklist, OnboardingTask, OnboardingTemplate,
    OnboardingTemplateItem,
)
from api.routers.documents import DOC_TYPES
from api.services.onboarding_service import (
    _maybe_close_checklist, instantiate_checklist,
)

router = APIRouter(prefix="/onboarding", tags=["onboarding"])


# ── Schemas ──────────────────────────────────────────────────────────────────

class TemplateItemIn(BaseModel):
    title: str
    description: Optional[str] = None
    required_doc_type: Optional[str] = None
    assignee_role: str = Field("employee", pattern="^(employee|hr)$")
    due_days: int = 7
    sort_order: int = 0


class TemplateIn(BaseModel):
    name: str
    description: Optional[str] = None
    is_default: bool = False
    items: List[TemplateItemIn]


class TemplateItemOut(TemplateItemIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: Optional[str]
    is_default: bool
    is_active: bool
    items: List[TemplateItemOut]


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    description: Optional[str]
    required_doc_type: Optional[str]
    assignee_role: str
    due_date: Optional[date]
    status: str
    completed_at: Optional[datetime]
    sort_order: int


class ChecklistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int
    template_id: int
    created_at: datetime
    completed_at: Optional[datetime]
    tasks: List[TaskOut]


class ChecklistSummary(BaseModel):
    checklist_id: int
    employee_id: int
    emp_code: str
    employee_name: str
    created_at: datetime
    total_tasks: int
    done_tasks: int
    overdue_tasks: int


# ── Templates (HR) ───────────────────────────────────────────────────────────

@router.get("/templates", response_model=List[TemplateOut])
def list_templates(
    db: Session = Depends(get_db),
    _: Principal = Depends(require_roles("hr")),
):
    return (
        db.query(OnboardingTemplate)
        .options(joinedload(OnboardingTemplate.items))
        .filter(OnboardingTemplate.is_active.is_(True))
        .all()
    )


@router.post("/templates", response_model=TemplateOut, status_code=201)
def create_template(
    payload: TemplateIn,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("hr")),
):
    if db.query(OnboardingTemplate).filter(OnboardingTemplate.name == payload.name).first():
        raise HTTPException(status_code=409, detail="A template with this name already exists")
    for item in payload.items:
        if item.required_doc_type and item.required_doc_type not in DOC_TYPES:
            raise HTTPException(
                status_code=422,
                detail=f"required_doc_type '{item.required_doc_type}' must be one of {sorted(DOC_TYPES)}",
            )
    if payload.is_default:
        # Only one default template at a time
        db.query(OnboardingTemplate).filter(OnboardingTemplate.is_default.is_(True)).update(
            {"is_default": False}
        )

    template = OnboardingTemplate(
        name=payload.name, description=payload.description, is_default=payload.is_default,
    )
    db.add(template)
    db.flush()
    for item in payload.items:
        db.add(OnboardingTemplateItem(template_id=template.id, **item.model_dump()))
    log_action(db, principal, "create", "onboarding_template", template.id,
               after={"name": payload.name, "items": len(payload.items)}, request=request)
    db.commit()
    return (
        db.query(OnboardingTemplate)
        .options(joinedload(OnboardingTemplate.items))
        .get(template.id)
    )


# ── Checklists ───────────────────────────────────────────────────────────────

@router.get("/overview", response_model=List[ChecklistSummary])
def onboarding_overview(
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("hr")),
):
    """Open checklists with progress — the HR onboarding board."""
    out = []
    q = (
        db.query(OnboardingChecklist)
        .options(joinedload(OnboardingChecklist.tasks), joinedload(OnboardingChecklist.employee))
        .filter(OnboardingChecklist.completed_at.is_(None))
    )
    q = apply_employee_scope(q, principal, OnboardingChecklist.employee_id)
    open_lists = q.order_by(OnboardingChecklist.created_at.asc()).all()
    today = date.today()
    for cl in open_lists:
        done = sum(1 for t in cl.tasks if t.status != "Pending")
        overdue = sum(
            1 for t in cl.tasks
            if t.status == "Pending" and t.due_date and t.due_date < today
        )
        out.append(ChecklistSummary(
            checklist_id=cl.id,
            employee_id=cl.employee_id,
            emp_code=cl.employee.emp_code,
            employee_name=f"{cl.employee.first_name} {cl.employee.last_name}",
            created_at=cl.created_at,
            total_tasks=len(cl.tasks),
            done_tasks=done,
            overdue_tasks=overdue,
        ))
    return out


@router.get("/checklists/{emp_id}", response_model=ChecklistOut)
def get_checklist(
    emp_id: int,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    ensure_self_or_roles(principal, emp_id, "hr")
    checklist = (
        db.query(OnboardingChecklist)
        .options(joinedload(OnboardingChecklist.tasks))
        .filter(OnboardingChecklist.employee_id == emp_id)
        .first()
    )
    if not checklist:
        raise HTTPException(status_code=404, detail="No onboarding checklist for this employee")
    return checklist


@router.post("/checklists/{emp_id}", response_model=ChecklistOut, status_code=201)
def create_checklist(
    emp_id: int,
    request: Request,
    template_id: int,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("hr")),
):
    employee = db.get(Employee, emp_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    template = db.get(OnboardingTemplate, template_id)
    if not template or not template.is_active:
        raise HTTPException(status_code=404, detail="Template not found")
    if db.query(OnboardingChecklist).filter(OnboardingChecklist.employee_id == emp_id).first():
        raise HTTPException(status_code=409, detail="Employee already has a checklist")

    checklist = instantiate_checklist(db, employee, template)
    log_action(db, principal, "create", "onboarding_checklist", checklist.id,
               after={"employee_id": emp_id, "template": template.name}, request=request)
    db.commit()
    return (
        db.query(OnboardingChecklist)
        .options(joinedload(OnboardingChecklist.tasks))
        .get(checklist.id)
    )


@router.patch("/tasks/{task_id}/complete", response_model=TaskOut)
def complete_task(
    task_id: int,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    task = db.get(OnboardingTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    # HR can complete anything; an employee only their own employee-assigned tasks
    if not principal.has_role("hr"):
        checklist = db.get(OnboardingChecklist, task.checklist_id)
        if checklist.employee_id != principal.employee_id or task.assignee_role != "employee":
            raise HTTPException(status_code=403, detail="Insufficient permissions")
    if task.status != "Pending":
        raise HTTPException(status_code=400, detail="Task is not pending")
    task.status = "Done"
    task.completed_at = datetime.now()
    task.completed_by_user_id = principal.id
    _maybe_close_checklist(db, task.checklist_id)
    log_action(db, principal, "update", "onboarding_task", task.id,
               before={"status": "Pending"}, after={"status": "Done"}, request=request)
    db.commit()
    db.refresh(task)
    return task


@router.patch("/tasks/{task_id}/skip", response_model=TaskOut)
def skip_task(
    task_id: int,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("hr")),
):
    task = db.get(OnboardingTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status != "Pending":
        raise HTTPException(status_code=400, detail="Task is not pending")
    task.status = "Skipped"
    task.completed_at = datetime.now()
    task.completed_by_user_id = principal.id
    _maybe_close_checklist(db, task.checklist_id)
    log_action(db, principal, "update", "onboarding_task", task.id,
               before={"status": "Pending"}, after={"status": "Skipped"}, request=request)
    db.commit()
    db.refresh(task)
    return task
