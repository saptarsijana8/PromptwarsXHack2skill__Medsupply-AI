"""Security / RBAC: public registration, role assignment, facility-level permissions, approvals."""
from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.models.models import InventoryBatch, RedistributionProposal, User
from helpers import ADMIN, MANAGER, STAFF, batch_payload, login_headers


def _register(client: TestClient, **overrides):
    payload = {
        "email": "new.user@hospital.org",
        "full_name": "New User",
        "password": "Secret123",
        "facility_id": 1,
    }
    payload.update(overrides)
    return client.post("/api/v1/auth/register", json=payload)


def _user_by_email(email: str):
    db = SessionLocal()
    try:
        return db.query(User).filter(User.email == email).first()
    finally:
        db.close()


# ---------------------------------------------------------------- public registration
def test_public_registration_defaults_to_facility_staff(fresh_client):
    res = _register(fresh_client)
    assert res.status_code == 201
    assert res.json()["user"]["role"] == "facility_staff"
    assert _user_by_email("new.user@hospital.org").role == "facility_staff"


def test_public_registration_explicit_facility_staff_is_allowed(fresh_client):
    res = _register(fresh_client, email="explicit.staff@hospital.org", role="facility_staff")
    assert res.status_code == 201
    assert res.json()["user"]["role"] == "facility_staff"


def test_public_registration_rejects_inventory_manager_and_admin(fresh_client):
    for i, role in enumerate(["inventory_manager", "admin", "superuser"]):
        email = f"escalate{i}@hospital.org"
        res = _register(fresh_client, email=email, role=role)
        assert res.status_code == 403, f"{role} registration must be refused"
        assert _user_by_email(email) is None, "no account may be created for a refused registration"


# ---------------------------------------------------------------- role assignment
def test_only_admin_can_assign_inventory_manager(fresh_client):
    new_user = _register(fresh_client).json()["user"]
    uid = new_user["id"]
    url = f"/api/v1/settings/users/{uid}"

    # the new user, the seeded staff user and even an inventory manager cannot grant roles
    new_headers = {"Authorization": f"Bearer {_register(fresh_client, email='x@y.org').json()['access_token']}"}
    for headers in (new_headers, login_headers(fresh_client, STAFF), login_headers(fresh_client, MANAGER)):
        assert fresh_client.patch(url, headers=headers, json={"role": "inventory_manager"}).status_code == 403
    assert _user_by_email("new.user@hospital.org").role == "facility_staff"

    res = fresh_client.patch(url, headers=login_headers(fresh_client, ADMIN), json={"role": "inventory_manager"})
    assert res.status_code == 200
    assert res.json()["role"] == "inventory_manager"
    assert _user_by_email("new.user@hospital.org").role == "inventory_manager"


def test_profile_update_cannot_escalate_role(fresh_client):
    headers = login_headers(fresh_client, STAFF)
    res = fresh_client.put("/api/v1/auth/profile", headers=headers, json={"full_name": "Priya N", "role": "admin"})
    assert res.status_code == 200
    assert res.json()["role"] == "facility_staff"
    assert _user_by_email("staff@medsupply.ai").role == "facility_staff"


def test_admin_cannot_demote_or_deactivate_self(fresh_client):
    headers = login_headers(fresh_client, ADMIN)
    me = fresh_client.get("/api/v1/auth/me", headers=headers).json()
    url = f"/api/v1/settings/users/{me['id']}"
    assert fresh_client.patch(url, headers=headers, json={"role": "facility_staff"}).status_code == 400
    assert fresh_client.patch(url, headers=headers, json={"is_active": False}).status_code == 400


def test_non_admin_cannot_change_facility_assignment(fresh_client):
    headers = login_headers(fresh_client, STAFF)  # assigned to facility 1
    assert fresh_client.put("/api/v1/auth/profile", headers=headers, json={"facility_id": 2}).status_code == 403
    assert _user_by_email("staff@medsupply.ai").facility_id == 1
    # re-submitting the current facility (what the settings form does) is fine
    assert fresh_client.put("/api/v1/auth/profile", headers=headers, json={"facility_id": 1}).status_code == 200

    admin = login_headers(fresh_client, ADMIN)
    uid = _user_by_email("staff@medsupply.ai").id
    res = fresh_client.patch(f"/api/v1/settings/users/{uid}", headers=admin, json={"facility_id": 2})
    assert res.status_code == 200 and res.json()["facility_id"] == 2


# ---------------------------------------------------------------- facility-level permissions
def _first_batch(facility_id: int) -> int:
    db = SessionLocal()
    try:
        return db.query(InventoryBatch).filter(InventoryBatch.facility_id == facility_id).first().id
    finally:
        db.close()


def _qty(batch_id: int) -> int:
    db = SessionLocal()
    try:
        return db.query(InventoryBatch).get(batch_id).available_quantity
    finally:
        db.close()


