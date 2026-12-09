from datetime import date, timedelta
from fastapi.testclient import TestClient

# NOTE: the isolated test database, DEMO_MODE and the shared `client` fixture live in conftest.py.


def _get_token(client: TestClient, email: str, password: str) -> str:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_health_check(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


def test_auth_and_rbac(client: TestClient):
    # Invalid login
    bad = client.post("/api/v1/auth/login", json={"email": "admin@medsupply.ai", "password": "wrong"})
    assert bad.status_code == 401

    # Admin token
    admin_tok = _get_token(client, "admin@medsupply.ai", "Admin@2026")
    # Staff token
    staff_tok = _get_token(client, "staff@medsupply.ai", "Staff@2026")

    # Staff cannot list all users (admin only)
    users_res = client.get("/api/v1/settings/users", headers={"Authorization": f"Bearer {staff_tok}"})
    assert users_res.status_code == 403

    # Admin can list users
    admin_users = client.get("/api/v1/settings/users", headers={"Authorization": f"Bearer {admin_tok}"})
    assert admin_users.status_code == 200
    assert len(admin_users.json()) >= 3


def test_dashboard_and_demo_scenario(client: TestClient):
    tok = _get_token(client, "manager@medsupply.ai", "Manager@2026")
    res = client.get("/api/v1/dashboard/overview", headers={"Authorization": f"Bearer {tok}"})
    assert res.status_code == 200
    data = res.json()
    assert data["kpis"]["total_facilities"] == 5
    assert data["kpis"]["total_medicines_tracked"] == 10
    assert data["kpis"]["medicines_at_risk"] >= 1
    assert len(data["facility_markers"]) == 5


def test_expiry_never_recommends_expired_for_redistribution(client: TestClient):
    tok = _get_token(client, "manager@medsupply.ai", "Manager@2026")
    exp_res = client.get("/api/v1/intelligence/expiry", headers={"Authorization": f"Bearer {tok}"})
    assert exp_res.status_code == 200
    expired_items = [e for e in exp_res.json() if e["expiry_category"] == "Already Expired"]
    assert len(expired_items) >= 1
    assert "Never Distribute" in expired_items[0]["recommended_action"]

    # Ensure no redistribution proposal uses an expired batch
    red_res = client.get("/api/v1/intelligence/redistribution", headers={"Authorization": f"Bearer {tok}"})
    assert red_res.status_code == 200
    today_iso = date.today().isoformat()
    for prop in red_res.json():
        if prop["batch_expiry_date"]:
            assert prop["batch_expiry_date"] > today_iso


def test_inventory_crud_and_negative_validation(client: TestClient):
    tok = _get_token(client, "manager@medsupply.ai", "Manager@2026")
    headers = {"Authorization": f"Bearer {tok}"}

    # Reject negative stock
    neg_res = client.post(
        "/api/v1/inventory/batches",
        headers=headers,
        json={
            "facility_id": 1,
            "medicine_id": 1,
            "batch_number": "NEG-01",
            "available_quantity": -5,
            "minimum_stock_threshold": 10,
            "average_daily_consumption": 1.0,
            "manufacturing_date": (date.today() - timedelta(days=30)).isoformat(),
            "expiry_date": (date.today() + timedelta(days=180)).isoformat(),
        },
    )
    assert neg_res.status_code == 422

    # Reject expiry <= manufacturing date
    bad_dates = client.post(
        "/api/v1/inventory/batches",
        headers=headers,
        json={
            "facility_id": 1,
            "medicine_id": 1,
            "batch_number": "BAD-DATE",
            "available_quantity": 20,
            "minimum_stock_threshold": 10,
            "average_daily_consumption": 1.0,
            "manufacturing_date": date.today().isoformat(),
            "expiry_date": (date.today() - timedelta(days=1)).isoformat(),
        },
    )
    assert bad_dates.status_code == 400

    # Create valid batch & verify stock adjustment + delete
    create_res = client.post(
        "/api/v1/inventory/batches",
        headers=headers,
        json={
            "facility_id": 1,
            "medicine_id": 5,
            "batch_number": "TEST-BATCH-99",
            "available_quantity": 50,
            "minimum_stock_threshold": 15,
            "average_daily_consumption": 2.0,
            "manufacturing_date": (date.today() - timedelta(days=30)).isoformat(),
            "expiry_date": (date.today() + timedelta(days=200)).isoformat(),
        },
    )
    assert create_res.status_code == 201
    batch_id = create_res.json()["id"]

    adj_res = client.patch(
        f"/api/v1/inventory/batches/{batch_id}/stock",
        headers=headers,
        json={"new_quantity": 75, "notes": "Test replenishment"},
    )
    assert adj_res.status_code == 200
    assert adj_res.json()["available_quantity"] == 75

    del_res = client.delete(f"/api/v1/inventory/batches/{batch_id}", headers=headers)
    assert del_res.status_code == 200


def test_ai_deterministic_fallback_and_reports_csv(client: TestClient):
    tok = _get_token(client, "manager@medsupply.ai", "Manager@2026")
    headers = {"Authorization": f"Bearer {tok}"}

    ai_res = client.post(
        "/api/v1/intelligence/ai/query",
        headers=headers,
        json={"question": "Why is Medicine X at risk of stockout?"},
    )
    assert ai_res.status_code == 200
    ai_data = ai_res.json()
    assert ai_data["problem_identified"]
    assert len(ai_data["relevant_evidence"]) >= 1
    assert ai_data["suggested_action"]

    csv_res = client.get("/api/v1/reports/export/stockout", headers=headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
