from datetime import date
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_permission
from app.core.audit import log_audit
from app.core.database import get_db
from app.core.rbac import has_permission
from app.models.auth import User
from app.models.workforce import Attendance, Employee, LeaveRecord, Team, TeamMember
from app.schemas.schemas import AttendanceCreate, EmployeeCreate, EmployeeUpdate, LeaveCreate, TeamCreate

router = APIRouter(prefix="/api/v1/workforce", tags=["Teams & Workers"])


def _serialize_employee(e: Employee) -> dict:
    return {
        "id": e.id,
        "employee_code": e.employee_code,
        "user_id": e.user_id,
        "full_name": e.full_name,
        "mobile_number": e.mobile_number,
        "photo_url": e.photo_url,
        "address": e.address,
        "joining_date": e.joining_date.isoformat(),
        "monthly_salary": float(e.monthly_salary),
        "responsibility_role": e.responsibility_role,
        "emergency_contact_name": e.emergency_contact_name,
        "emergency_contact_phone": e.emergency_contact_phone,
        "is_active": e.is_active,
    }


@router.get("/employees")
def list_employees(db: Session = Depends(get_db), _user: User = Depends(require_permission("workforce:read"))):
    emps = db.query(Employee).order_by(Employee.id.asc()).all()
    return [_serialize_employee(e) for e in emps]


@router.post("/employees", status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("workforce:write")),
):
    count = db.query(Employee).count() + 1
    code = f"EMP-{count:03d}"
    while db.query(Employee).filter(Employee.employee_code == code).first():
        count += 1
        code = f"EMP-{count:03d}"
    emp = Employee(employee_code=code, **payload.model_dump())
    db.add(emp)
    db.flush()
    log_audit(db, user_id=current_user.id, action="create_employee", entity_type="employee", entity_id=emp.id)
    db.commit()
    db.refresh(emp)
    return _serialize_employee(emp)


@router.put("/employees/{employee_id}")
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("workforce:write")),
):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(emp, k, v)
    log_audit(db, user_id=current_user.id, action="update_employee", entity_type="employee", entity_id=emp.id)
    db.commit()
    db.refresh(emp)
    return _serialize_employee(emp)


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
def create_team(
    payload: TeamCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("workforce:write")),
):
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


@router.get("/attendance")
def list_attendance(
    attendance_date: date | None = None,
    employee_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Attendance).options(joinedload(Attendance.employee))
    role_name = current_user.role.name if current_user.role else ""
    if not has_permission(role_name, "attendance:read"):
        if current_user.employee:
            q = q.filter(Attendance.employee_id == current_user.employee.id)
        else:
            return []
    if attendance_date:
        q = q.filter(Attendance.attendance_date == attendance_date)
    if employee_id:
        q = q.filter(Attendance.employee_id == employee_id)

    rows = q.order_by(Attendance.attendance_date.desc(), Attendance.id.desc()).limit(200).all()
    return [
        {
            "id": a.id,
            "employee_id": a.employee_id,
            "employee_name": a.employee.full_name if a.employee else "",
            "attendance_date": a.attendance_date.isoformat(),
            "status": a.status,
            "clock_in": a.clock_in.isoformat() if a.clock_in else None,
            "clock_out": a.clock_out.isoformat() if a.clock_out else None,
            "break_hours": float(a.break_hours),
            "working_hours": float(a.working_hours),
            "overtime_hours": float(a.overtime_hours),
            "gps_lat": float(a.gps_lat) if a.gps_lat is not None else None,
            "gps_lng": float(a.gps_lng) if a.gps_lng is not None else None,
            "gps_consent": a.gps_consent,
            "remarks": a.remarks,
        }
        for a in rows
    ]


@router.post("/attendance", status_code=status.HTTP_201_CREATED)
def record_attendance(
    payload: AttendanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role_name = current_user.role.name if current_user.role else ""
    if not has_permission(role_name, "attendance:write"):
        if not (has_permission(role_name, "attendance:self") and current_user.employee and current_user.employee.id == payload.employee_id):
            raise HTTPException(status_code=403, detail="Not permitted to record attendance for this employee")

    if payload.idempotency_key:
        existing_idem = db.query(Attendance).filter(Attendance.idempotency_key == payload.idempotency_key).first()
        if existing_idem:
            return {"id": existing_idem.id, "status": existing_idem.status, "duplicate": True}

    existing = (
        db.query(Attendance)
        .filter(Attendance.employee_id == payload.employee_id, Attendance.attendance_date == payload.attendance_date)
        .first()
    )
    data = payload.model_dump()
    if not payload.gps_consent:
        data["gps_lat"] = None
        data["gps_lng"] = None

    if existing:
        for k, v in data.items():
            if k != "idempotency_key" and v is not None:
                setattr(existing, k, v)
        db.commit()
        return {"id": existing.id, "status": existing.status, "updated": True}

    rec = Attendance(**data)
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "status": rec.status, "created": True}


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
def create_leave(
    payload: LeaveCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date must be on or after start date")
    lv = LeaveRecord(**payload.model_dump(), status="pending")
    db.add(lv)
    db.commit()
    db.refresh(lv)
    return {"id": lv.id, "status": lv.status}
