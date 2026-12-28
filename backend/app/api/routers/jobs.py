from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.core.rbac import has_permission
from app.core.websocket import ws_manager
from app.models.assets import Tractor
from app.models.auth import BusinessSetting, User
from app.models.customers import Customer, SolarPlant, SolarPlantSection
from app.models.operations import CleaningJob, JOB_STATUS_ORDER, QualityInspection
from app.models.workforce import Team
from app.schemas.schemas import JobAssignUpdate, JobCreate, JobStatusUpdate

router = APIRouter(prefix="/api/v1/jobs", tags=["Cleaning Jobs"])


def _serialize_job(j: CleaningJob, lookup: dict) -> dict:
    return {
        "id": j.id,
        "job_code": j.job_code,
        "customer_id": j.customer_id,
        "customer_name": lookup["customers"].get(j.customer_id, ""),
        "solar_plant_id": j.solar_plant_id,
        "plant_name": lookup["plants"].get(j.solar_plant_id, ""),
        "section_id": j.section_id,
        "section_name": lookup["sections"].get(j.section_id, "") if j.section_id else "Full Plant",
        "contract_id": j.contract_id,
        "team_id": j.team_id,
        "team_name": lookup["teams"].get(j.team_id, "Unassigned") if j.team_id else "Unassigned",
        "tractor_id": j.tractor_id,
        "tractor_reg": lookup["tractors"].get(j.tractor_id, "Unassigned") if j.tractor_id else "Unassigned",
        "scheduled_date": j.scheduled_date.isoformat(),
        "planned_panels": j.planned_panels,
        "applicable_rate": float(j.applicable_rate),
        "status": j.status,
        "instructions": j.instructions,
        "cancellation_reason": j.cancellation_reason,
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        "approved_at": j.approved_at.isoformat() if j.approved_at else None,
    }


def _build_lookup(db: Session) -> dict:
    return {
        "customers": {c.id: c.company_name for c in db.query(Customer.id, Customer.company_name).all()},
        "plants": {p.id: p.name for p in db.query(SolarPlant.id, SolarPlant.name).all()},
        "sections": {s.id: s.name for s in db.query(SolarPlantSection.id, SolarPlantSection.name).all()},
        "teams": {t.id: t.name for t in db.query(Team.id, Team.name).all()},
        "tractors": {tr.id: tr.registration_number for tr in db.query(Tractor.id, Tractor.registration_number).all()},
    }