def test_staff_can_modify_own_facility_inventory(fresh_client):
    headers = login_headers(fresh_client, STAFF)  # facility 1
    own = _first_batch(1)

    assert fresh_client.patch(f"/api/v1/inventory/batches/{own}/stock", headers=headers,
                              json={"new_quantity": 77}).status_code == 200
    assert _qty(own) == 77
    assert fresh_client.put(f"/api/v1/inventory/batches/{own}", headers=headers,
                            json={"minimum_stock_threshold": 12}).status_code == 200
    created = fresh_client.post("/api/v1/inventory/batches", headers=headers, json=batch_payload(1, 5, "OWN-1"))
    assert created.status_code == 201


def test_staff_cannot_modify_other_facility_inventory(fresh_client):
    headers = login_headers(fresh_client, STAFF)  # facility 1
    other = _first_batch(2)
    before = _qty(other)

    res = fresh_client.patch(f"/api/v1/inventory/batches/{other}/stock", headers=headers, json={"new_quantity": 0})
    assert res.status_code == 403
    res = fresh_client.put(f"/api/v1/inventory/batches/{other}", headers=headers, json={"available_quantity": 1})
    assert res.status_code == 403
    res = fresh_client.post("/api/v1/inventory/batches", headers=headers, json=batch_payload(2, 5, "FOREIGN-1"))
    assert res.status_code == 403
    assert fresh_client.delete(f"/api/v1/inventory/batches/{other}", headers=headers).status_code == 403

    assert _qty(other) == before, "another facility's stock must be untouched"
    db = SessionLocal()
    try:
        assert db.query(InventoryBatch).filter(InventoryBatch.batch_number == "FOREIGN-1").count() == 0
    finally:
        db.close()


def test_staff_without_facility_cannot_modify_any_inventory(fresh_client):
    reg = _register(fresh_client, facility_id=None)
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    batch_id = _first_batch(1)
    assert fresh_client.patch(f"/api/v1/inventory/batches/{batch_id}/stock", headers=headers,
                              json={"new_quantity": 5}).status_code == 403
    assert fresh_client.post("/api/v1/inventory/batches", headers=headers,
                             json=batch_payload(1, 5, "NOFAC-1")).status_code == 403


def test_manager_and_admin_can_modify_any_facility_and_unauthenticated_cannot(fresh_client):
    other = _first_batch(3)
    for creds, qty in ((MANAGER, 41), (ADMIN, 42)):
        res = fresh_client.patch(f"/api/v1/inventory/batches/{other}/stock",
                                 headers=login_headers(fresh_client, creds), json={"new_quantity": qty})
        assert res.status_code == 200 and _qty(other) == qty
    assert fresh_client.patch(f"/api/v1/inventory/batches/{other}/stock", json={"new_quantity": 1}).status_code == 401


# ---------------------------------------------------------------- approval / rejection
def _pending_proposal_id() -> int:
    db = SessionLocal()
    try:
        return db.query(RedistributionProposal).filter(RedistributionProposal.status == "pending").first().id
    finally:
        db.close()


def test_approval_and_rejection_restricted_to_manager_and_admin(fresh_client):
    prop_id = _pending_proposal_id()
    url = f"/api/v1/intelligence/redistribution/{prop_id}/action"

    assert fresh_client.post(url, json={"action": "approve"}).status_code == 401
    staff = login_headers(fresh_client, STAFF)
    assert fresh_client.post(url, headers=staff, json={"action": "approve"}).status_code == 403
    assert fresh_client.post(url, headers=staff, json={"action": "reject"}).status_code == 403

    orders = fresh_client.get("/api/v1/intelligence/procurement", headers=staff).json()
    pending_order = next(o for o in orders if o["status"] == "pending")
    ourl = f"/api/v1/intelligence/procurement/{pending_order['id']}/action"
    assert fresh_client.post(ourl, headers=staff, json={"action": "approve"}).status_code == 403
    assert fresh_client.post(ourl, headers=staff, json={"action": "reject"}).status_code == 403

    manager = login_headers(fresh_client, MANAGER)
    assert fresh_client.post(url, headers=manager, json={"action": "approve"}).json()["status"] == "approved"
    assert fresh_client.post(ourl, headers=login_headers(fresh_client, ADMIN),
                             json={"action": "reject"}).json()["status"] == "rejected"


def test_review_workflow_rejects_invalid_transitions(fresh_client):
    prop_id = _pending_proposal_id()
    url = f"/api/v1/intelligence/redistribution/{prop_id}/action"
    manager = login_headers(fresh_client, MANAGER)

    assert fresh_client.post(url, headers=manager, json={"action": "complete"}).status_code == 409  # not approved yet
    assert fresh_client.post(url, headers=manager, json={"action": "reject"}).status_code == 200
    assert fresh_client.post(url, headers=manager, json={"action": "approve"}).status_code == 409  # final state
