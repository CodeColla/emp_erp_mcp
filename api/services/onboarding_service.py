"""Onboarding checklist logic, shared by the employees, documents and
onboarding routers (and later by AI write tools)."""

from datetime import date, datetime, timedelta
from typing import List, Optional

from sqlalchemy.orm import Session

from api.models import (
    Employee, OnboardingChecklist, OnboardingTask, OnboardingTemplate,
)


def instantiate_checklist(
    db: Session, employee: Employee, template: OnboardingTemplate
) -> OnboardingChecklist:
    """Create a checklist + tasks for an employee from a template. Caller commits."""
    checklist = OnboardingChecklist(employee_id=employee.id, template_id=template.id)
    db.add(checklist)
    db.flush()
    base = date.today()
    for item in template.items:
        db.add(OnboardingTask(
            checklist_id=checklist.id,
            title=item.title,
            description=item.description,
            required_doc_type=item.required_doc_type,
            assignee_role=item.assignee_role,
            due_date=base + timedelta(days=item.due_days),
            sort_order=item.sort_order,
        ))
    return checklist


def instantiate_default_checklist(db: Session, employee: Employee) -> Optional[OnboardingChecklist]:
    """Auto-spawn the default checklist for a new joiner (no-op when no default
    template exists, or the employee already has a checklist). Caller commits."""
    existing = (
        db.query(OnboardingChecklist)
        .filter(OnboardingChecklist.employee_id == employee.id)
        .first()
    )
    if existing:
        return None
    template = (
        db.query(OnboardingTemplate)
        .filter(OnboardingTemplate.is_default.is_(True), OnboardingTemplate.is_active.is_(True))
        .first()
    )
    if not template:
        return None
    return instantiate_checklist(db, employee, template)


def complete_tasks_for_doc(
    db: Session, employee_id: int, doc_type: str, user_id: Optional[int]
) -> List[OnboardingTask]:
    """Uploading a document auto-completes matching checklist tasks. Caller commits."""
    tasks = (
        db.query(OnboardingTask)
        .join(OnboardingChecklist, OnboardingTask.checklist_id == OnboardingChecklist.id)
        .filter(
            OnboardingChecklist.employee_id == employee_id,
            OnboardingTask.required_doc_type == doc_type,
            OnboardingTask.status == "Pending",
        )
        .all()
    )
    for task in tasks:
        task.status = "Done"
        task.completed_at = datetime.now()
        task.completed_by_user_id = user_id
    if tasks:
        _maybe_close_checklist(db, tasks[0].checklist_id)
    return tasks


def _maybe_close_checklist(db: Session, checklist_id: int) -> None:
    # The app session uses autoflush=False — flush so the count below sees
    # status changes made earlier in this request.
    db.flush()
    open_count = (
        db.query(OnboardingTask)
        .filter(OnboardingTask.checklist_id == checklist_id, OnboardingTask.status == "Pending")
        .count()
    )
    if open_count == 0:
        checklist = db.get(OnboardingChecklist, checklist_id)
        if checklist and not checklist.completed_at:
            checklist.completed_at = datetime.now()
