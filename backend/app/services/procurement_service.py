from datetime import date
import math
from typing import List
from sqlalchemy.orm import Session, joinedload

from app.services.codes import next_sequence
from app.models.models import (
    InventoryBatch,
    PredictionResult,
    ProcurementOrder,
    RedistributionProposal,
    Supplier,
)


def generate_procurement_recommendations(db: Session) -> List[ProcurementOrder]:
    """Generate simulated procurement proposals for medicines where current stock +
    pending/approved redistributions cannot safely cover 30-day forecasted demand + safety stock.
    """
    today = date.today()
    db.query(ProcurementOrder).filter(ProcurementOrder.status == "pending").delete()
    db.flush()

    predictions = (
        db.query(PredictionResult)
        .options(joinedload(PredictionResult.facility), joinedload(PredictionResult.medicine))
        .filter(PredictionResult.risk_level.in_(["Critical", "High", "Moderate"]))
        .all()
    )

    batches = (
        db.query(InventoryBatch)
        .options(joinedload(InventoryBatch.supplier))
        .all()
    )
    default_supplier = db.query(Supplier).first()

    # Account for approved redistributions coming into a facility
    incoming_redistribution = {}
    for prop in (
        db.query(RedistributionProposal)
        .filter(RedistributionProposal.status == "approved")
        .all()
    ):
        key = (prop.destination_facility_id, prop.medicine_id)
        incoming_redistribution[key] = incoming_redistribution.get(key, 0) + prop.suggested_quantity

    # Account for already approved procurement orders
    existing_approved = (
        db.query(ProcurementOrder)
        .filter(ProcurementOrder.status == "approved")
        .all()
    )
    incoming_procurement = {}
    for ord_item in existing_approved:
        key = (ord_item.facility_id, ord_item.medicine_id)
        incoming_procurement[key] = incoming_procurement.get(key, 0) + ord_item.suggested_quantity

    code_prefix = f"PO-{today.strftime('%y%m')}-"
    seq = next_sequence(db, ProcurementOrder.order_code, code_prefix)
    created: List[ProcurementOrder] = []

    for pred in predictions:
        fac_batches = [
            b for b in batches if b.facility_id == pred.facility_id and b.medicine_id == pred.medicine_id
        ]
        safety_stock = max((b.minimum_stock_threshold for b in fac_batches), default=20)
        supplier = next((b.supplier for b in fac_batches if b.supplier), default_supplier)
        lead_time = supplier.lead_time_days if supplier else 5

        incoming = (
            incoming_redistribution.get((pred.facility_id, pred.medicine_id), 0)
            + incoming_procurement.get((pred.facility_id, pred.medicine_id), 0)
        )

        required_30d = pred.predicted_30d_demand + safety_stock
        suggested_qty = int(math.ceil(max(0.0, required_30d - pred.current_stock - incoming)))

        if suggested_qty < 10:
            continue

        priority = pred.risk_level if pred.risk_level in ("Critical", "High", "Moderate") else "Low"
        estimated_cost = round(suggested_qty * pred.medicine.unit_price, 2)

        reason = (
            f"30-day forecasted demand ({pred.predicted_30d_demand:.0f} {pred.medicine.unit}) + "
            f"safety stock ({safety_stock}) exceeds usable stock ({pred.current_stock}) "
            f"and incoming supply ({incoming}). Lead time: {lead_time} days."
        )

        order = ProcurementOrder(
            order_code=f"{code_prefix}{seq:03d}",
            facility_id=pred.facility_id,
            medicine_id=pred.medicine_id,
            supplier_id=supplier.id if supplier else None,
            current_stock=pred.current_stock,
            forecasted_demand=pred.predicted_30d_demand,
            suggested_quantity=suggested_qty,
            estimated_lead_time_days=lead_time,
            estimated_cost=estimated_cost,
            priority=priority,
            status="pending",
            reason=reason,
        )
        db.add(order)
        created.append(order)
        seq += 1

    db.commit()
    return created
