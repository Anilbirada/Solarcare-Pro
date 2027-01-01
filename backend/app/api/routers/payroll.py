from calendar import month_name
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.core.rbac import has_permission
from app.models.auth import BusinessSetting, User
from app.models.payroll import PayrollItem, PayrollPeriod, PayrollRecord, Payslip, SalaryAdvance, SalaryPayment
from app.models.workforce import Attendance, Employee, Shift
from app.services.pdf_service import generate_payslip_pdf

router = APIRouter(prefix="/api/v1/payroll", tags=["Monthly Payroll & Payslips"])

TWOPLACES = Decimal("0.01")


def _dec(val) -> Decimal:
    return Decimal(str(val or 0)).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


class PayrollPreviewIn(BaseModel):
    year: int = Field(ge=2025, le=2100)
    month: int = Field(ge=1, le=12)


class PayrollAdjustIn(BaseModel):
    allowances: float | None = Field(default=None, ge=0)
    overtime_earnings: float | None = Field(default=None, ge=0)
    advance_deduction: float | None = Field(default=None, ge=0)
    other_deductions: float | None = Field(default=None, ge=0)
    remarks: str | None = None


class PayrollReopenIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class SalaryPaymentIn(BaseModel):
    payroll_record_id: int
    payment_date: date
    amount: float = Field(gt=0)
    payment_method: str = "bank_transfer"
    reference_number: str | None = None
    remarks: str | None = None


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    if month == 12:
        end = date(year, 12, 31)
    else:
        end = date(year, month + 1, 1)
        end = date.fromordinal(end.toordinal() - 1)
    return start, end


def _serialize_period(p: PayrollPeriod, include_records: bool = False, db: Session | None = None) -> dict:
    data = {
        "id": p.id,
        "year": p.year,
        "month": p.month,
        "period_label": p.period_label,
        "status": p.status,
        "total_gross": float(p.total_gross),
        "total_advances_deducted": float(p.total_advances_deducted),
        "total_other_deductions": float(p.total_other_deductions),
        "total_net_payable": float(p.total_net_payable),
        "total_paid": float(p.total_paid),
        "reopen_reason": p.reopen_reason,
        "approved_at": p.approved_at.isoformat() if p.approved_at else None,
    }
    if include_records and db is not None:
        emap = {e.id: (e.full_name, e.employee_code) for e in db.query(Employee.id, Employee.full_name, Employee.employee_code).all()}
        ps_map = {ps.payroll_record_id: ps.payslip_number for ps in db.query(Payslip).all()}
        data["records"] = [
            {
                "id": r.id,
                "employee_id": r.employee_id,
                "employee_name": emap.get(r.employee_id, ("", ""))[0],
                "employee_code": emap.get(r.employee_id, ("", ""))[1],
                "salary_type": r.salary_type,
                "base_rate": float(r.base_rate),
                "scheduled_shifts": r.scheduled_shifts,
                "attended_shifts": r.attended_shifts,
                "morning_shifts": r.morning_shifts,
                "evening_shifts": r.evening_shifts,
                "absent_shifts": r.absent_shifts,
                "leave_shifts": r.leave_shifts,
                "working_hours": float(r.working_hours),
                "overtime_hours": float(r.overtime_hours),
                "basic_earnings": float(r.basic_earnings),
                "overtime_earnings": float(r.overtime_earnings),
                "allowances": float(r.allowances),
                "gross_salary": float(r.gross_salary),
                "advance_deduction": float(r.advance_deduction),
                "other_deductions": float(r.other_deductions),
                "net_payable": float(r.net_payable),
                "amount_paid": float(r.amount_paid),
                "balance_due": float(r.balance_due),
                "payment_status": r.payment_status,
                "is_approved": r.is_approved,
                "payslip_number": ps_map.get(r.id),
                "remarks": r.remarks,
            }
            for r in p.records
        ]
    return data


