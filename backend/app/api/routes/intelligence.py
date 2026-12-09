from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.database.session import get_db
from app.models.models import (
    InventoryBatch,
    PredictionResult,
    ProcurementOrder,
    RedistributionProposal,
    User,
)
from app.predictions.stockout_engine import get_prediction_detail
from app.schemas.schemas import (
    AIQueryRequest,
    AIStructuredResponse,
    PredictionDetailOut,
    PredictionOut,
    ProcurementOrderOut,
    ProposalActionRequest,
    RedistributionProposalOut,
)
from app.services.ai_service import answer_supply_question
from app.services.expiry_service import analyze_expiry_batches
from app.services.intelligence_pipeline import run_full_intelligence_pipeline

router = APIRouter(prefix="/intelligence", tags=["Intelligence"])

# Allowed review workflow: pending -> approved/rejected, approved -> completed/rejected.
# Final states (rejected, completed) cannot be re-opened by a later action.
_ALLOWED_TRANSITIONS = {
    "pending": {"approve": "approved", "reject": "rejected"},
    "approved": {"complete": "completed", "reject": "rejected"},
}


def _next_status(current_status: str, action: str) -> str:
    target = _ALLOWED_TRANSITIONS.get(current_status, {}).get(action)
    if target is None:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot {action} a proposal that is already '{current_status}'.",
        )
    return target


@router.post("/recalculate")
def recalculate_all(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(["admin", "inventory_manager"])),
):
    return run_full_intelligence_pipeline(db)


