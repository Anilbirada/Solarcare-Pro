from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.core.phone import normalize_mobile
from app.core.rbac import has_permission
from app.core.security import hash_password
from app.models.auth import Role, User
from app.models.customers import SolarPlant
from app.models.operations import DailyProduction, ProductionEmployeeAssignment, QualityInspection, SolarTable
from app.models.payroll import PayrollPeriod, PayrollRecord, Payslip, SalaryAdvance, SalaryPayment
from app.models.workforce import (
    Attendance,
    AttendanceAuditLog,
    Employee,
    EmployeeEmploymentHistory,
    LeaveRecord,
    Shift,
    ShiftAssignment,
    Team,
    TeamMember,
)

router = APIRouter(prefix="/api/v1/workforce", tags=["Shifts, Workforce, Attendance & Advances"])

TWOPLACES = Decimal("0.01")


def _dec(val) -> Decimal:
    return Decimal(str(val or 0)).quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def _calc_minutes(hhmm: str | None) -> int | None:
    if not hhmm or ":" not in hhmm:
        return None
    try:
        h, m = hhmm.strip().split(":")[:2]
        return int(h) * 60 + int(m)
    except Exception:
        return None


def _calc_duration_hours(start_hhmm: str, end_hhmm: str, break_minutes: int = 0) -> float:
    s = _calc_minutes(start_hhmm)
    e = _calc_minutes(end_hhmm)
    if s is None or e is None:
        return 5.0
    diff = e - s
    if diff <= 0:
        diff += 24 * 60
    return round(max(0, diff - break_minutes) / 60.0, 2)


# ---------- Schemas ----------
class ShiftCreateIn(BaseModel):
    shift_code: str | None = None
    name: str = Field(min_length=2, max_length=80)
    start_time: str  # HH:MM
    end_time: str  # HH:MM
    break_minutes: int = Field(default=0, ge=0, le=240)
    is_active: bool = True
    notes: str | None = None


class ShiftUpdateIn(BaseModel):
    name: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    break_minutes: int | None = Field(default=None, ge=0, le=240)
    is_active: bool | None = None
    notes: str | None = None


class ShiftAssignIn(BaseModel):
    employee_id: int
    shift_id: int
    effective_from: date
    effective_to: date | None = None
    notes: str | None = None


class EmployeeCreateIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    mobile_number: str = Field(min_length=7, max_length=30)
    address: str | None = None
    joining_date: date
    monthly_salary: float = Field(default=0, ge=0)
    salary_type: str = "fixed_monthly"  # fixed_monthly, per_shift, per_day, hourly
    salary_rate: float = Field(default=0, ge=0)
    default_allowances: float = Field(default=0, ge=0)
    responsibility_role: str
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    user_id: int | None = None
    login_password: str | None = Field(default=None, min_length=8, max_length=128)
    login_role: str = "worker"


class EmployeeUpdateIn(BaseModel):
    full_name: str | None = None
    mobile_number: str | None = None
    address: str | None = None
    joining_date: date | None = None
    monthly_salary: float | None = Field(default=None, ge=0)
    salary_type: str | None = None
    salary_rate: float | None = Field(default=None, ge=0)
    default_allowances: float | None = Field(default=None, ge=0)
    responsibility_role: str | None = None
    employment_status: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    is_active: bool | None = None


class EmployeeResignIn(BaseModel):
    resignation_date: date
    reason: str = Field(min_length=2, max_length=500)


class TeamMemberAssignIn(BaseModel):
    employee_id: int
    assigned_role: str


class TeamCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    leader_employee_id: int | None = None
    default_tractor_id: int | None = None
    notes: str | None = None
    members: list[TeamMemberAssignIn] = Field(default_factory=list)


class ShiftAttendanceIn(BaseModel):
    employee_id: int
    attendance_date: date
    shift_id: int
    status: str = "present"  # present, absent, leave, half_day
    check_in_time: str | None = None
    check_out_time: str | None = None
    break_hours: float = Field(default=0, ge=0, le=12)
    working_hours: float | None = Field(default=None, ge=0, le=24)
    overtime_hours: float = Field(default=0, ge=0, le=16)
    remarks: str | None = None
    correction_reason: str | None = None
    idempotency_key: str | None = None


