from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.core.websocket import ws_manager
from app.models.auth import BusinessSetting, User
from app.models.customers import Customer
from app.models.finance import Expense, Invoice, InvoiceItem, Payment
from app.models.operations import CleaningJob, QualityInspection
from app.schemas.schemas import ExpenseCreate, InvoiceGenerateRequest, PaymentCreate
from app.services.pdf_service import generate_invoice_pdf

router = APIRouter(prefix="/api/v1/finance", tags=["Billing, Payments & Expenses"])


def _serialize_invoice(inv: Invoice) -> dict:
    return {
        "id": inv.id,
        "invoice_number": inv.invoice_number,
        "customer_id": inv.customer_id,
        "customer_name": inv.customer.company_name if inv.customer else "",
        "customer_gstin": inv.customer.gstin if inv.customer else None,
        "solar_plant_id": inv.solar_plant_id,
        "contract_id": inv.contract_id,
        "billing_cycle": inv.billing_cycle,
        "invoice_date": inv.invoice_date.isoformat(),
        "due_date": inv.due_date.isoformat(),
        "subtotal": float(inv.subtotal),
        "additional_charges": float(inv.additional_charges),
        "discount_amount": float(inv.discount_amount),
        "gst_percent": float(inv.gst_percent),
        "cgst_amount": float(inv.cgst_amount),
        "sgst_amount": float(inv.sgst_amount),
        "igst_amount": float(inv.igst_amount),
        "tax_amount": float(inv.tax_amount),
        "total_amount": float(inv.total_amount),
        "amount_paid": float(inv.amount_paid),
        "balance_due": float(inv.balance_due),
        "status": inv.status,
        "is_interstate": inv.is_interstate,
        "notes": inv.notes,
        "items": [
            {
                "id": it.id,
                "job_id": it.job_id,
                "description": it.description,
                "approved_panels": it.approved_panels,
                "unit_rate": float(it.unit_rate),
                "line_total": float(it.line_total),
            }
            for it in inv.items
        ],
        "payments": [
            {
                "id": p.id,
                "receipt_number": p.receipt_number,
                "payment_date": p.payment_date.isoformat(),
                "amount": float(p.amount),
                "payment_method": p.payment_method,
                "reference_number": p.reference_number,
            }
            for p in inv.payments
        ],
    }


@router.get("/invoices")
def list_invoices(
    customer_id: int | None = None,
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("invoices:read")),
):
    q = db.query(Invoice).options(joinedload(Invoice.customer), joinedload(Invoice.items), joinedload(Invoice.payments))
    if customer_id:
        q = q.filter(Invoice.customer_id == customer_id)
    if status_filter:
        q = q.filter(Invoice.status == status_filter)
    rows = q.order_by(Invoice.invoice_date.desc(), Invoice.id.desc()).all()
    return [_serialize_invoice(r) for r in rows]


