"""Interactive what-if simulation.

How the original data stays untouched
-------------------------------------
A simulation never writes to the real database. Instead it

1. reads a snapshot of the real records (read-only),
2. loads the snapshot into a throw-away in-memory SQLite database,
3. applies the user's what-if adjustments to that copy only, and
4. re-runs the *real* stockout, redistribution and procurement engines against the copy.

The same engines are run on an un-adjusted copy to produce the baseline, so the comparison is
always apples-to-apples. The copy is discarded afterwards. The only rows persisted for a
simulation are the user's list of adjustments (``simulation_adjustments``), which is separate
from the operational dataset.
"""
from __future__ import annotations

import math
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, joinedload, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.session import Base
from app.models.models import (
    ConsumptionHistory,
    Facility,
    InventoryBatch,
    Medicine,
    PredictionResult,
    ProcurementOrder,
    RedistributionProposal,
    SimulationAdjustment,
    Supplier,
)
from app.predictions.stockout_engine import run_stockout_predictions
from app.redistribution.redistribution_engine import generate_redistribution_proposals
from app.services.procurement_service import generate_procurement_recommendations

SIM_TYPES = ("consumption_increase", "stock_reduction", "procurement_delay")
MAX_ADJUSTMENTS_PER_USER = 25

# Tables copied into the sandbox (users/notifications are intentionally NOT copied).
_COPIED_MODELS = [
    Facility,
    Supplier,
    Medicine,
    InventoryBatch,
    ConsumptionHistory,
    RedistributionProposal,
    ProcurementOrder,
]
_RISK_ORDER = {"Healthy": 0, "Moderate": 1, "High": 2, "Critical": 3}


# ---------------------------------------------------------------------------
# Snapshot + sandbox
# ---------------------------------------------------------------------------
def _snapshot(db: Session) -> Dict[type, List[dict]]:
    """Read-only copy of the operational tables as plain dictionaries."""
    snap: Dict[type, List[dict]] = {}
    for model in _COPIED_MODELS:
        cols = [c.key for c in model.__mapper__.column_attrs]
        rows = []
        for obj in db.query(model).all():
            row = {k: getattr(obj, k) for k in cols}
            if "reviewed_by_id" in row:
                row["reviewed_by_id"] = None  # users are not part of the sandbox
            rows.append(row)
        snap[model] = rows
    return snap


def _build_sandbox(snap: Dict[type, List[dict]]) -> Tuple[Session, Any]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    for model in _COPIED_MODELS:
        if snap[model]:
            session.bulk_insert_mappings(model, [dict(r) for r in snap[model]])
    session.commit()
    return session, engine


def _in_scope(adj: Any, facility_id: int, medicine_id: int) -> bool:
    fac = adj["facility_id"] if isinstance(adj, dict) else adj.facility_id
    med = adj["medicine_id"] if isinstance(adj, dict) else adj.medicine_id
    return (fac is None or fac == facility_id) and (med is None or med == medicine_id)


# ---------------------------------------------------------------------------
# Applying adjustments (sandbox only)
# ---------------------------------------------------------------------------
def _apply_demand_and_stock(sb: Session, adjustments: List[dict]) -> None:
    today = date.today()
    for adj in adjustments:
        if adj["type"] == "consumption_increase":
            factor = 1.0 + adj["value"] / 100.0
            hist = sb.query(ConsumptionHistory)
            batches = sb.query(InventoryBatch)
            if adj["facility_id"] is not None:
                hist = hist.filter(ConsumptionHistory.facility_id == adj["facility_id"])
                batches = batches.filter(InventoryBatch.facility_id == adj["facility_id"])
            if adj["medicine_id"] is not None:
                hist = hist.filter(ConsumptionHistory.medicine_id == adj["medicine_id"])
                batches = batches.filter(InventoryBatch.medicine_id == adj["medicine_id"])
            for row in hist.all():
                row.quantity_consumed = float(row.quantity_consumed) * factor
            for b in batches.all():
                b.average_daily_consumption = float(b.average_daily_consumption) * factor
        elif adj["type"] == "stock_reduction":
            keep = max(0.0, 1.0 - adj["value"] / 100.0)
            batches = sb.query(InventoryBatch).filter(InventoryBatch.expiry_date >= today)
            if adj["facility_id"] is not None:
                batches = batches.filter(InventoryBatch.facility_id == adj["facility_id"])
            if adj["medicine_id"] is not None:
                batches = batches.filter(InventoryBatch.medicine_id == adj["medicine_id"])
            for b in batches.all():
                b.available_quantity = int(math.floor(b.available_quantity * keep))
    sb.commit()