class AdvanceCreateIn(BaseModel):
    employee_id: int
    advance_date: date
    amount: float = Field(gt=0)
    reason: str = Field(min_length=2, max_length=200)
    payment_method: str = "cash"
    reference_number: str | None = None
    remarks: str | None = None


class LeaveCreateIn(BaseModel):
    employee_id: int
    start_date: date
    end_date: date
    leave_type: str = "casual"
    reason: str | None = None


def _serialize_shift(s: Shift) -> dict:
    return {
        "id": s.id,
        "shift_code": s.shift_code,
        "name": s.name,
        "start_time": s.start_time,
        "end_time": s.end_time,
        "duration_hours": float(s.duration_hours),
        "break_minutes": s.break_minutes,
        "is_active": s.is_active,
        "sort_order": s.sort_order,
        "notes": s.notes,
    }


def _serialize_employee(e: Employee, outstanding_advance: float = 0.0) -> dict:
    return {
        "id": e.id,
        "employee_code": e.employee_code,
        "user_id": e.user_id,
        "full_name": e.full_name,
        "mobile_number": e.mobile_number,
        "photo_url": e.photo_url,
        "address": e.address,
        "joining_date": e.joining_date.isoformat(),
        "monthly_salary": float(e.monthly_salary or 0),
        "salary_type": e.salary_type or "fixed_monthly",
        "salary_rate": float(e.salary_rate or e.monthly_salary or 0),
        "default_allowances": float(e.default_allowances or 0),
        "responsibility_role": e.responsibility_role,
        "employment_status": e.employment_status or ("active" if e.is_active else "deactivated"),
        "resignation_date": e.resignation_date.isoformat() if e.resignation_date else None,
        "resignation_reason": e.resignation_reason,
        "emergency_contact_name": e.emergency_contact_name,
        "emergency_contact_phone": e.emergency_contact_phone,
        "is_active": e.is_active,
        "outstanding_advance": round(outstanding_advance, 2),
    }


def _outstanding_advance_for(db: Session, employee_id: int) -> float:
    advs = (
        db.query(SalaryAdvance)
        .filter(SalaryAdvance.employee_id == employee_id, SalaryAdvance.repayment_status.in_(["pending", "partially_deducted"]))
        .all()
    )
    total = Decimal("0.00")
    for a in advs:
        rem = _dec(a.amount) - _dec(a.deducted_amount)
        if rem > 0:
            total += rem
    return float(total)


# ---------- SHIFTS ----------
@router.get("/shifts")
def list_shifts(active_only: bool = False, db: Session = Depends(get_db), _user: User = Depends(require_permission("shifts:read"))):
    q = db.query(Shift)
    if active_only:
        q = q.filter(Shift.is_active.is_(True))
    return [_serialize_shift(s) for s in q.order_by(Shift.sort_order.asc(), Shift.id.asc()).all()]


@router.post("/shifts", status_code=status.HTTP_201_CREATED)
def create_shift(payload: ShiftCreateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("shifts:write"))):
    count = db.query(Shift).count() + 1
    code = payload.shift_code or f"SHIFT-{count:02d}"
    while db.query(Shift).filter(Shift.shift_code == code).first():
        count += 1
        code = f"SHIFT-{count:02d}"
    dur = _calc_duration_hours(payload.start_time, payload.end_time, payload.break_minutes)
    s = Shift(
        shift_code=code,
        name=payload.name.strip(),
        start_time=payload.start_time.strip(),
        end_time=payload.end_time.strip(),
        duration_hours=dur,
        break_minutes=payload.break_minutes,
        is_active=payload.is_active,
        sort_order=count,
        notes=payload.notes,
    )
    db.add(s)
    db.flush()
    log_audit(db, user_id=current_user.id, action="create_shift", entity_type="shift", entity_id=s.id, details={"name": s.name})
    db.commit()
    db.refresh(s)
    return _serialize_shift(s)


