"""
Audit trail helper — one call per event, from any endpoint.

Mutations: call with commit=False (the row commits atomically with the change).
Sensitive reads: call with commit=True (the endpoint itself never commits).
"""

from typing import Optional

from fastapi import Request
from sqlalchemy.orm import Session

from api.auth import Principal
from api.models import AuditLog


def log_action(
    db: Session,
    principal: Optional[Principal],
    action: str,
    entity_type: str,
    entity_id: Optional[object] = None,
    before: Optional[dict] = None,
    after: Optional[dict] = None,
    request: Optional[Request] = None,
    commit: bool = False,
) -> None:
    ip = None
    if request is not None and request.client:
        ip = request.client.host
    db.add(AuditLog(
        org_id=principal.org_id if principal else None,
        actor_user_id=principal.id if principal else None,
        actor_email=principal.email if principal else None,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        before=before,
        after=after,
        ip_address=ip,
    ))
    if commit:
        db.commit()