def _recalc_period_totals(period: PayrollPeriod) -> None:
    period.total_gross = sum((_dec(r.gross_salary) for r in period.records), Decimal("0.00"))
    period.total_advances_deducted = sum((_dec(r.advance_deduction) for r in period.records), Decimal("0.00"))
    period.total_other_deductions = sum((_dec(r.other_deductions) for r in period.records), Decimal("0.00"))
    period.total_net_payable = sum((_dec(r.net_payable) for r in period.records), Decimal("0.00"))
    period.total_paid = sum((_dec(r.amount_paid) for r in period.records), Decimal("0.00"))


@router.get("/periods")
def list_periods(db: Session = Depends(get_db), _user: User = Depends(require_permission("payroll:read"))):
    rows = db.query(PayrollPeriod).order_by(PayrollPeriod.year.desc(), PayrollPeriod.month.desc()).all()
    return [_serialize_period(p) for p in rows]


@router.get("/periods/{period_id}")
def get_period_detail(period_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("payroll:read"))):
    p = db.query(PayrollPeriod).options(joinedload(PayrollPeriod.records)).filter(PayrollPeriod.id == period_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Payroll period not found")
    return _serialize_period(p, include_records=True, db=db)


@router.post("/periods/preview")
def generate_payroll_preview(payload: PayrollPreviewIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("payroll:write"))):
    start_d, end_d = _month_bounds(payload.year, payload.month)
    label = f"{month_name[payload.month]} {payload.year}"

    period = db.query(PayrollPeriod).options(joinedload(PayrollPeriod.records)).filter(
        PayrollPeriod.year == payload.year, PayrollPeriod.month == payload.month
    ).first()
    if period and period.status in ("approved", "locked"):
        raise HTTPException(status_code=409, detail=f"Payroll for {label} is locked/approved. Reopen with a reason to adjust.")

    if not period:
        period = PayrollPeriod(year=payload.year, month=payload.month, period_label=label, status="draft")
        db.add(period)
        db.flush()

    shifts = db.query(Shift).all()
    morning_ids = {s.id for s in shifts if "morning" in s.name.lower()}
    evening_ids = {s.id for s in shifts if "evening" in s.name.lower()}
    settings_row = db.query(BusinessSetting).first()
    planned_days = Decimal(str(settings_row.default_working_days_per_month if settings_row else 28))

    # Include active employees + any who had attendance during this month
    emps = db.query(Employee).filter(Employee.joining_date <= end_d).all()
    existing_map = {r.employee_id: r for r in period.records}

    for emp in emps:
        if not emp.is_active and (emp.resignation_date is None or emp.resignation_date < start_d):
            continue

        atts = (
            db.query(Attendance)
            .filter(Attendance.employee_id == emp.id, Attendance.attendance_date >= start_d, Attendance.attendance_date <= end_d)
            .all()
        )
        attended = sum(1 for a in atts if a.status == "present")
        half_days = sum(1 for a in atts if a.status == "half_day")
        payable_shifts = Decimal(str(attended)) + (Decimal(str(half_days)) * Decimal("0.5"))
        morning_cnt = sum(1 for a in atts if a.status == "present" and a.shift_id in morning_ids)
        evening_cnt = sum(1 for a in atts if a.status == "present" and a.shift_id in evening_ids)
        absent_cnt = sum(1 for a in atts if a.status == "absent")
        leave_cnt = sum(1 for a in atts if a.status == "leave")
        work_hrs = sum((_dec(a.working_hours) for a in atts), Decimal("0.00"))
        ot_hrs = sum((_dec(a.overtime_hours) for a in atts), Decimal("0.00"))
        attended_days_unique = len({a.attendance_date for a in atts if a.status in ("present", "half_day")})

        stype = emp.salary_type or "fixed_monthly"
        rate = _dec(emp.salary_rate if emp.salary_rate and float(emp.salary_rate) > 0 else emp.monthly_salary)
        allowances = _dec(emp.default_allowances)

        if stype == "per_shift":
            basic = (payable_shifts * rate).quantize(TWOPLACES, rounding=ROUND_HALF_UP)
        elif stype == "per_day":
            basic = (Decimal(str(attended_days_unique)) * rate).quantize(TWOPLACES, rounding=ROUND_HALF_UP)
        elif stype == "hourly":
            basic = (work_hrs * rate).quantize(TWOPLACES, rounding=ROUND_HALF_UP)
        else:
            # fixed_monthly: full monthly salary if active & no attendance recorded yet or prorated by payable days
            basic = rate if len(atts) == 0 else min(rate, ((rate / planned_days) * Decimal(str(attended_days_unique + leave_cnt))).quantize(TWOPLACES, rounding=ROUND_HALF_UP))

        # Pending advances (never double-deducted)
        pend_advs = (
            db.query(SalaryAdvance)
            .filter(
                SalaryAdvance.employee_id == emp.id,
                SalaryAdvance.repayment_status.in_(["pending", "partially_deducted"]),
            )
            .all()
        )
        outstanding_adv = sum((_dec(a.amount) - _dec(a.deducted_amount) for a in pend_advs), Decimal("0.00"))
        gross = (basic + allowances).quantize(TWOPLACES, rounding=ROUND_HALF_UP)
        adv_deduct = min(outstanding_adv, gross)
        net = max(Decimal("0.00"), (gross - adv_deduct).quantize(TWOPLACES, rounding=ROUND_HALF_UP))

        rec = existing_map.get(emp.id)
        if not rec:
            rec = PayrollRecord(payroll_period_id=period.id, employee_id=emp.id)
            db.add(rec)
            period.records.append(rec)

        rec.salary_type = stype
        rec.base_rate = rate
        rec.scheduled_shifts = len(atts)
        rec.attended_shifts = attended
        rec.morning_shifts = morning_cnt
        rec.evening_shifts = evening_cnt
        rec.absent_shifts = absent_cnt
        rec.leave_shifts = leave_cnt
        rec.working_hours = work_hrs
        rec.overtime_hours = ot_hrs
        rec.basic_earnings = basic
        rec.overtime_earnings = Decimal("0.00")
        rec.allowances = allowances
        rec.gross_salary = gross
        rec.advance_deduction = adv_deduct
        rec.other_deductions = Decimal("0.00")
        rec.net_payable = net
        paid_so_far = _dec(rec.amount_paid)
        rec.amount_paid = paid_so_far
        rec.balance_due = max(Decimal("0.00"), (net - paid_so_far).quantize(TWOPLACES, rounding=ROUND_HALF_UP))
        rec.payment_status = "paid" if rec.balance_due == 0 and net > 0 else ("partial" if paid_so_far > 0 else "unpaid")

    db.flush()
    _recalc_period_totals(period)
    log_audit(db, user_id=current_user.id, action="payroll_preview", entity_type="payroll_period", entity_id=period.id)
    db.commit()
    db.refresh(period)
    return _serialize_period(period, include_records=True, db=db)