@router.get("")
def list_jobs(
    status_filter: str | None = None,
    customer_id: int | None = None,
    solar_plant_id: int | None = None,
    scheduled_date: date | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("jobs:read")),
):
    q = db.query(CleaningJob)
    if status_filter:
        q = q.filter(CleaningJob.status == status_filter)
    if customer_id:
        q = q.filter(CleaningJob.customer_id == customer_id)
    if solar_plant_id:
        q = q.filter(CleaningJob.solar_plant_id == solar_plant_id)
    if scheduled_date:
        q = q.filter(CleaningJob.scheduled_date == scheduled_date)

    jobs = q.order_by(CleaningJob.scheduled_date.desc(), CleaningJob.id.desc()).all()
    lookup = _build_lookup(db)
    return [_serialize_job(j, lookup) for j in jobs]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_job(
    payload: JobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("jobs:write")),
):
    plant = db.query(SolarPlant).filter(SolarPlant.id == payload.solar_plant_id).first()
    if not plant:
        raise HTTPException(status_code=404, detail="Solar plant not found")

    # Prevent duplicate job on same plant + section + date
    dup = (
        db.query(CleaningJob)
        .filter(
            CleaningJob.solar_plant_id == payload.solar_plant_id,
            CleaningJob.section_id == payload.section_id,
            CleaningJob.scheduled_date == payload.scheduled_date,
            CleaningJob.status != "cancelled",
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate cleaning job already scheduled ({dup.job_code}) for this plant/section on {payload.scheduled_date}.",
        )

    # Prevent conflicting team assignment on same date
    if payload.team_id:
        team_conflict = (
            db.query(CleaningJob)
            .filter(
                CleaningJob.team_id == payload.team_id,
                CleaningJob.scheduled_date == payload.scheduled_date,
                CleaningJob.status.notin_(["cancelled", "completed", "approved", "invoiced"]),
            )
            .first()
        )
        if team_conflict:
            raise HTTPException(
                status_code=409,
                detail=f"Selected team is already assigned to job {team_conflict.job_code} on {payload.scheduled_date}.",
            )

    # Prevent conflicting tractor assignment on same date
    if payload.tractor_id:
        tractor_conflict = (
            db.query(CleaningJob)
            .filter(
                CleaningJob.tractor_id == payload.tractor_id,
                CleaningJob.scheduled_date == payload.scheduled_date,
                CleaningJob.status.notin_(["cancelled", "completed", "approved", "invoiced"]),
            )
            .first()
        )
        if tractor_conflict:
            raise HTTPException(
                status_code=409,
                detail=f"Selected tractor is already assigned to job {tractor_conflict.job_code} on {payload.scheduled_date}.",
            )

    rate = payload.applicable_rate
    if rate is None:
        settings_row = db.query(BusinessSetting).first()
        rate = float(plant.cleaning_rate_per_panel or (settings_row.default_cleaning_rate_per_panel if settings_row else 1.30))

    count = db.query(CleaningJob).count() + 1
    code = f"JOB-{payload.scheduled_date.year}-{count:03d}"
    while db.query(CleaningJob).filter(CleaningJob.job_code == code).first():
        count += 1
        code = f"JOB-{payload.scheduled_date.year}-{count:03d}"

    initial_status = "assigned" if payload.team_id else "scheduled"
    job = CleaningJob(
        job_code=code,
        customer_id=payload.customer_id,
        solar_plant_id=payload.solar_plant_id,
        section_id=payload.section_id,
        contract_id=payload.contract_id,
        team_id=payload.team_id,
        tractor_id=payload.tractor_id,
        scheduled_date=payload.scheduled_date,
        planned_panels=payload.planned_panels,
        applicable_rate=rate,
        status=initial_status,
        instructions=payload.instructions,
    )
    db.add(job)
    db.flush()
    log_audit(db, user_id=current_user.id, action="create_job", entity_type="cleaning_job", entity_id=job.id)
    db.commit()
    db.refresh(job)

    res = _serialize_job(job, _build_lookup(db))
    await ws_manager.broadcast("job_created", res)
    return res


@router.patch("/{job_id}/assign")
async def assign_job(
    job_id: int,
    payload: JobAssignUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("jobs:write")),
):
    job = db.query(CleaningJob).filter(CleaningJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if payload.team_id is not None:
        conflict = (
            db.query(CleaningJob)
            .filter(
                CleaningJob.id != job.id,
                CleaningJob.team_id == payload.team_id,
                CleaningJob.scheduled_date == job.scheduled_date,
                CleaningJob.status.notin_(["cancelled", "completed", "approved", "invoiced"]),
            )
            .first()
        )
        if conflict:
            raise HTTPException(status_code=409, detail=f"Team conflict with {conflict.job_code}")
        job.team_id = payload.team_id
        if job.status == "scheduled":
            job.status = "assigned"

    if payload.tractor_id is not None:
        job.tractor_id = payload.tractor_id

    log_audit(db, user_id=current_user.id, action="assign_job", entity_type="cleaning_job", entity_id=job.id)
    db.commit()
    db.refresh(job)
    res = _serialize_job(job, _build_lookup(db))
    await ws_manager.broadcast("job_updated", res)
    return res


@router.patch("/{job_id}/status")
async def update_job_status(
    job_id: int,
    payload: JobStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role_name = current_user.role.name if current_user.role else ""
    if not (has_permission(role_name, "jobs:write") or has_permission(role_name, "jobs:status")):
        raise HTTPException(status_code=403, detail="Not permitted to update job status")

    job = db.query(CleaningJob).filter(CleaningJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    target = payload.status.strip().lower()
    if target == "cancelled":
        if job.status == "invoiced":
            raise HTTPException(status_code=400, detail="Cannot cancel an already invoiced job")
        if not payload.cancellation_reason or len(payload.cancellation_reason.strip()) < 3:
            raise HTTPException(status_code=400, detail="Cancellation reason is required")
        job.status = "cancelled"
        job.cancellation_reason = payload.cancellation_reason.strip()
    else:
        if target not in JOB_STATUS_ORDER:
            raise HTTPException(status_code=400, detail=f"Invalid job status '{target}'")
        if target == "approved":
            if not has_permission(role_name, "jobs:approve"):
                raise HTTPException(status_code=403, detail="Only Supervisor, Admin, or Owner can approve jobs")
            qc = db.query(QualityInspection).filter(QualityInspection.job_id == job.id).first()
            if not qc or qc.accepted_panels <= 0:
                raise HTTPException(status_code=400, detail="Quality inspection with accepted panels is required before approval")
            job.approved_at = datetime.now(timezone.utc)
            job.approved_by_user_id = current_user.id
        if target == "work_started" and not job.started_at:
            job.started_at = datetime.now(timezone.utc)
        if target == "completed" and not job.completed_at:
            job.completed_at = datetime.now(timezone.utc)
        job.status = target

    log_audit(
        db,
        user_id=current_user.id,
        action="update_job_status",
        entity_type="cleaning_job",
        entity_id=job.id,
        details={"status": job.status},
    )
    db.commit()
    db.refresh(job)
    res = _serialize_job(job, _build_lookup(db))
    await ws_manager.broadcast("job_status_changed", res)
    return res
