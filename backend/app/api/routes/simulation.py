"""What-if simulation endpoints.

Every endpoint works on the caller's own list of adjustments and on a temporary in-memory copy
of the data. None of them modifies inventory, consumption history, predictions, proposals or
orders in the real database.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import Facility, Medicine, SimulationAdjustment, User
from app.schemas.schemas import SimulationAdjustmentCreate, SimulationState
from app.services.simulation_service import (
    MAX_ADJUSTMENTS_PER_USER,
    run_simulation,
)

router = APIRouter(prefix="/simulation", tags=["Simulation"])

_VALUE_LIMITS = {
    "consumption_increase": (0.0, 500.0, "Consumption increase must be between 0 and 500 percent."),
    "stock_reduction": (0.0, 100.0, "Stock reduction must be between 0 and 100 percent."),
    "procurement_delay": (0.0, 90.0, "Procurement delay must be between 1 and 90 days."),
}


@router.get("", response_model=SimulationState)
def get_simulation(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return run_simulation(db, current_user.id)


@router.post("/adjustments", response_model=SimulationState, status_code=status.HTTP_201_CREATED)
def add_adjustment(
    payload: SimulationAdjustmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    low, high, message = _VALUE_LIMITS[payload.type]
    value = payload.value
    if payload.type == "procurement_delay":
        value = float(round(value))
        if value < 1:
            raise HTTPException(status_code=422, detail=message)
    if value <= low or value > high:
        raise HTTPException(status_code=422, detail=message)

    if payload.facility_id is not None and not db.query(Facility).filter(Facility.id == payload.facility_id).first():
        raise HTTPException(status_code=404, detail="Facility not found")
    if payload.medicine_id is not None and not db.query(Medicine).filter(Medicine.id == payload.medicine_id).first():
        raise HTTPException(status_code=404, detail="Medicine not found")

    existing = db.query(SimulationAdjustment).filter(SimulationAdjustment.user_id == current_user.id).count()
    if existing >= MAX_ADJUSTMENTS_PER_USER:
        raise HTTPException(
            status_code=400,
            detail=f"A simulation can hold at most {MAX_ADJUSTMENTS_PER_USER} adjustments. Remove or reset some first.",
        )

    db.add(
        SimulationAdjustment(
            user_id=current_user.id,
            adjustment_type=payload.type,
            facility_id=payload.facility_id,
            medicine_id=payload.medicine_id,
            value=value,
        )
    )
    db.commit()  # only the simulation_adjustments table is written
    return run_simulation(db, current_user.id)


@router.delete("/adjustments/{adjustment_id}", response_model=SimulationState)
def remove_adjustment(
    adjustment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    adj = (
        db.query(SimulationAdjustment)
        .filter(SimulationAdjustment.id == adjustment_id, SimulationAdjustment.user_id == current_user.id)
        .first()
    )
    if not adj:
        raise HTTPException(status_code=404, detail="Simulation adjustment not found")
    db.delete(adj)
    db.commit()
    return run_simulation(db, current_user.id)


@router.post("/reset", response_model=SimulationState)
def reset_simulation(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Discard all of the caller's simulated changes. The original dataset is untouched either way."""
    db.query(SimulationAdjustment).filter(SimulationAdjustment.user_id == current_user.id).delete()
    db.commit()
    return run_simulation(db, current_user.id)
