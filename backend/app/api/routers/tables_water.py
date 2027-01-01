from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.models.assets import Tractor
from app.models.auth import User
from app.models.customers import SolarPlant, SolarPlantSection
from app.models.operations import CleaningCycle, DailyProduction, QualityInspection, SolarTable, WaterTankRecord
from app.models.workforce import Attendance, Employee, Shift, Team

router = APIRouter(prefix="/api/v1", tags=["Solar Tables, Water Tanks & Manager"])


class SolarTableCreateIn(BaseModel):
    solar_plant_id: int
    section_id: int | None = None
    table_number: str = Field(min_length=1, max_length=60)
    total_panels: int = Field(gt=0)
    panel_wattage: int | None = Field(default=None, gt=0)
    location_ref: str | None = None
    gps_lat: float | None = None
    gps_lng: float | None = None
    status: str = "active"
    remarks: str | None = None


class SolarTableUpdateIn(BaseModel):
    table_number: str | None = None
    section_id: int | None = None
    total_panels: int | None = Field(default=None, gt=0)
    panel_wattage: int | None = None
    location_ref: str | None = None
    status: str | None = None
    remarks: str | None = None


class CleaningCycleCreateIn(BaseModel):
    solar_plant_id: int
    cycle_name: str = Field(min_length=2, max_length=120)
    start_date: date
    notes: str | None = None


class WaterTankCreateIn(BaseModel):
    record_date: date
    solar_plant_id: int
    shift_id: int | None = None
    team_id: int | None = None
    tractor_id: int | None = None
    tanks_used: float = Field(gt=0)
    tank_capacity_liters: float = Field(gt=0)
    start_time: str | None = None
    end_time: str | None = None
    operator_name: str | None = None
    remarks: str | None = None


def _get_active_cycle(db: Session, solar_plant_id: int) -> CleaningCycle | None:
    return (
        db.query(CleaningCycle)
        .filter(CleaningCycle.solar_plant_id == solar_plant_id, CleaningCycle.status == "active")
        .order_by(CleaningCycle.cycle_number.desc())
        .first()
    )


def _table_status_payload(db: Session, t: SolarTable, cycle_id: int | None, plants_map: dict, sections_map: dict) -> dict:
    # Cleaning events in current cycle
    prod_q = db.query(DailyProduction).filter(DailyProduction.table_id == t.id)
    qc_q = db.query(QualityInspection).filter(QualityInspection.table_id == t.id)
    if cycle_id:
        prod_q = prod_q.filter(DailyProduction.cleaning_cycle_id == cycle_id)
        qc_q = qc_q.filter(QualityInspection.cleaning_cycle_id == cycle_id)

    prods = prod_q.all()
    qcs = qc_q.all()

    cleaned_events = sum(p.panels_cleaned for p in prods)
    # Unique accepted panels capped at total_panels so re-cleaning never inflates unique completion
    accepted_raw = sum(q.accepted_panels for q in qcs) if qcs else 0
    unique_accepted = min(t.total_panels, accepted_raw)
    reclean_panels = sum(q.reclean_panels for q in qcs)
    pending_panels = max(0, t.total_panels - unique_accepted)

    if unique_accepted >= t.total_panels and t.total_panels > 0:
        cleaning_status = "completed"
    elif unique_accepted > 0 or cleaned_events > 0:
        cleaning_status = "partial"
    else:
        cleaning_status = "pending"

    last_prod = max((p.production_date for p in prods), default=None)
    return {
        "id": t.id,
        "solar_plant_id": t.solar_plant_id,
        "plant_name": plants_map.get(t.solar_plant_id, ""),
        "section_id": t.section_id,
        "section_name": sections_map.get(t.section_id, "") if t.section_id else "",
        "table_number": t.table_number,
        "total_panels": t.total_panels,
        "panel_wattage": t.panel_wattage,
        "location_ref": t.location_ref,
        "status": t.status,
        "remarks": t.remarks,
        "cleaning_cycle_id": cycle_id,
        "cleaned_events_current_cycle": cleaned_events,
        "accepted_panels_unique": unique_accepted,
        "pending_panels": pending_panels,
        "reclean_panels": reclean_panels,
        "cleaning_status": cleaning_status,
        "progress_percent": round((unique_accepted / t.total_panels) * 100.0, 1) if t.total_panels > 0 else 0.0,
        "last_cleaned_date": last_prod.isoformat() if last_prod else None,
    }


