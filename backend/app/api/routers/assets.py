from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.core.rbac import has_permission
from app.models.assets import Equipment, FuelRecord, MaintenanceRecord, Tractor
from app.models.auth import User
from app.schemas.schemas import EquipmentCreate, FuelRecordCreate, MaintenanceRecordCreate, TractorCreate

router = APIRouter(prefix="/api/v1/assets", tags=["Tractors & Equipment"])


@router.get("/tractors")
def list_tractors(db: Session = Depends(get_db), _user: User = Depends(require_permission("assets:read"))):
    today = date.today()
    tractors = db.query(Tractor).filter(Tractor.is_active.is_(True)).order_by(Tractor.id.asc()).all()
    return [
        {
            "id": t.id,
            "registration_number": t.registration_number,
            "model": t.model,
            "purchase_date": t.purchase_date.isoformat() if t.purchase_date else None,
            "fuel_type": t.fuel_type,
            "total_running_hours": float(t.total_running_hours),
            "next_service_due_date": t.next_service_due_date.isoformat() if t.next_service_due_date else None,
            "insurance_expiry_date": t.insurance_expiry_date.isoformat() if t.insurance_expiry_date else None,
            "service_due_soon": bool(t.next_service_due_date and t.next_service_due_date <= today + timedelta(days=15)),
            "insurance_expiring_soon": bool(t.insurance_expiry_date and t.insurance_expiry_date <= today + timedelta(days=30)),
            "status": t.status,
            "notes": t.notes,
        }
        for t in tractors
    ]


@router.post("/tractors", status_code=status.HTTP_201_CREATED)
def create_tractor(
    payload: TractorCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("assets:write")),
):
    if db.query(Tractor).filter(Tractor.registration_number == payload.registration_number).first():
        raise HTTPException(status_code=400, detail="Tractor registration number already exists")
    t = Tractor(**payload.model_dump())
    db.add(t)
    db.flush()
    log_audit(db, user_id=current_user.id, action="create_tractor", entity_type="tractor", entity_id=t.id)
    db.commit()
    db.refresh(t)
    return {"id": t.id, "registration_number": t.registration_number, "model": t.model, "status": t.status}


@router.get("/equipment")
def list_equipment(db: Session = Depends(get_db), _user: User = Depends(require_permission("assets:read"))):
    rows = db.query(Equipment).order_by(Equipment.id.asc()).all()
    return [
        {
            "id": e.id,
            "equipment_code": e.equipment_code,
            "name": e.name,
            "category": e.category,
            "tractor_id": e.tractor_id,
            "quantity": e.quantity,
            "condition": e.condition,
            "purchase_date": e.purchase_date.isoformat() if e.purchase_date else None,
            "purchase_cost": float(e.purchase_cost),
            "last_maintenance_date": e.last_maintenance_date.isoformat() if e.last_maintenance_date else None,
            "notes": e.notes,
        }
        for e in rows
    ]


@router.post("/equipment", status_code=status.HTTP_201_CREATED)
def create_equipment(
    payload: EquipmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("assets:write")),
):
    count = db.query(Equipment).count() + 1
    code = f"EQP-{count:03d}"
    while db.query(Equipment).filter(Equipment.equipment_code == code).first():
        count += 1
        code = f"EQP-{count:03d}"
    eq = Equipment(equipment_code=code, **payload.model_dump())
    db.add(eq)
    db.flush()
    log_audit(db, user_id=current_user.id, action="create_equipment", entity_type="equipment", entity_id=eq.id)
    db.commit()
    db.refresh(eq)
    return {"id": eq.id, "equipment_code": eq.equipment_code, "name": eq.name}


@router.get("/fuel")
def list_fuel_records(db: Session = Depends(get_db), _user: User = Depends(require_permission("assets:read"))):
    rows = db.query(FuelRecord).order_by(FuelRecord.record_date.desc()).limit(100).all()
    tmap = {t.id: t.registration_number for t in db.query(Tractor.id, Tractor.registration_number).all()}
    return [
        {
            "id": f.id,
            "tractor_id": f.tractor_id,
            "tractor_reg": tmap.get(f.tractor_id, ""),
            "record_date": f.record_date.isoformat(),
            "running_hours": float(f.running_hours),
            "diesel_liters": float(f.diesel_liters),
            "cost_amount": float(f.cost_amount),
            "remarks": f.remarks,
        }
        for f in rows
    ]


@router.post("/fuel", status_code=status.HTTP_201_CREATED)
def create_fuel_record(
    payload: FuelRecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role_name = current_user.role.name if current_user.role else ""
    if not (has_permission(role_name, "assets:write") or has_permission(role_name, "assets:fuel")):
        raise HTTPException(status_code=403, detail="Not permitted to record fuel usage")
    tractor = db.query(Tractor).filter(Tractor.id == payload.tractor_id).first()
    if not tractor:
        raise HTTPException(status_code=404, detail="Tractor not found")
    rec = FuelRecord(**payload.model_dump())
    tractor.total_running_hours = float(tractor.total_running_hours) + float(payload.running_hours)
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "diesel_liters": float(rec.diesel_liters), "cost_amount": float(rec.cost_amount)}


@router.get("/maintenance")
def list_maintenance(db: Session = Depends(get_db), _user: User = Depends(require_permission("assets:read"))):
    rows = db.query(MaintenanceRecord).order_by(MaintenanceRecord.service_date.desc()).limit(100).all()
    return [
        {
            "id": m.id,
            "tractor_id": m.tractor_id,
            "equipment_id": m.equipment_id,
            "service_date": m.service_date.isoformat(),
            "service_type": m.service_type,
            "description": m.description,
            "cost_amount": float(m.cost_amount),
            "vendor_name": m.vendor_name,
            "next_due_date": m.next_due_date.isoformat() if m.next_due_date else None,
        }
        for m in rows
    ]


@router.post("/maintenance", status_code=status.HTTP_201_CREATED)
def create_maintenance(
    payload: MaintenanceRecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("assets:write")),
):
    rec = MaintenanceRecord(**payload.model_dump())
    db.add(rec)
    if payload.tractor_id and payload.next_due_date:
        tr = db.query(Tractor).filter(Tractor.id == payload.tractor_id).first()
        if tr:
            tr.next_service_due_date = payload.next_due_date
    log_audit(db, user_id=current_user.id, action="create_maintenance", entity_type="maintenance", entity_id=payload.tractor_id)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "service_type": rec.service_type, "cost_amount": float(rec.cost_amount)}
