from datetime import date


def test_mobile_number_login_normalization_duplicate_guard_and_employee_isolation(client):
    # Setup owner if isolated test DB
    st = client.get("/api/v1/auth/setup-status").json()
    if st["needs_owner_setup"]:
        r = client.post(
            "/api/v1/auth/owner-setup",
            json={
                "full_name": "Basavaraj Biradar",
                "email": "basavaraj.mob@solarcarepro.in",
                "phone": "+91 98765 00001",
                "password": "OwnerPassword@2026",
                "confirm_password": "OwnerPassword@2026",
            },
        )
        assert r.status_code == 201
        owner_token = r.json()["access_token"]
    else:
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "basavaraj.test@solarcarepro.in", "password": "ProdSecurePassword@2026"},
        )
        assert r.status_code == 200
        owner_token = r.json()["access_token"]
    hdr = {"Authorization": f"Bearer {owner_token}"}
    today = date.today()

    # Admin creates Employee Anil with Mobile Number + Password in ONE step (using +91 formatting)
    emp1 = client.post(
        "/api/v1/workforce/employees",
        json={
            "full_name": "Anil Kumar",
            "mobile_number": "+91 98765 43210",
            "joining_date": today.isoformat(),
            "responsibility_role": "water_pressure_operator",
            "salary_type": "per_shift",
            "salary_rate": 500,
            "login_password": "AnilPassword@123",
            "login_role": "worker",
        },
        headers=hdr,
    )
    assert emp1.status_code == 201, emp1.text
    emp1_id = emp1.json()["id"]

    # Duplicate normalized mobile number MUST be rejected (409)
    dup = client.post(
        "/api/v1/workforce/employees",
        json={
            "full_name": "Duplicate Person",
            "mobile_number": "09876543210",
            "joining_date": today.isoformat(),
            "responsibility_role": "brush_operator",
            "salary_type": "per_shift",
            "salary_rate": 500,
        },
        headers=hdr,
    )
    assert dup.status_code == 409

    # Anil logs in using plain 10-digit mobile number (no email required!)
    login_10 = client.post("/api/v1/auth/login", json={"mobile_number": "9876543210", "password": "AnilPassword@123"})
    assert login_10.status_code == 200, login_10.text
    assert login_10.json()["user"]["role_name"] == "worker"
    assert login_10.json()["user"]["employee_id"] == emp1_id

    # Anil ALSO logs in using +91 formatted mobile number
    login_91 = client.post("/api/v1/auth/login", json={"mobile_number": "+91 98765 43210", "password": "AnilPassword@123"})
    assert login_91.status_code == 200
    emp_hdr = {"Authorization": f"Bearer {login_91.json()['access_token']}"}

    # Wrong password returns generic non-leaking message
    bad_pw = client.post("/api/v1/auth/login", json={"mobile_number": "9876543210", "password": "WrongPassword"})
    assert bad_pw.status_code == 401
    assert "Invalid mobile number or password" in bad_pw.json()["detail"]

    # Forgot password returns generic non-leaking message for unknown mobile
    fp = client.post("/api/v1/auth/forgot-password", json={"mobile_number": "9999999999"})
    assert fp.status_code == 200

    # Anil views his own Employee Dashboard (no foreign data)
    me_dash = client.get("/api/v1/workforce/me/dashboard", headers=emp_hdr)
    assert me_dash.status_code == 200
    assert me_dash.json()["profile"]["employee"]["id"] == emp1_id

    # Anil CANNOT publish updates or view admin release dashboard
    assert client.get("/api/v1/updates/admin/dashboard", headers=emp_hdr).status_code == 403
