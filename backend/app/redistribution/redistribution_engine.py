from datetime import date, timedelta
import math
from typing import Dict, List
from sqlalchemy.orm import Session, joinedload

from app.services.codes import next_sequence
from app.models.models import (
    Facility,
    InventoryBatch,
    Medicine,
    PredictionResult,
    RedistributionProposal,
)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 1)


def generate_redistribution_proposals(db: Session) -> List[RedistributionProposal]:
    """8-step Smart Redistribution Engine:
    1. Identify shortage-risk facilities (Critical, High, Moderate).
    2. Search other facilities for same medicine.
    3. Protect source facility minimum required stock.
    4. Enforce expiry suitability (NEVER redistribute expired or <14d expiry stock).
    5. Compute distance & estimated transit time.
    6. Calculate optimal transfer quantity.
    7. Persist pending proposals (preserving approved/rejected/completed history).
    """
    today = date.today()

    # Remove only stale pending proposals so reviewed history stays intact
    db.query(RedistributionProposal).filter(RedistributionProposal.status == "pending").delete()
    db.flush()

    predictions = (
        db.query(PredictionResult)
        .options(joinedload(PredictionResult.facility), joinedload(PredictionResult.medicine))
        .filter(PredictionResult.risk_level.in_(["Critical", "High", "Moderate"]))
        .order_by(PredictionResult.estimated_days_remaining.asc())
        .all()
    )

    all_batches = (
        db.query(InventoryBatch)
        .options(joinedload(InventoryBatch.facility), joinedload(InventoryBatch.medicine))
        .filter(InventoryBatch.expiry_date > today + timedelta(days=14))
        .filter(InventoryBatch.available_quantity > 0)
        .all()
    )

    # Track already-allocated surplus across proposals in this run
    allocated_from_batch: Dict[int, int] = {}
    existing_active = (
        db.query(RedistributionProposal)
        .filter(RedistributionProposal.status == "approved")
        .all()
    )
    for ex in existing_active:
        if ex.source_batch_id:
            allocated_from_batch[ex.source_batch_id] = (
                allocated_from_batch.get(ex.source_batch_id, 0) + ex.suggested_quantity
            )

    created: List[RedistributionProposal] = []
    code_prefix = f"RED-{today.strftime('%y%m')}-"
    seq = next_sequence(db, RedistributionProposal.proposal_code, code_prefix)
    # (destination, medicine) pairs that already hold a pending proposal in this run.
    pending_pairs = set()

    for pred in predictions:
        # Check if there is already an approved proposal for this destination + medicine
        already_covered = any(
            ex.destination_facility_id == pred.facility_id and ex.medicine_id == pred.medicine_id
            for ex in existing_active
        )
        if already_covered:
            continue
        if (pred.facility_id, pred.medicine_id) in pending_pairs:
            continue  # duplicate pending transfer prevention

        dest_batches = [
            b for b in all_batches if b.facility_id == pred.facility_id and b.medicine_id == pred.medicine_id
        ]
        dest_min_thresh = max((b.minimum_stock_threshold for b in dest_batches), default=20)
        target_stock = max(int(dest_min_thresh * 1.5), int(math.ceil(pred.predicted_daily_demand * 14)))
        deficit = max(0, target_stock - pred.current_stock)
        if deficit <= 0:
            continue

        # Step 2-4: Find eligible source batches at other facilities
        candidates = []
        for b in all_batches:
            if b.medicine_id != pred.medicine_id or b.facility_id == pred.facility_id:
                continue
            # Protect source minimum stock + 7 days of source demand
            safety_floor = max(
                b.minimum_stock_threshold,
                int(math.ceil(b.average_daily_consumption * 7)),
            )
            already_used = allocated_from_batch.get(b.id, 0)
            surplus = b.available_quantity - safety_floor - already_used
            if surplus >= 5:  # Only propose meaningful transfers
                dist_km = haversine_km(
                    b.facility.latitude,
                    b.facility.longitude,
                    pred.facility.latitude,
                    pred.facility.longitude,
                )
                candidates.append((b, surplus, dist_km))

        # Prefer closest facility with largest surplus
        candidates.sort(key=lambda item: (item[2], -item[1]))

        if not candidates:
            continue

        src_batch, surplus, dist_km = candidates[0]
        transfer_qty = min(deficit, surplus)
        if transfer_qty <= 0:
            continue

        allocated_from_batch[src_batch.id] = allocated_from_batch.get(src_batch.id, 0) + transfer_qty
        delivery_hours = round(0.5 + dist_km / 40.0, 1)
        days_to_exp = (src_batch.expiry_date - today).days

        reason = (
            f"{pred.facility.name} faces a {pred.risk_level} stockout risk "
            f"({pred.current_stock} {pred.medicine.unit} remaining, ~{pred.estimated_days_remaining} days). "
            f"{src_batch.facility.name} holds {src_batch.available_quantity} {pred.medicine.unit} "
            f"(batch {src_batch.batch_number}, expires in {days_to_exp} days), leaving a safe transferable "
            f"surplus of {surplus} {pred.medicine.unit} above its safety floor."
        )

        proposal = RedistributionProposal(
            proposal_code=f"{code_prefix}{seq:03d}",
            medicine_id=pred.medicine_id,
            source_facility_id=src_batch.facility_id,
            destination_facility_id=pred.facility_id,
            source_batch_id=src_batch.id,
            suggested_quantity=transfer_qty,
            risk_addressed=f"{pred.risk_level} Stockout",
            estimated_distance_km=dist_km,
            estimated_delivery_hours=delivery_hours,
            reason=reason,
            status="pending",
        )
        db.add(proposal)
        pending_pairs.add((pred.facility_id, pred.medicine_id))
        created.append(proposal)
        seq += 1

    db.commit()
    return created
