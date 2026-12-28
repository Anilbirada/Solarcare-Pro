from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.core.rbac import (
    ROLE_ACCOUNTANT,
    ROLE_ADMIN,
    ROLE_OWNER,
    ROLE_PERMISSIONS,
    ROLE_SUPERVISOR,
    ROLE_TEAM_LEADER,
    ROLE_WORKER,
)
from app.core.security import hash_password
from app.models.assets import Equipment, FuelRecord, Tractor
from app.models.auth import BusinessSetting, Permission, Role, RolePermission, User
from app.models.customers import Contract, Customer, SolarModule, SolarPlant, SolarPlantSection
from app.models.finance import Expense, Invoice, InvoiceItem, Payment
from app.models.media import MediaLibrary, Notification
from app.models.operations import CleaningJob, DailyProduction, QualityInspection
from app.models.workforce import Attendance, Employee, Team, TeamMember

ROLE_META = {
    ROLE_OWNER: ("Owner / Super Admin", "Complete business, operational, and financial access."),
    ROLE_ADMIN: ("Administrator", "Manage customers, plants, contracts, jobs, and workforce."),
    ROLE_SUPERVISOR: ("Supervisor", "Manage teams, schedules, inspections, and daily production."),
    ROLE_TEAM_LEADER: ("Team Leader", "Manage assigned jobs, production logs, and field photos."),
    ROLE_WORKER: ("Field Worker", "View assigned responsibilities, jobs, and self attendance."),
    ROLE_ACCOUNTANT: ("Accountant", "Manage invoices, payments, expenses, and financial reports."),
}


