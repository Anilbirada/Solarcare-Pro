from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.core.websocket import ws_manager
from app.models.auth import User
from app.models.operations import CleaningJob, QualityInspection
from app.schemas.schemas import QualityInspectionCreate

router = APIRouter(prefix="/api/v1/quality", tags=["Quality Control"])


def _serialize_qc(q: QualityInspection, jobs_map: dict) -> dict:
    return {
        "id": q.id,
        "job_id": q.job_id,
        "job_code": jobs_map.get(q.job_id, ""),
        "inspector_name": q.inspector_name,
        "inspection_date": q.inspection_date.isoformat(),
        "all_panels_cleaned": q.all_panels_cleaned,
        "dirt_removed": q.dirt_removed,
        "no_panel_damage": q.no_panel_damage,
        "soft_cleaning_completed": q.soft_cleaning_completed,
        "photos_uploaded": q.photos_uploaded,
        "inspection_completed": q.inspection_completed,
        "supervisor_approved": q.supervisor_approved,
        "accepted_panels": q.accepted_panels,
        "rejected_panels": q.rejected_panels,
        "reclean_required": q.reclean_required,
        "remarks": q.remarks,
    }


@router.get("")
def list_inspections(
    job_id: int | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("quality:read")),
):
    q = db.query(QualityInspection)
    if job_id:
        q = q.filter(QualityInspection.job_id == job_id)
    rows = q.order_by(QualityInspection.inspection_date.desc(), QualityInspection.id.desc()).limit(100).all()
    jobs_map = {j.id: j.job_code for j in db.query(CleaningJob.id, CleaningJob.job_code).all()}
    return [_serialize_qc(r, jobs_map) for r in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_inspection(
    payload: QualityInspectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("quality:write")),
):
    if payload.idempotency_key:
        existing = db.query(QualityInspection).filter(QualityInspection.idempotency_key == payload.idempotency_key).first()
        if existing:
            jobs_map = {j.id: j.job_code for j in db.query(CleaningJob.id, CleaningJob.job_code).all()}
            res = _serialize_qc(existing, jobs_map)
            res["duplicate"] = True
            return res

    job = db.query(CleaningJob).filter(CleaningJob.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Cleaning job not found")

    qc = QualityInspection(
        inspector_user_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(qc)

    if payload.supervisor_approved and payload.inspection_completed and payload.accepted_panels > 0 and not payload.reclean_required:
        job.status = "approved"
        job.approved_at = datetime.now(timezone.utc)
        job.approved_by_user_id = current_user.id
        if not job.completed_at:
            job.completed_at = datetime.now(timezone.utc)
    elif payload.inspection_completed:
        job.status = "completed"
        if not job.completed_at:
            job.completed_at = datetime.now(timezone.utc)

    db.flush()
    log_audit(db, user_id=current_user.id, action="create_quality_inspection", entity_type="quality_inspection", entity_id=qc.id)
    db.commit()
    db.refresh(qc)

    jobs_map = {job.id: job.job_code}
    res = _serialize_qc(qc, jobs_map)
    await ws_manager.broadcast("quality_inspection_saved", res)
    return res
