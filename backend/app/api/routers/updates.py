import hashlib
import json
from datetime import datetime, timezone
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.core.websocket import ws_manager
from app.models.auth import BusinessSetting, User
from app.models.media import Notification
from app.models.updates import AppDeviceStatus, AppRelease, AppRemoteConfig
from app.models.workforce import Shift

router = APIRouter(prefix="/api/v1/updates", tags=["Application Updates & Remote Config"])


class ReleaseCreateIn(BaseModel):
    platform: str = "android"  # android, web, ios
    channel: str = "production"  # production, staging
    release_type: str = "ota_patch"  # ota_patch, recommended_full, mandatory_security
    version_name: str = Field(min_length=1, max_length=30)
    version_code: int = Field(ge=1)
    patch_number: int = Field(default=0, ge=0)
    min_supported_version_code: int = Field(default=1, ge=1)
    download_url: str | None = None
    checksum_sha256: str | None = None
    release_notes: str = Field(min_length=3, max_length=2000)
    rollout_percent: int = Field(default=100, ge=0, le=100)


class ReleaseUpdateIn(BaseModel):
    status: str | None = None  # active, paused, rolled_back
    rollout_percent: int | None = Field(default=None, ge=0, le=100)
    release_notes: str | None = None


class ReleaseRollbackIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class DeviceReportIn(BaseModel):
    device_id: str = Field(min_length=3, max_length=120)
    platform: str = "android"
    installed_version_name: str
    installed_version_code: int = Field(ge=1)
    installed_patch_number: int = Field(default=0, ge=0)
    update_status: str = "up_to_date"
    last_error: str | None = None
    wifi_only_preference: bool = False


class RemoteConfigUpdateIn(BaseModel):
    feature_flags: dict | None = None
    ota_auto_download: bool | None = None
    wifi_only_default: bool | None = None


def _serialize_release(r: AppRelease) -> dict:
    return {
        "id": r.id,
        "platform": r.platform,
        "channel": r.channel,
        "release_type": r.release_type,
        "version_name": r.version_name,
        "version_code": r.version_code,
        "patch_number": r.patch_number,
        "min_supported_version_code": r.min_supported_version_code,
        "download_url": r.download_url,
        "checksum_sha256": r.checksum_sha256,
        "package_name": r.package_name,
        "release_notes": r.release_notes,
        "rollout_percent": r.rollout_percent,
        "status": r.status,
        "rollback_reason": r.rollback_reason,
        "published_at": r.published_at.isoformat() if r.published_at else None,
    }


def _in_rollout_bucket(device_id: str | None, rollout_percent: int) -> bool:
    if rollout_percent >= 100:
        return True
    if rollout_percent <= 0:
        return False
    if not device_id:
        return True
    bucket = int(hashlib.sha256(device_id.encode("utf-8")).hexdigest()[:8], 16) % 100
    return bucket < rollout_percent


@router.get("/check")
def check_for_updates(
    platform: str = "android",
    channel: str = "production",
    version_code: int = 2,
    patch_number: int = 0,
    device_id: str | None = None,
    db: Session = Depends(get_db),
):
    """Real update check endpoint used by Web PWA, Capacitor Android APK, and Flutter Shorebird client."""
    active_releases = (
        db.query(AppRelease)
        .filter(AppRelease.platform == platform, AppRelease.channel == channel, AppRelease.status == "active")
        .order_by(AppRelease.version_code.desc(), AppRelease.patch_number.desc(), AppRelease.id.desc())
        .all()
    )

    # Filter by rollout percentage deterministically per device
    latest = next((r for r in active_releases if _in_rollout_bucket(device_id, r.rollout_percent)), None)
    cfg = db.query(AppRemoteConfig).first()

    if not latest:
        return {
            "update_available": False,
            "update_status": "up_to_date",
            "release_type": None,
            "installed_version_code": version_code,
            "installed_patch_number": patch_number,
            "latest_release": None,
            "config_version": cfg.config_version if cfg else 1,
        }

    # Check if mandatory minimum version is violated
    is_mandatory = (
        version_code < latest.min_supported_version_code
        or (latest.release_type == "mandatory_security" and version_code < latest.version_code)
    )
    full_update_needed = version_code < latest.version_code
    ota_update_needed = (version_code == latest.version_code and patch_number < latest.patch_number)

    if is_mandatory:
        update_available = True
        rel_type = "mandatory_security"
    elif full_update_needed:
        update_available = True
        rel_type = latest.release_type if latest.release_type != "ota_patch" else "recommended_full"
    elif ota_update_needed:
        update_available = True
        rel_type = "ota_patch"
    else:
        update_available = False
        rel_type = None

    return {
        "update_available": update_available,
        "update_status": "update_available" if update_available else "up_to_date",
        "release_type": rel_type,
        "is_mandatory": is_mandatory,
        "installed_version_code": version_code,
        "installed_patch_number": patch_number,
        "latest_release": _serialize_release(latest),
        "ota_auto_download": cfg.ota_auto_download if cfg else True,
        "config_version": cfg.config_version if cfg else 1,
    }