def _pair_lead_times(sb: Session) -> Dict[Tuple[int, int], int]:
    """Supplier lead time per (facility, medicine), mirroring the procurement service."""
    default_supplier = sb.query(Supplier).first()
    leads: Dict[Tuple[int, int], int] = {}
    batches = sb.query(InventoryBatch).options(joinedload(InventoryBatch.supplier)).all()
    grouped: Dict[Tuple[int, int], List[InventoryBatch]] = {}
    for b in batches:
        grouped.setdefault((b.facility_id, b.medicine_id), []).append(b)
    for key, fac_batches in grouped.items():
        supplier = next((b.supplier for b in fac_batches if b.supplier), default_supplier)
        leads[key] = supplier.lead_time_days if supplier else 5
    return leads


def _delay_for_pair(adjustments: List[dict], facility_id: int, medicine_id: int) -> int:
    return int(
        sum(
            a["value"]
            for a in adjustments
            if a["type"] == "procurement_delay" and _in_scope(a, facility_id, medicine_id)
        )
    )


def _delivery_metrics(days_remaining: float, demand: float, lead_days: int, delay_days: int) -> dict:
    effective = lead_days + delay_days
    uncovered = max(0.0, effective - days_remaining)
    return {
        "procurement_lead_time_days": lead_days,
        "procurement_delay_days": delay_days,
        "effective_lead_time_days": effective,
        "stockout_before_delivery": uncovered > 0,
        "uncovered_days": round(uncovered, 1),
        "projected_shortfall_units": int(math.ceil(uncovered * demand)),
    }


# ---------------------------------------------------------------------------
# Running the engines on one sandbox
# ---------------------------------------------------------------------------
def _run_engines(sb: Session, adjustments: List[dict]) -> dict:
    """Run the real engines on a sandbox and return plain, serialisable results."""
    _apply_demand_and_stock(sb, adjustments)
    run_stockout_predictions(sb)

    leads = _pair_lead_times(sb)
    preds = (
        sb.query(PredictionResult)
        .options(joinedload(PredictionResult.facility), joinedload(PredictionResult.medicine))
        .all()
    )

    # Delayed procurement: if resupply would now land after the projected stockout, the pair is
    # treated as (at least) High risk so redistribution and procurement planning react to it.
    escalated = set()
    for p in preds:
        delay = _delay_for_pair(adjustments, p.facility_id, p.medicine_id)
        if delay <= 0:
            continue
        effective = leads.get((p.facility_id, p.medicine_id), 5) + delay
        if p.estimated_days_remaining < effective and _RISK_ORDER[p.risk_level] < _RISK_ORDER["High"]:
            p.risk_level = "High"
            p.explanation = (
                f"[Simulated] Resupply delayed by {delay} day(s) (effective lead time {effective}d) "
                f"but stock lasts only {p.estimated_days_remaining:.1f}d; risk escalated to High. "
                + (p.explanation or "")
            )
            escalated.add((p.facility_id, p.medicine_id))
    sb.commit()

    generate_redistribution_proposals(sb)
    generate_procurement_recommendations(sb)

    # Reflect procurement delays on simulated order lead times.
    orders = sb.query(ProcurementOrder).all()
    for o in orders:
        delay = _delay_for_pair(adjustments, o.facility_id, o.medicine_id)
        if delay and o.status in ("pending", "approved"):
            o.estimated_lead_time_days = o.estimated_lead_time_days + delay
    sb.commit()

    pairs: Dict[Tuple[int, int], dict] = {}
    for p in preds:
        key = (p.facility_id, p.medicine_id)
        delay = _delay_for_pair(adjustments, p.facility_id, p.medicine_id)
        pairs[key] = {
            "facility_id": p.facility_id,
            "facility_name": p.facility.name,
            "medicine_id": p.medicine_id,
            "medicine_name": p.medicine.name,
            "unit": p.medicine.unit,
            "stock": p.current_stock,
            "daily_demand": p.predicted_daily_demand,
            "days_remaining": p.estimated_days_remaining,
            "stockout_date": p.estimated_stockout_date,
            "risk_level": p.risk_level,
            "risk_escalated_by_delay": key in escalated,
            **_delivery_metrics(
                p.estimated_days_remaining, p.predicted_daily_demand, leads.get(key, 5), delay
            ),
        }

    proposals = (
        sb.query(RedistributionProposal)
        .options(
            joinedload(RedistributionProposal.medicine),
            joinedload(RedistributionProposal.source_facility),
            joinedload(RedistributionProposal.destination_facility),
            joinedload(RedistributionProposal.source_batch),
        )
        .filter(RedistributionProposal.status == "pending")
        .all()
    )
    transfers: Dict[Tuple[int, int, int], dict] = {}
    for pr in proposals:
        transfers[(pr.source_facility_id, pr.destination_facility_id, pr.medicine_id)] = {
            "medicine_id": pr.medicine_id,
            "medicine_name": pr.medicine.name,
            "unit": pr.medicine.unit,
            "source_facility_id": pr.source_facility_id,
            "source_facility_name": pr.source_facility.name,
            "destination_facility_id": pr.destination_facility_id,
            "destination_facility_name": pr.destination_facility.name,
            "batch_number": pr.source_batch.batch_number if pr.source_batch else None,
            "quantity": pr.suggested_quantity,
            "risk_addressed": pr.risk_addressed,
            "distance_km": pr.estimated_distance_km,
            "delivery_hours": pr.estimated_delivery_hours,
            "reason": pr.reason,
        }

    pending_orders = [o for o in sb.query(ProcurementOrder).all() if o.status == "pending"]
    return {
        "pairs": pairs,
        "transfers": transfers,
        "procurement_orders": len(pending_orders),
        "procurement_units": int(sum(o.suggested_quantity for o in pending_orders)),
    }


