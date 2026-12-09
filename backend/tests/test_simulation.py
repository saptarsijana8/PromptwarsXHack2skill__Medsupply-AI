"""What-if simulation: recalculation, isolation from the original dataset, and reset."""
import pytest

from helpers import ADMIN, MANAGER, STAFF, login_headers, operational_snapshot

SIM = "/api/v1/simulation"
FAC_A, FAC_B = 1, 2


def _add(client, headers, **body):
    return client.post(f"{SIM}/adjustments", headers=headers, json=body)


def _items(state, facility_id=None):
    return {
        (i["facility_id"], i["medicine_id"]): i
        for i in state["items"]
        if facility_id is None or i["facility_id"] == facility_id
    }


@pytest.fixture()
def staff(fresh_client):
    return fresh_client, login_headers(fresh_client, STAFF)


# ------------------------------------------------------------------ baseline / no changes
def test_empty_simulation_matches_original_data(staff):
    client, headers = staff
    state = client.get(SIM, headers=headers).json()

    assert state["adjustments"] == []
    assert state["original_data_modified"] is False
    assert state["simulated_summary"] == state["baseline_summary"]
    assert state["items"], "the whole network is listed"
    assert not any(i["is_simulated"] or i["changed"] for i in state["items"])
    assert all(t["change"] == "unchanged" and not t["is_simulated"] for t in state["redistribution"])


def test_baseline_matches_real_predictions(staff):
    """The comparison baseline must agree with the stored, real prediction results."""
    client, headers = staff
    state = client.get(SIM, headers=headers).json()
    real = {(p["facility_id"], p["medicine_id"]): p for p in client.get("/api/v1/intelligence/predictions", headers=headers).json()}
    for key, item in _items(state).items():
        assert item["baseline_risk"] == real[key]["risk_level"]
        assert item["baseline_stock"] == real[key]["current_stock"]
        assert item["baseline_days_remaining"] == pytest.approx(real[key]["estimated_days_remaining"], abs=0.11)


# ------------------------------------------------------------------ recalculation
def test_consumption_increase_recalculates_stockout_predictions(staff):
    client, headers = staff
    res = _add(client, headers, type="consumption_increase", facility_id=FAC_A, medicine_id=None, value=50)
    assert res.status_code == 201
    state = res.json()

    in_scope, out_scope = _items(state, FAC_A), {k: v for k, v in _items(state).items() if k[0] != FAC_A}
    assert in_scope and out_scope
    for item in in_scope.values():
        assert item["is_simulated"] and item["applied_adjustments"] == ["Demand +50%"]
        assert item["simulated_daily_demand"] == pytest.approx(item["baseline_daily_demand"] * 1.5, rel=0.03)
        assert item["simulated_days_remaining"] < item["baseline_days_remaining"]
        assert item["simulated_stock"] == item["baseline_stock"]  # stock itself is unchanged
    for item in out_scope.values():  # other facilities are unaffected
        assert not item["is_simulated"] and not item["changed"]
        assert item["simulated_days_remaining"] == item["baseline_days_remaining"]

    assert state["simulated_summary"]["at_risk_pairs"] >= state["baseline_summary"]["at_risk_pairs"]
    assert state["simulated_summary"]["at_risk_pairs"] > state["baseline_summary"]["at_risk_pairs"] or any(
        i["simulated_risk"] != i["baseline_risk"] for i in in_scope.values()
    )


def test_stock_reduction_removes_usable_stock_and_shortens_runway(staff):
    client, headers = staff
    state = _add(client, headers, type="stock_reduction", facility_id=FAC_B, medicine_id=None, value=40).json()

    reduced = [i for i in _items(state, FAC_B).values() if i["baseline_stock"] > 0]
    assert reduced
    for item in reduced:
        assert item["simulated_stock"] < item["baseline_stock"]
        assert item["simulated_stock"] >= int(item["baseline_stock"] * 0.6) - 5  # ~40% removed (per-batch floor rounding)
        assert item["simulated_days_remaining"] < item["baseline_days_remaining"]
        assert item["is_simulated"] and item["applied_adjustments"] == ["Stock -40%"]
    assert state["simulated_summary"]["total_usable_stock"] < state["baseline_summary"]["total_usable_stock"]


def test_delayed_procurement_extends_lead_time_and_escalates_risk(staff):
    client, headers = staff
    state = _add(client, headers, type="procurement_delay", facility_id=None, medicine_id=None, value=45).json()

    items = list(_items(state).values())
    for item in items:
        assert item["procurement_delay_days"] == 45
        assert item["effective_lead_time_days"] == item["procurement_lead_time_days"] + 45
        assert item["simulated_days_remaining"] == item["baseline_days_remaining"]  # delay does not change stock/demand
        assert item["simulated_risk"] in ("Critical", "High", "Moderate", "Healthy")
    escalated = [i for i in items if i["risk_escalated_by_delay"]]
    assert escalated, "a 45-day delay must push at least one healthy pair into High risk"
    assert all(i["baseline_risk"] in ("Healthy", "Moderate") and i["simulated_risk"] == "High" for i in escalated)
    assert state["simulated_summary"]["pairs_stocking_out_before_delivery"] >= state["baseline_summary"]["pairs_stocking_out_before_delivery"]
    assert state["simulated_summary"]["projected_shortfall_units"] > state["baseline_summary"]["projected_shortfall_units"]


