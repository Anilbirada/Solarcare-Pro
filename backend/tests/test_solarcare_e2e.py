from datetime import date, timedelta


def _login(client, email: str, password: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def test_health_and_auth_lifecycle(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"

    # Owner login
    owner = _login(client, "owner@solarcarepro.in", "SolarCare@2026")
    assert owner["user"]["role_name"] == "owner"

    # Refresh token flow
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": owner["refresh_token"]})
    assert ref.status_code == 200
    new_tokens = ref.json()

    # Register worker & verify RBAC blocks financial data
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Field Worker Test",
            "email": "fieldworker@solarcarepro.in",
            "phone": "+91 90000 00001",
            "password": "WorkerPassword@123",
            "role_name": "worker",
        },
    )
    assert reg.status_code == 201
    worker_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Worker cannot access invoices or expenses
    assert client.get("/api/v1/finance/invoices", headers=worker_headers).status_code == 403
    assert client.get("/api/v1/finance/expenses", headers=worker_headers).status_code == 403

    # Worker dashboard hides financial section
    dash = client.get("/api/v1/dashboard/summary", headers=worker_headers)
    assert dash.status_code == 200
    assert dash.json()["financials"] is None

    # Logout owner
    lo = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert lo.status_code == 200


def test_full_business_lifecycle_and_financial_accuracy(client):
    owner = _login(client, "owner@solarcarepro.in", "SolarCare@2026")
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    today = date.today()

    # 1. Configurable business settings
    st = client.put(
        "/api/v1/settings",
        json={"default_cleaning_rate_per_panel": 1.30, "default_working_hours_per_day": 8.0, "default_working_days_per_month": 28},
        headers=headers,
    )
    assert st.status_code == 200
    assert st.json()["default_cleaning_rate_per_panel"] == 1.3

    # 2. Create customer
    cust = client.post(
        "/api/v1/customers",
        json={
            "company_name": "Deccan Solar Park LLP",
            "contact_person": "A. Deshpande",
            "mobile_number": "+91 98230 10001",
            "email": "ops@deccansolar.in",
            "gstin": "27AABCD1234E1Z1",
            "payment_terms": "Net 15 Days",
        },
        headers=headers,
    )
    assert cust.status_code == 201, cust.text
    customer_id = cust.json()["id"]

    # 3. Create 450 kW Solar Plant with Blocks A-D (819 x 550W modules)
    plant = client.post(
        "/api/v1/plants",
        json={
            "customer_id": customer_id,
            "name": "Satara 450 kW Commercial Solar Plant",
            "location": "Satara, Maharashtra",
            "capacity_kw": 450,
            "total_modules": 819,
            "default_module_wattage": 550,
            "cleaning_rate_per_panel": 1.30,
            "sections": [
                {"name": "Block A", "module_count": 205, "module_wattage": 550},
                {"name": "Block B", "module_count": 205, "module_wattage": 550},
                {"name": "Block C", "module_count": 205, "module_wattage": 550},
                {"name": "Block D", "module_count": 204, "module_wattage": 550},
            ],
        },
        headers=headers,
    )
    assert plant.status_code == 201, plant.text
    plant_id = plant.json()["id"]
    section_a_id = plant.json()["sections"][0]["id"]
    section_b_id = plant.json()["sections"][1]["id"]

    # 4. Create Contract
    contract = client.post(
        "/api/v1/contracts",
        json={
            "customer_id": customer_id,
            "solar_plant_id": plant_id,
            "contract_type": "monthly",
            "start_date": today.isoformat(),
            "expiry_date": (today + timedelta(days=365)).isoformat(),
            "cleaning_frequency": "monthly",
            "rate_per_panel": 1.30,
            "gst_percent": 18.0,
        },
        headers=headers,
    )
    assert contract.status_code == 201
    contract_id = contract.json()["id"]

    # 5. Register 4 workers, Team & Tractor
    roles_4 = ["water_pressure_operator", "brush_operator", "wiper_operator", "final_inspection_operator"]
    emp_ids = []
    for i, rname in enumerate(roles_4, start=1):
        e = client.post(
            "/api/v1/workforce/employees",
            json={
                "full_name": f"Crew Member {i}",
                "mobile_number": f"+91 98111 0000{i}",
                "joining_date": today.isoformat(),
                "monthly_salary": 16000,
                "responsibility_role": rname,
            },
            headers=headers,
        )
        assert e.status_code == 201
        emp_ids.append(e.json()["id"])

    tractor = client.post(
        "/api/v1/assets/tractors",
        json={"registration_number": "MH-11-TR-8899", "model": "Mahindra 575 DI"},
        headers=headers,
    )
    assert tractor.status_code == 201
    tractor_id = tractor.json()["id"]

    team = client.post(
        "/api/v1/workforce/teams",
        json={
            "name": "Solar Crew One",
            "leader_employee_id": emp_ids[0],
            "default_tractor_id": tractor_id,
            "members": [{"employee_id": eid, "assigned_role": r} for eid, r in zip(emp_ids, roles_4)],
        },
        headers=headers,
    )
    assert team.status_code == 201
    team_id = team.json()["id"]

    # 6. Schedule Cleaning Job & verify duplicate / team conflict guards
    job = client.post(
        "/api/v1/jobs",
        json={
            "customer_id": customer_id,
            "solar_plant_id": plant_id,
            "section_id": section_a_id,
            "contract_id": contract_id,
            "team_id": team_id,
            "tractor_id": tractor_id,
            "scheduled_date": today.isoformat(),
            "planned_panels": 800,
            "applicable_rate": 1.30,
        },
        headers=headers,
    )
    assert job.status_code == 201, job.text
    job_id = job.json()["id"]

    # Duplicate job on same plant + section + date must fail (409)
    dup_job = client.post(
        "/api/v1/jobs",
        json={
            "customer_id": customer_id,
            "solar_plant_id": plant_id,
            "section_id": section_a_id,
            "scheduled_date": today.isoformat(),
            "planned_panels": 800,
        },
        headers=headers,
    )
    assert dup_job.status_code == 409

    # Conflicting team on different section same date must fail (409)
    conflict_job = client.post(
        "/api/v1/jobs",
        json={
            "customer_id": customer_id,
            "solar_plant_id": plant_id,
            "section_id": section_b_id,
            "team_id": team_id,
            "scheduled_date": today.isoformat(),
            "planned_panels": 205,
        },
        headers=headers,
    )
    assert conflict_job.status_code == 409

    # 7. Attempt invoicing BEFORE QC approval -> MUST FAIL (400)
    bad_inv = client.post(
        "/api/v1/finance/invoices/generate",
        json={
            "customer_id": customer_id,
            "job_ids": [job_id],
            "invoice_date": today.isoformat(),
            "due_date": (today + timedelta(days=15)).isoformat(),
        },
        headers=headers,
    )
    assert bad_inv.status_code == 400

    # 8. Record Daily Production (800 modules in 8 hours = 100 panels/hr, ₹1,040)
    prod = client.post(
        "/api/v1/production",
        json={
            "job_id": job_id,
            "production_date": today.isoformat(),
            "actual_working_hours": 8.0,
            "panels_cleaned": 800,
            "panels_inspected": 800,
            "accepted_panels": 800,
            "rejected_panels": 0,
            "water_consumption_liters": 1800,
        },
        headers=headers,
    )
    assert prod.status_code == 201, prod.text
    assert prod.json()["productivity_panels_per_hour"] == 100.0
    assert prod.json()["estimated_revenue"] == 1040.0

    # 9. Complete Quality Inspection & Supervisor Approval
    qc = client.post(
        "/api/v1/quality",
        json={
            "job_id": job_id,
            "inspector_name": "Supervisor Suresh",
            "inspection_date": today.isoformat(),
            "all_panels_cleaned": True,
            "dirt_removed": True,
            "no_panel_damage": True,
            "soft_cleaning_completed": True,
            "photos_uploaded": True,
            "inspection_completed": True,
            "supervisor_approved": True,
            "accepted_panels": 800,
            "rejected_panels": 0,
        },
        headers=headers,
    )
    assert qc.status_code == 201

    # 10. Generate Invoice (800 x ₹1.30 = ₹1,040 + 18% GST ₹187.20 = ₹1,227.20)
    inv = client.post(
        "/api/v1/finance/invoices/generate",
        json={
            "customer_id": customer_id,
            "job_ids": [job_id],
            "invoice_date": today.isoformat(),
            "due_date": (today + timedelta(days=15)).isoformat(),
            "gst_percent": 18.0,
        },
        headers=headers,
    )
    assert inv.status_code == 201, inv.text
    inv_data = inv.json()
    assert inv_data["subtotal"] == 1040.0
    assert inv_data["tax_amount"] == 187.2
    assert inv_data["total_amount"] == 1227.2
    invoice_id = inv_data["id"]

    # Download Invoice PDF
    pdf = client.get(f"/api/v1/finance/invoices/{invoice_id}/pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content[:4] == b"%PDF"

    # 11. Record partial payment of ₹500 -> balance should be ₹727.20
    pay = client.post(
        "/api/v1/finance/payments",
        json={
            "invoice_id": invoice_id,
            "payment_date": today.isoformat(),
            "amount": 500.0,
            "payment_method": "upi",
            "reference_number": "UPI-TEST-001",
        },
        headers=headers,
    )
    assert pay.status_code == 201
    assert pay.json()["invoice_status"] == "partial"
    assert pay.json()["remaining_balance"] == 727.2

    # 12. Record expense & verify accounting P&L distinction
    exp = client.post(
        "/api/v1/finance/expenses",
        json={
            "expense_date": today.isoformat(),
            "category": "tractor_diesel",
            "description": "Diesel for cleaning run",
            "amount": 400.0,
            "tractor_id": tractor_id,
        },
        headers=headers,
    )
    assert exp.status_code == 201

    acct = client.get("/api/v1/finance/accounting-summary", headers=headers)
    assert acct.status_code == 200
    assert acct.json()["recognized_revenue"] == 1227.2
    assert acct.json()["cash_received"] == 500.0
    assert acct.json()["outstanding_receivables"] == 727.2
    assert acct.json()["operating_expenses"] == 400.0
    assert acct.json()["net_operating_profit"] == 827.2

    # 13. Export PDF & Excel reports
    r_pdf = client.get("/api/v1/reports/export/pdf?period=monthly", headers=headers)
    assert r_pdf.status_code == 200 and r_pdf.content[:4] == b"%PDF"
    r_xls = client.get("/api/v1/reports/export/excel?period=monthly", headers=headers)
    assert r_xls.status_code == 200 and len(r_xls.content) > 500

    # 14. Offline Sync Batch & Idempotency deduplication
    batch_payload = {
        "operations": [
            {
                "operation_id": "offline-att-001",
                "entity_type": "attendance",
                "payload": {
                    "employee_id": emp_ids[0],
                    "attendance_date": today.isoformat(),
                    "status": "present",
                    "working_hours": 8.0,
                    "gps_consent": True,
                    "gps_lat": 17.6805,
                    "gps_lng": 74.0183,
                },
            }
        ]
    }
    s1 = client.post("/api/v1/sync/batch", json=batch_payload, headers=headers)
    assert s1.status_code == 200
    assert s1.json()["results"][0]["status"] == "synced"

    # Sending same operation_id again must be deduplicated safely
    s2 = client.post("/api/v1/sync/batch", json=batch_payload, headers=headers)
    assert s2.status_code == 200
    assert s2.json()["results"][0]["status"] == "duplicate_skipped"
