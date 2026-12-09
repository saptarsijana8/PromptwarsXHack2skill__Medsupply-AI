from sqlalchemy.orm import Session

from app.models.models import Notification
from app.predictions.stockout_engine import run_stockout_predictions
from app.redistribution.redistribution_engine import generate_redistribution_proposals
from app.services.expiry_service import analyze_expiry_batches
from app.services.procurement_service import generate_procurement_recommendations


def run_full_intelligence_pipeline(db: Session) -> dict:
    """Execute the end-to-end intelligence workflow on current database records:
    Inventory -> Stockout Prediction -> Expiry Analysis -> Redistribution -> Procurement -> Alerts.
    """
    predictions = run_stockout_predictions(db)
    proposals = generate_redistribution_proposals(db)
    orders = generate_procurement_recommendations(db)
    expiries = analyze_expiry_batches(db)

    # Sync system notifications cleanly
    db.query(Notification).delete()
    critical_preds = [p for p in predictions if p.risk_level == "Critical"]
    for p in critical_preds[:4]:
        db.add(
            Notification(
                facility_id=p.facility_id,
                title=f"Critical Stockout Risk: {p.medicine.name}",
                message=f"{p.facility.name} has {p.current_stock} {p.medicine.unit} (~{p.estimated_days_remaining}d left).",
                severity="critical",
                category="stockout",
                link="/predictions",
            )
        )

    urgent_expiries = [e for e in expiries if e["days_remaining"] <= 7]
    for e in urgent_expiries[:3]:
        sev = "critical" if e["days_remaining"] < 0 else "warning"
        db.add(
            Notification(
                facility_id=e["facility_id"],
                title=f"Expiry Alert: {e['medicine_name']} ({e['batch_number']})",
                message=f"{e['available_quantity']} {e['unit']} at {e['facility_name']} ({e['expiry_category']}).",
                severity=sev,
                category="expiry",
                link="/expiry",
            )
        )

    for prop in proposals[:3]:
        db.add(
            Notification(
                facility_id=prop.destination_facility_id,
                title=f"Redistribution Ready: {prop.proposal_code}",
                message=f"Move {prop.suggested_quantity} units from {prop.source_facility.name} to {prop.destination_facility.name}.",
                severity="info",
                category="redistribution",
                link="/redistribution",
            )
        )

    db.commit()

    return {
        "predictions_count": len(predictions),
        "redistribution_proposals_created": len(proposals),
        "procurement_orders_created": len(orders),
    }