@router.put("/shifts/{shift_id}")
def update_shift(shift_id: int, payload: ShiftUpdateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("shifts:write"))):
    s = db.query(Shift).filter(Shift.id == shift_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Shift not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(s, k, v)
    s.duration_hours = _calc_duration_hours(s.start_time, s.end_time, s.break_minutes)
    log_audit(db, user_id=current_user.id, action="update_shift", entity_type="shift", entity_id=s.id)
    db.commit()
    db.refresh(s)
    return _serialize_shift(s)


# ---------- SHIFT ASSIGNMENTS ----------
@router.get("/shift-assignments")
def list_shift_assignments(
    employee_id: int | None = None,
    shift_id: int | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("shifts:read")),
):
    q = db.query(ShiftAssignment).options(joinedload(ShiftAssignment.employee), joinedload(ShiftAssignment.shift))
    if employee_id:
        q = q.filter(ShiftAssignment.employee_id == employee_id)
    if shift_id:
        q = q.filter(ShiftAssignment.shift_id == shift_id)
    rows = q.order_by(ShiftAssignment.effective_from.desc(), ShiftAssignment.id.desc()).all()
    return [
        {
            "id": a.id,
            "employee_id": a.employee_id,
            "employee_name": a.employee.full_name if a.employee else "",
            "shift_id": a.shift_id,
            "shift_name": a.shift.name if a.shift else "",
            "start_time": a.shift.start_time if a.shift else "",
            "end_time": a.shift.end_time if a.shift else "",
            "effective_from": a.effective_from.isoformat(),
            "effective_to": a.effective_to.isoformat() if a.effective_to else None,
            "is_active": a.is_active,
            "notes": a.notes,
        }
        for a in rows
    ]


@router.post("/shift-assignments", status_code=status.HTTP_201_CREATED)
def assign_employee_shift(payload: ShiftAssignIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("shifts:write"))):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    if not emp.is_active or emp.employment_status in ("resigned", "deactivated"):
        raise HTTPException(status_code=400, detail="Cannot assign shifts to a resigned or deactivated employee")
    shift = db.query(Shift).filter(Shift.id == payload.shift_id).first()
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")

    rec = ShiftAssignment(
        employee_id=emp.id,
        shift_id=shift.id,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        is_active=True,
        notes=payload.notes,
        assigned_by_user_id=current_user.id,
    )
    db.add(rec)
    db.flush()
    log_audit(db, user_id=current_user.id, action="assign_shift", entity_type="shift_assignment", entity_id=rec.id)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "employee_id": emp.id, "shift_id": shift.id, "effective_from": rec.effective_from.isoformat()}


# ---------- EMPLOYEES ----------
@router.get("/employees")
def list_employees(include_inactive: bool = False, db: Session = Depends(get_db), _user: User = Depends(require_permission("workforce:read"))):
    q = db.query(Employee)
    if not include_inactive:
        q = q.filter(Employee.is_active.is_(True))
    emps = q.order_by(Employee.id.asc()).all()
    return [_serialize_employee(e, _outstanding_advance_for(db, e.id)) for e in emps]


@router.post("/employees", status_code=status.HTTP_201_CREATED)
def create_employee(payload: EmployeeCreateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("workforce:write"))):
    norm_phone = normalize_mobile(payload.mobile_number)
    if len(norm_phone) < 10:
        raise HTTPException(status_code=400, detail="Please enter a valid 10-digit Indian mobile number")

    # Enforce unique mobile number across active employees
    for existing_emp in db.query(Employee).filter(Employee.is_active.is_(True)).all():
        if normalize_mobile(existing_emp.mobile_number) == norm_phone:
            raise HTTPException(status_code=409, detail=f"Mobile number {norm_phone} is already registered to {existing_emp.full_name}")

    count = db.query(Employee).count() + 1
    code = f"EMP-{count:03d}"
    while db.query(Employee).filter(Employee.employee_code == code).first():
        count += 1
        code = f"EMP-{count:03d}"

    data = payload.model_dump(exclude={"login_password", "login_role"})
    data["mobile_number"] = norm_phone
    if (not data.get("salary_rate") or data["salary_rate"] == 0) and data.get("monthly_salary", 0) > 0:
        data["salary_rate"] = data["monthly_salary"]
    if (not data.get("monthly_salary") or data["monthly_salary"] == 0) and data.get("salary_type") == "fixed_monthly":
        data["monthly_salary"] = data.get("salary_rate", 0)

    # Optionally create linked Mobile Number + Password login account in the same transaction
    if not data.get("user_id") and payload.login_password:
        for existing_u in db.query(User).filter(User.phone.isnot(None), User.is_active.is_(True)).all():
            if normalize_mobile(existing_u.phone) == norm_phone:
                raise HTTPException(status_code=409, detail="Mobile number is already linked to another active user login")
        role_obj = db.query(Role).filter(Role.name == payload.login_role).first() or db.query(Role).filter(Role.name == "worker").first()
        synth_email = f"{norm_phone}@emp.solarcarepro.in"
        new_user = User(
            full_name=payload.full_name.strip(),
            email=synth_email,
            phone=norm_phone,
            password_hash=hash_password(payload.login_password),
            role_id=role_obj.id,
            is_active=True,
        )
        db.add(new_user)
        db.flush()
        data["user_id"] = new_user.id

    emp = Employee(employee_code=code, employment_status="active", is_active=True, **data)
    db.add(emp)
    db.flush()
    db.add(
        EmployeeEmploymentHistory(
            employee_id=emp.id,
            event_type="joined",
            event_date=emp.joining_date,
            new_status="active",
            details=f"Registered as {emp.responsibility_role} ({emp.salary_type}: ₹{emp.salary_rate})",
            recorded_by_user_id=current_user.id,
        )
    )
    log_audit(db, user_id=current_user.id, action="create_employee", entity_type="employee", entity_id=emp.id)
    db.commit()
    db.refresh(emp)
    return _serialize_employee(emp, 0.0)