def _summarise(result: dict) -> dict:
    pairs = list(result["pairs"].values())
    counts = {lvl: 0 for lvl in _RISK_ORDER}
    for p in pairs:
        counts[p["risk_level"]] += 1
    return {
        "critical": counts["Critical"],
        "high": counts["High"],
        "moderate": counts["Moderate"],
        "healthy": counts["Healthy"],
        "at_risk_pairs": counts["Critical"] + counts["High"] + counts["Moderate"],
        "stockouts_within_7_days": sum(1 for p in pairs if p["days_remaining"] <= 7),
        "total_usable_stock": int(sum(p["stock"] for p in pairs)),
        "redistribution_transfers": len(result["transfers"]),
        "redistribution_units": int(sum(t["quantity"] for t in result["transfers"].values())),
        "procurement_orders": result["procurement_orders"],
        "procurement_units": result["procurement_units"],
        "projected_shortfall_units": int(sum(p["projected_shortfall_units"] for p in pairs)),
        "pairs_stocking_out_before_delivery": sum(1 for p in pairs if p["stockout_before_delivery"]),
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def describe_adjustment(adj: dict) -> str:
    scope_fac = adj.get("facility_name") or "All facilities"
    scope_med = adj.get("medicine_name") or "all medicines"
    if adj["type"] == "consumption_increase":
        what = f"Consumption +{adj['value']:g}%"
    elif adj["type"] == "stock_reduction":
        what = f"Unexpected stock loss -{adj['value']:g}%"
    else:
        what = f"Procurement delayed +{adj['value']:g} day(s)"
    return f"{what} · {scope_fac} · {scope_med}"


def _short_label(adj: dict) -> str:
    if adj["type"] == "consumption_increase":
        return f"Demand +{adj['value']:g}%"
    if adj["type"] == "stock_reduction":
        return f"Stock -{adj['value']:g}%"
    return f"Resupply +{adj['value']:g}d"


def list_adjustments(db: Session, user_id: int) -> List[dict]:
    rows = (
        db.query(SimulationAdjustment)
        .options(joinedload(SimulationAdjustment.facility), joinedload(SimulationAdjustment.medicine))
        .filter(SimulationAdjustment.user_id == user_id)
        .order_by(SimulationAdjustment.id.asc())
        .all()
    )
    out = []
    for r in rows:
        item = {
            "id": r.id,
            "type": r.adjustment_type,
            "facility_id": r.facility_id,
            "facility_name": r.facility.name if r.facility else None,
            "medicine_id": r.medicine_id,
            "medicine_name": r.medicine.name if r.medicine else None,
            "value": r.value,
            "created_at": r.created_at,
        }
        item["description"] = describe_adjustment(item)
        out.append(item)
    return out


def run_simulation(db: Session, user_id: int) -> dict:
    """Build the full baseline-vs-simulated comparison for one user's adjustments.

    ``db`` is only ever read from here.
    """
    adjustments = list_adjustments(db, user_id)
    snap = _snapshot(db)

    base_sb, base_engine = _build_sandbox(snap)
    try:
        baseline = _run_engines(base_sb, [])
    finally:
        base_sb.close()
        base_engine.dispose()

    if adjustments:
        sim_sb, sim_engine = _build_sandbox(snap)
        try:
            simulated = _run_engines(sim_sb, adjustments)
        finally:
            sim_sb.close()
            sim_engine.dispose()
    else:
        simulated = baseline  # no changes -> the simulated dataset equals the original

    items = []
    for key, sim in simulated["pairs"].items():
        base = baseline["pairs"][key]
        scoped = [a for a in adjustments if _in_scope(a, *key)]
        changed = (
            base["risk_level"] != sim["risk_level"]
            or base["stock"] != sim["stock"]
            or abs(base["daily_demand"] - sim["daily_demand"]) > 1e-9
            or base["effective_lead_time_days"] != sim["effective_lead_time_days"]
        )
        items.append(
            {
                "facility_id": sim["facility_id"],
                "facility_name": sim["facility_name"],
                "medicine_id": sim["medicine_id"],
                "medicine_name": sim["medicine_name"],
                "unit": sim["unit"],
                "is_simulated": bool(scoped),
                "changed": changed,
                "applied_adjustments": [_short_label(a) for a in scoped],
                "baseline_stock": base["stock"],
                "simulated_stock": sim["stock"],
                "baseline_daily_demand": base["daily_demand"],
                "simulated_daily_demand": sim["daily_demand"],
                "baseline_days_remaining": base["days_remaining"],
                "simulated_days_remaining": sim["days_remaining"],
                "baseline_stockout_date": base["stockout_date"],
                "simulated_stockout_date": sim["stockout_date"],
                "baseline_risk": base["risk_level"],
                "simulated_risk": sim["risk_level"],
                "risk_escalated_by_delay": sim["risk_escalated_by_delay"],
                "procurement_lead_time_days": sim["procurement_lead_time_days"],
                "procurement_delay_days": sim["procurement_delay_days"],
                "effective_lead_time_days": sim["effective_lead_time_days"],
                "stockout_before_delivery": sim["stockout_before_delivery"],
                "uncovered_days": sim["uncovered_days"],
                "projected_shortfall_units": sim["projected_shortfall_units"],
            }
        )
    items.sort(key=lambda i: (i["simulated_days_remaining"], i["facility_id"], i["medicine_id"]))

    transfers = []
    keys = list(dict.fromkeys(list(simulated["transfers"].keys()) + list(baseline["transfers"].keys())))
    for key in keys:
        b = baseline["transfers"].get(key)
        s = simulated["transfers"].get(key)
        if b and s:
            change = "unchanged" if b["quantity"] == s["quantity"] else "changed"
        elif s:
            change = "new"
        else:
            change = "removed"
        ref = s or b
        transfers.append(
            {
                **{k: ref[k] for k in (
                    "medicine_id", "medicine_name", "unit", "source_facility_id", "source_facility_name",
                    "destination_facility_id", "destination_facility_name", "batch_number",
                    "risk_addressed", "distance_km", "delivery_hours", "reason",
                )},
                "baseline_quantity": b["quantity"] if b else None,
                "simulated_quantity": s["quantity"] if s else None,
                "change": change,
                "is_simulated": change != "unchanged",
            }
        )
    order = {"new": 0, "changed": 1, "removed": 2, "unchanged": 3}
    transfers.sort(key=lambda t: (order[t["change"]], t["destination_facility_name"], t["medicine_name"]))

    return {
        "is_simulation": True,
        "original_data_modified": False,
        "notice": (
            "SIMULATION — computed on a temporary copy of the data. "
            "Your original inventory, consumption history and approvals are not changed."
        ),
        "adjustments": adjustments,
        "baseline_summary": _summarise(baseline),
        "simulated_summary": _summarise(simulated),
        "items": items,
        "redistribution": transfers,
    }
