from datetime import date, timedelta
from fastapi import APIRouter, Depends, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.rbac import has_permission
from app.models.assets import FuelRecord
from app.models.auth import User
from app.models.customers import Customer, SolarPlant
from app.models.finance import Expense, Invoice, Payment
from app.models.operations import CleaningJob, DailyProduction
from app.models.workforce import Attendance
from app.services.excel_service import generate_report_excel
from app.services.pdf_service import generate_report_pdf

router = APIRouter(prefix="/api/v1/reports", tags=["Reports & Analytics"])


def _compute_period_report(db: Session, start: date, end: date, include_financials: bool) -> dict:
    prods = (
        db.query(DailyProduction)
        .filter(DailyProduction.production_date >= start, DailyProduction.production_date <= end)
        .all()
    )
    jobs_completed = (
        db.query(func.count(CleaningJob.id))
        .filter(
            CleaningJob.scheduled_date >= start,
            CleaningJob.scheduled_date <= end,
            CleaningJob.status.in_(["completed", "approved", "invoiced"]),
        )
        .scalar()
        or 0
    )
    total_panels = sum(p.accepted_panels for p in prods)
    total_hours = round(sum(float(p.actual_working_hours) for p in prods), 2)
    avg_productivity = round(total_panels / total_hours, 2) if total_hours > 0 else 0.0

    fuel_liters = float(
        db.query(func.coalesce(func.sum(FuelRecord.diesel_liters), 0))
        .filter(FuelRecord.record_date >= start, FuelRecord.record_date <= end)
        .scalar()
        or 0
    )
    attendance_days = (
        db.query(func.count(Attendance.id))
        .filter(Attendance.attendance_date >= start, Attendance.attendance_date <= end, Attendance.status == "present")
        .scalar()
        or 0
    )

    plants_map = {p.id: p.name for p in db.query(SolarPlant.id, SolarPlant.name).all()}
    cust_map = {c.id: c.company_name for c in db.query(Customer.id, Customer.company_name).all()}

    result: dict = {
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "operations": {
            "total_panels_cleaned": total_panels,
            "jobs_completed": jobs_completed,
            "total_working_hours": total_hours,
            "avg_panels_per_hour": avg_productivity,
            "diesel_liters_used": round(fuel_liters, 2),
            "worker_present_days": attendance_days,
        },
        "production_rows": [
            {
                "date": p.production_date.isoformat(),
                "customer": cust_map.get(p.customer_id, ""),
                "plant": plants_map.get(p.solar_plant_id, ""),
                "accepted_panels": p.accepted_panels,
                "working_hours": float(p.actual_working_hours),
                "panels_per_hour": float(p.productivity_panels_per_hour),
            }
            for p in prods
        ],
    }

    if include_financials:
        invoiced = float(
            db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
            .filter(Invoice.invoice_date >= start, Invoice.invoice_date <= end, Invoice.status != "cancelled")
            .scalar()
            or 0
        )
        collected = float(
            db.query(func.coalesce(func.sum(Payment.amount), 0))
            .filter(Payment.payment_date >= start, Payment.payment_date <= end)
            .scalar()
            or 0
        )
        pending = float(
            db.query(func.coalesce(func.sum(Invoice.balance_due), 0))
            .filter(Invoice.status.in_(["issued", "partial", "overdue"]))
            .scalar()
            or 0
        )
        expenses = float(
            db.query(func.coalesce(func.sum(Expense.amount), 0))
            .filter(Expense.expense_date >= start, Expense.expense_date <= end)
            .scalar()
            or 0
        )
        result["financials"] = {
            "invoiced_revenue": round(invoiced, 2),
            "payment_collection": round(collected, 2),
            "pending_invoices_total": round(pending, 2),
            "operating_expenses": round(expenses, 2),
            "net_profit": round(invoiced - expenses, 2),
        }

    return result


@router.get("/summary")
def get_report(
    period: str = "monthly",  # daily, weekly, monthly
    reference_date: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("reports:ops")),
):
    ref = reference_date or date.today()
    if period == "daily":
        start, end = ref, ref
    elif period == "weekly":
        start = ref - timedelta(days=6)
        end = ref
    else:
        start = ref.replace(day=1)
        end = ref
    include_fin = has_permission(current_user.role.name, "reports:financial")
    return _compute_period_report(db, start, end, include_fin)