@router.put("/employees/{employee_id}")
def update_employee(employee_id: int, payload: EmployeeUpdateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("workforce:write"))):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(emp, k, v)
    db.add(
        EmployeeEmploymentHistory(
            employee_id=emp.id,
            event_type="updated",
            event_date=date.today(),
            previous_status=emp.employment_status,
            new_status=emp.employment_status,
            details=f"Updated fields: {', '.join(updates.keys())}",
            recorded_by_user_id=current_user.id,
        )
    )
    log_audit(db, user_id=current_user.id, action="update_employee", entity_type="employee", entity_id=emp.id, details=updates)
    db.commit()
    db.refresh(emp)
    return _serialize_employee(emp, _outstanding_advance_for(db, emp.id))


@router.post("/employees/{employee_id}/resign")
def resign_employee(employee_id: int, payload: EmployeeResignIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("workforce:write"))):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    prev_status = emp.employment_status
    emp.employment_status = "resigned"
    emp.resignation_date = payload.resignation_date
    emp.resignation_reason = payload.reason.strip()
    emp.is_active = False

    # Disable linked login account without deleting history
    if emp.user_id:
        u = db.query(User).filter(User.id == emp.user_id).first()
        if u:
            u.is_active = False

    # Deactivate future shift assignments
    db.query(ShiftAssignment).filter(ShiftAssignment.employee_id == emp.id, ShiftAssignment.is_active.is_(True)).update(
        {"is_active": False, "effective_to": payload.resignation_date}
    )

    db.add(
        EmployeeEmploymentHistory(
            employee_id=emp.id,
            event_type="resigned",
            event_date=payload.resignation_date,
            previous_status=prev_status,
            new_status="resigned",
            reason=payload.reason.strip(),
            recorded_by_user_id=current_user.id,
        )
    )
    log_audit(db, user_id=current_user.id, action="resign_employee", entity_type="employee", entity_id=emp.id, details={"reason": payload.reason})
    db.commit()
    return {"message": "Employee marked resigned; login disabled and all history preserved.", "id": emp.id}


@router.post("/employees/{employee_id}/reactivate")
def reactivate_employee(employee_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_permission("workforce:write"))):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    prev_status = emp.employment_status
    emp.employment_status = "active"
    emp.is_active = True
    if emp.user_id:
        u = db.query(User).filter(User.id == emp.user_id).first()
        if u:
            u.is_active = True
    db.add(
        EmployeeEmploymentHistory(
            employee_id=emp.id,
            event_type="reactivated",
            event_date=date.today(),
            previous_status=prev_status,
            new_status="active",
            recorded_by_user_id=current_user.id,
        )
    )
    log_audit(db, user_id=current_user.id, action="reactivate_employee", entity_type="employee", entity_id=emp.id)
    db.commit()
    return {"message": "Employee reactivated successfully.", "id": emp.id}


