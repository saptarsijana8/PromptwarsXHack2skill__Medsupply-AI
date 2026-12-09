from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import ensure_facility_access, get_current_user, require_roles
from app.database.session import get_db
from app.models.models import (
    Facility,
    InventoryBatch,
    Medicine,
    StockMovement,
    Supplier,
    User,
)
from app.schemas.schemas import (
    FacilityOut,
    InventoryBatchCreate,
    InventoryBatchOut,
    InventoryBatchUpdate,
    MedicineOut,
    StockAdjustRequest,
    StockMovementOut,
    SupplierOut,
)
from app.services.expiry_service import classify_expiry, classify_inventory_status
from app.services.intelligence_pipeline import run_full_intelligence_pipeline

router = APIRouter(prefix="/inventory", tags=["Inventory"])


def _serialize_batch(b: InventoryBatch) -> InventoryBatchOut:
    today = date.today()
    days_rem = (b.expiry_date - today).days
    return InventoryBatchOut(
        id=b.id,
        facility_id=b.facility_id,
        facility_name=b.facility.name,
        facility_code=b.facility.code,
        medicine_id=b.medicine_id,
        medicine_name=b.medicine.name,
        medicine_sku=b.medicine.sku,
        category=b.medicine.category,
        unit=b.medicine.unit,
        unit_price=b.medicine.unit_price,
        supplier_id=b.supplier_id,
        supplier_name=b.supplier.name if b.supplier else None,
        batch_number=b.batch_number,
        available_quantity=b.available_quantity,
        minimum_stock_threshold=b.minimum_stock_threshold,
        average_daily_consumption=b.average_daily_consumption,
        manufacturing_date=b.manufacturing_date,
        expiry_date=b.expiry_date,
        days_until_expiry=days_rem,
        expiry_category=classify_expiry(days_rem),
        inventory_status=classify_inventory_status(b.available_quantity, b.minimum_stock_threshold, days_rem),
        last_updated=b.last_updated,
    )


@router.get("/facilities", response_model=List[FacilityOut])
def list_facilities(db: Session = Depends(get_db)):
    return db.query(Facility).order_by(Facility.code.asc()).all()