def test_redistribution_recommendations_are_recalculated(staff):
    client, headers = staff
    base = client.get(SIM, headers=headers).json()
    state = _add(client, headers, type="consumption_increase", facility_id=None, medicine_id=None, value=120).json()

    changes = {t["change"] for t in state["redistribution"]}
    assert changes & {"new", "changed", "removed"}, "a network-wide surge must alter the redistribution plan"
    assert state["simulated_summary"]["redistribution_units"] != base["baseline_summary"]["redistribution_units"]
    for t in state["redistribution"]:
        assert t["is_simulated"] == (t["change"] != "unchanged")
        if t["change"] == "new":
            assert t["baseline_quantity"] is None and t["simulated_quantity"] > 0
        if t["change"] == "removed":
            assert t["simulated_quantity"] is None


# ------------------------------------------------------------------ original dataset is never modified
def test_running_simulation_does_not_modify_original_dataset(staff):
    client, headers = staff
    before = operational_snapshot()
    real_before = client.get("/api/v1/intelligence/predictions", headers=headers).json()

    for body in (
        {"type": "consumption_increase", "facility_id": FAC_A, "medicine_id": None, "value": 90},
        {"type": "stock_reduction", "facility_id": None, "medicine_id": None, "value": 75},
        {"type": "procurement_delay", "facility_id": FAC_B, "medicine_id": None, "value": 30},
    ):
        assert _add(client, headers, **body).status_code == 201
    client.get(SIM, headers=headers)

    assert operational_snapshot() == before, "inventory, history, predictions, proposals and orders must be unchanged"
    assert client.get("/api/v1/intelligence/predictions", headers=headers).json() == real_before
    batches = client.get("/api/v1/inventory/batches", headers=headers).json()
    assert sum(b["available_quantity"] for b in batches) > 0


# ------------------------------------------------------------------ reset + isolation
def test_reset_restores_original_values_and_clears_adjustments(staff):
    client, headers = staff
    before = operational_snapshot()
    baseline = client.get(SIM, headers=headers).json()

    _add(client, headers, type="consumption_increase", facility_id=FAC_A, medicine_id=None, value=100)
    modified = _add(client, headers, type="stock_reduction", facility_id=FAC_A, medicine_id=None, value=50).json()
    assert len(modified["adjustments"]) == 2
    assert modified["simulated_summary"] != modified["baseline_summary"]

    reset = client.post(f"{SIM}/reset", headers=headers)
    assert reset.status_code == 200
    state = reset.json()
    assert state["adjustments"] == []
    assert state["simulated_summary"] == state["baseline_summary"] == baseline["baseline_summary"]
    assert not any(i["is_simulated"] or i["changed"] for i in state["items"])
    assert client.get(SIM, headers=headers).json()["adjustments"] == []
    assert operational_snapshot() == before


def test_single_adjustment_can_be_removed(staff):
    client, headers = staff
    first = _add(client, headers, type="consumption_increase", facility_id=FAC_A, medicine_id=None, value=60).json()
    second = _add(client, headers, type="stock_reduction", facility_id=FAC_B, medicine_id=None, value=20).json()
    assert len(second["adjustments"]) == 2

    removed = client.delete(f"{SIM}/adjustments/{first['adjustments'][0]['id']}", headers=headers).json()
    assert [a["type"] for a in removed["adjustments"]] == ["stock_reduction"]
    assert client.delete(f"{SIM}/adjustments/999999", headers=headers).status_code == 404


def test_each_user_has_their_own_simulation(fresh_client):
    staff_h, manager_h = login_headers(fresh_client, STAFF), login_headers(fresh_client, MANAGER)
    adj = _add(fresh_client, staff_h, type="consumption_increase", facility_id=FAC_A, medicine_id=None, value=70).json()["adjustments"][0]

    manager_state = fresh_client.get(SIM, headers=manager_h).json()
    assert manager_state["adjustments"] == []
    assert manager_state["simulated_summary"] == manager_state["baseline_summary"]
    # another user can neither delete nor reset my scenario
    assert fresh_client.delete(f"{SIM}/adjustments/{adj['id']}", headers=manager_h).status_code == 404
    fresh_client.post(f"{SIM}/reset", headers=manager_h)
    assert len(fresh_client.get(SIM, headers=staff_h).json()["adjustments"]) == 1


# ------------------------------------------------------------------ validation / auth
@pytest.mark.parametrize(
    "body,status",
    [
        ({"type": "meteor_strike", "value": 10}, 422),
        ({"type": "consumption_increase", "value": 0}, 422),
        ({"type": "consumption_increase", "value": -5}, 422),
        ({"type": "consumption_increase", "value": 900}, 422),
        ({"type": "stock_reduction", "value": 150}, 422),
        ({"type": "procurement_delay", "value": 0.2}, 422),
        ({"type": "procurement_delay", "value": 400}, 422),
        ({"type": "stock_reduction", "value": 10, "facility_id": 9999}, 404),
        ({"type": "stock_reduction", "value": 10, "medicine_id": 9999}, 404),
    ],
)
def test_invalid_adjustments_are_rejected(staff, body, status):
    client, headers = staff
    assert client.post(f"{SIM}/adjustments", headers=headers, json=body).status_code == status
    assert client.get(SIM, headers=headers).json()["adjustments"] == []


def test_simulation_requires_authentication(fresh_client):
    assert fresh_client.get(SIM).status_code == 401
    assert fresh_client.post(f"{SIM}/reset").status_code == 401
    assert fresh_client.post(f"{SIM}/adjustments", json={"type": "stock_reduction", "value": 5}).status_code == 401