@router.get("/employees/{employee_id}/profile")
def get_employee_profile(
    employee_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role_name = current_user.role.name if current_user.role else ""
    is_self = bool(current_user.employee and current_user.employee.id == employee_id)
    if not (has_permission(role_name, "workforce:read") or is_self):
        raise HTTPException(status_code=403, detail="Not permitted to view this employee profile")

    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Tab 2: Shift Attendance History
    att_q = db.query(Attendance).options(joinedload(Attendance.shift)).filter(Attendance.employee_id == emp.id)
    if start_date:
        att_q = att_q.filter(Attendance.attendance_date >= start_date)
    if end_date:
        att_q = att_q.filter(Attendance.attendance_date <= end_date)
    att_rows = att_q.order_by(Attendance.attendance_date.desc(), Attendance.shift_id.asc()).all()

    by_date: dict[str, dict] = {}
    morning_present = 0
    evening_present = 0
    total_present = 0
    total_absent = 0
    total_leave = 0
    total_hours = 0.0
    total_ot = 0.0
    for a in att_rows:
        dkey = a.attendance_date.isoformat()
        sname = a.shift.name if a.shift else "General"
        if dkey not in by_date:
            by_date[dkey] = {"date": dkey, "morning": "—", "evening": "—", "total_shifts": 0, "working_hours": 0.0}
        if "morning" in sname.lower():
            by_date[dkey]["morning"] = a.status.capitalize()
            if a.status == "present":
                morning_present += 1
        elif "evening" in sname.lower():
            by_date[dkey]["evening"] = a.status.capitalize()
            if a.status == "present":
                evening_present += 1
        if a.status == "present":
            total_present += 1
            by_date[dkey]["total_shifts"] += 1
        elif a.status == "absent":
            total_absent += 1
        elif a.status == "leave":
            total_leave += 1
        wh = float(a.working_hours or 0)
        by_date[dkey]["working_hours"] = round(by_date[dkey]["working_hours"] + wh, 2)
        total_hours += wh
        total_ot += float(a.overtime_hours or 0)

    # Tab 3: Salary History (hide from manager unless self/payroll:read)
    salary_history = []
    if has_permission(role_name, "payroll:read") or is_self:
        precs = (
            db.query(PayrollRecord)
            .options(joinedload(PayrollRecord.period))
            .filter(PayrollRecord.employee_id == emp.id)
            .order_by(PayrollRecord.created_at.desc())
            .all()
        )
        for pr in precs:
            ps = db.query(Payslip).filter(Payslip.payroll_record_id == pr.id).first()
            salary_history.append(
                {
                    "id": pr.id,
                    "period_label": pr.period.period_label if pr.period else "",
                    "salary_type": pr.salary_type,
                    "attended_shifts": pr.attended_shifts,
                    "gross_salary": float(pr.gross_salary),
                    "allowances": float(pr.allowances),
                    "advance_deduction": float(pr.advance_deduction),
                    "other_deductions": float(pr.other_deductions),
                    "net_payable": float(pr.net_payable),
                    "amount_paid": float(pr.amount_paid),
                    "balance_due": float(pr.balance_due),
                    "payment_status": pr.payment_status,
                    "payslip_number": ps.payslip_number if ps else None,
                }
            )

    # Tab 4: Advances
    adv_rows = []
    if has_permission(role_name, "advances:read") or is_self:
        advs = (
            db.query(SalaryAdvance)
            .filter(SalaryAdvance.employee_id == emp.id)
            .order_by(SalaryAdvance.advance_date.desc(), SalaryAdvance.id.desc())
            .all()
        )
        adv_rows = [
            {
                "id": a.id,
                "advance_date": a.advance_date.isoformat(),
                "amount": float(a.amount),
                "deducted_amount": float(a.deducted_amount),
                "remaining_amount": float(_dec(a.amount) - _dec(a.deducted_amount)),
                "reason": a.reason,
                "payment_method": a.payment_method,
                "reference_number": a.reference_number,
                "repayment_status": a.repayment_status,
            }
            for a in advs
        ]

    # Tab 5: Work History
    prod_links = db.query(ProductionEmployeeAssignment.production_id).filter(ProductionEmployeeAssignment.employee_id == emp.id).all()
    prod_ids = [r[0] for r in prod_links]
    work_history = []
    if prod_ids:
        prods = db.query(DailyProduction).filter(DailyProduction.id.in_(prod_ids)).order_by(DailyProduction.production_date.desc()).limit(50).all()
        plants_map = {p.id: p.name for p in db.query(SolarPlant.id, SolarPlant.name).all()}
        tables_map = {t.id: t.table_number for t in db.query(SolarTable.id, SolarTable.table_number).all()}
        shifts_map = {s.id: s.name for s in db.query(Shift.id, Shift.name).all()}
        work_history = [
            {
                "id": p.id,
                "date": p.production_date.isoformat(),
                "plant_name": plants_map.get(p.solar_plant_id, ""),
                "shift_name": shifts_map.get(p.shift_id, "") if p.shift_id else "",
                "table_number": tables_map.get(p.table_id, "") if p.table_id else "",
                "panels_cleaned": p.panels_cleaned,
                "accepted_panels": p.accepted_panels,
                "remarks": p.worker_remarks,
            }
            for p in prods
        ]

    emp_hist = (
        db.query(EmployeeEmploymentHistory)
        .filter(EmployeeEmploymentHistory.employee_id == emp.id)
        .order_by(EmployeeEmploymentHistory.event_date.desc(), EmployeeEmploymentHistory.id.desc())
        .all()
    )

    return {
        "employee": _serialize_employee(emp, _outstanding_advance_for(db, emp.id)),
        "attendance_summary": {
            "total_scheduled_shifts": len(att_rows),
            "total_attended_shifts": total_present,
            "total_absent_shifts": total_absent,
            "total_leave_shifts": total_leave,
            "morning_present": morning_present,
            "evening_present": evening_present,
            "total_working_hours": round(total_hours, 2),
            "total_overtime_hours": round(total_ot, 2),
        },
        "attendance_table": list(by_date.values()),
        "salary_history": salary_history,
        "advances": adv_rows,
        "work_history": work_history,
        "employment_history": [
            {
                "event_type": h.event_type,
                "event_date": h.event_date.isoformat(),
                "previous_status": h.previous_status,
                "new_status": h.new_status,
                "reason": h.reason,
                "details": h.details,
            }
            for h in emp_hist
        ],
    }


# ---------- MONEY ADVANCES ----------
@router.get("/advances")
def list_advances(employee_id: int | None = None, db: Session = Depends(get_db), _user: User = Depends(require_permission("advances:read"))):
    q = db.query(SalaryAdvance)
    if employee_id:
        q = q.filter(SalaryAdvance.employee_id == employee_id)
    rows = q.order_by(SalaryAdvance.advance_date.desc(), SalaryAdvance.id.desc()).all()
    emap = {e.id: e.full_name for e in db.query(Employee.id, Employee.full_name).all()}
    return [
        {
            "id": a.id,
            "employee_id": a.employee_id,
            "employee_name": emap.get(a.employee_id, ""),
            "advance_date": a.advance_date.isoformat(),
            "amount": float(a.amount),
            "deducted_amount": float(a.deducted_amount),
            "remaining_amount": float(_dec(a.amount) - _dec(a.deducted_amount)),
            "reason": a.reason,
            "payment_method": a.payment_method,
            "reference_number": a.reference_number,
            "repayment_status": a.repayment_status,
            "remarks": a.remarks,
        }
        for a in rows
    ]


@router.post("/advances", status_code=status.HTTP_201_CREATED)
def record_advance(payload: AdvanceCreateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("advances:write"))):
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    adv = SalaryAdvance(
        employee_id=emp.id,
        advance_date=payload.advance_date,
        amount=_dec(payload.amount),
        deducted_amount=Decimal("0.00"),
        reason=payload.reason.strip(),
        payment_method=payload.payment_method,
        reference_number=payload.reference_number,
        remarks=payload.remarks,
        repayment_status="pending",
        recorded_by_user_id=current_user.id,
    )
    db.add(adv)
    db.flush()
    log_audit(db, user_id=current_user.id, action="record_salary_advance", entity_type="salary_advance", entity_id=adv.id, details={"amount": float(adv.amount)})
    db.commit()
    db.refresh(adv)
    return {
        "id": adv.id,
        "employee_id": emp.id,
        "amount": float(adv.amount),
        "remaining_amount": float(adv.amount),
        "repayment_status": adv.repayment_status,
    }