@router.post("/invoices/generate", status_code=status.HTTP_201_CREATED)
async def generate_invoice(
    payload: InvoiceGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("invoices:write")),
):
    customer = db.query(Customer).filter(Customer.id == payload.customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    jobs = db.query(CleaningJob).filter(CleaningJob.id.in_(payload.job_ids)).all()
    if len(jobs) != len(set(payload.job_ids)):
        raise HTTPException(status_code=404, detail="One or more jobs were not found")

    line_items: list[tuple[CleaningJob, int, float, float]] = []
    subtotal = 0.0
    for j in jobs:
        if j.customer_id != payload.customer_id:
            raise HTTPException(status_code=400, detail=f"Job {j.job_code} does not belong to selected customer")
        if j.status != "approved":
            raise HTTPException(
                status_code=400,
                detail=f"Job {j.job_code} cannot be invoiced until Quality Control approves it (current status: {j.status})",
            )
        qc = (
            db.query(QualityInspection)
            .filter(QualityInspection.job_id == j.id)
            .order_by(QualityInspection.id.desc())
            .first()
        )
        if not qc or qc.accepted_panels <= 0:
            raise HTTPException(status_code=400, detail=f"Job {j.job_code} has no verified accepted panels")

        rate = float(j.applicable_rate)
        line_total = round(qc.accepted_panels * rate, 2)
        subtotal = round(subtotal + line_total, 2)
        line_items.append((j, qc.accepted_panels, rate, line_total))

    settings_row = db.query(BusinessSetting).first()
    gst_percent = payload.gst_percent if payload.gst_percent is not None else float(settings_row.default_gst_rate_percent if settings_row else 18.0)
    prefix = settings_row.invoice_prefix if settings_row else "SCP-INV"

    taxable = max(0.0, round(subtotal + payload.additional_charges - payload.discount_amount, 2))
    tax_amount = round(taxable * gst_percent / 100.0, 2)
    if payload.is_interstate:
        igst = tax_amount
        cgst = 0.0
        sgst = 0.0
    else:
        cgst = round(tax_amount / 2.0, 2)
        sgst = round(tax_amount - cgst, 2)
        igst = 0.0
    total_amount = round(taxable + tax_amount, 2)

    count = db.query(Invoice).count() + 1
    inv_no = f"{prefix}-{payload.invoice_date.year}-{count:04d}"
    while db.query(Invoice).filter(Invoice.invoice_number == inv_no).first():
        count += 1
        inv_no = f"{prefix}-{payload.invoice_date.year}-{count:04d}"

    inv = Invoice(
        invoice_number=inv_no,
        customer_id=payload.customer_id,
        solar_plant_id=payload.solar_plant_id or jobs[0].solar_plant_id,
        contract_id=payload.contract_id or jobs[0].contract_id,
        billing_cycle=payload.billing_cycle,
        invoice_date=payload.invoice_date,
        due_date=payload.due_date,
        subtotal=subtotal,
        additional_charges=payload.additional_charges,
        discount_amount=payload.discount_amount,
        gst_percent=gst_percent,
        cgst_amount=cgst,
        sgst_amount=sgst,
        igst_amount=igst,
        tax_amount=tax_amount,
        total_amount=total_amount,
        amount_paid=0.0,
        balance_due=total_amount,
        status="issued",
        is_interstate=payload.is_interstate,
        notes=payload.notes,
        created_by_user_id=current_user.id,
    )
    db.add(inv)
    db.flush()

    for j, approved_panels, rate, line_total in line_items:
        db.add(
            InvoiceItem(
                invoice_id=inv.id,
                job_id=j.id,
                description=f"Solar Panel Cleaning - {j.job_code} ({approved_panels} verified modules)",
                approved_panels=approved_panels,
                unit_rate=rate,
                line_total=line_total,
            )
        )
        j.status = "invoiced"

    log_audit(db, user_id=current_user.id, action="generate_invoice", entity_type="invoice", entity_id=inv.id, details={"total": total_amount})
    db.commit()

    inv = db.query(Invoice).options(joinedload(Invoice.customer), joinedload(Invoice.items), joinedload(Invoice.payments)).filter(Invoice.id == inv.id).first()
    res = _serialize_invoice(inv)
    await ws_manager.broadcast("invoice_created", res)
    return res


@router.get("/invoices/{invoice_id}/pdf")
def download_invoice_pdf(
    invoice_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("invoices:read")),
):
    inv = db.query(Invoice).options(joinedload(Invoice.customer), joinedload(Invoice.items), joinedload(Invoice.payments)).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    s = db.query(BusinessSetting).first()
    company_cfg = {
        "company_name": s.company_name if s else "SolarCare Pro Services Pvt. Ltd.",
        "company_gstin": s.company_gstin if s else "",
        "company_address": s.company_address if s else "",
        "company_phone": s.company_phone if s else "",
        "currency_symbol": s.currency_symbol if s else "₹",
    }
    pdf_bytes = generate_invoice_pdf(_serialize_invoice(inv), company_cfg)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{inv.invoice_number}.pdf"'},
    )