@router.get("/export/pdf")
def export_report_pdf(
    period: str = "monthly",
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("reports:ops")),
):
    ref = date.today()
    start = ref if period == "daily" else (ref - timedelta(days=6) if period == "weekly" else ref.replace(day=1))
    include_fin = has_permission(current_user.role.name, "reports:financial")
    rep = _compute_period_report(db, start, ref, include_fin)

    summary = [
        ("Period", f"{rep['period_start']} to {rep['period_end']}"),
        ("Total Panels Cleaned", str(rep["operations"]["total_panels_cleaned"])),
        ("Jobs Completed", str(rep["operations"]["jobs_completed"])),
        ("Working Hours", str(rep["operations"]["total_working_hours"])),
        ("Avg Productivity (Panels/Hr)", str(rep["operations"]["avg_panels_per_hour"])),
        ("Diesel Consumed (Liters)", str(rep["operations"]["diesel_liters_used"])),
    ]
    if include_fin and "financials" in rep:
        f = rep["financials"]
        summary.extend(
            [
                ("Invoiced Revenue", f"Rs. {f['invoiced_revenue']:,.2f}"),
                ("Payments Collected", f"Rs. {f['payment_collection']:,.2f}"),
                ("Pending Receivables", f"Rs. {f['pending_invoices_total']:,.2f}"),
                ("Operating Expenses", f"Rs. {f['operating_expenses']:,.2f}"),
                ("Net Profit", f"Rs. {f['net_profit']:,.2f}"),
            ]
        )

    headers = ["Date", "Customer", "Solar Plant", "Accepted Panels", "Hours", "Panels/Hr"]
    rows = [
        [r["date"], r["customer"][:24], r["plant"][:24], str(r["accepted_panels"]), str(r["working_hours"]), str(r["panels_per_hour"])]
        for r in rep["production_rows"]
    ]
    pdf_bytes = generate_report_pdf(f"{period.capitalize()} Business Report", summary, headers, rows)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="solarcare_{period}_report.pdf"'},
    )


@router.get("/export/excel")
def export_report_excel(
    period: str = "monthly",
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("reports:ops")),
):
    ref = date.today()
    start = ref if period == "daily" else (ref - timedelta(days=6) if period == "weekly" else ref.replace(day=1))
    include_fin = has_permission(current_user.role.name, "reports:financial")
    rep = _compute_period_report(db, start, ref, include_fin)

    summary = [
        ("Period", f"{rep['period_start']} to {rep['period_end']}"),
        ("Total Panels Cleaned", rep["operations"]["total_panels_cleaned"]),
        ("Jobs Completed", rep["operations"]["jobs_completed"]),
        ("Working Hours", rep["operations"]["total_working_hours"]),
        ("Avg Productivity (Panels/Hr)", rep["operations"]["avg_panels_per_hour"]),
        ("Diesel Consumed (L)", rep["operations"]["diesel_liters_used"]),
    ]
    if include_fin and "financials" in rep:
        f = rep["financials"]
        summary.extend(
            [
                ("Invoiced Revenue (INR)", f["invoiced_revenue"]),
                ("Payments Collected (INR)", f["payment_collection"]),
                ("Pending Receivables (INR)", f["pending_invoices_total"]),
                ("Operating Expenses (INR)", f["operating_expenses"]),
                ("Net Profit (INR)", f["net_profit"]),
            ]
        )

    sheets = {
        "Production": (
            ["Date", "Customer", "Solar Plant", "Accepted Panels", "Working Hours", "Panels/Hr"],
            [[r["date"], r["customer"], r["plant"], r["accepted_panels"], r["working_hours"], r["panels_per_hour"]] for r in rep["production_rows"]],
        )
    }
    xlsx_bytes = generate_report_excel(f"{period.capitalize()} Report", summary, sheets)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="solarcare_{period}_report.xlsx"'},
    )