@router.get("/remote-config")
def get_remote_config(db: Session = Depends(get_db)):
    """Versioned server-driven config: changes to shifts, rates, business info & flags need zero APK update."""
    cfg = db.query(AppRemoteConfig).first()
    bs = db.query(BusinessSetting).first()
    shifts = db.query(Shift).filter(Shift.is_active.is_(True)).order_by(Shift.sort_order.asc()).all()
    try:
        flags = json.loads(cfg.feature_flags_json) if cfg else {}
    except Exception:
        flags = {}

    return {
        "config_version": cfg.config_version if cfg else 1,
        "ota_auto_download": cfg.ota_auto_download if cfg else True,
        "wifi_only_default": cfg.wifi_only_default if cfg else False,
        "feature_flags": flags,
        "business": {
            "company_name": bs.company_name if bs else "SolarCare Pro",
            "owner_name": bs.owner_name if bs else "Basavaraj Biradar",
            "currency_symbol": bs.currency_symbol if bs else "₹",
            "timezone": bs.timezone if bs else "Asia/Kolkata",
            "date_format": bs.date_format if bs else "DD-MM-YYYY",
            "default_cleaning_rate_per_panel": float(bs.default_cleaning_rate_per_panel) if bs else 1.30,
            "default_working_hours_per_day": float(bs.default_working_hours_per_day) if bs else 8.0,
            "default_working_days_per_month": bs.default_working_days_per_month if bs else 28,
        },
        "shifts": [
            {
                "id": s.id,
                "name": s.name,
                "start_time": s.start_time,
                "end_time": s.end_time,
                "duration_hours": float(s.duration_hours),
            }
            for s in shifts
        ],
    }