@router.post("/payments", status_code=status.HTTP_201_CREATED)
async def record_payment(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("payments:write")),
):
    inv = db.query(Invoice).filter(Invoice.id == payload.invoice_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")
    if inv.status == "cancelled":
        raise HTTPException(status_code=400, detail="Cannot record payment on a cancelled invoice")
    if payload.amount > float(inv.balance_due) + 0.01:
        raise HTTPException(status_code=400, detail="Payment exceeds remaining invoice balance")

    count = db.query(Payment).count() + 1
    rcp = f"RCP-{payload.payment_date.year}-{count:04d}"
    while db.query(Payment).filter(Payment.receipt_number == rcp).first():
        count += 1
        rcp = f"RCP-{payload.payment_date.year}-{count:04d}"

    pay = Payment(
        receipt_number=rcp,
        invoice_id=inv.id,
        customer_id=inv.customer_id,
        payment_date=payload.payment_date,
        amount=payload.amount,
        payment_method=payload.payment_method,
        reference_number=payload.reference_number,
        notes=payload.notes,
        recorded_by_user_id=current_user.id,
    )
    db.add(pay)

    inv.amount_paid = round(float(inv.amount_paid) + float(payload.amount), 2)
    inv.balance_due = max(0.0, round(float(inv.total_amount) - float(inv.amount_paid), 2))
    inv.status = "paid" if inv.balance_due <= 0.01 else "partial"

    db.flush()
    log_audit(db, user_id=current_user.id, action="record_payment", entity_type="payment", entity_id=pay.id, details={"amount": payload.amount})
    db.commit()
    db.refresh(pay)

    res = {
        "id": pay.id,
        "receipt_number": pay.receipt_number,
        "invoice_id": inv.id,
        "amount": float(pay.amount),
        "invoice_status": inv.status,
        "remaining_balance": float(inv.balance_due),
    }
    await ws_manager.broadcast("payment_recorded", res)
    return res


@router.get("/expenses")
def list_expenses(
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("expenses:read")),
):
    q = db.query(Expense)
    if category:
        q = q.filter(Expense.category == category)
    if start_date:
        q = q.filter(Expense.expense_date >= start_date)
    if end_date:
        q = q.filter(Expense.expense_date <= end_date)
    rows = q.order_by(Expense.expense_date.desc(), Expense.id.desc()).limit(200).all()
    return [
        {
            "id": e.id,
            "expense_date": e.expense_date.isoformat(),
            "category": e.category,
            "description": e.description,
            "amount": float(e.amount),
            "vendor_name": e.vendor_name,
            "payment_method": e.payment_method,
            "tractor_id": e.tractor_id,
            "solar_plant_id": e.solar_plant_id,
            "receipt_url": e.receipt_url,
        }
        for e in rows
    ]


@router.post("/expenses", status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("expenses:write")),
):
    e = Expense(**payload.model_dump(), recorded_by_user_id=current_user.id)
    db.add(e)
    db.flush()
    log_audit(db, user_id=current_user.id, action="create_expense", entity_type="expense", entity_id=e.id, details={"amount": payload.amount})
    db.commit()
    db.refresh(e)
    return {"id": e.id, "category": e.category, "amount": float(e.amount), "expense_date": e.expense_date.isoformat()}


@router.get("/accounting-summary")
def get_accounting_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("reports:financial")),
):
    total_revenue = float(
        db.query(func.coalesce(func.sum(Invoice.total_amount), 0)).filter(Invoice.status != "cancelled").scalar() or 0
    )
    cash_received = float(db.query(func.coalesce(func.sum(Payment.amount), 0)).scalar() or 0)
    outstanding = float(
        db.query(func.coalesce(func.sum(Invoice.balance_due), 0))
        .filter(Invoice.status.in_(["issued", "partial", "overdue"]))
        .scalar()
        or 0
    )
    total_expenses = float(db.query(func.coalesce(func.sum(Expense.amount), 0)).scalar() or 0)
    net_profit = round(total_revenue - total_expenses, 2)

    by_category = (
        db.query(Expense.category, func.coalesce(func.sum(Expense.amount), 0))
        .group_by(Expense.category)
        .all()
    )

    return {
        "recognized_revenue": round(total_revenue, 2),
        "cash_received": round(cash_received, 2),
        "outstanding_receivables": round(outstanding, 2),
        "operating_expenses": round(total_expenses, 2),
        "net_operating_profit": net_profit,
        "expenses_by_category": [{"category": cat, "amount": round(float(amt), 2)} for cat, amt in by_category],
    }
