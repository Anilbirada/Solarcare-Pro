def test_enterprise_update_system_type_a_b_c_rollback_and_rbac(client):
    # Ensure owner exists
    st = client.get("/api/v1/auth/setup-status").json()
    if st["needs_owner_setup"]:
        owner_res = client.post(
            "/api/v1/auth/owner-setup",
            json={
                "full_name": "Basavaraj Biradar",
                "email": "basavaraj.upd@solarcarepro.in",
                "phone": "+91 90000 11119",
                "password": "ProdSecurePassword@2026",
                "confirm_password": "ProdSecurePassword@2026",
            },
        )
        assert owner_res.status_code == 201
        owner_token = owner_res.json()["access_token"]
    else:
        owner_token = client.post(
            "/api/v1/auth/login",
            json={"email": "basavaraj.test@solarcarepro.in", "password": "ProdSecurePassword@2026"},
        ).json()["access_token"]
    hdr = {"Authorization": f"Bearer {owner_token}"}

    # Create employee & manager accounts for RBAC checks
    emp_tok = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Emp Upd", "email": "emp.upd@solarcarepro.in", "password": "EmpPassword@2026", "role_name": "worker"},
        headers=hdr,
    ).json()["access_token"]
    emp_hdr = {"Authorization": f"Bearer {emp_tok}"}

    mgr_tok = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Mgr Upd", "email": "mgr.upd@solarcarepro.in", "password": "MgrPassword@2026", "role_name": "manager"},
        headers=hdr,
    ).json()["access_token"]
    mgr_hdr = {"Authorization": f"Bearer {mgr_tok}"}

    # TEST J: Unauthorized users (worker/manager) CANNOT publish releases or view admin update dashboard
    assert client.post(
        "/api/v1/updates/admin/releases",
        json={"release_type": "ota_patch", "version_name": "2.0.0", "version_code": 2, "patch_number": 1, "release_notes": "Hack"},
        headers=emp_hdr,
    ).status_code == 403
    assert client.get("/api/v1/updates/admin/dashboard", headers=mgr_hdr).status_code == 403

    # Remote config versioning works without APK update
    rc1 = client.get("/api/v1/updates/remote-config").json()
    rc_upd = client.put("/api/v1/updates/admin/remote-config", json={"ota_auto_download": True, "feature_flags": {"payroll": True, "ota": True}}, headers=hdr)
    assert rc_upd.status_code == 200
    assert rc_upd.json()["config_version"] >= rc1["config_version"]

    # TEST A: Publish Type A OTA Patch (v2.0.0 Build 2, Patch 1)
    ota = client.post(
        "/api/v1/updates/admin/releases",
        json={"platform": "android", "channel": "production", "release_type": "ota_patch", "version_name": "2.0.0", "version_code": 2, "patch_number": 1, "release_notes": "Faster attendance screen"},
        headers=hdr,
    )
    assert ota.status_code == 201
    ota_id = ota.json()["id"]

    chk = client.get("/api/v1/updates/check?platform=android&channel=production&version_code=2&patch_number=0").json()
    assert chk["update_available"] is True
    assert chk["release_type"] == "ota_patch"
    assert chk["is_mandatory"] is False

    # Already on Patch 1 -> up_to_date
    chk_same = client.get("/api/v1/updates/check?platform=android&channel=production&version_code=2&patch_number=1").json()
    assert chk_same["update_available"] is False

    # TEST F: Pause & Rollback bad OTA patch -> device falls back cleanly!
    assert client.patch(f"/api/v1/updates/admin/releases/{ota_id}", json={"status": "paused"}, headers=hdr).json()["status"] == "paused"
    assert client.post(f"/api/v1/updates/admin/releases/{ota_id}/rollback", json={"reason": "UI glitch on small screen"}, headers=hdr).json()["status"] == "rolled_back"
    assert client.get("/api/v1/updates/check?platform=android&channel=production&version_code=2&patch_number=0").json()["update_available"] is False

    # TEST C & D: Publish Type C Mandatory Security Update (v2.1.0 Build 3)
    mand = client.post(
        "/api/v1/updates/admin/releases",
        json={"platform": "android", "channel": "production", "release_type": "mandatory_security", "version_name": "2.1.0", "version_code": 3, "patch_number": 0, "min_supported_version_code": 3, "download_url": "https://solarcare-pro.onrender.com/downloads/SolarCarePro-release.apk", "release_notes": "Critical security update"},
        headers=hdr,
    )
    assert mand.status_code == 201
    chk_mand = client.get("/api/v1/updates/check?platform=android&channel=production&version_code=2&patch_number=0").json()
    assert chk_mand["update_available"] is True
    assert chk_mand["is_mandatory"] is True
    assert chk_mand["release_type"] == "mandatory_security"

    # Device adoption reporting & Admin dashboard metrics
    assert client.post(
        "/api/v1/updates/device-report",
        json={"device_id": "test-dev-01", "platform": "android", "installed_version_name": "2.0.0", "installed_version_code": 2, "installed_patch_number": 0, "update_status": "available"},
        headers=emp_hdr,
    ).status_code == 200
    assert client.post(
        "/api/v1/updates/device-report",
        json={"device_id": "test-dev-02", "platform": "android", "installed_version_name": "2.1.0", "installed_version_code": 3, "installed_patch_number": 0, "update_status": "up_to_date"},
        headers=hdr,
    ).status_code == 200

    dash = client.get("/api/v1/updates/admin/dashboard", headers=hdr).json()
    assert dash["metrics"]["active_devices"] == 2
    assert dash["metrics"]["updated_devices"] == 1
    assert dash["metrics"]["pending_devices"] == 1