@router.get("/predictions", response_model=List[PredictionOut])
def list_predictions(
    facility_id: Optional[int] = None,
    risk_level: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(PredictionResult).options(
        joinedload(PredictionResult.facility),
        joinedload(PredictionResult.medicine),
    )
    if facility_id:
        query = query.filter(PredictionResult.facility_id == facility_id)
    if risk_level and risk_level != "All":
        query = query.filter(PredictionResult.risk_level == risk_level)

    preds = query.order_by(PredictionResult.estimated_days_remaining.asc()).all()
    batches = db.query(InventoryBatch).all()
    thresh_map = {}
    for b in batches:
        key = (b.facility_id, b.medicine_id)
        thresh_map[key] = max(thresh_map.get(key, 0), b.minimum_stock_threshold)

    return [
        PredictionOut(
            id=p.id,
            facility_id=p.facility_id,
            facility_name=p.facility.name,
            medicine_id=p.medicine_id,
            medicine_name=p.medicine.name,
            category=p.medicine.category,
            unit=p.medicine.unit,
            current_stock=p.current_stock,
            minimum_stock_threshold=thresh_map.get((p.facility_id, p.medicine_id), 20),
            predicted_daily_demand=p.predicted_daily_demand,
            predicted_7d_demand=p.predicted_7d_demand,
            predicted_30d_demand=p.predicted_30d_demand,
            estimated_days_remaining=p.estimated_days_remaining,
            estimated_stockout_date=p.estimated_stockout_date,
            risk_level=p.risk_level,
            confidence_score=p.confidence_score,
            model_used=p.model_used,
            explanation=p.explanation or "",
            calculated_at=p.calculated_at,
        )
        for p in preds
    ]


@router.get("/predictions/{prediction_id}", response_model=PredictionDetailOut)
def prediction_detail(
    prediction_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    detail = get_prediction_detail(db, prediction_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Prediction record not found")
    return detail


@router.get("/expiry")
def list_expiry_intelligence(
    facility_id: Optional[int] = None,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    items = analyze_expiry_batches(db, facility_id=facility_id)
    if category and category != "All":
        items = [i for i in items if i["expiry_category"] == category]
    return items


@router.get("/redistribution", response_model=List[RedistributionProposalOut])
def list_redistribution_proposals(
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(RedistributionProposal).options(
        joinedload(RedistributionProposal.medicine),
        joinedload(RedistributionProposal.source_facility),
        joinedload(RedistributionProposal.destination_facility),
        joinedload(RedistributionProposal.source_batch),
    )
    if status_filter and status_filter != "All":
        query = query.filter(RedistributionProposal.status == status_filter.lower())

    props = query.order_by(RedistributionProposal.created_at.desc()).all()
    return [
        RedistributionProposalOut(
            id=p.id,
            proposal_code=p.proposal_code,
            medicine_id=p.medicine_id,
            medicine_name=p.medicine.name,
            medicine_unit=p.medicine.unit,
            source_facility_id=p.source_facility_id,
            source_facility_name=p.source_facility.name,
            destination_facility_id=p.destination_facility_id,
            destination_facility_name=p.destination_facility.name,
            source_batch_id=p.source_batch_id,
            batch_number=p.source_batch.batch_number if p.source_batch else None,
            batch_expiry_date=p.source_batch.expiry_date if p.source_batch else None,
            suggested_quantity=p.suggested_quantity,
            risk_addressed=p.risk_addressed,
            estimated_distance_km=p.estimated_distance_km,
            estimated_delivery_hours=p.estimated_delivery_hours,
            reason=p.reason,
            status=p.status,
            reviewed_at=p.reviewed_at,
            created_at=p.created_at,
        )
        for p in props
    ]


@router.post("/redistribution/{proposal_id}/action", response_model=RedistributionProposalOut)
def act_on_redistribution(
    proposal_id: int,
    payload: ProposalActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "inventory_manager"])),
):
    prop = (
        db.query(RedistributionProposal)
        .options(
            joinedload(RedistributionProposal.medicine),
            joinedload(RedistributionProposal.source_facility),
            joinedload(RedistributionProposal.destination_facility),
            joinedload(RedistributionProposal.source_batch),
        )
        .filter(RedistributionProposal.id == proposal_id)
        .first()
    )
    if not prop:
        raise HTTPException(status_code=404, detail="Redistribution proposal not found")

    prop.status = _next_status(prop.status, payload.action)
    prop.reviewed_by_id = current_user.id
    prop.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(prop)

    return RedistributionProposalOut(
        id=prop.id,
        proposal_code=prop.proposal_code,
        medicine_id=prop.medicine_id,
        medicine_name=prop.medicine.name,
        medicine_unit=prop.medicine.unit,
        source_facility_id=prop.source_facility_id,
        source_facility_name=prop.source_facility.name,
        destination_facility_id=prop.destination_facility_id,
        destination_facility_name=prop.destination_facility.name,
        source_batch_id=prop.source_batch_id,
        batch_number=prop.source_batch.batch_number if prop.source_batch else None,
        batch_expiry_date=prop.source_batch.expiry_date if prop.source_batch else None,
        suggested_quantity=prop.suggested_quantity,
        risk_addressed=prop.risk_addressed,
        estimated_distance_km=prop.estimated_distance_km,
        estimated_delivery_hours=prop.estimated_delivery_hours,
        reason=prop.reason,
        status=prop.status,
        reviewed_at=prop.reviewed_at,
        created_at=prop.created_at,
    )


@router.get("/procurement", response_model=List[ProcurementOrderOut])
def list_procurement_orders(
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(ProcurementOrder).options(
        joinedload(ProcurementOrder.facility),
        joinedload(ProcurementOrder.medicine),
        joinedload(ProcurementOrder.supplier),
    )
    if status_filter and status_filter != "All":
        query = query.filter(ProcurementOrder.status == status_filter.lower())

    orders = query.order_by(ProcurementOrder.created_at.desc()).all()
    return [
        ProcurementOrderOut(
            id=o.id,
            order_code=o.order_code,
            facility_id=o.facility_id,
            facility_name=o.facility.name,
            medicine_id=o.medicine_id,
            medicine_name=o.medicine.name,
            medicine_unit=o.medicine.unit,
            supplier_id=o.supplier_id,
            supplier_name=o.supplier.name if o.supplier else None,
            current_stock=o.current_stock,
            forecasted_demand=o.forecasted_demand,
            suggested_quantity=o.suggested_quantity,
            estimated_lead_time_days=o.estimated_lead_time_days,
            estimated_cost=o.estimated_cost,
            priority=o.priority,
            status=o.status,
            reason=o.reason,
            reviewed_at=o.reviewed_at,
            created_at=o.created_at,
        )
        for o in orders
    ]


@router.post("/procurement/{order_id}/action", response_model=ProcurementOrderOut)
def act_on_procurement(
    order_id: int,
    payload: ProposalActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "inventory_manager"])),
):
    order = (
        db.query(ProcurementOrder)
        .options(
            joinedload(ProcurementOrder.facility),
            joinedload(ProcurementOrder.medicine),
            joinedload(ProcurementOrder.supplier),
        )
        .filter(ProcurementOrder.id == order_id)
        .first()
    )
    if not order:
        raise HTTPException(status_code=404, detail="Procurement proposal not found")

    order.status = _next_status(order.status, payload.action)
    order.reviewed_by_id = current_user.id
    order.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(order)

    return ProcurementOrderOut(
        id=order.id,
        order_code=order.order_code,
        facility_id=order.facility_id,
        facility_name=order.facility.name,
        medicine_id=order.medicine_id,
        medicine_name=order.medicine.name,
        medicine_unit=order.medicine.unit,
        supplier_id=order.supplier_id,
        supplier_name=order.supplier.name if order.supplier else None,
        current_stock=order.current_stock,
        forecasted_demand=order.forecasted_demand,
        suggested_quantity=order.suggested_quantity,
        estimated_lead_time_days=order.estimated_lead_time_days,
        estimated_cost=order.estimated_cost,
        priority=order.priority,
        status=order.status,
        reason=order.reason,
        reviewed_at=order.reviewed_at,
        created_at=order.created_at,
    )


@router.post("/ai/query", response_model=AIStructuredResponse)
def query_ai_insights(
    payload: AIQueryRequest,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return answer_supply_question(
        db=db,
        question=payload.question,
        facility_id=payload.facility_id,
        medicine_id=payload.medicine_id,
    )
