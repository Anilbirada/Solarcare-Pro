from datetime import date, timedelta


def test_a_to_j_workforce_shifts_tables_water_qci_manager_payroll(client):
    # Ensure owner exists (create via owner-setup if running isolated)
    st = client.get("/api/v1/auth/setup-status").json()
    if st["needs_owner_setup"]:
        owner_res = client.post(
            "/api/v1/auth/owner-setup",
            json={
                "full_name": "Basavaraj Biradar",
                "email": "basavaraj.v2@solarcarepro.in",
                "phone": "+91 90000 11112",
                "password": "ProdSecurePassword@2026",
                "confirm_password": "ProdSecurePassword@2026",
            },
        )
        assert owner_res.status_code == 201, owner_res.text
        owner_token = owner_res.json()["access_token"]
    else:
        owner_token = client.post(
            "/api/v1/auth/login",
            json={"email": "basavaraj.test@solarcarepro.in", "password": "ProdSecurePassword@2026"},
        ).json()["access_token"]
    hdr = {"Authorization": f"Bearer {owner_token}"}
    today = date.today()

    # TEST A: Shift configuration (Morning 05:00-10:00, Evening 17:00-22:00 + custom shift)
    shifts = client.get("/api/v1/workforce/shifts", headers=hdr).json()
    assert len(shifts) >= 2
    morning_id = next(s["id"] for s in shifts if "Morning" in s["name"])
    evening_id = next(s["id"] for s in shifts if "Evening" in s["name"])

    upd_shift = client.put(f"/api/v1/workforce/shifts/{morning_id}", json={"end_time": "10:30"}, headers=hdr)
    assert upd_shift.status_code == 200 and upd_shift.json()["duration_hours"] == 5.5
    client.put(f"/api/v1/workforce/shifts/{morning_id}", json={"end_time": "10:00"}, headers=hdr)

    # Create Worker & Manager logins
    emp_user = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Anil Test", "email": "anil.emp@solarcarepro.in", "password": "EmpPassword@2026", "role_name": "worker"},
        headers=hdr,
    )
    assert emp_user.status_code == 201
    emp_hdr = {"Authorization": f"Bearer {emp_user.json()['access_token']}"}
    emp_user_id = emp_user.json()["user"]["id"]

    mgr_user = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Manager Test", "email": "mgr.test@solarcarepro.in", "password": "MgrPassword@2026", "role_name": "manager"},
        headers=hdr,
    )
    assert mgr_user.status_code == 201
    mgr_hdr = {"Authorization": f"Bearer {mgr_user.json()['access_token']}"}

    # Register Employee A (linked to worker login, per_shift ₹500/shift) & Employee B (fixed ₹15,000)
    emp_a = client.post(
        "/api/v1/workforce/employees",
        json={
            "full_name": "Anil Test",
            "mobile_number": "+91 98000 00001",
            "joining_date": today.isoformat(),
            "responsibility_role": "water_pressure_operator",
            "salary_type": "per_shift",
            "salary_rate": 500,
            "user_id": emp_user_id,
        },
        headers=hdr,
    )
    assert emp_a.status_code == 201, emp_a.text
    emp_a_id = emp_a.json()["id"]

    emp_b = client.post(
        "/api/v1/workforce/employees",
        json={
            "full_name": "Suresh Test",
            "mobile_number": "+91 98000 00002",
            "joining_date": today.isoformat(),
            "responsibility_role": "brush_operator",
            "salary_type": "fixed_monthly",
            "salary_rate": 15000,
        },
        headers=hdr,
    )
    assert emp_b.status_code == 201
    emp_b_id = emp_b.json()["id"]

    # TEST B: Admin-only Shift Attendance (Morning vs Evening independent, duplicate guard, employee blocked 403)
    assert (
        client.post(
            "/api/v1/workforce/attendance",
            json={"employee_id": emp_a_id, "attendance_date": today.isoformat(), "shift_id": morning_id, "status": "present"},
            headers=emp_hdr,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/workforce/attendance",
            json={"employee_id": emp_a_id, "attendance_date": today.isoformat(), "shift_id": morning_id, "status": "present"},
            headers=mgr_hdr,
        ).status_code
        == 403
    )

    assert client.post(
        "/api/v1/workforce/attendance",
        json={"employee_id": emp_a_id, "attendance_date": today.isoformat(), "shift_id": morning_id, "status": "present", "check_in_time": "05:00", "check_out_time": "10:00"},
        headers=hdr,
    ).status_code == 201
    assert client.post(
        "/api/v1/workforce/attendance",
        json={"employee_id": emp_a_id, "attendance_date": today.isoformat(), "shift_id": evening_id, "status": "absent"},
        headers=hdr,
    ).status_code == 201
    # Duplicate without correction_reason blocked (409)
    assert client.post(
        "/api/v1/workforce/attendance",
        json={"employee_id": emp_a_id, "attendance_date": today.isoformat(), "shift_id": morning_id, "status": "present"},
        headers=hdr,
    ).status_code == 409
    # Correction WITH reason succeeds & logs audit
    assert client.post(
        "/api/v1/workforce/attendance",
        json={"employee_id": emp_a_id, "attendance_date": today.isoformat(), "shift_id": evening_id, "status": "present", "correction_reason": "Supervisor verified evening attendance"},
        headers=hdr,
    ).status_code == 201

    # TEST C: Employee Profile & Advances (₹1,000 + ₹500 = ₹1,500)
    assert client.post(
        "/api/v1/workforce/advances",
        json={"employee_id": emp_a_id, "advance_date": today.isoformat(), "amount": 200, "reason": "Salary advance"},
        headers=hdr,
    ).status_code == 201
    assert client.post(
        "/api/v1/workforce/advances",
        json={"employee_id": emp_a_id, "advance_date": today.isoformat(), "amount": 100, "reason": "Personal advance"},
        headers=hdr,
    ).status_code == 201

    prof = client.get(f"/api/v1/workforce/employees/{emp_a_id}/profile", headers=emp_hdr).json()
    assert prof["employee"]["outstanding_advance"] == 300.0
    assert prof["attendance_summary"]["total_attended_shifts"] == 2
    assert prof["attendance_summary"]["morning_present"] == 1
    assert prof["attendance_summary"]["evening_present"] == 1
    # Employee cannot view another employee's profile
    assert client.get(f"/api/v1/workforce/employees/{emp_b_id}/profile", headers=emp_hdr).status_code == 403

    # TEST E: Solar Table Management & Cycles
    cust = client.post(
        "/api/v1/customers",
        json={"company_name": "V2 Solar Customer", "contact_person": "Lead", "mobile_number": "+91 99000 00001"},
        headers=hdr,
    ).json()
    plant = client.post(
        "/api/v1/plants",
        json={"customer_id": cust["id"], "name": "V2 Test Plant", "location": "Karnataka", "capacity_kw": 300, "total_modules": 220, "default_module_wattage": 550, "cleaning_rate_per_panel": 1.30},
        headers=hdr,
    ).json()
    cycle = client.post(
        "/api/v1/tables/cycles",
        json={"solar_plant_id": plant["id"], "cycle_name": "Cycle 1 - Jan 2027", "start_date": today.isoformat()},
        headers=hdr,
    ).json()
    t1 = client.post(
        "/api/v1/tables",
        json={"solar_plant_id": plant["id"], "table_number": "Table 1", "total_panels": 120, "panel_wattage": 550},
        headers=hdr,
    ).json()
    t2 = client.post(
        "/api/v1/tables",
        json={"solar_plant_id": plant["id"], "table_number": "Table 2", "total_panels": 100, "panel_wattage": 550},
        headers=hdr,
    ).json()
    # Duplicate table number rejected (409)
    assert client.post(
        "/api/v1/tables",
        json={"solar_plant_id": plant["id"], "table_number": "Table 1", "total_panels": 120},
        headers=hdr,
    ).status_code == 409

    # TEST F & G: Shift-Wise Production + Table-Wise QCI
    job = client.post(
        "/api/v1/jobs",
        json={"customer_id": cust["id"], "solar_plant_id": plant["id"], "scheduled_date": today.isoformat(), "planned_panels": 120, "applicable_rate": 1.30},
        headers=hdr,
    ).json()
    assert client.post(
        "/api/v1/production",
        json={"job_id": job["id"], "shift_id": morning_id, "table_id": t1["id"], "cleaning_cycle_id": cycle["id"], "employee_ids": [emp_a_id], "production_date": today.isoformat(), "actual_working_hours": 5.0, "panels_cleaned": 80, "accepted_panels": 80},
        headers=hdr,
    ).status_code == 201
    assert client.post(
        "/api/v1/production",
        json={"job_id": job["id"], "shift_id": evening_id, "table_id": t1["id"], "cleaning_cycle_id": cycle["id"], "employee_ids": [emp_a_id], "production_date": today.isoformat(), "actual_working_hours": 5.0, "panels_cleaned": 40, "accepted_panels": 40},
        headers=hdr,
    ).status_code == 201
    # Table-wise QCI: 80 accepted, 40 reclean -> pending = 40 (partial)
    assert client.post(
        "/api/v1/quality",
        json={"job_id": job["id"], "table_id": t1["id"], "cleaning_cycle_id": cycle["id"], "shift_id": morning_id, "inspector_name": "Basavaraj Biradar", "inspection_date": today.isoformat(), "all_panels_cleaned": True, "dirt_removed": True, "no_panel_damage": True, "soft_cleaning_completed": True, "photos_uploaded": True, "inspection_completed": True, "supervisor_approved": False, "accepted_panels": 80, "rejected_panels": 0, "reclean_panels": 40, "qci_status": "partial"},
        headers=hdr,
    ).status_code == 201
    tbls = client.get(f"/api/v1/tables?solar_plant_id={plant['id']}", headers=hdr).json()
    t1_row = next(r for r in tbls["tables"] if r["id"] == t1["id"])
    assert t1_row["cleaned_events_current_cycle"] == 120
    assert t1_row["accepted_panels_unique"] == 80
    assert t1_row["pending_panels"] == 40
    assert t1_row["cleaning_status"] == "partial"

    # TEST H: Water Tank Tracking (Morning 2 tanks + Evening 3 tanks = 5 tanks / 10,000L)
    assert client.post(
        "/api/v1/water-tanks",
        json={"record_date": today.isoformat(), "solar_plant_id": plant["id"], "shift_id": morning_id, "tanks_used": 2, "tank_capacity_liters": 2000},
        headers=hdr,
    ).status_code == 201
    assert client.post(
        "/api/v1/water-tanks",
        json={"record_date": today.isoformat(), "solar_plant_id": plant["id"], "shift_id": evening_id, "tanks_used": 3, "tank_capacity_liters": 2000},
        headers=hdr,
    ).status_code == 201
    wsum = client.get(f"/api/v1/water-tanks?record_date={today.isoformat()}", headers=hdr).json()["summary"]
    assert wsum["total_tanks"] == 5.0 and wsum["total_liters"] == 10000.0

    # TEST J: Manager Dashboard works & blocks payroll/advances
    md = client.get("/api/v1/manager/dashboard", headers=mgr_hdr)
    assert md.status_code == 200
    assert md.json()["water"]["tanks_used_today"] == 5.0
    assert client.post("/api/v1/payroll/periods/preview", json={"year": today.year, "month": today.month}, headers=mgr_hdr).status_code == 403
    assert client.post("/api/v1/workforce/advances", json={"employee_id": emp_a_id, "advance_date": today.isoformat(), "amount": 50, "reason": "Unauthorized"}, headers=mgr_hdr).status_code == 403

    # TEST I: Monthly Payroll (2 shifts x ₹500 = ₹1,000 gross - ₹300 advance = ₹700 net), approve, PDF payslip, partial payment
    prev = client.post("/api/v1/payroll/periods/preview", json={"year": today.year, "month": today.month}, headers=hdr)
    assert prev.status_code == 200, prev.text
    period_id = prev.json()["id"]
    rec_a = next(r for r in prev.json()["records"] if r["employee_id"] == emp_a_id)
    assert rec_a["gross_salary"] == 1000.0
    assert rec_a["advance_deduction"] == 300.0
    assert rec_a["net_payable"] == 700.0

    appr = client.post(f"/api/v1/payroll/periods/{period_id}/approve", headers=hdr)
    assert appr.status_code == 200 and appr.json()["status"] == "locked"

    # Double-deduction protection: advance balance is now 0!
    assert client.get(f"/api/v1/workforce/employees/{emp_a_id}/profile", headers=hdr).json()["employee"]["outstanding_advance"] == 0.0

    # PDF Payslip accessible by Owner & self Employee
    pdf_r = client.get(f"/api/v1/payroll/payslips/{rec_a['id']}/pdf", headers=emp_hdr)
    assert pdf_r.status_code == 200 and pdf_r.content[:4] == b"%PDF"

    # Partial salary payment ₹400 -> balance ₹300
    sp = client.post(
        "/api/v1/payroll/payments",
        json={"payroll_record_id": rec_a["id"], "payment_date": today.isoformat(), "amount": 400, "payment_method": "upi"},
        headers=hdr,
    )
    assert sp.status_code == 201 and sp.json()["balance_due"] == 300.0 and sp.json()["payment_status"] == "partial"

    # TEST D: Resign Employee A -> disables login, blocks future shifts, preserves history
    assert client.post(
        f"/api/v1/workforce/employees/{emp_a_id}/resign",
        json={"resignation_date": today.isoformat(), "reason": "Moved to another city"},
        headers=hdr,
    ).status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": "anil.emp@solarcarepro.in", "password": "EmpPassword@2026"}).status_code in (401, 403)
    assert client.post(
        "/api/v1/workforce/shift-assignments",
        json={"employee_id": emp_a_id, "shift_id": morning_id, "effective_from": (today + timedelta(days=1)).isoformat()},
        headers=hdr,
    ).status_code == 400
    # History still preserved for Admin
    preserved = client.get(f"/api/v1/workforce/employees/{emp_a_id}/profile", headers=hdr).json()
    assert preserved["employee"]["employment_status"] == "resigned"
    assert preserved["attendance_summary"]["total_attended_shifts"] == 2
