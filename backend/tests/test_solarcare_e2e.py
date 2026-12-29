from datetime import date, timedelta


def _setup_owner(client) -> dict:
    # Verify fresh production DB requires first-time owner onboarding
    st = client.get("/api/v1/auth/setup-status")
    assert st.status_code == 200
    assert st.json()["needs_owner_setup"] is True
    assert st.json()["owner_name"] == "Basavaraj Biradar"

    # Complete one-time owner onboarding for Basavaraj Biradar (isolated test DB only)
    res = client.post(
        "/api/v1/auth/owner-setup",
        json={
            "full_name": "Basavaraj Biradar",
            "email": "basavaraj.test@solarcarepro.in",
            "phone": "+91 90000 11111",
            "password": "ProdSecurePassword@2026",
            "confirm_password": "ProdSecurePassword@2026",
            "company_address": "Karnataka, India",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_1_and_7_owner_onboarding_auth_rbac_and_security(client):
    # Health check
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"

    # Unauthenticated access blocked
    assert client.get("/api/v1/customers").status_code == 401
    assert client.post(
        "/api/v1/auth/register",
        json={"full_name": "Attacker", "email": "x@y.com", "password": "Password@123", "role_name": "owner"},
    ).status_code == 401

    # One-time owner onboarding
    owner = _setup_owner(client)
    assert owner["user"]["full_name"] == "Basavaraj Biradar"
    assert owner["user"]["role_name"] == "owner"
    owner_headers = {"Authorization": f"Bearer {owner['access_token']}"}

    # Setup status now locked (cannot hijack owner setup twice)
    assert client.get("/api/v1/auth/setup-status").json()["needs_owner_setup"] is False
    second = client.post(
        "/api/v1/auth/owner-setup",
        json={
            "full_name": "Unauthorized",
            "email": "other@solarcarepro.in",
            "phone": "+91 90000 22222",
            "password": "Password@123",
            "confirm_password": "Password@123",
        },
    )
    assert second.status_code == 403

    # Wrong password rejected
    bad = client.post(
        "/api/v1/auth/login",
        json={"email": "basavaraj.test@solarcarepro.in", "password": "WrongPassword!"},
    )
    assert bad.status_code == 401

    # Refresh token rotation
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": owner["refresh_token"]})
    assert ref.status_code == 200
    new_tokens = ref.json()

    # Owner creates a Field Worker account -> verify strict RBAC isolation
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Field Worker Test",
            "email": "worker.test@solarcarepro.in",
            "phone": "+91 90000 00001",
            "password": "WorkerPassword@123",
            "role_name": "worker",
        },
        headers=owner_headers,
    )
    assert reg.status_code == 201
    worker_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    assert client.get("/api/v1/finance/invoices", headers=worker_headers).status_code == 403
    assert client.get("/api/v1/finance/expenses", headers=worker_headers).status_code == 403
    dash = client.get("/api/v1/dashboard/summary", headers=worker_headers)
    assert dash.status_code == 200
    assert dash.json()["financials"] is None

    # Disallowed file upload extension rejected
    bad_upload = client.post(
        "/api/v1/media/photos/upload",
        data={"entity_type": "cleaning_job", "entity_id": "1", "photo_stage": "after"},
        files={"file": ("malware.exe", b"MZ12345", "application/octet-stream")},
        headers=owner_headers,
    )
    assert bad_upload.status_code == 400

    # Logout & password recovery
    lo = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_tokens["refresh_token"]},
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert lo.status_code == 200