# ---------- TEAMS ----------
@router.get("/teams")
def list_teams(db: Session = Depends(get_db), _user: User = Depends(require_permission("workforce:read"))):
    teams = db.query(Team).options(joinedload(Team.members).joinedload(TeamMember.employee)).all()
    return [
        {
            "id": t.id,
            "team_code": t.team_code,
            "name": t.name,
            "leader_employee_id": t.leader_employee_id,
            "default_tractor_id": t.default_tractor_id,
            "is_active": t.is_active,
            "notes": t.notes,
            "members": [
                {
                    "employee_id": m.employee_id,
                    "employee_name": m.employee.full_name if m.employee else "",
                    "employee_code": m.employee.employee_code if m.employee else "",
                    "assigned_role": m.assigned_role,
                }
                for m in t.members
            ],
        }
        for t in teams
    ]


@router.post("/teams", status_code=status.HTTP_201_CREATED)
def create_team(payload: TeamCreateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("workforce:write"))):
    count = db.query(Team).count() + 1
    code = f"TEAM-{count:02d}"
    team = Team(
        team_code=code,
        name=payload.name,
        leader_employee_id=payload.leader_employee_id,
        default_tractor_id=payload.default_tractor_id,
        notes=payload.notes,
    )
    db.add(team)
    db.flush()
    for m in payload.members:
        db.add(TeamMember(team_id=team.id, employee_id=m.employee_id, assigned_role=m.assigned_role))
    log_audit(db, user_id=current_user.id, action="create_team", entity_type="team", entity_id=team.id)
    db.commit()
    return {"id": team.id, "team_code": team.team_code, "name": team.name}


