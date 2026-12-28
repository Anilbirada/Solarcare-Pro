from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.websocket import ws_manager
from app.models.auth import User
from app.models.operations import CleaningJob, DailyProduction, QualityInspection
from app.models.workforce import Attendance
from app.schemas.schemas import OfflineSyncBatchRequest

router = APIRouter(prefix="/api/v1/sync", tags=["Offline Sync"])


@router.post("/batch")
async def sync_offline_batch(
    payload: OfflineSyncBatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("sync:write")),
):
    """Processes queued offline mobile/field operations idempotently without discarding worker data."""
    results = []

    for op in payload.operations:
        try:
            if op.entity_type == "daily_production":
                existing = db.query(DailyProduction).filter(DailyProduction.idempotency_key == op.operation_id).first()
                if existing:
                    results.append({"operation_id": op.operation_id, "status": "duplicate_skipped", "server_id": existing.id})
                    continue
                p = op.payload
                job = db.query(CleaningJob).filter(CleaningJob.id == int(p["job_id"])).first()
                if not job:
                    results.append({"operation_id": op.operation_id, "status": "conflict", "error": "Referenced job not found"})
                    continue
                hours = float(p.get("actual_working_hours", 8.0))
                cleaned = int(p.get("panels_cleaned", 0))
                rejected = int(p.get("rejected_panels", 0))
                accepted = int(p.get("accepted_panels") or max(0, cleaned - rejected))
                rec = DailyProduction(
                    job_id=job.id,
                    customer_id=job.customer_id,
                    solar_plant_id=job.solar_plant_id,
                    section_id=job.section_id,
                    team_id=job.team_id,
                    tractor_id=job.tractor_id,
                    production_date=date.fromisoformat(p["production_date"]),
                    actual_working_hours=hours,
                    planned_panels=job.planned_panels,
                    panels_cleaned=cleaned,
                    panels_inspected=int(p.get("panels_inspected", cleaned)),
                    accepted_panels=accepted,
                    rejected_panels=rejected,
                    reclean_panels=int(p.get("reclean_panels", 0)),
                    water_consumption_liters=float(p.get("water_consumption_liters", 0)),
                    downtime_minutes=int(p.get("downtime_minutes", 0)),
                    worker_remarks=p.get("worker_remarks"),
                    productivity_panels_per_hour=round(accepted / hours, 2) if hours > 0 else 0,
                    estimated_revenue=round(accepted * float(job.applicable_rate), 2),
                    idempotency_key=op.operation_id,
                    recorded_by_user_id=current_user.id,
                )
                db.add(rec)
                if job.status in ("scheduled", "assigned", "work_started", "in_progress"):
                    job.status = "quality_check"
                db.flush()
                results.append({"operation_id": op.operation_id, "status": "synced", "server_id": rec.id})

            elif op.entity_type == "attendance":
                existing = db.query(Attendance).filter(Attendance.idempotency_key == op.operation_id).first()
                if existing:
                    results.append({"operation_id": op.operation_id, "status": "duplicate_skipped", "server_id": existing.id})
                    continue
                p = op.payload
                att_date = date.fromisoformat(p["attendance_date"])
                emp_id = int(p["employee_id"])
                same_day = db.query(Attendance).filter(Attendance.employee_id == emp_id, Attendance.attendance_date == att_date).first()
                if same_day:
                    same_day.status = p.get("status", same_day.status)
                    same_day.working_hours = float(p.get("working_hours", same_day.working_hours))
                    results.append({"operation_id": op.operation_id, "status": "merged", "server_id": same_day.id})
                    continue
                rec = Attendance(
                    employee_id=emp_id,
                    attendance_date=att_date,
                    status=p.get("status", "present"),
                    working_hours=float(p.get("working_hours", 8.0)),
                    break_hours=float(p.get("break_hours", 0)),
                    overtime_hours=float(p.get("overtime_hours", 0)),
                    gps_consent=bool(p.get("gps_consent", False)),
                    gps_lat=p.get("gps_lat") if p.get("gps_consent") else None,
                    gps_lng=p.get("gps_lng") if p.get("gps_consent") else None,
                    remarks=p.get("remarks"),
                    idempotency_key=op.operation_id,
                )
                db.add(rec)
                db.flush()
                results.append({"operation_id": op.operation_id, "status": "synced", "server_id": rec.id})

            elif op.entity_type == "quality_inspection":
                existing = db.query(QualityInspection).filter(QualityInspection.idempotency_key == op.operation_id).first()
                if existing:
                    results.append({"operation_id": op.operation_id, "status": "duplicate_skipped", "server_id": existing.id})
                    continue
                p = op.payload
                qc = QualityInspection(
                    job_id=int(p["job_id"]),
                    inspector_user_id=current_user.id,
                    inspector_name=p.get("inspector_name", current_user.full_name),
                    inspection_date=date.fromisoformat(p["inspection_date"]),
                    all_panels_cleaned=bool(p.get("all_panels_cleaned", True)),
                    dirt_removed=bool(p.get("dirt_removed", True)),
                    no_panel_damage=bool(p.get("no_panel_damage", True)),
                    soft_cleaning_completed=bool(p.get("soft_cleaning_completed", True)),
                    photos_uploaded=bool(p.get("photos_uploaded", False)),
                    inspection_completed=bool(p.get("inspection_completed", True)),
                    supervisor_approved=bool(p.get("supervisor_approved", False)),
                    accepted_panels=int(p.get("accepted_panels", 0)),
                    rejected_panels=int(p.get("rejected_panels", 0)),
                    reclean_required=bool(p.get("reclean_required", False)),
                    remarks=p.get("remarks"),
                    idempotency_key=op.operation_id,
                )
                db.add(qc)
                db.flush()
                results.append({"operation_id": op.operation_id, "status": "synced", "server_id": qc.id})

            elif op.entity_type == "job_status":
                p = op.payload
                job = db.query(CleaningJob).filter(CleaningJob.id == int(p["job_id"])).first()
                if not job:
                    results.append({"operation_id": op.operation_id, "status": "conflict", "error": "Job not found"})
                    continue
                job.status = p["status"]
                if p["status"] == "work_started" and not job.started_at:
                    job.started_at = datetime.now(timezone.utc)
                if p["status"] == "completed" and not job.completed_at:
                    job.completed_at = datetime.now(timezone.utc)
                results.append({"operation_id": op.operation_id, "status": "synced", "server_id": job.id})
            else:
                results.append({"operation_id": op.operation_id, "status": "error", "error": f"Unknown entity_type {op.entity_type}"})
        except Exception as exc:
            results.append({"operation_id": op.operation_id, "status": "error", "error": str(exc)})

    db.commit()
    await ws_manager.broadcast("offline_batch_synced", {"count": len(results)})
    return {"synced_at": datetime.now(timezone.utc).isoformat(), "results": results}
