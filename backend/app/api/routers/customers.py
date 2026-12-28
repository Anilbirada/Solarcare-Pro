from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.models.auth import User
from app.models.customers import Contract, Customer, SolarPlant
from app.models.finance import Invoice, Payment
from app.schemas.schemas import CustomerCreate, CustomerUpdate

router = APIRouter(prefix="/api/v1/customers", tags=["Customers"])


def _serialize_customer(c: Customer, plant_count: int = 0) -> dict:
    return {
        "id": c.id,
        "customer_code": c.customer_code,
        "company_name": c.company_name,
        "contact_person": c.contact_person,
        "mobile_number": c.mobile_number,
        "email": c.email,
        "company_address": c.company_address,
        "billing_address": c.billing_address,
        "gstin": c.gstin,
        "category": c.category,
        "payment_terms": c.payment_terms,
        "notes": c.notes,
        "is_active": c.is_active,
        "plant_count": plant_count,
        "created_at": c.created_at.isoformat(),
    }


@router.get("")
def list_customers(
    search: str | None = None,
    category: str | None = None,
    active_only: bool = True,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("customers:read")),
):
    q = db.query(Customer)
    if active_only:
        q = q.filter(Customer.is_active.is_(True))
    if category:
        q = q.filter(Customer.category == category)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Customer.company_name.ilike(like),
                Customer.contact_person.ilike(like),
                Customer.customer_code.ilike(like),
                Customer.mobile_number.ilike(like),
            )
        )
    customers = q.order_by(Customer.created_at.desc()).all()
    return [_serialize_customer(c, len(c.solar_plants)) for c in customers]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("customers:write")),
):
    count = db.query(Customer).count() + 1
    code = f"CUST-{count:03d}"
    while db.query(Customer).filter(Customer.customer_code == code).first():
        count += 1
        code = f"CUST-{count:03d}"

    c = Customer(customer_code=code, **payload.model_dump())
    db.add(c)
    db.flush()
    log_audit(db, user_id=current_user.id, action="create_customer", entity_type="customer", entity_id=c.id)
    db.commit()
    db.refresh(c)
    return _serialize_customer(c, 0)


@router.get("/{customer_id}")
def get_customer_detail(
    customer_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("customers:read")),
):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")

    plants = db.query(SolarPlant).filter(SolarPlant.customer_id == c.id).all()
    contracts = db.query(Contract).filter(Contract.customer_id == c.id).all()
    invoices = db.query(Invoice).filter(Invoice.customer_id == c.id).order_by(Invoice.invoice_date.desc()).all()
    payments = db.query(Payment).filter(Payment.customer_id == c.id).order_by(Payment.payment_date.desc()).all()

    data = _serialize_customer(c, len(plants))
    data["solar_plants"] = [
        {
            "id": p.id,
            "plant_code": p.plant_code,
            "name": p.name,
            "location": p.location,
            "capacity_kw": float(p.capacity_kw),
            "total_modules": p.total_modules,
            "cleaning_rate_per_panel": float(p.cleaning_rate_per_panel),
        }
        for p in plants
    ]
    data["contracts"] = [
        {
            "id": ct.id,
            "contract_code": ct.contract_code,
            "contract_type": ct.contract_type,
            "start_date": ct.start_date.isoformat(),
            "expiry_date": ct.expiry_date.isoformat(),
            "rate_per_panel": float(ct.rate_per_panel),
            "status": ct.status,
        }
        for ct in contracts
    ]
    data["invoices"] = [
        {
            "id": inv.id,
            "invoice_number": inv.invoice_number,
            "invoice_date": inv.invoice_date.isoformat(),
            "total_amount": float(inv.total_amount),
            "balance_due": float(inv.balance_due),
            "status": inv.status,
        }
        for inv in invoices
    ]
    data["payments"] = [
        {
            "id": pay.id,
            "receipt_number": pay.receipt_number,
            "payment_date": pay.payment_date.isoformat(),
            "amount": float(pay.amount),
            "payment_method": pay.payment_method,
        }
        for pay in payments
    ]
    return data


@router.put("/{customer_id}")
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("customers:write")),
):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(c, k, v)
    log_audit(db, user_id=current_user.id, action="update_customer", entity_type="customer", entity_id=c.id, details=updates)
    db.commit()
    db.refresh(c)
    return _serialize_customer(c, len(c.solar_plants))


@router.delete("/{customer_id}")
def deactivate_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("customers:write")),
):
    c = db.query(Customer).filter(Customer.id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")

    unpaid = (
        db.query(Invoice)
        .filter(Invoice.customer_id == c.id, Invoice.balance_due > 0, Invoice.status != "cancelled")
        .count()
    )
    if unpaid > 0:
        raise HTTPException(
            status_code=400,
            detail="Cannot deactivate customer with unpaid outstanding invoices.",
        )

    c.is_active = False
    log_audit(db, user_id=current_user.id, action="deactivate_customer", entity_type="customer", entity_id=c.id)
    db.commit()
    return {"message": "Customer deactivated safely", "id": c.id}