# ---------- ADMIN-ONLY SHIFT ATTENDANCE ----------
@router.get("/attendance")
def list_attendance(
    attendance_date: date | None = None,
    shift_id: int | None = None,
    employee_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role_name = current_user.role.name if current_user.role else ""
    q = db.query(Attendance).options(joinedload(Attendance.employee), joinedload(Attendance.shift))
    if not has_permission(role_name, "attendance:read"):
        if current_user.employee:
            q = q.filter(Attendance.employee_id == current_user.employee.id)
        else:
            return []
    if attendance_date:
        q = q.filter(Attendance.attendance_date == attendance_date)
    if shift_id:
        q = q.filter(Attendance.shift_id == shift_id)
    if employee_id:
        q = q.filter(Attendance.employee_id == employee_id)

    rows = q.order_by(Attendance.attendance_date.desc(), Attendance.shift_id.asc(), Attendance.id.desc()).limit(300).all()
    return [
        {
            "id": a.id,
            "employee_id": a.employee_id,
            "employee_name": a.employee.full_name if a.employee else "",
            "attendance_date": a.attendance_date.isoformat(),
            "shift_id": a.shift_id,
            "shift_name": a.shift.name if a.shift else "General",
            "scheduled_start": a.scheduled_start or (a.shift.start_time if a.shift else None),
            "scheduled_end": a.scheduled_end or (a.shift.end_time if a.shift else None),
            "check_in_time": a.check_in_time,
            "check_out_time": a.check_out_time,
            "status": a.status,
            "working_hours": float(a.working_hours or 0),
            "overtime_hours": float(a.overtime_hours or 0),
            "late_minutes": a.late_minutes or 0,
            "early_departure_minutes": a.early_departure_minutes or 0,
            "remarks": a.remarks,
            "correction_reason": a.correction_reason,
        }
        for a in rows
    ]


@router.post("/attendance", status_code=status.HTTP_201_CREATED)
def record_shift_attendance(
    payload: ShiftAttendanceIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("attendance:write")),
):
    """STRICTLY Admin/Owner only. Employees & Managers receive 403 Forbidden."""
    if payload.idempotency_key:
        existing_idem = db.query(Attendance).filter(Attendance.idempotency_key == payload.idempotency_key).first()
        if existing_idem:
            return {"id": existing_idem.id, "status": existing_idem.status, "duplicate": True}

    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    shift = db.query(Shift).filter(Shift.id == payload.shift_id).first()
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")

    if payload.status not in ("present", "absent", "leave", "half_day"):
        raise HTTPException(status_code=400, detail="Status must be present, absent, leave, or half_day")

    # Late & early calculations
    sched_s = _calc_minutes(shift.start_time)
    sched_e = _calc_minutes(shift.end_time)
    actual_in = _calc_minutes(payload.check_in_time)
    actual_out = _calc_minutes(payload.check_out_time)
    late_min = max(0, actual_in - sched_s) if (actual_in is not None and sched_s is not None) else 0
    early_min = max(0, sched_e - actual_out) if (actual_out is not None and sched_e is not None) else 0

    work_hrs = payload.working_hours
    if work_hrs is None:
        if payload.status == "present":
            if payload.check_in_time and payload.check_out_time:
                work_hrs = _calc_duration_hours(payload.check_in_time, payload.check_out_time, shift.break_minutes)
            else:
                work_hrs = float(shift.duration_hours)
        elif payload.status == "half_day":
            work_hrs = round(float(shift.duration_hours) / 2.0, 2)
        else:
            work_hrs = 0.0

    existing = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == payload.employee_id,
            Attendance.attendance_date == payload.attendance_date,
            Attendance.shift_id == payload.shift_id,
        )
        .first()
    )

    if existing:
        if not payload.correction_reason or len(payload.correction_reason.strip()) < 3:
            raise HTTPException(
                status_code=409,
                detail="Attendance already exists for this employee, date, and shift. Provide a correction_reason to update it.",
            )
        prev_status = existing.status
        prev_in = existing.check_in_time
        prev_out = existing.check_out_time
        existing.status = payload.status
        existing.check_in_time = payload.check_in_time
        existing.check_out_time = payload.check_out_time
        existing.working_hours = work_hrs
        existing.overtime_hours = payload.overtime_hours
        existing.late_minutes = late_min
        existing.early_departure_minutes = early_min
        existing.remarks = payload.remarks
        existing.correction_reason = payload.correction_reason.strip()
        existing.recorded_by_user_id = current_user.id
        db.add(
            AttendanceAuditLog(
                attendance_id=existing.id,
                action="corrected",
                previous_status=prev_status,
                new_status=existing.status,
                previous_check_in=prev_in,
                new_check_in=existing.check_in_time,
                previous_check_out=prev_out,
                new_check_out=existing.check_out_time,
                reason=payload.correction_reason.strip(),
                changed_by_user_id=current_user.id,
            )
        )
        db.commit()
        return {"id": existing.id, "status": existing.status, "corrected": True}

    rec = Attendance(
        employee_id=emp.id,
        attendance_date=payload.attendance_date,
        shift_id=shift.id,
        scheduled_start=shift.start_time,
        scheduled_end=shift.end_time,
        status=payload.status,
        check_in_time=payload.check_in_time,
        check_out_time=payload.check_out_time,
        break_hours=round(shift.break_minutes / 60.0, 2),
        working_hours=work_hrs,
        overtime_hours=payload.overtime_hours,
        late_minutes=late_min,
        early_departure_minutes=early_min,
        remarks=payload.remarks,
        recorded_by_user_id=current_user.id,
        idempotency_key=payload.idempotency_key,
    )
    db.add(rec)
    db.flush()
    db.add(
        AttendanceAuditLog(
            attendance_id=rec.id,
            action="created",
            new_status=rec.status,
            new_check_in=rec.check_in_time,
            new_check_out=rec.check_out_time,
            changed_by_user_id=current_user.id,
        )
    )
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "status": rec.status, "created": True, "working_hours": float(rec.working_hours)}