@router.get("/tables/cycles")
def list_cycles(solar_plant_id: int | None = None, db: Session = Depends(get_db), _user: User = Depends(require_permission("tables:read"))):
    q = db.query(CleaningCycle)
    if solar_plant_id:
        q = q.filter(CleaningCycle.solar_plant_id == solar_plant_id)
    rows = q.order_by(CleaningCycle.cycle_number.desc()).all()
    return [
        {
            "id": c.id,
            "solar_plant_id": c.solar_plant_id,
            "cycle_number": c.cycle_number,
            "cycle_name": c.cycle_name,
            "start_date": c.start_date.isoformat(),
            "end_date": c.end_date.isoformat() if c.end_date else None,
            "status": c.status,
            "notes": c.notes,
        }
        for c in rows
    ]


@router.post("/tables/cycles", status_code=status.HTTP_201_CREATED)
def create_cycle(payload: CleaningCycleCreateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("tables:write"))):
    if not db.query(SolarPlant).filter(SolarPlant.id == payload.solar_plant_id).first():
        raise HTTPException(status_code=404, detail="Solar plant not found")

    # Complete previous active cycle without destroying history
    db.query(CleaningCycle).filter(
        CleaningCycle.solar_plant_id == payload.solar_plant_id,
        CleaningCycle.status == "active",
    ).update({"status": "completed", "end_date": payload.start_date})

    max_num = db.query(func.coalesce(func.max(CleaningCycle.cycle_number), 0)).filter(CleaningCycle.solar_plant_id == payload.solar_plant_id).scalar() or 0
    cyc = CleaningCycle(
        solar_plant_id=payload.solar_plant_id,
        cycle_number=max_num + 1,
        cycle_name=payload.cycle_name.strip(),
        start_date=payload.start_date,
        status="active",
        notes=payload.notes,
    )
    db.add(cyc)
    db.flush()
    log_audit(db, user_id=current_user.id, action="create_cleaning_cycle", entity_type="cleaning_cycle", entity_id=cyc.id)
    db.commit()
    db.refresh(cyc)
    return {"id": cyc.id, "cycle_number": cyc.cycle_number, "cycle_name": cyc.cycle_name, "status": cyc.status}


@router.get("/tables")
def list_tables(
    solar_plant_id: int | None = None,
    cycle_id: int | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("tables:read")),
):
    q = db.query(SolarTable)
    if solar_plant_id:
        q = q.filter(SolarTable.solar_plant_id == solar_plant_id)
    tables = q.order_by(SolarTable.solar_plant_id.asc(), SolarTable.id.asc()).all()
    plants_map = {p.id: p.name for p in db.query(SolarPlant.id, SolarPlant.name).all()}
    sections_map = {s.id: s.name for s in db.query(SolarPlantSection.id, SolarPlantSection.name).all()}

    results = []
    cycle_cache: dict[int, int | None] = {}
    for t in tables:
        cid = cycle_id
        if cid is None:
            if t.solar_plant_id not in cycle_cache:
                ac = _get_active_cycle(db, t.solar_plant_id)
                cycle_cache[t.solar_plant_id] = ac.id if ac else None
            cid = cycle_cache[t.solar_plant_id]
        results.append(_table_status_payload(db, t, cid, plants_map, sections_map))

    total_panels_sum = sum(r["total_panels"] for r in results)
    accepted_sum = sum(r["accepted_panels_unique"] for r in results)
    return {
        "summary": {
            "total_tables": len(results),
            "completed_tables": sum(1 for r in results if r["cleaning_status"] == "completed"),
            "partial_tables": sum(1 for r in results if r["cleaning_status"] == "partial"),
            "pending_tables": sum(1 for r in results if r["cleaning_status"] == "pending"),
            "total_panels": total_panels_sum,
            "accepted_panels": accepted_sum,
            "pending_panels": max(0, total_panels_sum - accepted_sum),
        },
        "tables": results,
    }


