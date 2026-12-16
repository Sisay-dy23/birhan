from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import STAFF_ROLES, get_current_user
from app.models import Alert, SME, User
from app.schemas import AlertOut, AlertUpdate
from app.services import alert_guidance, audit

router = APIRouter(tags=["alerts"])


def alert_to_dict(a: Alert) -> dict:
    guidance = alert_guidance(a.alert_type, a.metadata_json)
    return {
        **guidance,
        "id": a.id,
        "project_id": a.project_id,
        "sme_id": a.sme_id,
        "application_id": a.application_id,
        "alert_type": a.alert_type,
        "severity": a.severity,
        "title": a.title,
        "message": a.message,
        "status": a.status,
        "assigned_to": a.assigned_to,
        "acknowledged_at": a.acknowledged_at,
        "resolved_at": a.resolved_at,
        "resolution_note": a.resolution_note,
        "metadata_json": a.metadata_json,
        "created_at": a.created_at,
        "project_title": a.project.title if a.project else None,
        "sme_name": a.project.sme.business_name if a.project and a.project.sme else None,
    }


@router.get("/alerts", response_model=list[AlertOut])
def list_alerts(status: str | None = None, severity: str | None = None, project_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Alert).order_by(Alert.created_at.desc())
    if user.role not in STAFF_ROLES:
        my_sme_ids = [s.id for s in db.scalars(select(SME).where(SME.user_id == user.id)).all()]
        stmt = stmt.where(Alert.sme_id.in_(my_sme_ids or [-1]))
    if user.role == "fi_partner":
        # Partner institutions see alerts for businesses with an application to their programmes only.
        org = user.organization or user.full_name
        from app.models import Application

        app_sme_ids = {
            s_id
            for (s_id,) in db.execute(
                select(Application.sme_id).join(Application.opportunity).where(Application.opportunity.has(provider=org))
            ).all()
        }
        if not app_sme_ids:
            return []
        stmt = stmt.where(Alert.sme_id.in_(app_sme_ids))
    if status:
        stmt = stmt.where(Alert.status == status)
    if severity:
        stmt = stmt.where(Alert.severity == severity)
    if project_id:
        stmt = stmt.where(Alert.project_id == project_id)
    rows = db.scalars(stmt.limit(300)).all()
    return [alert_to_dict(a) for a in rows]


@router.patch("/alerts/{alert_id}", response_model=AlertOut)
def update_alert(alert_id: int, payload: AlertUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    if user.role not in STAFF_ROLES:
        if alert.sme_id is None or alert.sme_id not in [s.id for s in db.scalars(select(SME).where(SME.user_id == user.id)).all()]:
            raise HTTPException(status_code=404, detail="Alert not found")
        if payload.action != "acknowledge":
            raise HTTPException(status_code=403, detail="Businesses can acknowledge alerts; officers resolve them.")
    if payload.action == "acknowledge":
        if alert.status != "open":
            raise HTTPException(status_code=409, detail=f"Only open alerts can be acknowledged (current: {alert.status}).")
        alert.status = "acknowledged"
        alert.acknowledged_by = user.id
        alert.acknowledged_at = datetime.now(timezone.utc)
    elif payload.action == "resolve":
        if alert.status not in ("open", "acknowledged"):
            raise HTTPException(status_code=409, detail=f"Alert is already {alert.status}.")
        if not (payload.note or "").strip():
            raise HTTPException(status_code=400, detail="A resolution note is required.")
        alert.status = "resolved"
        alert.resolved_by = user.id
        alert.resolved_at = datetime.now(timezone.utc)
        alert.resolution_note = payload.note.strip()
    elif payload.action == "dismiss":
        if alert.status not in ("open", "acknowledged"):
            raise HTTPException(status_code=409, detail=f"Alert is already {alert.status}.")
        if not (payload.note or "").strip():
            raise HTTPException(status_code=400, detail="A reason is required to dismiss an alert.")
        alert.status = "dismissed"
        alert.resolved_by = user.id
        alert.resolved_at = datetime.now(timezone.utc)
        alert.resolution_note = payload.note.strip()
    else:
        raise HTTPException(status_code=400, detail="Action must be acknowledge, resolve or dismiss.")
    audit(db, user, f"alert.{payload.action}", "alert", alert.id, {"note": payload.note})
    db.commit()
    db.refresh(alert)
    return alert_to_dict(alert)
