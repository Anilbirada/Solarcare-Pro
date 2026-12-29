from collections import defaultdict
from datetime import date, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import require_permission
from app.core.database import get_db
from app.core.rbac import has_permission
from app.models.assets import Tractor
from app.models.auth import BusinessSetting, User
from app.models.customers import Contract, Customer, SolarPlant
from app.models.finance import Expense, Invoice, Payment
from app.models.operations import CleaningJob, DailyProduction
from app.models.workforce import Employee, Team

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


@router.get("/summary")
def get_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("dashboard:view")),
):
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    can_view_financial = has_permission(current_user.role.name, "dashboard:financial")

    total_customers = db.query(func.count(Customer.id)).filter(Customer.is_active.is_(True)).scalar() or 0
    total_plants = db.query(func.count(SolarPlant.id)).filter(SolarPlant.is_active.is_(True)).scalar() or 0
    total_panels = db.query(func.coalesce(func.sum(SolarPlant.total_modules), 0)).filter(SolarPlant.is_active.is_(True)).scalar() or 0
    active_contracts = db.query(func.count(Contract.id)).filter(Contract.status == "active").scalar() or 0
    total_jobs = db.query(func.count(CleaningJob.id)).scalar() or 0
    active_jobs = db.query(func.count(CleaningJob.id)).filter(CleaningJob.status.in_(["work_started", "in_progress", "quality_check"])).scalar() or 0
    scheduled_jobs = db.query(func.count(CleaningJob.id)).filter(CleaningJob.status.in_(["scheduled", "assigned"])).scalar() or 0
    active_workers = db.query(func.count(Employee.id)).filter(Employee.is_active.is_(True)).scalar() or 0
    active_teams = db.query(func.count(Team.id)).filter(Team.is_active.is_(True)).scalar() or 0
    available_tractors = db.query(func.count(Tractor.id)).filter(Tractor.is_active.is_(True), Tractor.status == "available").scalar() or 0
    cfg = db.query(BusinessSetting).first()

    panels_today = (
        db.query(func.coalesce(func.sum(DailyProduction.accepted_panels), 0))
        .filter(DailyProduction.production_date == today)
        .scalar()
        or 0
    )
    panels_week = (
        db.query(func.coalesce(func.sum(DailyProduction.accepted_panels), 0))
        .filter(DailyProduction.production_date >= week_start)
        .scalar()
        or 0
    )
    panels_month = (
        db.query(func.coalesce(func.sum(DailyProduction.accepted_panels), 0))
        .filter(DailyProduction.production_date >= month_start)
        .scalar()
        or 0
    )

    upcoming_jobs_rows = (
        db.query(CleaningJob)
        .filter(CleaningJob.scheduled_date >= today, CleaningJob.status.notin_(["cancelled", "invoiced"]))
        .order_by(CleaningJob.scheduled_date.asc())
        .limit(8)
        .all()
    )
    plant_names = {p.id: p.name for p in db.query(SolarPlant.id, SolarPlant.name).all()}
    cust_names = {c.id: c.company_name for c in db.query(Customer.id, Customer.company_name).all()}
    team_names = {t.id: t.name for t in db.query(Team.id, Team.name).all()}

    upcoming_schedules = [
        {
            "id": j.id,
            "job_code": j.job_code,
            "scheduled_date": j.scheduled_date.isoformat(),
            "customer_name": cust_names.get(j.customer_id, ""),
            "plant_name": plant_names.get(j.solar_plant_id, ""),
            "team_name": team_names.get(j.team_id, "Unassigned") if j.team_id else "Unassigned",
            "planned_panels": j.planned_panels,
            "status": j.status,
        }
        for j in upcoming_jobs_rows
    ]

    # Daily production chart (last 14 days)
    start_14 = today - timedelta(days=13)
    prod_rows = (
        db.query(DailyProduction)
        .filter(DailyProduction.production_date >= start_14)
        .all()
    )
    daily_map: dict[str, dict] = {
        (start_14 + timedelta(days=i)).isoformat(): {"date": (start_14 + timedelta(days=i)).isoformat(), "panels": 0, "revenue": 0.0}
        for i in range(14)
    }
    plant_prod: dict[int, int] = defaultdict(int)
    team_prod: dict[int, dict] = defaultdict(lambda: {"panels": 0, "hours": 0.0})

    for p in prod_rows:
        dkey = p.production_date.isoformat()
        if dkey in daily_map:
            daily_map[dkey]["panels"] += p.accepted_panels
            daily_map[dkey]["revenue"] += float(p.estimated_revenue or 0)
        plant_prod[p.solar_plant_id] += p.accepted_panels
        if p.team_id:
            team_prod[p.team_id]["panels"] += p.accepted_panels
            team_prod[p.team_id]["hours"] += float(p.actual_working_hours or 0)

    plant_production_chart = [
        {"plant_name": plant_names.get(pid, f"Plant #{pid}"), "panels": cnt}
        for pid, cnt in plant_prod.items()
    ]
    team_productivity_chart = [
        {
            "team_name": team_names.get(tid, f"Team #{tid}"),
            "panels": v["panels"],
            "panels_per_hour": round(v["panels"] / v["hours"], 2) if v["hours"] > 0 else 0,
        }
        for tid, v in team_prod.items()
    ]

    # Financial metrics (strictly gated by RBAC so workers never see owner financials)
    financials = None
    customer_revenue_chart = []
    revenue_expense_chart = []
    pending_payments_chart = []

    if can_view_financial:
        today_revenue = float(
            db.query(func.coalesce(func.sum(DailyProduction.estimated_revenue), 0))
            .filter(DailyProduction.production_date == today)
            .scalar()
            or 0
        )
        monthly_revenue = float(
            db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
            .filter(Invoice.invoice_date >= month_start, Invoice.status != "cancelled")
            .scalar()
            or 0
        )
        total_invoiced = float(
            db.query(func.coalesce(func.sum(Invoice.total_amount), 0))
            .filter(Invoice.status != "cancelled")
            .scalar()
            or 0
        )
        total_cash_received = float(db.query(func.coalesce(func.sum(Payment.amount), 0)).scalar() or 0)
        total_outstanding = float(
            db.query(func.coalesce(func.sum(Invoice.balance_due), 0))
            .filter(Invoice.status.in_(["issued", "partial", "overdue"]))
            .scalar()
            or 0
        )
        monthly_expenses = float(
            db.query(func.coalesce(func.sum(Expense.amount), 0))
            .filter(Expense.expense_date >= month_start)
            .scalar()
            or 0
        )
        total_expenses = float(db.query(func.coalesce(func.sum(Expense.amount), 0)).scalar() or 0)
        net_profit = round(monthly_revenue - monthly_expenses, 2)

        financials = {
            "today_revenue": round(today_revenue, 2),
            "monthly_revenue": round(monthly_revenue, 2),
            "total_invoiced": round(total_invoiced, 2),
            "total_cash_received": round(total_cash_received, 2),
            "total_outstanding": round(total_outstanding, 2),
            "monthly_expenses": round(monthly_expenses, 2),
            "total_expenses": round(total_expenses, 2),
            "net_profit": net_profit,
        }

        inv_rows = db.query(Invoice).filter(Invoice.status != "cancelled").all()
        cust_rev: dict[int, float] = defaultdict(float)
        cust_pending: dict[int, float] = defaultdict(float)
        monthly_rev_map: dict[str, float] = defaultdict(float)
        for inv in inv_rows:
            cust_rev[inv.customer_id] += float(inv.total_amount)
            if float(inv.balance_due) > 0:
                cust_pending[inv.customer_id] += float(inv.balance_due)
            mkey = inv.invoice_date.strftime("%Y-%m")
            monthly_rev_map[mkey] += float(inv.total_amount)

        exp_rows = db.query(Expense).all()
        monthly_exp_map: dict[str, float] = defaultdict(float)
        for e in exp_rows:
            mkey = e.expense_date.strftime("%Y-%m")
            monthly_exp_map[mkey] += float(e.amount)

        months = sorted(set(monthly_rev_map.keys()) | set(monthly_exp_map.keys()) | {today.strftime("%Y-%m")})
        revenue_expense_chart = [
            {
                "month": m,
                "revenue": round(monthly_rev_map.get(m, 0.0), 2),
                "expenses": round(monthly_exp_map.get(m, 0.0), 2),
                "profit": round(monthly_rev_map.get(m, 0.0) - monthly_exp_map.get(m, 0.0), 2),
            }
            for m in months[-6:]
        ]
        customer_revenue_chart = [
            {"customer_name": cust_names.get(cid, f"Customer #{cid}"), "revenue": round(val, 2)}
            for cid, val in cust_rev.items()
        ]
        pending_payments_chart = [
            {"customer_name": cust_names.get(cid, f"Customer #{cid}"), "outstanding": round(val, 2)}
            for cid, val in cust_pending.items()
        ]

    # Expiring contracts alert count (within 30 days)
    expiring_contracts = (
        db.query(func.count(Contract.id))
        .filter(Contract.status == "active", Contract.expiry_date <= today + timedelta(days=30))
        .scalar()
        or 0
    )

    return {
        "business": {
            "company_name": cfg.company_name if cfg else "SolarCare Pro",
            "owner_name": cfg.owner_name if cfg else "Basavaraj Biradar",
        },
        "kpis": {
            "total_customers": total_customers,
            "total_plants": total_plants,
            "total_panels": int(total_panels),
            "active_contracts": active_contracts,
            "expiring_contracts": expiring_contracts,
            "total_jobs": total_jobs,
            "active_jobs": active_jobs,
            "scheduled_jobs": scheduled_jobs,
            "active_workers": active_workers,
            "panels_cleaned_today": int(panels_today),
            "panels_cleaned_week": int(panels_week),
            "panels_cleaned_month": int(panels_month),
            "active_teams": active_teams,
            "available_tractors": available_tractors,
        },
        "financials": financials,
        "upcoming_schedules": upcoming_schedules,
        "charts": {
            "daily_production": list(daily_map.values()),
            "plant_production": plant_production_chart,
            "team_productivity": team_productivity_chart,
            "revenue_vs_expenses": revenue_expense_chart,
            "customer_revenue": customer_revenue_chart,
            "pending_payments": pending_payments_chart,
        },
    }
