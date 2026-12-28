from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.core.websocket import ws_manager
from app.models.auth import User
from app.models.customers import Customer, SolarPlant, SolarPlantSection
from app.models.operations import CleaningJob, DailyProduction
from app.schemas.schemas import ProductionCreate

router = APIRouter(prefix="/api/v1/production", tags=["Daily Production"])


def _serialize_production(p: DailyProduction, plants: dict, customers: dict) -> dict:
    return {
        "id": p.id,
        "job_id": p.job_id,
        "customer_id": p.customer_id,
        "customer_name": customers.get(p.customer_id, ""),
        "solar_plant_id": p.solar_plant_id,
        "plant_name": plants.get(p.solar_plant_id, ""),
        "section_id": p.section_id,
        "team_id": p.team_id,
        "tractor_id": p.tractor_id,
        "production_date": p.production_date.isoformat(),
        "start_time": p.start_time,
        "end_time": p.end_time,
        "actual_working_hours": float(p.actual_working_hours),
        "planned_panels": p.planned_panels,
        "panels_cleaned": p.panels_cleaned,
        "panels_inspected": p.panels_inspected,
        "accepted_panels": p.accepted_panels,
        "rejected_panels": p.rejected_panels,
        "reclean_panels": p.reclean_panels,
        "water_consumption_liters": float(p.water_consumption_liters),
        "downtime_minutes": p.downtime_minutes,
        "delay_reason": p.delay_reason,
        "worker_remarks": p.worker_remarks,
        "productivity_panels_per_hour": float(p.productivity_panels_per_hour),
        "estimated_revenue": float(p.estimated_revenue),
    }


@router.get("")
def list_production(
    start_date: date | None = None,
    end_date: date | None = None,
    solar_plant_id: int | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("production:read")),
):
    q = db.query(DailyProduction)
    if start_date:
        q = q.filter(DailyProduction.production_date >= start_date)
    if end_date:
        q = q.filter(DailyProduction.production_date <= end_date)
    if solar_plant_id:
        q = q.filter(DailyProduction.solar_plant_id == solar_plant_id)
    rows = q.order_by(DailyProduction.production_date.desc(), DailyProduction.id.desc()).limit(200).all()
    plants = {p.id: p.name for p in db.query(SolarPlant.id, SolarPlant.name).all()}
    customers = {c.id: c.company_name for c in db.query(Customer.id, Customer.company_name).all()}
    return [_serialize_production(r, plants, customers) for r in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_production(
    payload: ProductionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("production:write")),
):
    # Prevent duplicate offline submissions via idempotency key
    if payload.idempotency_key:
        existing = db.query(DailyProduction).filter(DailyProduction.idempotency_key == payload.idempotency_key).first()
        if existing:
            plants = {p.id: p.name for p in db.query(SolarPlant.id, SolarPlant.name).all()}
            customers = {c.id: c.company_name for c in db.query(Customer.id, Customer.company_name).all()}
            res = _serialize_production(existing, plants, customers)
            res["duplicate"] = True
            return res

    job = db.query(CleaningJob).filter(CleaningJob.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Cleaning job not found")
    if job.status == "cancelled":
        raise HTTPException(status_code=400, detail="Cannot record production for a cancelled job")

    accepted = payload.accepted_panels if payload.accepted_panels > 0 else max(0, payload.panels_cleaned - payload.rejected_panels)
    productivity = round(accepted / float(payload.actual_working_hours), 2) if payload.actual_working_hours > 0 else 0.0
    estimated_rev = round(accepted * float(job.applicable_rate), 2)

    rec = DailyProduction(
        job_id=job.id,
        customer_id=job.customer_id,
        solar_plant_id=job.solar_plant_id,
        section_id=job.section_id,
        team_id=job.team_id,
        tractor_id=job.tractor_id,
        production_date=payload.production_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        actual_working_hours=payload.actual_working_hours,
        planned_panels=job.planned_panels,
        panels_cleaned=payload.panels_cleaned,
        panels_inspected=payload.panels_inspected or payload.panels_cleaned,
        accepted_panels=accepted,
        rejected_panels=payload.rejected_panels,
        reclean_panels=payload.reclean_panels,
        water_consumption_liters=payload.water_consumption_liters,
        downtime_minutes=payload.downtime_minutes,
        delay_reason=payload.delay_reason,
        worker_remarks=payload.worker_remarks,
        productivity_panels_per_hour=productivity,
        estimated_revenue=estimated_rev,
        idempotency_key=payload.idempotency_key,
        recorded_by_user_id=current_user.id,
    )
    db.add(rec)

    if job.status in ("scheduled", "assigned", "work_started", "in_progress"):
        job.status = "quality_check"

    if job.section_id:
        sec = db.query(SolarPlantSection).filter(SolarPlantSection.id == job.section_id).first()
        if sec:
            sec.last_cleaned_date = payload.production_date

    db.flush()
    log_audit(db, user_id=current_user.id, action="record_production", entity_type="daily_production", entity_id=rec.id)
    db.commit()
    db.refresh(rec)

    plants = {p.id: p.name for p in db.query(SolarPlant.id, SolarPlant.name).all()}
    customers = {c.id: c.company_name for c in db.query(Customer.id, Customer.company_name).all()}
    res = _serialize_production(rec, plants, customers)
    await ws_manager.broadcast("production_recorded", res)
    return res