@router.post("/device-report")
def report_device_status(payload: DeviceReportIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    dev = db.query(AppDeviceStatus).filter(AppDeviceStatus.device_id == payload.device_id).first()
    now = datetime.now(timezone.utc)
    if dev:
        dev.user_id = current_user.id
        dev.role_name = current_user.role.name if current_user.role else "worker"
        dev.platform = payload.platform
        dev.installed_version_name = payload.installed_version_name
        dev.installed_version_code = payload.installed_version_code
        dev.installed_patch_number = payload.installed_patch_number
        dev.update_status = payload.update_status
        dev.last_error = payload.last_error
        dev.wifi_only_preference = payload.wifi_only_preference
        dev.last_seen_at = now
    else:
        dev = AppDeviceStatus(
            device_id=payload.device_id,
            user_id=current_user.id,
            role_name=current_user.role.name if current_user.role else "worker",
            platform=payload.platform,
            installed_version_name=payload.installed_version_name,
            installed_version_code=payload.installed_version_code,
            installed_patch_number=payload.installed_patch_number,
            update_status=payload.update_status,
            last_error=payload.last_error,
            wifi_only_preference=payload.wifi_only_preference,
            last_seen_at=now,
        )
        db.add(dev)
    db.commit()
    return {"status": "recorded"}


@router.get("/admin/dashboard")
def admin_update_dashboard(db: Session = Depends(get_db), _user: User = Depends(require_permission("settings:write"))):
    releases = db.query(AppRelease).order_by(AppRelease.version_code.desc(), AppRelease.patch_number.desc(), AppRelease.id.desc()).all()
    devices = db.query(AppDeviceStatus).order_by(AppDeviceStatus.last_seen_at.desc()).all()
    latest = next((r for r in releases if r.status == "active" and r.channel == "production"), None)

    updated_count = 0
    pending_count = 0
    failed_count = 0
    for d in devices:
        if d.update_status == "failed":
            failed_count += 1
        elif latest and (d.installed_version_code > latest.version_code or (d.installed_version_code == latest.version_code and d.installed_patch_number >= latest.patch_number)):
            updated_count += 1
        else:
            pending_count += 1

    cfg = db.query(AppRemoteConfig).first()
    return {
        "latest_production": _serialize_release(latest) if latest else None,
        "metrics": {
            "active_devices": len(devices),
            "updated_devices": updated_count,
            "pending_devices": pending_count,
            "failed_updates": failed_count,
        },
        "remote_config_version": cfg.config_version if cfg else 1,
        "releases": [_serialize_release(r) for r in releases],
        "devices": [
            {
                "device_id": d.device_id,
                "role_name": d.role_name,
                "platform": d.platform,
                "installed_version": f"{d.installed_version_name} (Build {d.installed_version_code}, Patch {d.installed_patch_number})",
                "update_status": d.update_status,
                "last_error": d.last_error,
                "last_seen_at": d.last_seen_at.isoformat() if d.last_seen_at else None,
            }
            for d in devices
        ],
    }


@router.post("/admin/releases", status_code=status.HTTP_201_CREATED)
async def publish_release(payload: ReleaseCreateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("settings:write"))):
    if payload.release_type not in ("ota_patch", "recommended_full", "mandatory_security"):
        raise HTTPException(status_code=400, detail="Invalid release_type")

    rel = AppRelease(
        platform=payload.platform,
        channel=payload.channel,
        release_type=payload.release_type,
        version_name=payload.version_name.strip(),
        version_code=payload.version_code,
        patch_number=payload.patch_number,
        min_supported_version_code=payload.min_supported_version_code,
        download_url=payload.download_url,
        checksum_sha256=payload.checksum_sha256,
        release_notes=payload.release_notes.strip(),
        rollout_percent=payload.rollout_percent,
        status="active",
        published_by_user_id=current_user.id,
        published_at=datetime.now(timezone.utc),
    )
    db.add(rel)
    db.flush()

    db.add(
        Notification(
            title=f"SolarCare Pro v{rel.version_name} (Patch {rel.patch_number}) Available",
            message=rel.release_notes[:180],
            category="app_update",
        )
    )
    log_audit(db, user_id=current_user.id, action="publish_app_release", entity_type="app_release", entity_id=rel.id, details={"version": rel.version_name, "patch": rel.patch_number, "type": rel.release_type})
    db.commit()
    db.refresh(rel)

    res = _serialize_release(rel)
    await ws_manager.broadcast("app_update_published", res)
    return res


@router.patch("/admin/releases/{release_id}")
def update_release(release_id: int, payload: ReleaseUpdateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("settings:write"))):
    rel = db.query(AppRelease).filter(AppRelease.id == release_id).first()
    if not rel:
        raise HTTPException(status_code=404, detail="Release not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rel, k, v)
    log_audit(db, user_id=current_user.id, action="update_app_release", entity_type="app_release", entity_id=rel.id, details=payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(rel)
    return _serialize_release(rel)


@router.post("/admin/releases/{release_id}/rollback")
async def rollback_release(release_id: int, payload: ReleaseRollbackIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("settings:write"))):
    rel = db.query(AppRelease).filter(AppRelease.id == release_id).first()
    if not rel:
        raise HTTPException(status_code=404, detail="Release not found")
    rel.status = "rolled_back"
    rel.rollback_reason = payload.reason.strip()
    log_audit(db, user_id=current_user.id, action="rollback_app_release", entity_type="app_release", entity_id=rel.id, details={"reason": payload.reason})
    db.commit()
    await ws_manager.broadcast("app_update_rolled_back", {"release_id": rel.id, "version": rel.version_name, "patch": rel.patch_number})
    return _serialize_release(rel)


@router.put("/admin/remote-config")
def update_remote_config(payload: RemoteConfigUpdateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("settings:write"))):
    cfg = db.query(AppRemoteConfig).first()
    if not cfg:
        cfg = AppRemoteConfig(config_version=1, feature_flags_json="{}")
        db.add(cfg)
    if payload.feature_flags is not None:
        cfg.feature_flags_json = json.dumps(payload.feature_flags)
    if payload.ota_auto_download is not None:
        cfg.ota_auto_download = payload.ota_auto_download
    if payload.wifi_only_default is not None:
        cfg.wifi_only_default = payload.wifi_only_default
    cfg.config_version = (cfg.config_version or 1) + 1
    log_audit(db, user_id=current_user.id, action="update_remote_config", entity_type="app_remote_config", entity_id=cfg.id, details={"config_version": cfg.config_version})
    db.commit()
    return {"config_version": cfg.config_version, "ota_auto_download": cfg.ota_auto_download, "wifi_only_default": cfg.wifi_only_default}
