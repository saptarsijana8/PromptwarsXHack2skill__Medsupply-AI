from datetime import date, timedelta
from typing import Dict

from fastapi.testclient import TestClient

from app.database.session import SessionLocal
from app.models.models import (
    ConsumptionHistory,
    Facility,
    InventoryBatch,
    Medicine,
    Notification,
    PredictionResult,
    ProcurementOrder,
    RedistributionProposal,
    StockMovement,
    Supplier,
)

ADMIN = ("admin@medsupply.ai", "Admin@2026")
MANAGER = ("manager@medsupply.ai", "Manager@2026")
STAFF = ("staff@medsupply.ai", "Staff@2026")  # seeded with facility_id == 1 (Facility A)


def login_headers(client: TestClient, creds) -> Dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": creds[0], "password": creds[1]})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def batch_payload(facility_id: int, medicine_id: int = 5, batch_number: str = "T-BATCH-1") -> dict:
    return {
        "facility_id": facility_id,
        "medicine_id": medicine_id,
        "batch_number": batch_number,
        "available_quantity": 50,
        "minimum_stock_threshold": 15,
        "average_daily_consumption": 2.0,
        "manufacturing_date": (date.today() - timedelta(days=30)).isoformat(),
        "expiry_date": (date.today() + timedelta(days=200)).isoformat(),
    }


def operational_snapshot() -> dict:
    """Everything that makes up the *original* dataset, for before/after comparisons."""
    db = SessionLocal()
    try:
        return {
            "batches": sorted(
                (b.id, b.facility_id, b.medicine_id, b.available_quantity, b.minimum_stock_threshold,
                 round(b.average_daily_consumption, 6), b.expiry_date.isoformat())
                for b in db.query(InventoryBatch).all()
            ),
            "consumption": sorted(
                (c.id, c.facility_id, c.medicine_id, c.date.isoformat(), round(c.quantity_consumed, 6))
                for c in db.query(ConsumptionHistory).all()
            ),
            "predictions": sorted(
                (p.id, p.facility_id, p.medicine_id, p.current_stock, p.predicted_daily_demand,
                 p.estimated_days_remaining, p.risk_level)
                for p in db.query(PredictionResult).all()
            ),
            "proposals": sorted(
                (r.id, r.proposal_code, r.status, r.source_facility_id, r.destination_facility_id,
                 r.medicine_id, r.suggested_quantity)
                for r in db.query(RedistributionProposal).all()
            ),
            "orders": sorted(
                (o.id, o.order_code, o.status, o.facility_id, o.medicine_id, o.suggested_quantity)
                for o in db.query(ProcurementOrder).all()
            ),
            "movements": db.query(StockMovement).count(),
            "notifications": db.query(Notification).count(),
        }
    finally:
        db.close()


# --- tiny hand-built scenario for engine-level tests -----------------------------------------
def build_world(db, n_facilities: int = 3):
    """Facilities spread along a line (so distance ordering is deterministic) + one medicine."""
    facilities = []
    for i in range(n_facilities):
        f = Facility(
            code=f"F{i + 1}", name=f"Facility {i + 1}", city="Testville", state="TS",
            latitude=42.0 + i * 0.05, longitude=-71.0,
        )
        db.add(f)
        facilities.append(f)
    med = Medicine(sku="MED-1", name="Test Medicine", category="Antibiotic", unit="units", unit_price=2.0)
    sup = Supplier(code="SUP-T", name="Test Supplier", lead_time_days=4)
    db.add_all([med, sup])
    db.flush()
    return facilities, med, sup


def add_batch(db, facility, med, sup, qty, *, min_threshold=20, adc=2.0, expires_in_days=200, number=None):
    b = InventoryBatch(
        facility_id=facility.id, medicine_id=med.id, supplier_id=sup.id,
        batch_number=number or f"B-{facility.code}-{qty}-{expires_in_days}",
        available_quantity=qty, minimum_stock_threshold=min_threshold, average_daily_consumption=adc,
        manufacturing_date=date.today() - timedelta(days=60),
        expiry_date=date.today() + timedelta(days=expires_in_days),
    )
    db.add(b)
    db.flush()
    return b


def add_history(db, facility, med, per_day: float, days: int = 30):
    for d in range(days, 0, -1):
        db.add(
            ConsumptionHistory(
                facility_id=facility.id, medicine_id=med.id,
                date=date.today() - timedelta(days=d), quantity_consumed=per_day,
            )
        )
    db.flush()
