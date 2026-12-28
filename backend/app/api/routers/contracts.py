from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.models.auth import User
from app.models.customers import Contract, Customer, SolarPlant
from app.models.media import Notification
from app.schemas.schemas import ContractCreate, ContractUpdate

router = APIRouter(prefix="/api/v1/contracts", tags=["Contracts"])


def _serialize_contract(c: Contract) -> dict:
    days_left = (c.expiry_date - date.today()).days
    return {
        "id": c.id,
        "contract_code": c.contract_code,
        "customer_id": c.customer_id,
        "customer_name": c.customer.company_name if c.customer else "",
        "solar_plant_id": c.solar_plant_id,
        "plant_name": c.solar_plant.name if c.solar_plant else "",
        "contract_type": c.contract_type,
        "start_date": c.start_date.isoformat(),
        "expiry_date": c.expiry_date.isoformat(),
        "days_until_expiry": days_left,
        "cleaning_frequency": c.cleaning_frequency,
        "contract_price": float(c.contract_price),
        "rate_per_panel": float(c.rate_per_panel),
        "rate_per_kw": float(c.rate_per_kw) if c.rate_per_kw is not None else None,
        "fixed_service_charge": float(c.fixed_service_charge),
        "additional_charges": float(c.additional_charges),
        "gst_percent": float(c.gst_percent),
        "payment_terms": c.payment_terms,
        "status": c.status,
        "notes": c.notes,
    }


@router.get("")
def list_contracts(
    customer_id: int | None = None,
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("contracts:read")),
):
    q = db.query(Contract).options(joinedload(Contract.customer), joinedload(Contract.solar_plant))
    if customer_id:
        q = q.filter(Contract.customer_id == customer_id)
    if status_filter:
        q = q.filter(Contract.status == status_filter)
    return [_serialize_contract(c) for c in q.order_by(Contract.expiry_date.asc()).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_contract(
    payload: ContractCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("contracts:write")),
):
    if payload.expiry_date < payload.start_date:
        raise HTTPException(status_code=400, detail="Expiry date must be on or after start date")
    if not db.query(Customer).filter(Customer.id == payload.customer_id).first():
        raise HTTPException(status_code=404, detail="Customer not found")
    if not db.query(SolarPlant).filter(SolarPlant.id == payload.solar_plant_id).first():
        raise HTTPException(status_code=404, detail="Solar plant not found")

    count = db.query(Contract).count() + 1
    code = f"CNT-{date.today().year}-{count:03d}"
    while db.query(Contract).filter(Contract.contract_code == code).first():
        count += 1
        code = f"CNT-{date.today().year}-{count:03d}"

    c = Contract(contract_code=code, status="active", **payload.model_dump())
    db.add(c)
    db.flush()

    if (c.expiry_date - date.today()).days <= 30:
        db.add(
            Notification(
                title=f"Contract Expiring Soon: {c.contract_code}",
                message=f"Contract {c.contract_code} expires on {c.expiry_date.isoformat()}.",
                category="contract_expiry",
            )
        )

    log_audit(db, user_id=current_user.id, action="create_contract", entity_type="contract", entity_id=c.id)
    db.commit()
    c = db.query(Contract).options(joinedload(Contract.customer), joinedload(Contract.solar_plant)).filter(Contract.id == c.id).first()
    return _serialize_contract(c)


@router.put("/{contract_id}")
def update_contract(
    contract_id: int,
    payload: ContractUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("contracts:write")),
):
    c = db.query(Contract).filter(Contract.id == contract_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Contract not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    log_audit(db, user_id=current_user.id, action="update_contract", entity_type="contract", entity_id=c.id)
    db.commit()
    c = db.query(Contract).options(joinedload(Contract.customer), joinedload(Contract.solar_plant)).filter(Contract.id == c.id).first()
    return _serialize_contract(c)


@router.get("/expiring")
def get_expiring_contracts(
    within_days: int = 30,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("contracts:read")),
):
    cutoff = date.today() + timedelta(days=within_days)
    items = (
        db.query(Contract)
        .options(joinedload(Contract.customer), joinedload(Contract.solar_plant))
        .filter(Contract.status == "active", Contract.expiry_date <= cutoff)
        .order_by(Contract.expiry_date.asc())
        .all()
    )
    return [_serialize_contract(c) for c in items]
