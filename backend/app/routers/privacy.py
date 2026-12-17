"""Transparent data-sharing, consent and privacy APIs (Trust Center backend)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import (
    ADMIN_ROLES,
    CREDIT_ROLES,
    STAFF_ROLES,
    can_view_sme,
    get_current_user,
    get_visible_sme,
    require_roles,
)
from app.models import ConsentGrant, DataAccessLog, Institution, SME, User
from app.privacy_policy import CATEGORY_KEYS, CATEGORY_LABELS, PURPOSES, PURPOSE_MAP, STATEMENT_VERSION, catalog
from app.schemas import ConsentGrantIn, PrivacyRequestIn
from app.services import audit, log_data_access, resolve_institution, upsert_alert
from app.verification import compute_verification

router = APIRouter(tags=["privacy"])

CONSENT_READER_ROLES = STAFF_ROLES | {"sme"}


def _serialize_grant(g: ConsentGrant, institution: Institution | None = None, names: dict[int, str] | None = None) -> dict:
    inst = institution or g.institution
    purpose = PURPOSE_MAP.get(g.purpose, {})
    return {
        "id": g.id,
        "sme_id": g.sme_id,
        "purpose": g.purpose,
        "purpose_label": purpose.get("label", g.purpose),
        "institution_id": g.institution_id,
        "institution_name": inst.name if inst else g.institution_name,
        "institution_kind": inst.kind if inst else None,
        "categories": g.categories or [],
        "category_labels": [CATEGORY_LABELS.get(c, c) for c in (g.categories or [])],
        "status": g.status,
        "is_optional": g.is_optional,
        "statement_version": g.statement_version,
        "note": g.note,
        "granted_at": g.granted_at.isoformat() if g.granted_at else None,
        "withdrawn_at": g.withdrawn_at.isoformat() if g.withdrawn_at else None,
        "withdrawn_by_id": g.withdrawn_by_id,
    }


def _is_owner(sme: SME, user: User) -> bool:
    return user.role == "sme" and sme.user_id == user.id


def _require_consent_editor(sme: SME, user: User) -> None:
    """Owner, or credit officer/admin for assisted registration."""
    if _is_owner(sme, user):
        return
    if user.role in CREDIT_ROLES or user.role in ADMIN_ROLES:
        return
    raise HTTPException(status_code=403, detail="Only the business owner or an authorised officer can change consent.")


@router.get("/privacy/catalog")
def privacy_catalog():
    """Public privacy statement: what is collected, why, and the SME's rights."""
    return catalog()


@router.get("/institutions")
def list_institutions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Institution).where(Institution.is_active == True).order_by(Institution.name)).all()  # noqa: E712
    return [
        {"id": i.id, "name": i.name, "kind": i.kind, "description": i.description, "contact_email": i.contact_email}
        for i in rows
    ]