@router.post("/tables", status_code=status.HTTP_201_CREATED)
def create_table(payload: SolarTableCreateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("tables:write"))):
    if not db.query(SolarPlant).filter(SolarPlant.id == payload.solar_plant_id).first():
        raise HTTPException(status_code=404, detail="Solar plant not found")
    dup = (
        db.query(SolarTable)
        .filter(SolarTable.solar_plant_id == payload.solar_plant_id, SolarTable.table_number == payload.table_number.strip())
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail=f"Table '{payload.table_number}' already exists in this solar plant.")
    t = SolarTable(**{**payload.model_dump(), "table_number": payload.table_number.strip()})
    db.add(t)
    db.flush()
    log_audit(db, user_id=current_user.id, action="create_solar_table", entity_type="solar_table", entity_id=t.id)
    db.commit()
    db.refresh(t)
    return {"id": t.id, "table_number": t.table_number, "total_panels": t.total_panels, "solar_plant_id": t.solar_plant_id}


@router.put("/tables/{table_id}")
def update_table(table_id: int, payload: SolarTableUpdateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("tables:write"))):
    t = db.query(SolarTable).filter(SolarTable.id == table_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Solar table not found")
    updates = payload.model_dump(exclude_unset=True)
    if "table_number" in updates and updates["table_number"]:
        dup = (
            db.query(SolarTable)
            .filter(
                SolarTable.solar_plant_id == t.solar_plant_id,
                SolarTable.table_number == updates["table_number"].strip(),
                SolarTable.id != t.id,
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail="Duplicate table number in this solar plant.")
        updates["table_number"] = updates["table_number"].strip()
    for k, v in updates.items():
        setattr(t, k, v)
    log_audit(db, user_id=current_user.id, action="update_solar_table", entity_type="solar_table", entity_id=t.id)
    db.commit()
    db.refresh(t)
    return {"id": t.id, "table_number": t.table_number, "total_panels": t.total_panels}


# ---------- WATER TANK TRACKING ----------
@router.get("/water-tanks")
def list_water_tanks(
    record_date: date | None = None,
    solar_plant_id: int | None = None,
    shift_id: int | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("water:read")),
):
    q = db.query(WaterTankRecord)
    if record_date:
        q = q.filter(WaterTankRecord.record_date == record_date)
    if solar_plant_id:
        q = q.filter(WaterTankRecord.solar_plant_id == solar_plant_id)
    if shift_id:
        q = q.filter(WaterTankRecord.shift_id == shift_id)
    rows = q.order_by(WaterTankRecord.record_date.desc(), WaterTankRecord.id.desc()).limit(200).all()

    plants_map = {p.id: p.name for p in db.query(SolarPlant.id, SolarPlant.name).all()}
    shifts_map = {s.id: s.name for s in db.query(Shift.id, Shift.name).all()}
    tractors_map = {tr.id: tr.registration_number for tr in db.query(Tractor.id, Tractor.registration_number).all()}

    total_tanks = sum(float(r.tanks_used) for r in rows)
    total_liters = sum(float(r.total_liters) for r in rows)
    return {
        "summary": {"total_tanks": round(total_tanks, 2), "total_liters": round(total_liters, 2)},
        "records": [
            {
                "id": r.id,
                "record_date": r.record_date.isoformat(),
                "solar_plant_id": r.solar_plant_id,
                "plant_name": plants_map.get(r.solar_plant_id, ""),
                "shift_id": r.shift_id,
                "shift_name": shifts_map.get(r.shift_id, "General") if r.shift_id else "General",
                "tractor_id": r.tractor_id,
                "tractor_reg": tractors_map.get(r.tractor_id, "") if r.tractor_id else "",
                "tanks_used": float(r.tanks_used),
                "tank_capacity_liters": float(r.tank_capacity_liters),
                "total_liters": float(r.total_liters),
                "operator_name": r.operator_name,
                "start_time": r.start_time,
                "end_time": r.end_time,
                "remarks": r.remarks,
            }
            for r in rows
        ],
    }


@router.post("/water-tanks", status_code=status.HTTP_201_CREATED)
def record_water_tanks(payload: WaterTankCreateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("water:write"))):
    total_l = (Decimal(str(payload.tanks_used)) * Decimal(str(payload.tank_capacity_liters))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    rec = WaterTankRecord(
        **payload.model_dump(),
        total_liters=total_l,
        recorded_by_user_id=current_user.id,
    )
    db.add(rec)
    db.flush()
    log_audit(db, user_id=current_user.id, action="record_water_tank", entity_type="water_tank_record", entity_id=rec.id)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "tanks_used": float(rec.tanks_used), "total_liters": float(rec.total_liters)}


