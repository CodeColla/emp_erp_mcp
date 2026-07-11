"""
Document vault — upload, verification workflow, presigned downloads.

Access model:
  - upload/list/download own docs: the employee themself, or HR
  - verify/reject/queue: HR only
  - every download of an identity document is audit-logged (DPDP)

Files are validated (size cap, magic-byte MIME sniff, optional ClamAV scan)
before touching object storage; the DB row and the object are written together.
"""

import hashlib
import socket
import uuid
from datetime import date, datetime
from typing import List, Optional

from fastapi import (
    APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile,
)
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from api.audit import log_action
from api.auth import Principal, ensure_self_or_roles, get_current_user, require_roles
from api.config import settings
from api.database import get_db
from api.models import Document, Employee
from api.services.onboarding_service import complete_tasks_for_doc
from api.storage import get_storage

router = APIRouter(prefix="/documents", tags=["documents"])

DOC_TYPES = {
    "aadhaar", "pan", "passport", "photo", "resume", "education_certificate",
    "experience_letter", "offer_letter", "signed_contract", "bank_proof", "other",
}

# Magic-byte signatures — extension and Content-Type headers are client-controlled
# and therefore untrusted.
_SIGNATURES = [
    (b"%PDF-", "application/pdf"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
]


def _sniff_mime(head: bytes) -> Optional[str]:
    for sig, mime in _SIGNATURES:
        if head.startswith(sig):
            return mime
    return None


def _clamav_scan(data: bytes) -> None:
    """INSTREAM scan against clamd. Refuses the upload on any virus hit; a scan
    infrastructure failure is a 503 (fail closed — better to block uploads than
    to store unscanned files)."""
    if not settings.clamav_enabled:
        return
    try:
        with socket.create_connection((settings.clamav_host, settings.clamav_port), timeout=10) as s:
            s.sendall(b"zINSTREAM\0")
            for i in range(0, len(data), 8192):
                chunk = data[i:i + 8192]
                s.sendall(len(chunk).to_bytes(4, "big") + chunk)
            s.sendall(b"\x00\x00\x00\x00")
            verdict = s.recv(4096).decode("utf-8", "replace")
    except OSError:
        raise HTTPException(status_code=503, detail="Virus scanner unavailable — upload rejected")
    if "FOUND" in verdict:
        raise HTTPException(status_code=422, detail="File failed the virus scan")


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    doc_type: str
    original_filename: Optional[str]
    mime_type: Optional[str]
    size_bytes: Optional[int]
    status: str
    expiry_date: Optional[date]
    uploaded_at: datetime
    verified_at: Optional[datetime]
    rejection_reason: Optional[str]
    has_file: bool = False


class QueueDocumentOut(DocumentOut):
    emp_code: str
    employee_name: str


class RejectRequest(BaseModel):
    reason: str


@router.post("/{emp_id}/upload", response_model=DocumentOut, status_code=201)
async def upload_document(
    emp_id: int,
    request: Request,
    file: UploadFile = File(...),
    doc_type: str = Form(...),
    doc_number: Optional[str] = Form(None),
    expiry_date: Optional[date] = Form(None),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    ensure_self_or_roles(principal, emp_id, "hr")
    if not db.get(Employee, emp_id):
        raise HTTPException(status_code=404, detail="Employee not found")
    if doc_type not in DOC_TYPES:
        raise HTTPException(status_code=422, detail=f"doc_type must be one of {sorted(DOC_TYPES)}")

    data = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) == 0:
        raise HTTPException(status_code=422, detail="Empty file")
    if len(data) > max_bytes:
        raise HTTPException(status_code=422, detail=f"File exceeds {settings.max_upload_mb} MB limit")

    mime = _sniff_mime(data[:16])
    if not mime:
        raise HTTPException(status_code=422, detail="Only PDF, JPEG or PNG files are accepted")

    _clamav_scan(data)

    ext = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}[mime]
    key = f"employees/{emp_id}/documents/{uuid.uuid4()}.{ext}"

    import io
    get_storage().put(key, io.BytesIO(data), mime)

    doc = Document(
        employee_id=emp_id,
        doc_type=doc_type,
        doc_number=doc_number,
        expiry_date=expiry_date,
        storage_key=key,
        original_filename=file.filename,
        mime_type=mime,
        size_bytes=len(data),
        checksum_sha256=hashlib.sha256(data).hexdigest(),
        status="Pending",
        uploaded_by_user_id=principal.id,
    )
    db.add(doc)
    db.flush()

    completed = complete_tasks_for_doc(db, emp_id, doc_type, principal.id)
    log_action(
        db, principal, "create", "document", doc.id,
        after={"doc_type": doc_type, "filename": file.filename,
               "auto_completed_tasks": [t.id for t in completed]},
        request=request,
    )
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/employee/{emp_id}", response_model=List[DocumentOut])
def list_employee_documents(
    emp_id: int,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    ensure_self_or_roles(principal, emp_id, "hr")
    return (
        db.query(Document)
        .filter(Document.employee_id == emp_id)
        .order_by(Document.uploaded_at.desc())
        .all()
    )


@router.get("/queue", response_model=List[QueueDocumentOut])
def verification_queue(
    db: Session = Depends(get_db),
    _: Principal = Depends(require_roles("hr")),
):
    rows = (
        db.query(Document, Employee.emp_code, Employee.first_name, Employee.last_name)
        .join(Employee, Document.employee_id == Employee.id)
        .filter(Document.status == "Pending", Document.storage_key.isnot(None))
        .order_by(Document.uploaded_at.asc())
        .all()
    )
    return [
        QueueDocumentOut(
            **DocumentOut.model_validate(doc).model_dump(),
            emp_code=code,
            employee_name=f"{first} {last}",
        )
        for doc, code, first, last in rows
    ]


@router.get("/{doc_id}/download")
def download_document(
    doc_id: int,
    request: Request,
    disposition: str = Query("attachment", pattern="^(attachment|inline)$"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    """Presigned URL for the file. disposition=inline → browser renders it
    (the in-app preview); attachment → saves under the original filename."""
    doc = db.get(Document, doc_id)
    if not doc or not doc.storage_key:
        raise HTTPException(status_code=404, detail="Document not found")
    ensure_self_or_roles(principal, doc.employee_id, "hr")
    log_action(
        db, principal, "read_sensitive", "document", doc.id,
        after={"doc_type": doc.doc_type, "employee_id": doc.employee_id,
               "mode": disposition},
        request=request, commit=True,
    )
    url = get_storage().presigned_url(
        doc.storage_key,
        doc.original_filename or f"document-{doc.id}",
        inline=disposition == "inline",
    )
    return {"url": url, "mime_type": doc.mime_type,
            "expires_in": settings.s3_presign_expiry_seconds}


@router.patch("/{doc_id}/verify", response_model=DocumentOut)
def verify_document(
    doc_id: int,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("hr")),
):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.status != "Pending":
        raise HTTPException(status_code=400, detail="Only pending documents can be verified")
    doc.status = "Verified"
    doc.is_verified = True
    doc.verified_by_user_id = principal.id
    doc.verified_at = datetime.now()
    log_action(
        db, principal, "update", "document", doc.id,
        before={"status": "Pending"}, after={"status": "Verified"}, request=request,
    )
    db.commit()
    db.refresh(doc)
    return doc


@router.patch("/{doc_id}/reject", response_model=DocumentOut)
def reject_document(
    doc_id: int,
    payload: RejectRequest,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_roles("hr")),
):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.status != "Pending":
        raise HTTPException(status_code=400, detail="Only pending documents can be rejected")
    doc.status = "Rejected"
    doc.is_verified = False
    doc.verified_by_user_id = principal.id
    doc.verified_at = datetime.now()
    doc.rejection_reason = payload.reason
    log_action(
        db, principal, "update", "document", doc.id,
        before={"status": "Pending"}, after={"status": "Rejected", "reason": payload.reason},
        request=request,
    )
    db.commit()
    db.refresh(doc)
    return doc


@router.delete("/{doc_id}", status_code=204)
def delete_document(
    doc_id: int,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_user),
):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    # Owners may withdraw a still-pending upload; anything else needs HR.
    if not (principal.has_role("hr") or
            (principal.employee_id == doc.employee_id and doc.status == "Pending")):
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if doc.storage_key:
        get_storage().delete(doc.storage_key)
    log_action(
        db, principal, "delete", "document", doc.id,
        before={"doc_type": doc.doc_type, "status": doc.status,
                "employee_id": doc.employee_id}, request=request,
    )
    db.delete(doc)
    db.commit()