@router.get("/smes/{sme_id}/privacy")
def trust_center(sme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Privacy dashboard data for a business: consents, sharing, access history and verification status."""
    sme = get_visible_sme(sme_id, db, user)
    if user.role == "sme" and sme.user_id != user.id:
        raise HTTPException(status_code=404, detail="Business not found")

    grants = db.scalars(
        select(ConsentGrant).where(ConsentGrant.sme_id == sme.id).order_by(ConsentGrant.granted_at.desc())
    ).all()
    active_grants = [g for g in grants if g.status == "granted"]
    institutions = {i.id: i for i in db.scalars(select(Institution)).all()}
    inst_names = {i.id: i.name for i in institutions.values()}

    shared_with: list[dict] = []
    for g in active_grants:
        if g.purpose == "share_with_institution" and g.institution_id:
            inst = institutions.get(g.institution_id)
            shared_with.append(
                {
                    "grant_id": g.id,
                    "institution_id": g.institution_id,
                    "institution_name": inst.name if inst else g.institution_name,
                    "institution_kind": inst.kind if inst else None,
                    "categories": g.categories or [],
                    "category_labels": [CATEGORY_LABELS.get(c, c) for c in (g.categories or [])],
                    "granted_at": g.granted_at.isoformat() if g.granted_at else None,
                    "statement_version": g.statement_version,
                }
            )

    logs = db.scalars(
        select(DataAccessLog).where(DataAccessLog.sme_id == sme.id).order_by(DataAccessLog.created_at.desc()).limit(100)
    ).all()
    access_log = [
        {
            "id": l.id,
            "actor_name": l.actor_name,
            "actor_role": l.actor_role,
            "organization": l.actor_organization or l.institution_name,
            "institution_name": l.institution_name,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "purpose": l.purpose,
            "detail": l.detail or {},
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]

    verification = compute_verification(sme)
    documents = verification["documents"]

    if not _is_owner(sme, user):
        log_data_access(
            db,
            user,
            sme.id,
            "trust_center.viewed",
            resource_type="privacy",
            purpose=user.role if user.role in STAFF_ROLES else "financing_partner",
            detail={"role": user.role},
        )
        db.commit()

    retention_months = int((sme.data_sharing_scope or {}).get("data_retention_months") or 84)
    return {
        "sme_id": sme.id,
        "business_name": sme.business_name,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "statement_version": STATEMENT_VERSION,
        "catalog": catalog(),
        "active_sharing": shared_with,
        "consents": [_serialize_grant(g, institutions.get(g.institution_id) if g.institution_id else None, inst_names) for g in grants],
        "available_institutions": [
            {"id": i.id, "name": i.name, "kind": i.kind, "description": i.description}
            for i in institutions.values()
            if i.is_active
        ],
        "access_log": access_log,
        "access_summary": {
            "total_events": len(access_log),
            "downloads": sum(1 for l in access_log if "download" in l["action"]),
            "sharing_events": sum(1 for l in access_log if "share" in l["action"] or "consent" in l["action"]),
            "institutions_with_access": sorted({l["institution_name"] for l in access_log if l["institution_name"]}),
        },
        "verification": {
            "statuses": verification["statuses"],
            "records": verification["records"],
            "documents": documents,
            "checks": verification["checks"],
            "integration_note": verification["integration_note"],
            "disclaimer": verification["disclaimer"],
        },
        "collected": {
            "financial_months": len(sme.financials),
            "documents": len(documents),
            "documents_by_category": {
                c: sum(1 for d in documents if d["doc_category"] == c) for c in sorted({d["doc_category"] for d in documents})
            },
        },
        "retention": {
            "months": retention_months,
            "statement": f"Information is retained for {retention_months} months from account creation unless a longer period is required by law, or deleted earlier on request where no legal duty to keep it applies.",
            "created_at": sme.created_at.isoformat() if sme.created_at else None,
        },
        "privacy_requests": [
            {
                "id": a.id,
                "title": a.title,
                "message": a.message,
                "status": a.status,
                "created_at": a.created_at.isoformat() if a.created_at else None,
                "metadata": a.metadata_json or {},
            }
            for a in sme_alerts(db, sme.id)
            if (a.metadata_json or {}).get("privacy_request_type")
        ],
    }


def sme_alerts(db: Session, sme_id: int):
    from app.models import Alert

    return db.scalars(
        select(Alert).where(Alert.sme_id == sme_id, Alert.alert_type == "human_review_request").order_by(Alert.created_at.desc())
    ).all()


@router.get("/smes/{sme_id}/consents")
def list_consents(sme_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    if user.role == "sme" and sme.user_id != user.id:
        raise HTTPException(status_code=404, detail="Business not found")
    grants = db.scalars(
        select(ConsentGrant).where(ConsentGrant.sme_id == sme.id).order_by(ConsentGrant.granted_at.desc())
    ).all()
    return [_serialize_grant(g) for g in grants]


@router.post("/smes/{sme_id}/consents", status_code=201)
def grant_consent(sme_id: int, payload: ConsentGrantIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    _require_consent_editor(sme, user)
    purpose = PURPOSE_MAP.get(payload.purpose)
    if purpose is None:
        raise HTTPException(status_code=400, detail="Unknown consent purpose.")
    if purpose["is_core"]:
        raise HTTPException(status_code=400, detail="Core processing consent is recorded when the business is registered and cannot be withdrawn while the account is active.")
    institution: Institution | None = None
    if purpose.get("requires_institution"):
        if not payload.institution_id:
            raise HTTPException(status_code=400, detail="Choose the exact institution that may receive your information.")
        institution = db.get(Institution, payload.institution_id)
        if institution is None or not institution.is_active:
            raise HTTPException(status_code=404, detail="Institution not found.")
    categories = payload.categories or list(purpose["categories"])
    allowed = set(purpose["categories"])
    invalid = [c for c in categories if c not in allowed or c not in CATEGORY_KEYS]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Categories not permitted for this purpose: {', '.join(invalid)}.")
    if not categories:
        raise HTTPException(status_code=400, detail="Select at least one category to share.")
    if payload.purpose == "tax_document_use" and "tax_documents" not in categories:
        categories = ["tax_documents"]

    # Re-activate an existing withdrawn grant for the same purpose/institution, or create a new row.
    existing = db.scalar(
        select(ConsentGrant).where(
            ConsentGrant.sme_id == sme.id,
            ConsentGrant.purpose == payload.purpose,
            ConsentGrant.institution_id == (institution.id if institution else None),
            ConsentGrant.status == "granted",
        )
    )
    if existing is not None:
        existing.categories = categories
        existing.note = payload.note
        existing.granted_by_id = user.id
        grant = existing
    else:
        grant = ConsentGrant(
            sme_id=sme.id,
            purpose=payload.purpose,
            institution_id=institution.id if institution else None,
            institution_name=institution.name if institution else None,
            categories=categories,
            status="granted",
            is_optional=True,
            statement_version=STATEMENT_VERSION,
            note=payload.note,
            granted_by_id=user.id,
        )
        db.add(grant)
    db.flush()
    log_data_access(
        db,
        user,
        sme.id,
        "consent.granted",
        resource_type="consent",
        resource_id=grant.id,
        purpose=payload.purpose,
        institution=institution,
        detail={"categories": categories, "statement_version": STATEMENT_VERSION},
    )
    audit(
        db,
        user,
        "privacy.consent.granted",
        "consent_grant",
        grant.id,
        {"sme_id": sme.id, "purpose": payload.purpose, "institution": institution.name if institution else None, "categories": categories},
    )
    db.commit()
    db.refresh(grant)
    return _serialize_grant(grant)


@router.post("/smes/{sme_id}/consents/{grant_id}/withdraw")
def withdraw_consent(sme_id: int, grant_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    grant = db.get(ConsentGrant, grant_id)
    if grant is None or grant.sme_id != sme.id:
        raise HTTPException(status_code=404, detail="Consent record not found.")
    if not (_is_owner(sme, user) or user.role in ADMIN_ROLES):
        raise HTTPException(status_code=403, detail="Only the business owner can withdraw consent.")
    if not grant.is_optional:
        raise HTTPException(status_code=400, detail="Core processing consent cannot be withdrawn while the account is active.")
    if grant.status == "withdrawn":
        return _serialize_grant(grant)
    grant.status = "withdrawn"
    grant.withdrawn_at = datetime.now(timezone.utc)
    grant.withdrawn_by_id = user.id
    inst = db.get(Institution, grant.institution_id) if grant.institution_id else None
    log_data_access(
        db,
        user,
        sme.id,
        "consent.withdrawn",
        resource_type="consent",
        resource_id=grant.id,
        purpose=grant.purpose,
        institution=inst,
        detail={"institution": inst.name if inst else None},
    )
    audit(db, user, "privacy.consent.withdrawn", "consent_grant", grant.id, {"sme_id": sme.id, "purpose": grant.purpose})
    db.commit()
    db.refresh(grant)
    return _serialize_grant(grant)


@router.get("/smes/{sme_id}/access-log")
def access_log(sme_id: int, limit: int = 200, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sme = get_visible_sme(sme_id, db, user)
    if user.role == "sme" and sme.user_id != user.id:
        raise HTTPException(status_code=404, detail="Business not found")
    rows = db.scalars(
        select(DataAccessLog)
        .where(DataAccessLog.sme_id == sme.id)
        .order_by(DataAccessLog.created_at.desc())
        .limit(min(max(limit, 1), 500))
    ).all()
    return [
        {
            "id": l.id,
            "actor_name": l.actor_name,
            "actor_role": l.actor_role,
            "organization": l.actor_organization or l.institution_name,
            "institution_name": l.institution_name,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "purpose": l.purpose,
            "detail": l.detail or {},
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in rows
    ]


@router.post("/smes/{sme_id}/privacy-requests", status_code=201)
def privacy_request(sme_id: int, payload: PrivacyRequestIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Request correction, erasure (subject to legal duties), restriction or access to information."""
    sme = get_visible_sme(sme_id, db, user)
    if not (_is_owner(sme, user) or user.role in STAFF_ROLES):
        raise HTTPException(status_code=403, detail="Not permitted")
    allowed = {"correction", "erasure", "restriction", "access", "other"}
    if payload.request_type not in allowed:
        raise HTTPException(status_code=400, detail="Request type must be correction, erasure, restriction, access or other.")
    if payload.request_type == "erasure":
        # Legal record-keeping duties may apply; acknowledge the request and explain limits.
        pass
    alert = upsert_alert(
        db,
        dedupe_key=f"privacy_request:{sme.id}:{payload.request_type}:{payload.assessment_id or 0}",
        alert_type="human_review_request",
        severity="medium",
        title=f"{sme.business_name}: data-rights request ({payload.request_type})",
        message=payload.note.strip(),
        sme_id=sme.id,
        metadata={
            "privacy_request_type": payload.request_type,
            "reason": payload.note.strip(),
            "assessment_id": payload.assessment_id,
            "requested_by_role": user.role,
            "note": "Data-subject request. A person will review it. Erasure may be limited by legal record-keeping duties.",
        },
    )
    log_data_access(
        db,
        user,
        sme.id,
        f"privacy_request.{payload.request_type}",
        resource_type="privacy",
        resource_id=alert.id,
        purpose="data_subject_request",
        detail={"note": payload.note.strip()[:500]},
    )
    audit(db, user, f"privacy.request.{payload.request_type}", "sme", sme.id, {"alert_id": alert.id})
    db.commit()
    return {
        "status": "submitted",
        "alert_id": alert.id,
        "request_type": payload.request_type,
        "message": "Your request has been logged and will be reviewed by a person. Correction requests can also be submitted through your profile and financial records.",
        "tax_notice": settings.consent_statement_version and "Birhan does not determine tax liability and cannot guarantee any tax outcome.",
    }
