from sqlalchemy.orm import Session

from app.core.rbac import (
    ROLE_ACCOUNTANT,
    ROLE_ADMIN,
    ROLE_MANAGER,
    ROLE_OWNER,
    ROLE_PERMISSIONS,
    ROLE_SUPERVISOR,
    ROLE_TEAM_LEADER,
    ROLE_WORKER,
)
from app.models.auth import BusinessSetting, Permission, Role, RolePermission
from app.models.media import MediaLibrary
from app.models.workforce import Shift

ROLE_META = {
    ROLE_OWNER: ("Owner / Super Admin", "Complete business, operational, and financial access."),
    ROLE_ADMIN: ("Administrator", "Manage customers, plants, contracts, shifts, attendance, payroll, and workforce."),
    ROLE_MANAGER: ("Manager", "Read-only operational dashboard for table progress, shifts, attendance, QCI, and water usage."),
    ROLE_SUPERVISOR: ("Supervisor", "Manage teams, schedules, inspections, water usage, and daily production."),
    ROLE_TEAM_LEADER: ("Team Leader", "Manage assigned jobs, production logs, water usage, and field photos."),
    ROLE_WORKER: ("Field Worker", "Read-only personal dashboard for assigned shifts, attendance, work history, and payslips."),
    ROLE_ACCOUNTANT: ("Accountant", "Manage invoices, payments, expenses, payroll, advances, and financial reports."),
}


def bootstrap_system_data(db: Session) -> None:
    """Idempotently creates required system roles, permissions, default shifts, and business config.

    Never creates dummy users, fake customers, fake employees, or demo financial records.
    """
    roles_by_name: dict[str, Role] = {}
    for role_name, (display_name, desc) in ROLE_META.items():
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            role = Role(name=role_name, display_name=display_name, description=desc)
            db.add(role)
            db.flush()
        roles_by_name[role_name] = role

    all_perm_codes = sorted({p for perms in ROLE_PERMISSIONS.values() for p in perms if p != "*"})
    perms_by_code: dict[str, Permission] = {}
    for code in all_perm_codes:
        perm = db.query(Permission).filter(Permission.code == code).first()
        if not perm:
            module = code.split(":")[0]
            perm = Permission(code=code, module=module, description=f"Access {code}")
            db.add(perm)
            db.flush()
        perms_by_code[code] = perm

    for role_name, perm_codes in ROLE_PERMISSIONS.items():
        role = roles_by_name[role_name]
        target_codes = all_perm_codes if "*" in perm_codes else perm_codes
        existing = {
            rp.permission_id
            for rp in db.query(RolePermission).filter(RolePermission.role_id == role.id).all()
        }
        for code in target_codes:
            perm = perms_by_code[code]
            if perm.id not in existing:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    if not db.query(BusinessSetting).first():
        db.add(
            BusinessSetting(
                company_name="SolarCare Pro",
                owner_name="Basavaraj Biradar",
                company_gstin=None,
                company_address=None,
                company_phone=None,
                company_email=None,
                currency_symbol="₹",
                currency_code="INR",
                timezone="Asia/Kolkata",
                date_format="DD-MM-YYYY",
                default_cleaning_rate_per_panel=1.30,
                default_working_hours_per_day=8.0,
                default_working_days_per_month=28,
                default_team_size=4,
                default_gst_rate_percent=18.0,
                invoice_prefix="SCP-INV",
            )
        )

    # Seed configurable operational shifts if none exist (Morning 05:00-10:00, Evening 17:00-22:00)
    if db.query(Shift).count() == 0:
        db.add_all(
            [
                Shift(
                    shift_code="SHIFT-M",
                    name="Morning Shift",
                    start_time="05:00",
                    end_time="10:00",
                    duration_hours=5.0,
                    break_minutes=0,
                    is_active=True,
                    sort_order=1,
                    notes="Initial morning cleaning shift (editable by Owner/Admin).",
                ),
                Shift(
                    shift_code="SHIFT-E",
                    name="Evening Shift",
                    start_time="17:00",
                    end_time="22:00",
                    duration_hours=5.0,
                    break_minutes=0,
                    is_active=True,
                    sort_order=2,
                    notes="Initial evening cleaning shift (editable by Owner/Admin).",
                ),
            ]
        )

    if db.query(MediaLibrary).count() == 0:
        default_media = [
            MediaLibrary(
                title="Commercial Ground-Mounted Solar Farm",
                media_type="image",
                placement="dashboard_banner",
                file_url="/media/solar-farm-wide.jpg",
                thumbnail_url="/media/solar-farm-wide.jpg",
                description="Commercial ground-mounted solar module array maintained by SolarCare Pro.",
                is_active=True,
                sort_order=1,
            ),
            MediaLibrary(
                title="Tractor Water-Pressure Cleaning Crew",
                media_type="image",
                placement="cleaning_intro",
                file_url="/media/tractor-cleaning-crew.jpg",
                thumbnail_url="/media/tractor-cleaning-crew.jpg",
                description="4-person commercial cleaning crew operating tractor-connected water-pressure system.",
                is_active=True,
                sort_order=2,
            ),
            MediaLibrary(
                title="Before & After Module Restoration",
                media_type="image",
                placement="equipment_intro",
                file_url="/media/clean-vs-dusty.jpg",
                thumbnail_url="/media/clean-vs-dusty.jpg",
                description="Visible output restoration comparing dusty solar modules with freshly washed modules.",
                is_active=True,
                sort_order=3,
            ),
        ]
        db.add_all(default_media)

    db.commit()
