from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.audit import log_audit
from app.core.config import settings as app_config
from app.core.database import get_db
from app.models.auth import BusinessSetting, User
from app.models.media import AuditLog, Notification
from app.schemas.schemas import BusinessSettingsUpdate
from app.services.seed import seed_development_demo_data

router = APIRouter(prefix="/api/v1/settings", tags=["Settings & System"])


def _serialize_settings(s: BusinessSetting) -> dict:
    return {
        "id": s.id,
        "company_name": s.company_name,
        "company_gstin": s.company_gstin,
        "company_address": s.company_address,
        "company_phone": s.company_phone,
        "company_email": s.company_email,
        "currency_symbol": s.currency_symbol,
        "currency_code": s.currency_code,
        "default_cleaning_rate_per_panel": float(s.default_cleaning_rate_per_panel),
        "default_working_hours_per_day": float(s.default_working_hours_per_day),
        "default_working_days_per_month": s.default_working_days_per_month,
        "default_team_size": s.default_team_size,
        "default_gst_rate_percent": float(s.default_gst_rate_percent),
        "invoice_prefix": s.invoice_prefix,
    }


@router.get("")
def get_settings(db: Session = Depends(get_db), _user: User = Depends(require_permission("settings:read"))):
    s = db.query(BusinessSetting).first()
    if not s:
        s = BusinessSetting()
        db.add(s)
        db.commit()
        db.refresh(s)
    return _serialize_settings(s)


@router.put("")
def update_settings(
    payload: BusinessSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("settings:write")),
):
    s = db.query(BusinessSetting).first()
    if not s:
        s = BusinessSetting()
        db.add(s)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(s, k, v)
    log_audit(db, user_id=current_user.id, action="update_settings", entity_type="business_settings", entity_id=s.id, details=updates)
    db.commit()
    db.refresh(s)
    return _serialize_settings(s)


@router.get("/notifications")
def list_notifications(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    items = (
        db.query(Notification)
        .filter((Notification.user_id.is_(None)) | (Notification.user_id == current_user.id))
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in items
    ]


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int, db: Session = Depends(get_db), _user: User = Depends(get_current_user)):
    n = db.query(Notification).filter(Notification.id == notif_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"status": "ok"}


@router.get("/audit-logs")
def list_audit_logs(limit: int = 50, db: Session = Depends(get_db), _user: User = Depends(require_permission("audit:read"))):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 200)).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


@router.post("/seed-dev-data")
def trigger_dev_seed(db: Session = Depends(get_db), current_user: User = Depends(require_permission("settings:write"))):
    if app_config.APP_ENV == "production":
        raise HTTPException(status_code=403, detail="Development seeding is disabled in production")
    res = seed_development_demo_data(db)
    log_audit(db, user_id=current_user.id, action="seed_dev_data", entity_type="system", details=res)
    db.commit()
    return res