def bootstrap_system_data(db: Session) -> None:
    """Idempotently creates roles, permissions, default settings, and initial owner user."""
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
                company_name="SolarCare Pro Services Pvt. Ltd.",
                company_gstin="27AABCS1429B1Z5",
                company_address="Solar Industrial Estate, Pune, Maharashtra 411018",
                company_phone="+91 98200 11223",
                company_email="operations@solarcarepro.in",
                currency_symbol="₹",
                currency_code="INR",
                default_cleaning_rate_per_panel=1.30,
                default_working_hours_per_day=8.0,
                default_working_days_per_month=28,
                default_team_size=4,
                default_gst_rate_percent=18.0,
                invoice_prefix="SCP-INV",
            )
        )

    # Ensure initial Owner account exists on fresh install
    if not db.query(User).filter(User.email == "owner@solarcarepro.in").first():
        db.add(
            User(
                full_name="Rajesh Deshmukh",
                email="owner@solarcarepro.in",
                phone="+91 98200 11223",
                password_hash=hash_password("SolarCare@2026"),
                role_id=roles_by_name[ROLE_OWNER].id,
                is_active=True,
            )
        )

    # Seed authorized company-owned solar media assets if media library is empty
    if db.query(MediaLibrary).count() == 0:
        default_media = [
            MediaLibrary(
                title="Commercial Ground-Mounted Solar Farm",
                media_type="image",
                placement="dashboard_banner",
                file_url="/media/solar-farm-wide.jpg",
                thumbnail_url="/media/solar-farm-wide.jpg",
                description="550W commercial ground-mounted solar module array maintained by SolarCare Pro.",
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


def seed_development_demo_data(db: Session) -> dict[str, str]:
    """Explicitly seeds clearly-labelled development data matching the 4-worker tractor model."""
    bootstrap_system_data(db)

    if db.query(Customer).count() > 0:
        return {"status": "already_seeded"}

    roles = {r.name: r for r in db.query(Role).all()}
    today = date.today()

    # Additional role accounts for development/testing RBAC
    demo_users = [
        ("Anita Kulkarni", "admin@solarcarepro.in", "+91 98200 11224", ROLE_ADMIN),
        ("Suresh Patil", "supervisor@solarcarepro.in", "+91 98200 11225", ROLE_SUPERVISOR),
        ("Vikram Jadhav", "leader@solarcarepro.in", "+91 98200 11226", ROLE_TEAM_LEADER),
        ("Ramesh Shinde", "worker@solarcarepro.in", "+91 98200 11227", ROLE_WORKER),
        ("Priya Mehta", "accountant@solarcarepro.in", "+91 98200 11228", ROLE_ACCOUNTANT),
    ]
    created_users: dict[str, User] = {}
    for name, email, phone, rname in demo_users:
        u = db.query(User).filter(User.email == email).first()
        if not u:
            u = User(
                full_name=name,
                email=email,
                phone=phone,
                password_hash=hash_password("SolarCare@2026"),
                role_id=roles[rname].id,
                is_active=True,
            )
            db.add(u)
            db.flush()
        created_users[rname] = u

    # Tractor & Equipment (actual business model)
    tractor = Tractor(
        registration_number="MH-12-TR-4590",
        model="Mahindra 575 DI XP Plus (Water-Pressure Rig)",
        purchase_date=today - timedelta(days=180),
        fuel_type="diesel",
        total_running_hours=342.5,
        next_service_due_date=today + timedelta(days=25),
        insurance_expiry_date=today + timedelta(days=185),
        status="available",
        notes="Primary tractor fitted with 2000L water tank & high-pressure pump.",
    )
    db.add(tractor)
    db.flush()

    equipment_items = [
        Equipment(equipment_code="EQP-001", name="High-Pressure Water Pump (150 Bar)", category="water_pressure_pump", tractor_id=tractor.id, quantity=1, condition="good", purchase_cost=28500),
        Equipment(equipment_code="EQP-002", name="Heavy-Duty Pressure Hoses (50m)", category="hose", tractor_id=tractor.id, quantity=2, condition="good", purchase_cost=9600),
        Equipment(equipment_code="EQP-003", name="Fan-Nozzle Water Sprayer Lance", category="sprayer", tractor_id=tractor.id, quantity=2, condition="good", purchase_cost=5400),
        Equipment(equipment_code="EQP-004", name="Soft Nylon Telescopic Solar Brushes", category="solar_brush", tractor_id=tractor.id, quantity=4, condition="good", purchase_cost=12800),
        Equipment(equipment_code="EQP-005", name="Silicone Rubber Solar Wipers", category="wiper", tractor_id=tractor.id, quantity=4, condition="good", purchase_cost=6200),
        Equipment(equipment_code="EQP-006", name="Microfiber Soft Final-Cleaning Kit", category="soft_cleaning", tractor_id=tractor.id, quantity=6, condition="good", purchase_cost=4500),
    ]
    db.add_all(equipment_items)

    # 4-person cleaning team (actual responsibilities)
    workers = [
        Employee(
            employee_code="EMP-001",
            user_id=created_users[ROLE_TEAM_LEADER].id,
            full_name="Vikram Jadhav",
            mobile_number="+91 98200 11226",
            joining_date=today - timedelta(days=200),
            monthly_salary=18000,
            responsibility_role="water_pressure_operator",
            emergency_contact_name="Sunita Jadhav",
            emergency_contact_phone="+91 98200 22001",
        ),
        Employee(
            employee_code="EMP-002",
            user_id=created_users[ROLE_WORKER].id,
            full_name="Ramesh Shinde",
            mobile_number="+91 98200 11227",
            joining_date=today - timedelta(days=190),
            monthly_salary=15500,
            responsibility_role="brush_operator",
            emergency_contact_name="Meena Shinde",
            emergency_contact_phone="+91 98200 22002",
        ),
        Employee(
            employee_code="EMP-003",
            full_name="Ganesh Pawar",
            mobile_number="+91 98200 11229",
            joining_date=today - timedelta(days=185),
            monthly_salary=15000,
            responsibility_role="wiper_operator",
            emergency_contact_name="Kiran Pawar",
            emergency_contact_phone="+91 98200 22003",
        ),
        Employee(
            employee_code="EMP-004",
            full_name="Deepak Gaikwad",
            mobile_number="+91 98200 11230",
            joining_date=today - timedelta(days=180),
            monthly_salary=16000,
            responsibility_role="final_inspection_operator",
            emergency_contact_name="Asha Gaikwad",
            emergency_contact_phone="+91 98200 22004",
        ),
    ]
    db.add_all(workers)
    db.flush()

    team = Team(
        team_code="TEAM-A1",
        name="Alpha Tractor Cleaning Crew",
        leader_employee_id=workers[0].id,
        default_tractor_id=tractor.id,
        notes="Core 4-worker tractor-mounted water-pressure cleaning team.",
    )
    db.add(team)
    db.flush()

    for w in workers:
        db.add(TeamMember(team_id=team.id, employee_id=w.id, assigned_role=w.responsibility_role))
        db.add(
            Attendance(
                employee_id=w.id,
                attendance_date=today,
                status="present",
                working_hours=8.0,
                break_hours=0.5,
                overtime_hours=0,
                gps_consent=True,
                gps_lat=18.5204,
                gps_lng=73.8567,
            )
        )

    # Customer & 450 kW Solar Plant (819 x 550W modules across Blocks A-D)
    cust1 = Customer(
        customer_code="CUST-001",
        company_name="[DEV DEMO] SuryaGrid Commercial Energy Pvt. Ltd.",
        contact_person="Mahesh Kulkarni",
        mobile_number="+91 98220 44556",
        email="ops@suryagrid.example.in",
        company_address="Plot 14, MIDC Baramati, Pune, Maharashtra",
        billing_address="Plot 14, MIDC Baramati, Pune, Maharashtra",
        gstin="27AAECS9981K1Z2",
        category="commercial_solar_farm",
        payment_terms="Net 15 Days",
        notes="Development sample customer for 450 kW ground-mounted solar farm.",
    )
    db.add(cust1)
    db.flush()

    plant1 = SolarPlant(
        plant_code="PLT-001",
        customer_id=cust1.id,
        name="Baramati 450 kW Ground-Mounted Solar Farm",
        location="Baramati, Pune, Maharashtra",
        gps_lat=18.1517,
        gps_lng=74.5777,
        capacity_kw=450.0,
        total_modules=819,
        default_module_wattage=550,
        site_contact_person="Prakash More",
        site_contact_phone="+91 98220 44557",
        access_instructions="Enter via East Gate; tractor access road along Block A.",
        safety_requirements="Insulated gloves, safety boots, high-vis vests; clean before 11:30 AM or after 3:30 PM.",
        cleaning_rate_per_panel=1.30,
        cleaning_frequency="monthly",
    )
    db.add(plant1)
    db.flush()

    block_counts = [("Block A", 205), ("Block B", 205), ("Block C", 205), ("Block D", 204)]
    sections: list[SolarPlantSection] = []
    for bname, count in block_counts:
        sec = SolarPlantSection(
            solar_plant_id=plant1.id,
            name=bname,
            module_count=count,
            module_wattage=550,
            last_cleaned_date=today - timedelta(days=2),
        )
        db.add(sec)
        db.flush()
        sections.append(sec)
        db.add(
            SolarModule(
                solar_plant_id=plant1.id,
                section_id=sec.id,
                manufacturer="Waaree Energies",
                model_number="Bi-55-550",
                wattage=550,
                quantity=count,
                verified_at_site=True,
                verified_date=today - timedelta(days=30),
            )
        )

    contract1 = Contract(
        contract_code="CNT-2026-001",
        customer_id=cust1.id,
        solar_plant_id=plant1.id,
        contract_type="annual_amc",
        start_date=today - timedelta(days=30),
        expiry_date=today + timedelta(days=335),
        cleaning_frequency="monthly",
        contract_price=25552.80,
        rate_per_panel=1.30,
        fixed_service_charge=0,
        additional_charges=0,
        gst_percent=18.0,
        payment_terms="Net 15 Days",
        status="active",
        notes="Monthly two-cycle cleaning contract at ₹1.30/panel.",
    )
    db.add(contract1)
    db.flush()

    # Completed & invoiced job (Block A + B) + Today's active job (Block C) + Scheduled job (Block D)
    job_done = CleaningJob(
        job_code="JOB-2026-001",
        customer_id=cust1.id,
        solar_plant_id=plant1.id,
        section_id=sections[0].id,
        contract_id=contract1.id,
        team_id=team.id,
        tractor_id=tractor.id,
        scheduled_date=today - timedelta(days=2),
        planned_panels=800,
        applicable_rate=1.30,
        status="invoiced",
        instructions="Full cycle wash for Blocks A–D sample batch.",
    )
    db.add(job_done)
    db.flush()

    db.add(
        DailyProduction(
            job_id=job_done.id,
            customer_id=cust1.id,
            solar_plant_id=plant1.id,
            section_id=sections[0].id,
            team_id=team.id,
            tractor_id=tractor.id,
            production_date=today - timedelta(days=2),
            start_time="07:00",
            end_time="15:00",
            actual_working_hours=8.0,
            planned_panels=800,
            panels_cleaned=800,
            panels_inspected=800,
            accepted_panels=800,
            rejected_panels=0,
            reclean_panels=0,
            water_consumption_liters=1850,
            downtime_minutes=15,
            productivity_panels_per_hour=100.0,
            estimated_revenue=1040.0,
            worker_remarks="Smooth tractor pressure wash; zero damaged modules.",
        )
    )
    db.add(
        QualityInspection(
            job_id=job_done.id,
            inspector_name="Suresh Patil",
            inspection_date=today - timedelta(days=2),
            all_panels_cleaned=True,
            dirt_removed=True,
            no_panel_damage=True,
            soft_cleaning_completed=True,
            photos_uploaded=True,
            inspection_completed=True,
            supervisor_approved=True,
            accepted_panels=800,
            rejected_panels=0,
            reclean_required=False,
            remarks="All 800 modules verified spotless.",
        )
    )

    job_today = CleaningJob(
        job_code="JOB-2026-002",
        customer_id=cust1.id,
        solar_plant_id=plant1.id,
        section_id=sections[2].id,
        contract_id=contract1.id,
        team_id=team.id,
        tractor_id=tractor.id,
        scheduled_date=today,
        planned_panels=205,
        applicable_rate=1.30,
        status="approved",
        instructions="Clean Block C thoroughly; check bird droppings on row 4.",
    )
    db.add(job_today)
    db.flush()

    db.add(
        DailyProduction(
            job_id=job_today.id,
            customer_id=cust1.id,
            solar_plant_id=plant1.id,
            section_id=sections[2].id,
            team_id=team.id,
            tractor_id=tractor.id,
            production_date=today,
            start_time="07:30",
            end_time="11:30",
            actual_working_hours=4.0,
            planned_panels=205,
            panels_cleaned=205,
            panels_inspected=205,
            accepted_panels=205,
            rejected_panels=0,
            reclean_panels=0,
            water_consumption_liters=520,
            downtime_minutes=0,
            productivity_panels_per_hour=51.25,
            estimated_revenue=266.50,
            worker_remarks="Block C completed ahead of midday heat.",
        )
    )
    db.add(
        QualityInspection(
            job_id=job_today.id,
            inspector_name="Suresh Patil",
            inspection_date=today,
            all_panels_cleaned=True,
            dirt_removed=True,
            no_panel_damage=True,
            soft_cleaning_completed=True,
            photos_uploaded=True,
            inspection_completed=True,
            supervisor_approved=True,
            accepted_panels=205,
            rejected_panels=0,
            reclean_required=False,
            remarks="Ready for invoicing.",
        )
    )

    job_upcoming = CleaningJob(
        job_code="JOB-2026-003",
        customer_id=cust1.id,
        solar_plant_id=plant1.id,
        section_id=sections[3].id,
        contract_id=contract1.id,
        team_id=team.id,
        tractor_id=tractor.id,
        scheduled_date=today + timedelta(days=2),
        planned_panels=204,
        applicable_rate=1.30,
        status="assigned",
        instructions="Scheduled Block D wash.",
    )
    db.add(job_upcoming)

    # Invoice & Partial Payment (800 x ₹1.30 = ₹1,040 + 18% GST = ₹1,227.20)
    inv = Invoice(
        invoice_number="SCP-INV-2026-0001",
        customer_id=cust1.id,
        solar_plant_id=plant1.id,
        contract_id=contract1.id,
        billing_cycle="job",
        invoice_date=today - timedelta(days=1),
        due_date=today + timedelta(days=14),
        subtotal=1040.00,
        additional_charges=0,
        discount_amount=0,
        gst_percent=18.0,
        cgst_amount=93.60,
        sgst_amount=93.60,
        igst_amount=0,
        tax_amount=187.20,
        total_amount=1227.20,
        amount_paid=800.00,
        balance_due=427.20,
        status="partial",
        notes="Cleaning invoice for JOB-2026-001 (800 approved modules @ ₹1.30).",
    )
    db.add(inv)
    db.flush()

    db.add(
        InvoiceItem(
            invoice_id=inv.id,
            job_id=job_done.id,
            description="Solar Panel Cleaning - JOB-2026-001 (Baramati 450 kW)",
            approved_panels=800,
            unit_rate=1.30,
            line_total=1040.00,
        )
    )
    db.add(
        Payment(
            receipt_number="RCP-2026-0001",
            invoice_id=inv.id,
            customer_id=cust1.id,
            payment_date=today,
            amount=800.00,
            payment_method="upi",
            reference_number="UPI-459012389",
            notes="Partial advance payment received.",
        )
    )

    # Fuel & Operating Expenses
    db.add(
        FuelRecord(
            tractor_id=tractor.id,
            record_date=today - timedelta(days=2),
            running_hours=6.5,
            diesel_liters=18.0,
            cost_amount=1656.0,
            odometer_or_hour_meter=342.5,
            remarks="Full tank before Baramati 450 kW run.",
        )
    )
    db.add_all(
        [
            Expense(
                expense_date=today - timedelta(days=2),
                category="tractor_diesel",
                description="Diesel refill for Mahindra 575 DI (18L)",
                amount=1656.0,
                vendor_name="HPCL Baramati Fuel Station",
                payment_method="upi",
                tractor_id=tractor.id,
                solar_plant_id=plant1.id,
            ),
            Expense(
                expense_date=today - timedelta(days=1),
                category="water_expenses",
                description="Borewell tanker water refill (4000L)",
                amount=600.0,
                vendor_name="Local Water Supply",
                payment_method="cash",
                solar_plant_id=plant1.id,
            ),
        ]
    )

    db.add(
        Notification(
            title="Welcome to SolarCare Pro",
            message="Development demo dataset loaded: Baramati 450 kW Solar Plant (819 modules) & Alpha 4-Worker Tractor Crew.",
            category="system",
        )
    )

    db.commit()
    return {"status": "seeded"}