# ---------- MANAGER OPERATIONAL DASHBOARD (NO OWNER FINANCIALS) ----------
@router.get("/manager/dashboard")
def get_manager_dashboard(
    target_date: date | None = None,
    shift_id: int | None = None,
    solar_plant_id: int | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("manager:dashboard")),
):
    day = target_date or date.today()
    table_data = list_tables(solar_plant_id=solar_plant_id, db=db, _user=_user)

    prod_q = db.query(DailyProduction).filter(DailyProduction.production_date == day)
    if solar_plant_id:
        prod_q = prod_q.filter(DailyProduction.solar_plant_id == solar_plant_id)
    prods_today = prod_q.all()

    shifts = db.query(Shift).order_by(Shift.sort_order.asc()).all()
    morning_ids = {s.id for s in shifts if "morning" in s.name.lower()}
    evening_ids = {s.id for s in shifts if "evening" in s.name.lower()}

    panels_today = sum(p.panels_cleaned for p in prods_today)
    accepted_today = sum(p.accepted_panels for p in prods_today)
    morning_panels = sum(p.panels_cleaned for p in prods_today if p.shift_id in morning_ids)
    evening_panels = sum(p.panels_cleaned for p in prods_today if p.shift_id in evening_ids)

    awaiting_qci = (
        db.query(func.coalesce(func.sum(DailyProduction.panels_cleaned - DailyProduction.accepted_panels), 0))
        .filter(DailyProduction.production_date == day)
        .scalar()
        or 0
    )

    active_emps = db.query(func.count(Employee.id)).filter(Employee.is_active.is_(True)).scalar() or 0
    att_q = db.query(Attendance).filter(Attendance.attendance_date == day)
    if shift_id:
        att_q = att_q.filter(Attendance.shift_id == shift_id)
    att_rows = att_q.all()
    present_count = sum(1 for a in att_rows if a.status == "present")
    absent_count = sum(1 for a in att_rows if a.status == "absent")

    water_rows = db.query(WaterTankRecord).filter(WaterTankRecord.record_date == day).all()
    water_tanks_today = sum(float(w.tanks_used) for w in water_rows)
    water_liters_today = sum(float(w.total_liters) for w in water_rows)

    return {
        "date": day.isoformat(),
        "tables_summary": table_data["summary"],
        "tables": table_data["tables"],
        "production": {
            "panels_cleaned_today": panels_today,
            "panels_accepted_today": accepted_today,
            "panels_awaiting_qci": int(max(0, awaiting_qci)),
            "morning_shift_panels": morning_panels,
            "evening_shift_panels": evening_panels,
        },
        "workforce": {
            "active_employees": active_emps,
            "present_selected_shift": present_count,
            "absent_selected_shift": absent_count,
        },
        "water": {
            "tanks_used_today": round(water_tanks_today, 2),
            "liters_used_today": round(water_liters_today, 2),
        },
    }
