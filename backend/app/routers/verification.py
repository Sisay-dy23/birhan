"""Evidence-based business verification APIs.

Separates self-reported, document-supported, independently verified and
needs-review information. No live bank/mobile-money/tax/government integration
exists in this prototype, so 'verified' can only be recorded by a credit
officer against a real authorised source reference (e.g. bank confirmation).
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import decrypt_bytes, encrypt_bytes
from app.core.database import get_db
from app.core.deps import (
    CREDIT_ROLES,
    STAFF_ROLES,
    get_current_user,
    get_visible_sme,
    require_roles,
)
from app.models import DocumentRequest, FinancialRecord, SmeDocument, User
from app.schemas import DocumentRequestIn, DocumentReviewIn, FinancialVerificationIn
from app.services import audit, log_data_access, upsert_alert
from app.verification import (
    DOC_CATEGORY_MAP,
    DOC_CATEGORY_LABELS,
    INTEGRATION_NOTE,
    STATUS_DOCUMENT_SUPPORTED,
    STATUS_META,
    STATUS_NEEDS_REVIEW,
    STATUS_SELF_REPORTED,
    STATUS_VERIFIED,
    STATUSES,
    compute_verification,
    evaluate_document_on_upload,
)

router = APIRouter(tags=["verification"])

UPLOAD_DIR = Path(settings.upload_dir)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_MIME = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}


def _owner_or_staff(sme, user: User) -> bool:
    if user.role == "sme":
        return sme.user_id == user.id
    return user.role in STAFF_ROLES


def _doc_row(d, checks: list | None = None) -> dict:
    return {
        "id": d.id,
        "sme_id": d.sme_id,
        "doc_category": d.doc_category,
        "category_label": DOC_CATEGORY_LABELS.get(d.doc_category, d.doc_category),
        "original_name": d.original_name,
        "mime": d.mime,
        "size": d.size,
        "period": d.period,
        "stated_amount": d.stated_amount,
        "doc_date": d.doc_date.isoformat() if d.doc_date else None,
        "issuer_name": d.issuer_name,
        "source_type": d.source_type,
        "verification_status": d.verification_status,
        "status_label": STATUS_META.get(d.verification_status, {}).get("label", d.verification_status),
        "verification_note": d.verification_note,
        "verified_by": d.verified_by,
        "verified_at": d.verified_at.isoformat() if d.verified_at else None,
        "authorized_source": d.authorized_source,
        "authorized_ref": d.authorized_ref,
        "checks": checks if checks is not None else (d.checks or []),
        "request_id": d.request_id,
        "notes": d.notes,
        "uploaded_by": d.uploaded_by,
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


@router.get("/smes/{sme_id}/verification")
def verification_report(sme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    if user.role == "sme" and sme.user_id != user.id:
        raise HTTPException(status_code=404, detail="Business not found")
    data = compute_verification(sme)
    data["doc_categories"] = [
        {**c, "label": c["label"]} for c in data["doc_categories"]
    ]
    if not _owner_or_staff(sme, user):
        log_data_access(
            db,
            user,
            sme.id,
            "verification.viewed",
            resource_type="verification",
            purpose="financing_partner",
            detail={"role": user.role},
        )
        db.commit()
    return data


@router.get("/smes/{sme_id}/documents")
def list_documents(sme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    if user.role == "sme" and sme.user_id != user.id:
        raise HTTPException(status_code=404, detail="Business not found")
    docs = sorted(db.scalars(select(SmeDocument).where(SmeDocument.sme_id == sme.id)).all(), key=lambda d: d.id, reverse=True)
    if not _owner_or_staff(sme, user):
        log_data_access(db, user, sme.id, "documents.listed", resource_type="document", purpose="financing_partner")
        db.commit()
    return [_doc_row(d) for d in docs]


@router.post("/smes/{sme_id}/documents", status_code=201)
async def upload_document(
    sme_id: int,
    file: UploadFile = File(...),
    doc_category: str = Form(...),
    period: str | None = Form(None),
    stated_amount: float | None = Form(None),
    doc_date: date | None = Form(None),
    issuer_name: str | None = Form(None),
    request_id: int | None = Form(None),
    notes: str | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sme = get_visible_sme(sme_id, db, user)
    if not _owner_or_staff(sme, user):
        raise HTTPException(status_code=403, detail="Not permitted")
    if doc_category not in DOC_CATEGORY_MAP:
        raise HTTPException(status_code=400, detail="Unknown document category.")
    mime = (file.content_type or "").lower()
    if mime not in ALLOWED_MIME:
        raise HTTPException(status_code=400, detail="Only PDF, PNG, JPEG or WebP documents are accepted.")
    if period is not None:
        try:
            y, m = period.split("-")
            if not (len(y) == 4 and len(m) == 2 and 1 <= int(m) <= 12):
                raise ValueError
        except Exception:
            raise HTTPException(status_code=400, detail="Period must be YYYY-MM.")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="File is too large.")
    sha = hashlib.sha256(content).hexdigest()

    if doc_category == "tax_document":
        # Optional tax evidence is used only as supporting evidence; never sent to tax authorities.
        pass

    stored_name = f"doc_{uuid.uuid4().hex}{ALLOWED_MIME[mime]}"
    encrypted = encrypt_bytes(content)
    (UPLOAD_DIR / stored_name).write_bytes(encrypted)

    doc = SmeDocument(
        sme_id=sme.id,
        uploaded_by=user.id,
        doc_category=doc_category,
        original_name=(file.filename or f"document{ALLOWED_MIME[mime]}")[:255],
        stored_name=stored_name,
        mime=mime,
        size=len(content),
        sha256=sha,
        period=period,
        stated_amount=stated_amount,
        doc_date=doc_date,
        issuer_name=issuer_name,
        source_type="uploaded",
        verification_status=STATUS_SELF_REPORTED,
        notes=notes,
        request_id=request_id,
    )
    siblings = db.scalars(select(SmeDocument).where(SmeDocument.sme_id == sme.id)).all()
    status, checks = evaluate_document_on_upload(doc, siblings)
    doc.verification_status = status
    doc.checks = checks
    db.add(doc)
    db.flush()

    if request_id is not None:
        req = db.get(DocumentRequest, request_id)
        if req is not None and req.sme_id == sme.id and req.status == "open":
            req.status = "fulfilled"
            req.fulfilled_document_id = doc.id
            req.resolved_at = datetime.now(timezone.utc)

    log_data_access(
        db,
        user,
        sme.id,
        "document.uploaded",
        resource_type="document",
        resource_id=doc.id,
        purpose="evidence_upload",
        detail={"doc_category": doc_category, "period": period, "encrypted": True},
    )
    audit(
        db,
        user,
        "verification.document_uploaded",
        "sme_document",
        doc.id,
        {"sme_id": sme.id, "doc_category": doc_category, "status": status, "sha256": sha[:16]},
    )
    db.commit()
    db.refresh(doc)
    return {
        **_doc_row(doc),
        "message": "Document uploaded and encrypted. It will not be shown as independently verified until a real authorised source confirms it.",
    }


@router.get("/smes/{sme_id}/documents/{doc_id}/download")
def download_document(sme_id: int, doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    if user.role == "sme" and sme.user_id != user.id:
        raise HTTPException(status_code=404, detail="Document not found")
    doc = db.get(SmeDocument, doc_id)
    if doc is None or doc.sme_id != sme.id:
        raise HTTPException(status_code=404, detail="Document not found")
    path = UPLOAD_DIR / doc.stored_name
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found")
    try:
        data = decrypt_bytes(path.read_bytes())
    except ValueError:
        raise HTTPException(status_code=500, detail="Stored document could not be decrypted.")
    log_data_access(
        db,
        user,
        sme.id,
        "document.downloaded",
        resource_type="document",
        resource_id=doc.id,
        purpose="evidence_review" if user.role != "sme" else "own_document",
        detail={"doc_category": doc.doc_category, "role": user.role},
    )
    audit(db, user, "verification.document_downloaded", "sme_document", doc.id, {"sme_id": sme.id})
    db.commit()
    from urllib.parse import quote

    filename = doc.original_name or f"document{ALLOWED_MIME.get(doc.mime, '.bin')}"
    return Response(
        content=data,
        media_type=doc.mime,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
            "Cache-Control": "no-store",
        },
    )


@router.delete("/smes/{sme_id}/documents/{doc_id}", status_code=204)
def delete_own_document(sme_id: int, doc_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    doc = db.get(SmeDocument, doc_id)
    if doc is None or doc.sme_id != sme.id:
        raise HTTPException(status_code=404, detail="Document not found")
    if not (user.role == "sme" and sme.user_id == user.id):
        raise HTTPException(status_code=403, detail="Only the business owner can remove their own document.")
    if doc.verification_status in (STATUS_VERIFIED, STATUS_DOCUMENT_SUPPORTED):
        raise HTTPException(status_code=409, detail="A reviewed document cannot be removed; contact an officer if it is incorrect.")
    path = UPLOAD_DIR / doc.stored_name
    path.unlink(missing_ok=True)
    log_data_access(db, user, sme.id, "document.deleted", resource_type="document", resource_id=doc.id, purpose="own_document")
    audit(db, user, "verification.document_deleted", "sme_document", doc.id, {"sme_id": sme.id})
    db.delete(doc)
    db.commit()
    return None


@router.post("/smes/{sme_id}/documents/{doc_id}/review")
def review_document(
    sme_id: int,
    doc_id: int,
    payload: DocumentReviewIn,
    user: User = Depends(require_roles(*CREDIT_ROLES)),
    db: Session = Depends(get_db),
):
    sme = get_visible_sme(sme_id, db, user)
    doc = db.get(SmeDocument, doc_id)
    if doc is None or doc.sme_id != sme.id:
        raise HTTPException(status_code=404, detail="Document not found")
    if payload.decision not in STATUSES:
        raise HTTPException(status_code=400, detail="Decision must be verified, document_supported, self_reported or needs_review.")
    if payload.decision == STATUS_VERIFIED:
        if not (payload.authorized_source or "").strip() or not (payload.authorized_ref or "").strip():
            raise HTTPException(
                status_code=400,
                detail="Marking a document independently verified requires the authorised source and its confirmation reference. Uploading a document alone is never verification.",
            )
        doc.authorized_source = payload.authorized_source.strip()
        doc.authorized_ref = payload.authorized_ref.strip()
    if payload.decision == STATUS_NEEDS_REVIEW and not (payload.note or "").strip():
        raise HTTPException(status_code=400, detail="Explain why the document needs review.")
    doc.verification_status = payload.decision
    doc.verification_note = payload.note
    doc.verified_by = user.id
    doc.verified_at = datetime.now(timezone.utc)
    if payload.decision != STATUS_VERIFIED:
        doc.authorized_source = None if payload.decision != STATUS_DOCUMENT_SUPPORTED else doc.authorized_source
        doc.authorized_ref = None if payload.decision != STATUS_DOCUMENT_SUPPORTED else doc.authorized_ref
    log_data_access(
        db,
        user,
        sme.id,
        "document.reviewed",
        resource_type="document",
        resource_id=doc.id,
        purpose="verification_review",
        detail={"decision": payload.decision},
    )
    audit(db, user, f"verification.document_{payload.decision}", "sme_document", doc.id, {"sme_id": sme.id, "note": payload.note})
    db.commit()
    db.refresh(doc)
    return _doc_row(doc)


@router.post("/smes/{sme_id}/financials/{record_id}/verify")
def verify_financial_record(
    sme_id: int,
    record_id: int,
    payload: FinancialVerificationIn,
    user: User = Depends(require_roles(*CREDIT_ROLES)),
    db: Session = Depends(get_db),
):
    sme = get_visible_sme(sme_id, db, user)
    rec = db.get(FinancialRecord, record_id)
    if rec is None or rec.sme_id != sme.id:
        raise HTTPException(status_code=404, detail="Financial record not found")
    if payload.verification_status not in STATUSES:
        raise HTTPException(status_code=400, detail="Status must be verified, document_supported, self_reported or needs_review.")
    if payload.verification_status == STATUS_VERIFIED:
        if not (payload.authorized_source or "").strip() or not (payload.authorized_ref or "").strip():
            raise HTTPException(
                status_code=400,
                detail="Marking a record independently verified requires the authorised source and its confirmation reference.",
            )
        rec.authorized_source = payload.authorized_source.strip()
        rec.authorized_ref = payload.authorized_ref.strip()
    else:
        rec.authorized_source = None
        rec.authorized_ref = None
    if payload.verification_status == STATUS_NEEDS_REVIEW and not (payload.note or "").strip():
        raise HTTPException(status_code=400, detail="Explain why the record needs review.")
    rec.verification_status = payload.verification_status
    rec.verification_note = payload.note
    rec.verified_by = user.id
    rec.verified_at = datetime.now(timezone.utc)
    log_data_access(
        db,
        user,
        sme.id,
        "financial_record.reviewed",
        resource_type="financial_record",
        resource_id=rec.id,
        purpose="verification_review",
        detail={"decision": payload.verification_status, "period": rec.period},
    )
    audit(db, user, f"verification.record_{payload.verification_status}", "financial_record", rec.id, {"sme_id": sme.id, "period": rec.period, "note": payload.note})
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "sme_id": rec.sme_id,
        "period": rec.period,
        "source": rec.source,
        "verification_status": rec.verification_status,
        "verification_note": rec.verification_note,
        "authorized_source": rec.authorized_source,
        "authorized_ref": rec.authorized_ref,
        "verified_at": rec.verified_at.isoformat() if rec.verified_at else None,
        "verified_by": rec.verified_by,
    }


@router.post("/smes/{sme_id}/document-requests", status_code=201)
def create_document_request(
    sme_id: int,
    payload: DocumentRequestIn,
    user: User = Depends(require_roles(*CREDIT_ROLES)),
    db: Session = Depends(get_db),
):
    sme = get_visible_sme(sme_id, db, user)
    if payload.category not in DOC_CATEGORY_MAP:
        raise HTTPException(status_code=400, detail="Unknown document category.")
    req = DocumentRequest(
        sme_id=sme.id,
        requested_by=user.id,
        category=payload.category,
        period=payload.period,
        message=payload.message.strip(),
        status="open",
    )
    db.add(req)
    db.flush()
    alert = upsert_alert(
        db,
        dedupe_key=f"document_request:{req.id}",
        alert_type="document_request",
        severity="low",
        title=f"{sme.business_name}: additional document requested",
        message=f"An officer requested {DOC_CATEGORY_LABELS.get(payload.category, payload.category)}"
        + (f" for {payload.period}" if payload.period else "")
        + f": {payload.message.strip()}",
        sme_id=sme.id,
        metadata={"document_request_id": req.id, "category": req.category, "period": req.period},
    )
    audit(db, user, "verification.document_requested", "sme", sme.id, {"request_id": req.id, "category": req.category, "period": req.period})
    db.commit()
    return {
        "id": req.id,
        "sme_id": req.sme_id,
        "category": req.category,
        "category_label": DOC_CATEGORY_LABELS.get(req.category, req.category),
        "period": req.period,
        "message": req.message,
        "status": req.status,
        "alert_id": alert.id,
        "created_at": req.created_at.isoformat() if req.created_at else None,
    }


@router.post("/smes/{sme_id}/document-requests/{request_id}/cancel")
def cancel_document_request(
    sme_id: int,
    request_id: int,
    user: User = Depends(require_roles(*CREDIT_ROLES)),
    db: Session = Depends(get_db),
):
    sme = get_visible_sme(sme_id, db, user)
    req = db.get(DocumentRequest, request_id)
    if req is None or req.sme_id != sme.id:
        raise HTTPException(status_code=404, detail="Document request not found")
    req.status = "cancelled"
    req.resolved_at = datetime.now(timezone.utc)
    audit(db, user, "verification.document_request_cancelled", "sme", sme.id, {"request_id": req.id})
    db.commit()
    return {"id": req.id, "status": req.status}


@router.get("/meta/verification")
def verification_meta():
    return {
        "statuses": [{"key": k, **STATUS_META[k]} for k in STATUSES],
        "doc_categories": [
            {"key": k, **v} for k, v in DOC_CATEGORY_MAP.items()
        ],
        "integration_note": INTEGRATION_NOTE,
    }
