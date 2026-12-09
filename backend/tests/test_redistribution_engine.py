"""Redistribution engine safety rules, built on tiny hand-made scenarios (no seeded data)."""
from datetime import date, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.models import PredictionResult, RedistributionProposal
from app.predictions.stockout_engine import run_stockout_predictions
from app.redistribution.redistribution_engine import generate_redistribution_proposals
from app.services.procurement_service import generate_procurement_recommendations
from helpers import add_batch, add_history, build_world


def _run(db):
    run_stockout_predictions(db)
    return generate_redistribution_proposals(db)


def _pending(db):
    return db.query(RedistributionProposal).filter(RedistributionProposal.status == "pending").all()


def _shortage_destination(db, facility, med, sup, qty=4, demand=10.0):
    add_batch(db, facility, med, sup, qty, min_threshold=20, adc=demand)
    add_history(db, facility, med, demand)


# ------------------------------------------------------------------ safety-stock protection
@pytest.mark.parametrize(
    "source_qty,min_threshold,source_adc,expected_floor",
    [
        (100, 40, 2.0, 40),   # threshold dominates   -> floor 40
        (100, 20, 10.0, 70),  # 7 days of demand wins -> floor 70
        (250, 60, 5.0, 60),
    ],
)
def test_transfer_never_dips_into_source_safety_stock(empty_db, source_qty, min_threshold, source_adc, expected_floor):
    db = empty_db
    (dest, src, _), med, sup = build_world(db)
    _shortage_destination(db, dest, med, sup)
    src_batch = add_batch(db, src, med, sup, source_qty, min_threshold=min_threshold, adc=source_adc)
    add_history(db, src, med, source_adc)

    proposals = _run(db)

    assert len(proposals) == 1
    p = proposals[0]
    assert p.source_batch_id == src_batch.id
    assert p.suggested_quantity <= source_qty - expected_floor
    assert source_qty - p.suggested_quantity >= expected_floor, "source must keep its safety floor"


def test_no_transfer_when_source_has_no_meaningful_surplus(empty_db):
    db = empty_db
    (dest, src, _), med, sup = build_world(db)
    _shortage_destination(db, dest, med, sup)
    add_batch(db, src, med, sup, 43, min_threshold=40, adc=2.0)  # only 3 units above the floor (< 5)
    assert _run(db) == []

    add_batch(db, src, med, sup, 30, min_threshold=40, adc=2.0, number="BELOW")  # below its floor entirely
    assert _run(db) == []


def test_total_allocation_from_one_batch_respects_floor_across_destinations(empty_db):
    db = empty_db
    (d1, d2, src), med, sup = build_world(db)
    _shortage_destination(db, d1, med, sup)
    _shortage_destination(db, d2, med, sup)
    add_batch(db, src, med, sup, 100, min_threshold=40, adc=2.0)

    proposals = _run(db)

    assert proposals, "at least one transfer is expected"
    assert sum(p.suggested_quantity for p in proposals) <= 100 - 40


# ------------------------------------------------------------------ expired batch exclusion
@pytest.mark.parametrize("days_to_expiry", [-30, -1, 0, 7, 14])
def test_expired_or_near_expiry_batches_are_never_redistributed(empty_db, days_to_expiry):
    db = empty_db
    (dest, src, _), med, sup = build_world(db)
    _shortage_destination(db, dest, med, sup)
    add_batch(db, src, med, sup, 500, min_threshold=20, adc=2.0, expires_in_days=days_to_expiry)

    assert _run(db) == []
    assert _pending(db) == []


def test_valid_batch_is_used_while_expired_batch_is_skipped(empty_db):
    db = empty_db
    (dest, src_expired, src_valid), med, sup = build_world(db)
    _shortage_destination(db, dest, med, sup)
    # the expired source is nearer to the destination, so it would win if it were eligible
    add_batch(db, src_expired, med, sup, 500, expires_in_days=-5, number="EXPIRED")
    valid = add_batch(db, src_valid, med, sup, 200, expires_in_days=90, number="VALID")

    proposals = _run(db)

    # (the facility holding only expired stock has 0 usable units, so it is itself a destination)
    for_dest = [p for p in proposals if p.destination_facility_id == dest.id]
    assert len(for_dest) == 1
    assert for_dest[0].source_batch_id == valid.id
    assert for_dest[0].source_facility_id == src_valid.id
    assert all(p.source_batch.batch_number != "EXPIRED" for p in proposals)
    assert all(p.source_batch.expiry_date > date.today() + timedelta(days=14) for p in proposals)


def test_expired_stock_does_not_count_as_usable_stock_at_destination(empty_db):
    db = empty_db
    (dest, _, _), med, sup = build_world(db)
    add_batch(db, dest, med, sup, 500, expires_in_days=-10, number="DEST-EXPIRED")
    add_batch(db, dest, med, sup, 6, expires_in_days=120, number="DEST-OK")
    add_history(db, dest, med, 3.0)

    run_stockout_predictions(db)
    pred = db.query(PredictionResult).filter_by(facility_id=dest.id).one()
    assert pred.current_stock == 6, "the 500 expired units must be excluded"


# ------------------------------------------------------------------ duplicate pending prevention
def test_regeneration_never_creates_duplicate_pending_transfers(empty_db):
    db = empty_db
    (dest, src, _), med, sup = build_world(db)
    _shortage_destination(db, dest, med, sup)
    add_batch(db, src, med, sup, 200)

    for _ in range(4):
        _run(db)
    pending = _pending(db)

    keys = [(p.destination_facility_id, p.medicine_id) for p in pending]
    assert len(pending) == 1
    assert len(set(keys)) == len(keys)


def test_database_rejects_second_pending_transfer_for_same_destination_and_medicine(empty_db):
    db = empty_db
    (dest, src, _), med, sup = build_world(db)
    _shortage_destination(db, dest, med, sup)
    add_batch(db, src, med, sup, 200)
    original = _run(db)[0]

    duplicate = RedistributionProposal(
        proposal_code="RED-DUP-001", medicine_id=original.medicine_id,
        source_facility_id=original.source_facility_id, destination_facility_id=original.destination_facility_id,
        source_batch_id=original.source_batch_id, suggested_quantity=5, reason="duplicate", status="pending",
    )
    db.add(duplicate)
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_approved_transfer_blocks_new_pending_and_codes_stay_unique(empty_db):
    db = empty_db
    (dest, src, _), med, sup = build_world(db)
    _shortage_destination(db, dest, med, sup)
    add_batch(db, src, med, sup, 200)

    first = _run(db)[0]
    first.status = "approved"
    db.commit()

    again = _run(db)  # must not raise (unique codes) and must not add a second transfer for the same need
    assert again == []
    assert _pending(db) == []
    codes = [p.proposal_code for p in db.query(RedistributionProposal).all()]
    assert len(codes) == len(set(codes))


def test_procurement_regeneration_keeps_order_codes_unique(empty_db):
    db = empty_db
    (dest, _, _), med, sup = build_world(db)
    _shortage_destination(db, dest, med, sup)
    run_stockout_predictions(db)

    from app.models.models import ProcurementOrder

    first = generate_procurement_recommendations(db)
    assert first
    first[0].status = "approved"
    db.commit()
    generate_procurement_recommendations(db)
    generate_procurement_recommendations(db)

    codes = [o.order_code for o in db.query(ProcurementOrder).all()]
    assert len(codes) == len(set(codes))
