from datetime import date
from typing import Dict, List
from sqlalchemy.orm import Session, joinedload

from app.models.models import InventoryBatch


def classify_expiry(days_remaining: int) -> str:
    if days_remaining < 0:
        return "Already Expired"
    if days_remaining <= 7:
        return "Expiring within 7 days"
    if days_remaining <= 30:
        return "Expiring within 30 days"
    if days_remaining <= 60:
        return "Expiring within 60 days"
    return "Safe"


def classify_inventory_status(available_qty: int, min_threshold: int, days_remaining: int) -> str:
    if days_remaining < 0:
        return "Expired"
    if available_qty == 0 or available_qty <= max(1, int(min_threshold * 0.35)):
        return "Critical"
    if available_qty <= min_threshold:
        return "Low Stock"
    if days_remaining <= 30:
        return "Expiring Soon"
    if available_qty >= min_threshold * 2.5:
        return "Surplus"
    return "Healthy"


def get_recommended_expiry_action(
    days_remaining: int,
    available_qty: int,
    adc: float,
) -> str:
    if days_remaining < 0:
        return "Quarantine & Dispose (Never Distribute)"
    expected_use = adc * max(days_remaining, 0)
    will_waste = available_qty > expected_use and available_qty > 0
    if days_remaining <= 7:
        return (
            "Urgent: Prioritize immediate clinical dispensing or emergency local transfer"
            if will_waste
            else "Urgent: Prioritize FEFO dispensing within 7 days"
        )
    if days_remaining <= 30:
        return (
            "Transfer excess units to high-demand facility (FEFO)"
            if will_waste
            else "Prioritize FEFO rotation within 30 days"
        )
    if days_remaining <= 60:
        return (
            "Monitor closely; projected surplus may expire before consumption"
            if will_waste
            else "Standard FEFO monitoring"
        )
    return "Safe — Normal stock rotation"


def analyze_expiry_batches(db: Session, facility_id: int | None = None) -> List[Dict]:
    today = date.today()
    query = db.query(InventoryBatch).options(
        joinedload(InventoryBatch.facility),
        joinedload(InventoryBatch.medicine),
        joinedload(InventoryBatch.supplier),
    )
    if facility_id:
        query = query.filter(InventoryBatch.facility_id == facility_id)

    batches = query.order_by(InventoryBatch.expiry_date.asc()).all()
    results: List[Dict] = []

    for b in batches:
        days_rem = (b.expiry_date - today).days
        category = classify_expiry(days_rem)
        expected_consumption = round(b.average_daily_consumption * max(days_rem, 0), 1)
        potential_waste_units = max(0, int(round(b.available_quantity - expected_consumption))) if days_rem >= 0 else b.available_quantity
        at_risk_of_waste = days_rem < 0 or (days_rem <= 60 and potential_waste_units > 0)

        results.append({
            "batch_id": b.id,
            "medicine_id": b.medicine_id,
            "medicine_name": b.medicine.name,
            "medicine_sku": b.medicine.sku,
            "unit": b.medicine.unit,
            "unit_price": b.medicine.unit_price,
            "batch_number": b.batch_number,
            "facility_id": b.facility_id,
            "facility_name": b.facility.name,
            "available_quantity": b.available_quantity,
            "average_daily_consumption": b.average_daily_consumption,
            "expiry_date": b.expiry_date.isoformat(),
            "days_remaining": days_rem,
            "expiry_category": category,
            "expected_consumption_before_expiry": expected_consumption,
            "potential_waste_units": potential_waste_units,
            "at_risk_of_waste": at_risk_of_waste,
            "recommended_action": get_recommended_expiry_action(
                days_rem, b.available_quantity, b.average_daily_consumption
            ),
        })

    return results
