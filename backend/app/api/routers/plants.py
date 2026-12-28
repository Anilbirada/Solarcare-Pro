from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.models.auth import User
from app.models.customers import Customer, SolarModule, SolarPlant, SolarPlantSection
from app.models.operations import DailyProduction
from app.schemas.schemas import ModuleInventoryCreate, SectionCreate, SolarPlantCreate, SolarPlantUpdate

router = APIRouter(prefix="/api/v1/plants", tags=["Solar Plants"])


def _serialize_plant(p: SolarPlant) -> dict:
    return {
        "id": p.id,
        "plant_code": p.plant_code,
        "customer_id": p.customer_id,
        "customer_name": p.customer.company_name if p.customer else "",
        "name": p.name,
        "location": p.location,
        "gps_lat": float(p.gps_lat) if p.gps_lat is not None else None,
        "gps_lng": float(p.gps_lng) if p.gps_lng is not None else None,
        "capacity_kw": float(p.capacity_kw),
        "total_modules": p.total_modules,
        "default_module_wattage": p.default_module_wattage,
        "site_contact_person": p.site_contact_person,
        "site_contact_phone": p.site_contact_phone,
        "access_instructions": p.access_instructions,
        "safety_requirements": p.safety_requirements,
        "cleaning_rate_per_panel": float(p.cleaning_rate_per_panel),
        "cleaning_frequency": p.cleaning_frequency,
        "is_active": p.is_active,
        "sections": [
            {
                "id": s.id,
                "name": s.name,
                "module_count": s.module_count,
                "module_wattage": s.module_wattage,
                "last_cleaned_date": s.last_cleaned_date.isoformat() if s.last_cleaned_date else None,
                "notes": s.notes,
            }
            for s in p.sections
        ],
        "modules": [
            {
                "id": m.id,
                "section_id": m.section_id,
                "manufacturer": m.manufacturer,
                "model_number": m.model_number,
                "wattage": m.wattage,
                "quantity": m.quantity,
                "verified_at_site": m.verified_at_site,
            }
            for m in p.modules
        ],
    }


@router.get("")
def list_plants(
    customer_id: int | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("plants:read")),
):
    q = (
        db.query(SolarPlant)
        .options(joinedload(SolarPlant.customer), joinedload(SolarPlant.sections), joinedload(SolarPlant.modules))
        .filter(SolarPlant.is_active.is_(True))
    )
    if customer_id:
        q = q.filter(SolarPlant.customer_id == customer_id)
    plants = q.order_by(SolarPlant.created_at.desc()).all()
    return [_serialize_plant(p) for p in plants]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_plant(
    payload: SolarPlantCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("plants:write")),
):
    if not db.query(Customer).filter(Customer.id == payload.customer_id).first():
        raise HTTPException(status_code=404, detail="Customer not found")

    count = db.query(SolarPlant).count() + 1
    code = f"PLT-{count:03d}"
    while db.query(SolarPlant).filter(SolarPlant.plant_code == code).first():
        count += 1
        code = f"PLT-{count:03d}"

    data = payload.model_dump(exclude={"sections"})
    plant = SolarPlant(plant_code=code, **data)
    db.add(plant)
    db.flush()

    for sec in payload.sections:
        db.add(SolarPlantSection(solar_plant_id=plant.id, **sec.model_dump()))

    log_audit(db, user_id=current_user.id, action="create_plant", entity_type="solar_plant", entity_id=plant.id)
    db.commit()
    plant = (
        db.query(SolarPlant)
        .options(joinedload(SolarPlant.customer), joinedload(SolarPlant.sections), joinedload(SolarPlant.modules))
        .filter(SolarPlant.id == plant.id)
        .first()
    )
    return _serialize_plant(plant)


@router.get("/{plant_id}")
def get_plant(plant_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("plants:read"))):
    plant = (
        db.query(SolarPlant)
        .options(joinedload(SolarPlant.customer), joinedload(SolarPlant.sections), joinedload(SolarPlant.modules))
        .filter(SolarPlant.id == plant_id)
        .first()
    )
    if not plant:
        raise HTTPException(status_code=404, detail="Solar plant not found")

    history = (
        db.query(DailyProduction)
        .filter(DailyProduction.solar_plant_id == plant_id)
        .order_by(DailyProduction.production_date.desc())
        .limit(30)
        .all()
    )
    res = _serialize_plant(plant)
    res["cleaning_history"] = [
        {
            "id": h.id,
            "section_id": h.section_id,
            "production_date": h.production_date.isoformat(),
            "panels_cleaned": h.panels_cleaned,
            "accepted_panels": h.accepted_panels,
            "productivity_panels_per_hour": float(h.productivity_panels_per_hour),
        }
        for h in history
    ]
    return res


@router.put("/{plant_id}")
def update_plant(
    plant_id: int,
    payload: SolarPlantUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("plants:write")),
):
    plant = db.query(SolarPlant).filter(SolarPlant.id == plant_id).first()
    if not plant:
        raise HTTPException(status_code=404, detail="Solar plant not found")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(plant, k, v)
    log_audit(db, user_id=current_user.id, action="update_plant", entity_type="solar_plant", entity_id=plant.id, details=updates)
    db.commit()
    plant = (
        db.query(SolarPlant)
        .options(joinedload(SolarPlant.customer), joinedload(SolarPlant.sections), joinedload(SolarPlant.modules))
        .filter(SolarPlant.id == plant.id)
        .first()
    )
    return _serialize_plant(plant)


@router.post("/{plant_id}/sections", status_code=status.HTTP_201_CREATED)
def add_section(
    plant_id: int,
    payload: SectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("plants:write")),
):
    if not db.query(SolarPlant).filter(SolarPlant.id == plant_id).first():
        raise HTTPException(status_code=404, detail="Solar plant not found")
    sec = SolarPlantSection(solar_plant_id=plant_id, **payload.model_dump())
    db.add(sec)
    log_audit(db, user_id=current_user.id, action="add_plant_section", entity_type="solar_plant", entity_id=plant_id)
    db.commit()
    db.refresh(sec)
    return {
        "id": sec.id,
        "solar_plant_id": sec.solar_plant_id,
        "name": sec.name,
        "module_count": sec.module_count,
        "module_wattage": sec.module_wattage,
        "notes": sec.notes,
    }


@router.post("/{plant_id}/modules", status_code=status.HTTP_201_CREATED)
def add_module_inventory(
    plant_id: int,
    payload: ModuleInventoryCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("plants:write")),
):
    if not db.query(SolarPlant).filter(SolarPlant.id == plant_id).first():
        raise HTTPException(status_code=404, detail="Solar plant not found")
    mod = SolarModule(solar_plant_id=plant_id, **payload.model_dump())
    db.add(mod)
    db.commit()
    db.refresh(mod)
    return {
        "id": mod.id,
        "solar_plant_id": mod.solar_plant_id,
        "section_id": mod.section_id,
        "manufacturer": mod.manufacturer,
        "model_number": mod.model_number,
        "wattage": mod.wattage,
        "quantity": mod.quantity,
        "verified_at_site": mod.verified_at_site,
    }