def test_2_to_6_full_business_lifecycle_decimal_finance_and_offline_sync(client):
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "basavaraj.test@solarcarepro.in", "password": "ProdSecurePassword@2026"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    today = date.today()

    # Configurable business settings (Basavaraj Biradar, ₹1.30, 8h, 28d, Asia/Kolkata, DD-MM-YYYY)
    st = client.get("/api/v1/settings", headers=headers)
    assert st.status_code == 200
    assert st.json()["owner_name"] == "Basavaraj Biradar"
    assert st.json()["timezone"] == "Asia/Kolkata"
    assert st.json()["date_format"] == "DD-MM-YYYY"

    # Customer + 450 kW Solar Plant (Blocks A-D, 819 x 550W) + Contract
    cust = client.post(
        "/api/v1/customers",
        json={
            "company_name": "Test Commercial Solar LLP",
            "contact_person": "Site Manager",
            "mobile_number": "+91 98000 10001",
            "email": "site@testsolar.in",
            "gstin": "29AABCT1234E1Z1",
            "payment_terms": "Net 15 Days",
        },
        headers=headers,
    )
    assert cust.status_code == 201
    customer_id = cust.json()["id"]

    plant = client.post(
        "/api/v1/plants",
        json={
            "customer_id": customer_id,
            "name": "450 kW Commercial Solar Plant",
            "location": "Vijayapura, Karnataka",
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
    assert plant.status_code == 201
    plant_id = plant.json()["id"]
    section_a_id = plant.json()["sections"][0]["id"]
    section_b_id = plant.json()["sections"][1]["id"]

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

    # Register 4 workers + Tractor + Team
    roles_4 = ["water_pressure_operator", "brush_operator", "wiper_operator", "final_inspection_operator"]
    emp_ids = []
    for i, rname in enumerate(roles_4, start=1):
        e = client.post(
            "/api/v1/workforce/employees",
            json={
                "full_name": f"Operator {i}",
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
        json={"registration_number": "KA-28-TR-4590", "model": "Mahindra 575 DI"},
        headers=headers,
    )
    assert tractor.status_code == 201
    tractor_id = tractor.json()["id"]

    team = client.post(
        "/api/v1/workforce/teams",
        json={
            "name": "Primary 4-Worker Crew",
            "leader_employee_id": emp_ids[0],
            "default_tractor_id": tractor_id,
            "members": [{"employee_id": eid, "assigned_role": r} for eid, r in zip(emp_ids, roles_4)],
        },
        headers=headers,
    )
    assert team.status_code == 201
    team_id = team.json()["id"]

    # Schedule Cleaning Job + Duplicate & Team Conflict Guards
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
    assert job.status_code == 201
    job_id = job.json()["id"]

    assert (
        client.post(
            "/api/v1/jobs",
            json={
                "customer_id": customer_id,
                "solar_plant_id": plant_id,
                "section_id": section_a_id,
                "scheduled_date": today.isoformat(),
                "planned_panels": 800,
            },
            headers=headers,
        ).status_code
        == 409
    )
    assert (
        client.post(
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
        ).status_code
        == 409
    )

    # Pre-QC Invoice MUST fail (400)
    assert (
        client.post(
            "/api/v1/finance/invoices/generate",
            json={
                "customer_id": customer_id,
                "job_ids": [job_id],
                "invoice_date": today.isoformat(),
                "due_date": (today + timedelta(days=15)).isoformat(),
            },
            headers=headers,
        ).status_code
        == 400
    )

    # Daily Production + QC Approval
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
    assert prod.status_code == 201
    assert prod.json()["productivity_panels_per_hour"] == 100.0
    assert prod.json()["estimated_revenue"] == 1040.0

    qc = client.post(
        "/api/v1/quality",
        json={
            "job_id": job_id,
            "inspector_name": "Basavaraj Biradar",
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

    # Exact Decimal GST Invoice: 800 x ₹1.30 = ₹1,040.00 + 18% GST (₹187.20) = ₹1,227.20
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
    assert inv.status_code == 201
    inv_data = inv.json()
    assert inv_data["subtotal"] == 1040.0
    assert inv_data["cgst_amount"] == 93.6
    assert inv_data["sgst_amount"] == 93.6
    assert inv_data["tax_amount"] == 187.2
    assert inv_data["total_amount"] == 1227.2
    invoice_id = inv_data["id"]

    # PDF Invoice + Partial Payment + Expense + Accounting P&L
    pdf = client.get(f"/api/v1/finance/invoices/{invoice_id}/pdf", headers=headers)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"

    pay = client.post(
        "/api/v1/finance/payments",
        json={
            "invoice_id": invoice_id,
            "payment_date": today.isoformat(),
            "amount": 500.0,
            "payment_method": "upi",
            "reference_number": "UPI-001",
        },
        headers=headers,
    )
    assert pay.status_code == 201
    assert pay.json()["invoice_status"] == "partial"
    assert pay.json()["remaining_balance"] == 727.2

    assert (
        client.post(
            "/api/v1/finance/expenses",
            json={
                "expense_date": today.isoformat(),
                "category": "tractor_diesel",
                "description": "Diesel refill",
                "amount": 400.0,
                "tractor_id": tractor_id,
            },
            headers=headers,
        ).status_code
        == 201
    )

    acct = client.get("/api/v1/finance/accounting-summary", headers=headers).json()
    assert acct["recognized_revenue"] == 1227.2
    assert acct["cash_received"] == 500.0
    assert acct["outstanding_receivables"] == 727.2
    assert acct["operating_expenses"] == 400.0
    assert acct["net_operating_profit"] == 827.2

    # PDF & Excel Reports
    assert client.get("/api/v1/reports/export/pdf?period=monthly", headers=headers).content[:4] == b"%PDF"
    assert len(client.get("/api/v1/reports/export/excel?period=monthly", headers=headers).content) > 500

    # Offline Sync Idempotency
    batch = {
        "operations": [
            {
                "operation_id": "offline-att-prod-001",
                "entity_type": "attendance",
                "payload": {
                    "employee_id": emp_ids[0],
                    "attendance_date": today.isoformat(),
                    "status": "present",
                    "working_hours": 8.0,
                    "gps_consent": True,
                },
            }
        ]
    }
    assert client.post("/api/v1/sync/batch", json=batch, headers=headers).json()["results"][0]["status"] == "synced"
    assert client.post("/api/v1/sync/batch", json=batch, headers=headers).json()["results"][0]["status"] == "duplicate_skipped"
