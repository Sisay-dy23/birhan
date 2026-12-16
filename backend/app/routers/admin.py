from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import ADMIN_ROLES, require_roles
from app.core.security import hash_password
from app.ml.inference import credit_bundle, delay_bundle
from app.models import (
    Alert,
    Application,
    AuditLog,
    CreditAssessment,
    EvidenceFile,
    Expense,
    FundingOpportunity,
    ProgressReport,
    Project,
    SME,
    User,
)
from app.schemas import AuditLogOut, UserCreateStaff, UserOut, UserRoleUpdate
from app.services import audit

router = APIRouter(tags=["admin"])

ASSIGNABLE_ROLES = {"admin", "credit_officer", "monitoring_officer", "fi_partner"}


@router.get("/admin/users", response_model=list[UserOut])
def list_users(user: User = Depends(require_roles(*ADMIN_ROLES)), db: Session = Depends(get_db)):
    return db.scalars(select(User).order_by(User.created_at)).all()


@router.post("/admin/users", response_model=UserOut, status_code=201)
def create_staff(payload: UserCreateStaff, user: User = Depends(require_roles(*ADMIN_ROLES)), db: Session = Depends(get_db)):
    if payload.role not in ASSIGNABLE_ROLES:
        raise HTTPException(status_code=400, detail="Invalid staff role.")
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Email already registered.")
    if payload.role == "fi_partner" and not (payload.organization or "").strip():
        raise HTTPException(status_code=400, detail="Partner institution users need an organisation name.")
    new_user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=payload.role,
        organization=payload.organization,
        phone=payload.phone,
    )
    db.add(new_user)
    db.flush()
    audit(db, user, "admin.user_created", "user", new_user.id, {"role": new_user.role, "organization": new_user.organization})
    db.commit()
    db.refresh(new_user)
    return new_user


@router.patch("/admin/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, payload: UserRoleUpdate, user: User = Depends(require_roles(*ADMIN_ROLES)), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")
    if payload.role is not None:
        if payload.role not in ASSIGNABLE_ROLES:
            raise HTTPException(status_code=400, detail="Invalid staff role. Business accounts keep the 'sme' role.")
        if target.id == user.id and payload.role != "admin":
            raise HTTPException(status_code=400, detail="You cannot remove your own administrator role.")
        target.role = payload.role
    if payload.is_active is not None:
        if target.id == user.id and not payload.is_active:
            raise HTTPException(status_code=400, detail="You cannot deactivate your own account.")
        target.is_active = payload.is_active
    audit(db, user, "admin.user_updated", "user", target.id, payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(target)
    return target


@router.get("/admin/audit", response_model=list[AuditLogOut])
def audit_logs(action: str | None = None, entity_type: str | None = None, limit: int = 150, user: User = Depends(require_roles(*ADMIN_ROLES)), db: Session = Depends(get_db)):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(max(limit, 1), 500))
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    rows = db.scalars(stmt).all()
    names = {u.id: u.full_name for u in db.scalars(select(User)).all()}
    out = []
    for r in rows:
        d = {c.name: getattr(r, c.name) for c in r.__table__.columns}
        d["actor_name"] = names.get(r.actor_id)
        out.append(d)
    return out


@router.get("/admin/system")
def system_info(user: User = Depends(require_roles(*ADMIN_ROLES)), db: Session = Depends(get_db)):
    def count(model):
        return int(db.scalar(select(func.count()).select_from(model)) or 0)

    cm = credit_bundle()["metrics"]
    dm = delay_bundle()["metrics"]
    uploads = db.scalar(select(func.coalesce(func.sum(EvidenceFile.size), 0))) or 0
    return {
        "database_dialect": db.get_bind().dialect.name,
        "counts": {
            "users": count(User),
            "smes": count(SME),
            "assessments": count(CreditAssessment),
            "opportunities": count(FundingOpportunity),
            "applications": count(Application),
            "projects": count(Project),
            "reports": count(ProgressReport),
            "evidence_files": count(EvidenceFile),
            "expenses": count(Expense),
            "alerts": count(Alert),
            "audit_logs": count(AuditLog),
        },
        "storage": {"evidence_bytes": int(uploads), "max_upload_mb": 8},
        "models": {
            "credit": {
                "version": cm["version"],
                "metrics": cm["metrics_primary"],
                "trained_on": cm["data"]["source"],
                "trained_at": cm.get("trained_at"),
                "oversight": cm.get("oversight"),
            },
            "delay": {
                "version": dm["version"],
                "metrics": dm["metrics_primary"],
                "trained_on": dm["data"]["source"],
                "trained_at": dm.get("trained_at"),
            },
        },
        "integrations": {"live": 0, "mode": "simulated", "adapters": 4},
        "data_protection_notes": [
            "Personal data is stored in the deployment database; production hosting must be in Ethiopia (PDPP Art. 22).",
            "Audit logs record sensitive actions (assessment, decisions, evidence access, alert resolution, admin changes).",
            "Evidence files are stored under access-controlled endpoints, not a public folder.",
            "Model inputs exclude gender, age-based ownership flags and region; protected attributes are used only for the fairness audit report.",
        ],
    }


@router.get("/admin/privacy")
def privacy_summary(user: User = Depends(require_roles(*ADMIN_ROLES)), db: Session = Depends(get_db)):
    """Consent, retention and data-protection overview for the administrator."""
    from datetime import datetime, timedelta, timezone

    smes = db.scalars(select(SME)).all()
    users = db.scalars(select(User)).all()
    now = datetime.now(timezone.utc)
    default_months = 84
    due_for_review: list[dict] = []
    consent_given = 0
    scope_counts: dict[str, int] = {}
    for s in smes:
        if s.consent_given_at is not None:
            consent_given += 1
        elif s.user_id is None:
            pass
        scope = s.data_sharing_scope or {}
        for k, v in scope.items():
            if isinstance(v, bool):
                scope_counts[k] = scope_counts.get(k, 0) + (1 if v else 0)
        months = int(scope.get("data_retention_months") or default_months)
        created = s.created_at
        if created is not None:
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            if created + timedelta(days=30 * months) <= now:
                due_for_review.append({"sme_id": s.id, "business_name": s.business_name, "retention_months": months, "created_at": created.isoformat()})
    return {
        "generated_at": now.isoformat(),
        "policy": {
            "default_retention_months": default_months,
            "framework": "Ethiopia Personal Data Protection Proclamation (PDPP) principles: lawful basis, purpose limitation, data minimisation, retention limits and data-subject rights.",
            "purpose": "Credit assessment and project monitoring for SME financing. Data is not sold or shared beyond the stated consent scope.",
            "subject_rights": ["access", "rectification (request human review / update profile)", "explanation of automated assessment", "erasure after retention period, subject to legal record-keeping duties"],
            "residency_note": "Production hosting must place personal data in Ethiopia or a jurisdiction approved under PDPP Article 22.",
        },
        "consent": {
            "smes_total": len(smes),
            "consent_recorded": consent_given,
            "consent_missing": len(smes) - consent_given,
            "scope_counts": scope_counts,
        },
        "retention": {
            "smes_due_for_retention_review": len(due_for_review),
            "examples": due_for_review[:10],
        },
        "accounts": {"users": len(users), "active": sum(1 for u in users if u.is_active), "disabled": sum(1 for u in users if not u.is_active)},
        "operational_notes": [
            "Audit logs are retained with the application database and should be backed up with the same policy.",
            "No passwords, tokens or full financial records are written to application logs.",
            "Evidence files are served only through authenticated, access-checked endpoints.",
        ],
    }