@router.put("/records/{record_id}")
def adjust_payroll_record(record_id: int, payload: PayrollAdjustIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("payroll:write"))):
    rec = db.query(PayrollRecord).options(joinedload(PayrollRecord.period)).filter(PayrollRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Payroll record not found")
    if rec.period.status in ("approved", "locked"):
        raise HTTPException(status_code=409, detail="Cannot edit a locked/approved payroll record")

    if payload.allowances is not None:
        rec.allowances = _dec(payload.allowances)
    if payload.overtime_earnings is not None:
        rec.overtime_earnings = _dec(payload.overtime_earnings)
    if payload.advance_deduction is not None:
        rec.advance_deduction = _dec(payload.advance_deduction)
    if payload.other_deductions is not None:
        rec.other_deductions = _dec(payload.other_deductions)
    if payload.remarks is not None:
        rec.remarks = payload.remarks

    rec.gross_salary = (_dec(rec.basic_earnings) + _dec(rec.overtime_earnings) + _dec(rec.allowances)).quantize(TWOPLACES, rounding=ROUND_HALF_UP)
    rec.net_payable = max(Decimal("0.00"), (_dec(rec.gross_salary) - _dec(rec.advance_deduction) - _dec(rec.other_deductions)).quantize(TWOPLACES, rounding=ROUND_HALF_UP))
    rec.balance_due = max(Decimal("0.00"), (_dec(rec.net_payable) - _dec(rec.amount_paid)).quantize(TWOPLACES, rounding=ROUND_HALF_UP))

    _recalc_period_totals(rec.period)
    log_audit(db, user_id=current_user.id, action="adjust_payroll_record", entity_type="payroll_record", entity_id=rec.id)
    db.commit()
    return {"id": rec.id, "gross_salary": float(rec.gross_salary), "net_payable": float(rec.net_payable)}


@router.post("/periods/{period_id}/approve")
def approve_and_lock_payroll(period_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_permission("payroll:write"))):
    period = db.query(PayrollPeriod).options(joinedload(PayrollPeriod.records)).filter(PayrollPeriod.id == period_id).first()
    if not period:
        raise HTTPException(status_code=404, detail="Payroll period not found")
    if period.status in ("approved", "locked"):
        raise HTTPException(status_code=400, detail="Payroll period is already approved and locked")

    for rec in period.records:
        rec.is_approved = True
        # Apply advance deduction safely without double-deducting
        remaining_to_deduct = _dec(rec.advance_deduction)
        if remaining_to_deduct > 0:
            advs = (
                db.query(SalaryAdvance)
                .filter(SalaryAdvance.employee_id == rec.employee_id, SalaryAdvance.repayment_status.in_(["pending", "partially_deducted"]))
                .order_by(SalaryAdvance.advance_date.asc(), SalaryAdvance.id.asc())
                .all()
            )
            for adv in advs:
                if remaining_to_deduct <= 0:
                    break
                avail = _dec(adv.amount) - _dec(adv.deducted_amount)
                if avail <= 0:
                    continue
                take = min(avail, remaining_to_deduct)
                adv.deducted_amount = (_dec(adv.deducted_amount) + take).quantize(TWOPLACES, rounding=ROUND_HALF_UP)
                adv.repayment_status = "deducted" if _dec(adv.deducted_amount) >= _dec(adv.amount) else "partially_deducted"
                db.add(
                    PayrollItem(
                        payroll_record_id=rec.id,
                        item_type="advance_deduction",
                        description=f"Advance deduction ({adv.reason})",
                        amount=take,
                        reference_advance_id=adv.id,
                    )
                )
                remaining_to_deduct -= take

        # Generate Payslip record (never marks salary as Paid!)
        existing_ps = db.query(Payslip).filter(Payslip.payroll_record_id == rec.id).first()
        if not existing_ps:
            ps_no = f"SCP-PAY-{period.year}{period.month:02d}-{rec.employee_id:03d}"
            db.add(Payslip(payroll_record_id=rec.id, employee_id=rec.employee_id, payslip_number=ps_no, generated_by_user_id=current_user.id))

    period.status = "locked"
    period.approved_by_user_id = current_user.id
    period.approved_at = datetime.now(timezone.utc)
    _recalc_period_totals(period)
    log_audit(db, user_id=current_user.id, action="approve_lock_payroll", entity_type="payroll_period", entity_id=period.id)
    db.commit()
    return _serialize_period(period, include_records=True, db=db)


