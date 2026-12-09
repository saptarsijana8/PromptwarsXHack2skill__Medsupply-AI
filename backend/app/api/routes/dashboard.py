from datetime import date, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import (
    Facility,
    InventoryBatch,
    Medicine,
    PredictionResult,
    ProcurementOrder,
    RedistributionProposal,
    User,
)
from app.services.expiry_service import analyze_expiry_batches, classify_inventory_status

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview")
def get_dashboard_overview(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    today = date.today()
    facilities = db.query(Facility).all()
    medicines = db.query(Medicine).all()
    batches = (
        db.query(InventoryBatch)
        .options(joinedload(InventoryBatch.facility), joinedload(InventoryBatch.medicine))
        .all()
    )
    predictions = (
        db.query(PredictionResult)
        .options(joinedload(PredictionResult.facility), joinedload(PredictionResult.medicine))
        .order_by(PredictionResult.estimated_days_remaining.asc())
        .all()
    )
    proposals = (
        db.query(RedistributionProposal)
        .options(
            joinedload(RedistributionProposal.medicine),
            joinedload(RedistributionProposal.source_facility),
            joinedload(RedistributionProposal.destination_facility),
        )
        .order_by(RedistributionProposal.created_at.desc())
        .all()
    )
    proc_orders = (
        db.query(ProcurementOrder)
        .options(joinedload(ProcurementOrder.facility), joinedload(ProcurementOrder.medicine))
        .order_by(ProcurementOrder.created_at.desc())
        .all()
    )
    expiry_items = analyze_expiry_batches(db)

    at_risk_preds = [p for p in predictions if p.risk_level in ("Critical", "High")]
    expiring_soon_items = [e for e in expiry_items if e["days_remaining"] <= 30]
    pending_proposals = [p for p in proposals if p.status == "pending"]

    kpis = {
        "total_medicines_tracked": len(medicines),
        "total_batches_tracked": len(batches),
        "medicines_at_risk": len(at_risk_preds),
        "medicines_expiring_soon": len(expiring_soon_items),
        "pending_redistributions": len(pending_proposals),
        "total_facilities": len(facilities),
    }

    # 1. Predictive Stockout Forecast (top 4 at-risk items over next 14 days)
    top_risk_preds = predictions[:4]
    forecast_chart = []
    for day_offset in range(0, 15, 2):
        d = today + timedelta(days=day_offset)
        point = {"day": f"Day {day_offset}" if day_offset > 0 else "Today", "date": d.isoformat()}
        for idx, p in enumerate(top_risk_preds):
            key = f"series_{idx}"
            projected = max(0.0, round(p.current_stock - p.predicted_daily_demand * day_offset, 1))
            point[key] = projected
        forecast_chart.append(point)

    forecast_series_meta = [
        {
            "key": f"series_{idx}",
            "label": f"{p.medicine.name.split(' (')[0]} ({p.facility.code})",
            "days_remaining": p.estimated_days_remaining,
            "risk_level": p.risk_level,
            "current_stock": p.current_stock,
        }
        for idx, p in enumerate(top_risk_preds)
    ]

    # 2. Facility Map Overview
    facility_markers = []
    for fac in facilities:
        fac_preds = [p for p in predictions if p.facility_id == fac.id]
        fac_batches = [b for b in batches if b.facility_id == fac.id]
        fac_expiries = [e for e in expiring_soon_items if e["facility_id"] == fac.id]

        has_critical = any(p.risk_level in ("Critical", "High") for p in fac_preds)
        has_expiring = len(fac_expiries) > 0
        if has_critical:
            status_color = "red"
            status_label = "At-Risk Inventory"
        elif has_expiring:
            status_color = "orange"
            status_label = "Expiring Inventory"
        else:
            status_color = "green"
            status_label = "Healthy Inventory"

        facility_markers.append({
            "id": fac.id,
            "code": fac.code,
            "name": fac.name,
            "city": fac.city,
            "state": fac.state,
            "facility_type": fac.facility_type,
            "latitude": fac.latitude,
            "longitude": fac.longitude,
            "status_color": status_color,
            "status_label": status_label,
            "total_units": sum(b.available_quantity for b in fac_batches),
            "at_risk_count": sum(1 for p in fac_preds if p.risk_level in ("Critical", "High")),
            "expiring_count": len(fac_expiries),
        })

    # 3. AI Recommendations feed
    ai_recommendations = []
    for p in at_risk_preds[:2]:
        ai_recommendations.append({
            "id": f"pred-{p.id}",
            "type": "shortage",
            "severity": p.risk_level.lower(),
            "title": f"{p.medicine.name} — {p.facility.code}",
            "description": f"Only {p.current_stock} {p.medicine.unit} left (~{p.estimated_days_remaining} days remaining).",
            "action_label": "Inspect Forecast",
            "action_href": f"/predictions/{p.id}",
        })
    for prop in pending_proposals[:2]:
        ai_recommendations.append({
            "id": f"red-{prop.id}",
            "type": "redistribution",
            "severity": "info",
            "title": f"Redistribute {prop.suggested_quantity} {prop.medicine.unit} of {prop.medicine.name.split(' (')[0]}",
            "description": f"{prop.source_facility.code} → {prop.destination_facility.code} ({prop.estimated_distance_km} km, ~{prop.estimated_delivery_hours}h).",
            "action_label": "Review Proposal",
            "action_href": "/redistribution",
        })
    for ord_item in [o for o in proc_orders if o.status == "pending"][:1]:
        ai_recommendations.append({
            "id": f"proc-{ord_item.id}",
            "type": "procurement",
            "severity": "warning",
            "title": f"Reorder {ord_item.suggested_quantity} {ord_item.medicine.unit} — {ord_item.medicine.name.split(' (')[0]}",
            "description": f"For {ord_item.facility.code} ({ord_item.priority} priority, {ord_item.estimated_lead_time_days}d lead time).",
            "action_label": "View Procurement",
            "action_href": "/procurement",
        })

    # 4. Inventory and Expiry Analysis table (earliest expiry per medicine/facility)
    inventory_expiry_summary = []
    for b in sorted(batches, key=lambda x: x.expiry_date)[:8]:
        days_rem = (b.expiry_date - today).days
        inventory_expiry_summary.append({
            "batch_id": b.id,
            "medicine_name": b.medicine.name,
            "facility_code": b.facility.code,
            "batch_number": b.batch_number,
            "available_stock": b.available_quantity,
            "unit": b.medicine.unit,
            "earliest_expiry_date": b.expiry_date.isoformat(),
            "days_remaining": days_rem,
            "status": classify_inventory_status(b.available_quantity, b.minimum_stock_threshold, days_rem),
        })

    # 5. Smart Redistribution Preview
    redistribution_preview = [
        {
            "id": prop.id,
            "proposal_code": prop.proposal_code,
            "source_facility": prop.source_facility.name,
            "destination_facility": prop.destination_facility.name,
            "medicine": prop.medicine.name,
            "quantity": prop.suggested_quantity,
            "unit": prop.medicine.unit,
            "status": prop.status,
            "estimated_impact": f"Mitigates {prop.risk_addressed} (~{prop.estimated_delivery_hours}h transit)",
        }
        for prop in proposals[:4]
    ]

    # 6. Expected Impact (calculated directly from pending/approved proposals & expiry risk)
    active_props = [p for p in proposals if p.status in ("pending", "approved", "completed")]
    receiving_facilities = {p.destination_facility_id for p in active_props}
    potential_waste_units = sum(e["potential_waste_units"] for e in expiry_items if e["at_risk_of_waste"] and e["days_remaining"] >= 0)

    expected_impact = {
        "potentially_avoided_stockouts": len({(p.destination_facility_id, p.medicine_id) for p in active_props}),
        "potentially_reduced_wastage_units": potential_waste_units,
        "facilities_receiving_support": len(receiving_facilities),
        "total_units_proposed_for_transfer": sum(p.suggested_quantity for p in active_props),
    }

    return {
        "kpis": kpis,
        "forecast_chart": forecast_chart,
        "forecast_series_meta": forecast_series_meta,
        "facility_markers": facility_markers,
        "ai_recommendations": ai_recommendations,
        "inventory_expiry_summary": inventory_expiry_summary,
        "redistribution_preview": redistribution_preview,
        "expected_impact": expected_impact,
    }