# ---------- EMPLOYEE SELF DASHBOARD (READ-ONLY) ----------
@router.get("/me/dashboard")
def get_my_employee_dashboard(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    emp = current_user.employee
    if not emp:
        return {"linked_employee": False, "message": "No employee profile linked to this user login yet."}
    return {"linked_employee": True, "profile": get_employee_profile(emp.id, db=db, current_user=current_user)}


# ---------- LEAVES ----------
@router.get("/leaves")
def list_leaves(db: Session = Depends(get_db), _user: User = Depends(require_permission("workforce:read"))):
    rows = db.query(LeaveRecord).options(joinedload(LeaveRecord.employee)).order_by(LeaveRecord.created_at.desc()).all()
    return [
        {
            "id": lv.id,
            "employee_id": lv.employee_id,
            "employee_name": lv.employee.full_name if lv.employee else "",
            "start_date": lv.start_date.isoformat(),
            "end_date": lv.end_date.isoformat(),
            "leave_type": lv.leave_type,
            "reason": lv.reason,
            "status": lv.status,
        }
        for lv in rows
    ]


@router.post("/leaves", status_code=status.HTTP_201_CREATED)
def create_leave(payload: LeaveCreateIn, db: Session = Depends(get_db), current_user: User = Depends(require_permission("workforce:write"))):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date must be on or after start date")
    lv = LeaveRecord(**payload.model_dump(), status="pending")
    db.add(lv)
    db.commit()
    db.refresh(lv)
    return {"id": lv.id, "status": lv.status}