@router.post("/periods/{period_id}/reopen")
def reopen_payroll(period_id: int, payload: PayrollReopenIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("payroll:write"))):
    period = db.query(PayrollPeriod).filter(PayrollPeriod.id == period_id).first()
    if not period:
        raise HTTPException(status_code=404, detail="Payroll period not found")
    period.status = "reopened"
    period.reopen_reason = payload.reason.strip()
    log_audit(db, user_id=current_user.id, action="reopen_payroll", entity_type="payroll_period", entity_id=period.id, details={"reason": payload.reason})
    db.commit()
    return {"id": period.id, "status": period.status, "reopen_reason": period.reopen_reason}


@router.post("/payments", status_code=status.HTTP_201_CREATED)
def record_salary_payment(payload: SalaryPaymentIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("payroll:write"))):
    rec = db.query(PayrollRecord).options(joinedload(PayrollRecord.period)).filter(PayrollRecord.id == payload.payroll_record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Payroll record not found")
    pay_amt = _dec(payload.amount)
    if pay_amt > _dec(rec.balance_due):
        raise HTTPException(status_code=400, detail="Payment exceeds remaining salary balance")

    sp = SalaryPayment(
        payroll_record_id=rec.id,
        employee_id=rec.employee_id,
        payment_date=payload.payment_date,
        amount=pay_amt,
        payment_method=payload.payment_method,
        reference_number=payload.reference_number,
        remarks=payload.remarks,
        recorded_by_user_id=current_user.id,
    )
    db.add(sp)

    rec.amount_paid = (_dec(rec.amount_paid) + pay_amt).quantize(TWOPLACES, rounding=ROUND_HALF_UP)
    rec.balance_due = max(Decimal("0.00"), (_dec(rec.net_payable) - _dec(rec.amount_paid)).quantize(TWOPLACES, rounding=ROUND_HALF_UP))
    rec.payment_status = "paid" if rec.balance_due == 0 else "partial"

    _recalc_period_totals(rec.period)
    log_audit(db, user_id=current_user.id, action="record_salary_payment", entity_type="salary_payment", entity_id=rec.id, details={"amount": float(pay_amt)})
    db.commit()
    return {"id": sp.id, "amount_paid": float(rec.amount_paid), "balance_due": float(rec.balance_due), "payment_status": rec.payment_status}


@router.get("/my-payslips")
def get_my_payslips(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not current_user.employee:
        return []
    recs = (
        db.query(PayrollRecord)
        .options(joinedload(PayrollRecord.period))
        .filter(PayrollRecord.employee_id == current_user.employee.id, PayrollRecord.is_approved.is_(True))
        .order_by(PayrollRecord.created_at.desc())
        .all()
    )
    ps_map = {ps.payroll_record_id: ps.payslip_number for ps in db.query(Payslip).filter(Payslip.employee_id == current_user.employee.id).all()}
    return [
        {
            "payroll_record_id": r.id,
            "payslip_number": ps_map.get(r.id),
            "period_label": r.period.period_label if r.period else "",
            "attended_shifts": r.attended_shifts,
            "working_hours": float(r.working_hours),
            "gross_salary": float(r.gross_salary),
            "advance_deduction": float(r.advance_deduction),
            "other_deductions": float(r.other_deductions),
            "net_payable": float(r.net_payable),
            "amount_paid": float(r.amount_paid),
            "balance_due": float(r.balance_due),
            "payment_status": r.payment_status,
        }
        for r in recs
    ]


@router.get("/payslips/{record_id}/pdf")
def download_payslip_pdf(record_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rec = db.query(PayrollRecord).options(joinedload(PayrollRecord.period)).filter(PayrollRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Payroll record not found")

    role_name = current_user.role.name if current_user.role else ""
    is_self = bool(current_user.employee and current_user.employee.id == rec.employee_id)
    if not (has_permission(role_name, "payroll:read") or is_self):
        raise HTTPException(status_code=403, detail="You may only download your own payslip")

    emp = db.query(Employee).filter(Employee.id == rec.employee_id).first()
    ps = db.query(Payslip).filter(Payslip.payroll_record_id == rec.id).first()
    cfg = db.query(BusinessSetting).first()

    pdf_bytes = generate_payslip_pdf(
        {
            "payslip_number": ps.payslip_number if ps else f"DRAFT-{rec.id}",
            "company_name": cfg.company_name if cfg else "SolarCare Pro",
            "owner_name": cfg.owner_name if cfg else "Basavaraj Biradar",
            "employee_name": emp.full_name if emp else "",
            "employee_code": emp.employee_code if emp else "",
            "period_label": rec.period.period_label if rec.period else "",
            "salary_type": rec.salary_type,
            "attended_shifts": rec.attended_shifts,
            "morning_shifts": rec.morning_shifts,
            "evening_shifts": rec.evening_shifts,
            "working_hours": float(rec.working_hours),
            "basic_earnings": float(rec.basic_earnings),
            "allowances": float(rec.allowances),
            "overtime_earnings": float(rec.overtime_earnings),
            "gross_salary": float(rec.gross_salary),
            "advance_deduction": float(rec.advance_deduction),
            "other_deductions": float(rec.other_deductions),
            "net_payable": float(rec.net_payable),
            "amount_paid": float(rec.amount_paid),
            "balance_due": float(rec.balance_due),
            "payment_status": rec.payment_status,
        }
    )
    fname = f"{ps.payslip_number if ps else f'payslip_{rec.id}'}.pdf"
    return Response(content=pdf_bytes, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{fname}"'})