@router.get("/medicines", response_model=List[MedicineOut])
def list_medicines(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return db.query(Medicine).order_by(Medicine.name.asc()).all()


@router.get("/suppliers", response_model=List[SupplierOut])
def list_suppliers(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return db.query(Supplier).order_by(Supplier.name.asc()).all()


@router.get("/batches", response_model=List[InventoryBatchOut])
def list_batches(
    search: Optional[str] = None,
    category: Optional[str] = None,
    facility_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    query = db.query(InventoryBatch).options(
        joinedload(InventoryBatch.facility),
        joinedload(InventoryBatch.medicine),
        joinedload(InventoryBatch.supplier),
    )
    if facility_id:
        query = query.filter(InventoryBatch.facility_id == facility_id)

    batches = query.order_by(InventoryBatch.expiry_date.asc()).all()
    serialized = [_serialize_batch(b) for b in batches]

    if search:
        q = search.lower().strip()
        serialized = [
            item for item in serialized
            if q in item.medicine_name.lower()
            or q in item.batch_number.lower()
            or q in item.medicine_sku.lower()
        ]
    if category and category != "All":
        serialized = [item for item in serialized if item.category == category]
    if status_filter and status_filter != "All":
        serialized = [item for item in serialized if item.inventory_status == status_filter]

    return serialized


@router.get("/batches/{batch_id}", response_model=InventoryBatchOut)
def get_batch(
    batch_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    batch = (
        db.query(InventoryBatch)
        .options(
            joinedload(InventoryBatch.facility),
            joinedload(InventoryBatch.medicine),
            joinedload(InventoryBatch.supplier),
        )
        .filter(InventoryBatch.id == batch_id)
        .first()
    )
    if not batch:
        raise HTTPException(status_code=404, detail="Inventory batch not found")
    return _serialize_batch(batch)


@router.get("/batches/{batch_id}/history", response_model=List[StockMovementOut])
def get_batch_history(
    batch_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    return (
        db.query(StockMovement)
        .filter(StockMovement.batch_id == batch_id)
        .order_by(StockMovement.created_at.desc())
        .all()
    )


@router.post("/batches", response_model=InventoryBatchOut, status_code=status.HTTP_201_CREATED)
def create_batch(
    payload: InventoryBatchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "inventory_manager", "facility_staff"])),
):
    # Facility-level permission: staff may only add stock to their own facility.
    ensure_facility_access(current_user, payload.facility_id)

    if payload.expiry_date <= payload.manufacturing_date:
        raise HTTPException(status_code=400, detail="Expiry date must be after manufacturing date")

    if not db.query(Facility).filter(Facility.id == payload.facility_id).first():
        raise HTTPException(status_code=404, detail="Facility not found")
    if not db.query(Medicine).filter(Medicine.id == payload.medicine_id).first():
        raise HTTPException(status_code=404, detail="Medicine not found")
    if payload.supplier_id is not None and not db.query(Supplier).filter(Supplier.id == payload.supplier_id).first():
        raise HTTPException(status_code=404, detail="Supplier not found")

    batch = InventoryBatch(**payload.model_dump())
    db.add(batch)
    db.flush()

    db.add(
        StockMovement(
            batch_id=batch.id,
            facility_id=batch.facility_id,
            medicine_id=batch.medicine_id,
            change_amount=batch.available_quantity,
            previous_quantity=0,
            new_quantity=batch.available_quantity,
            movement_type="replenishment",
            notes=f"Added batch {batch.batch_number}",
            created_by_id=current_user.id,
        )
    )
    db.commit()

    # Recalculate intelligence pipeline so dashboard & recommendations stay live
    run_full_intelligence_pipeline(db)

    created = (
        db.query(InventoryBatch)
        .options(
            joinedload(InventoryBatch.facility),
            joinedload(InventoryBatch.medicine),
            joinedload(InventoryBatch.supplier),
        )
        .filter(InventoryBatch.id == batch.id)
        .first()
    )
    return _serialize_batch(created)


@router.put("/batches/{batch_id}", response_model=InventoryBatchOut)
def update_batch(
    batch_id: int,
    payload: InventoryBatchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "inventory_manager", "facility_staff"])),
):
    batch = db.query(InventoryBatch).filter(InventoryBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Inventory batch not found")
    ensure_facility_access(current_user, batch.facility_id)

    prev_qty = batch.available_quantity
    update_data = payload.model_dump(exclude_unset=True)
    if update_data.get("supplier_id") is not None and not db.query(Supplier).filter(
        Supplier.id == update_data["supplier_id"]
    ).first():
        raise HTTPException(status_code=404, detail="Supplier not found")
    mfg = update_data.get("manufacturing_date", batch.manufacturing_date)
    exp = update_data.get("expiry_date", batch.expiry_date)
    if exp <= mfg:
        raise HTTPException(status_code=400, detail="Expiry date must be after manufacturing date")

    for field, value in update_data.items():
        setattr(batch, field, value)

    if batch.available_quantity != prev_qty:
        db.add(
            StockMovement(
                batch_id=batch.id,
                facility_id=batch.facility_id,
                medicine_id=batch.medicine_id,
                change_amount=batch.available_quantity - prev_qty,
                previous_quantity=prev_qty,
                new_quantity=batch.available_quantity,
                movement_type="adjustment",
                notes="Updated via batch edit",
                created_by_id=current_user.id,
            )
        )

    db.commit()
    run_full_intelligence_pipeline(db)

    updated = (
        db.query(InventoryBatch)
        .options(
            joinedload(InventoryBatch.facility),
            joinedload(InventoryBatch.medicine),
            joinedload(InventoryBatch.supplier),
        )
        .filter(InventoryBatch.id == batch.id)
        .first()
    )
    return _serialize_batch(updated)


@router.patch("/batches/{batch_id}/stock", response_model=InventoryBatchOut)
def adjust_stock(
    batch_id: int,
    payload: StockAdjustRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(["admin", "inventory_manager", "facility_staff"])),
):
    batch = db.query(InventoryBatch).filter(InventoryBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Inventory batch not found")
    ensure_facility_access(current_user, batch.facility_id)

    prev_qty = batch.available_quantity
    batch.available_quantity = payload.new_quantity
    db.add(
        StockMovement(
            batch_id=batch.id,
            facility_id=batch.facility_id,
            medicine_id=batch.medicine_id,
            change_amount=payload.new_quantity - prev_qty,
            previous_quantity=prev_qty,
            new_quantity=payload.new_quantity,
            movement_type=payload.movement_type,
            notes=payload.notes or "Manual stock adjustment",
            created_by_id=current_user.id,
        )
    )
    db.commit()
    run_full_intelligence_pipeline(db)

    updated = (
        db.query(InventoryBatch)
        .options(
            joinedload(InventoryBatch.facility),
            joinedload(InventoryBatch.medicine),
            joinedload(InventoryBatch.supplier),
        )
        .filter(InventoryBatch.id == batch.id)
        .first()
    )
    return _serialize_batch(updated)


@router.delete("/batches/{batch_id}", status_code=status.HTTP_200_OK)
def delete_batch(
    batch_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(["admin", "inventory_manager"])),
):
    batch = db.query(InventoryBatch).filter(InventoryBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Inventory batch not found")

    db.delete(batch)
    db.commit()
    run_full_intelligence_pipeline(db)
    return {"message": "Batch deleted successfully", "deleted_id": batch_id}
