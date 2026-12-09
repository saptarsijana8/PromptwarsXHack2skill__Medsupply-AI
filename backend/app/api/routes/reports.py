import csv
import io
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.models import (
    Facility,
    InventoryBatch,
    PredictionResult,
    ProcurementOrder,
    RedistributionProposal,
    User,
)
from app.services.expiry_service import analyze_expiry_batches

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/summary")
def get_reports_summary(
    facility_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    facilities = db.query(Facility).order_by(Facility.code.asc()).all()
    batches_q = db.query(InventoryBatch).options(
        joinedload(InventoryBatch.facility),
        joinedload(InventoryBatch.medicine),
    )
    if facility_id:
        batches_q = batches_q.filter(InventoryBatch.facility_id == facility_id)
    batches = batches_q.all()

    preds_q = db.query(PredictionResult).options(
        joinedload(PredictionResult.facility),
        joinedload(PredictionResult.medicine),
    )
    if facility_id:
        preds_q = preds_q.filter(PredictionResult.facility_id == facility_id)
    preds = preds_q.all()

    expiry_items = analyze_expiry_batches(db, facility_id=facility_id)

    redist_q = db.query(RedistributionProposal).options(
        joinedload(RedistributionProposal.medicine),
        joinedload(RedistributionProposal.source_facility),
        joinedload(RedistributionProposal.destination_facility),
    )
    if facility_id:
        redist_q = redist_q.filter(
            (RedistributionProposal.source_facility_id == facility_id)
            | (RedistributionProposal.destination_facility_id == facility_id)
        )
    redists = redist_q.all()

    proc_q = db.query(ProcurementOrder).options(
        joinedload(ProcurementOrder.facility),
        joinedload(ProcurementOrder.medicine),
        joinedload(ProcurementOrder.supplier),
    )
    if facility_id:
        proc_q = proc_q.filter(ProcurementOrder.facility_id == facility_id)
    procs = proc_q.all()

    # Facility-wise inventory comparison
    facility_comparison = []
    for fac in facilities:
        fac_batches = [b for b in batches if b.facility_id == fac.id]
        fac_preds = [p for p in preds if p.facility_id == fac.id]
        fac_exp = [e for e in expiry_items if e["facility_id"] == fac.id and e["days_remaining"] <= 30]
        facility_comparison.append({
            "facility_id": fac.id,
            "facility_code": fac.code,
            "facility_name": fac.name,
            "total_batches": len(fac_batches),
            "total_units": sum(b.available_quantity for b in fac_batches),
            "inventory_value": round(sum(b.available_quantity * b.medicine.unit_price for b in fac_batches), 2),
            "at_risk_count": sum(1 for p in fac_preds if p.risk_level in ("Critical", "High")),
            "expiring_soon_count": len(fac_exp),
        })

    return {
        "inventory_overview": {
            "total_batches": len(batches),
            "total_units": sum(b.available_quantity for b in batches),
            "total_value": round(sum(b.available_quantity * b.medicine.unit_price for b in batches), 2),
        },
        "stockout_risk_report": [
            {
                "medicine": p.medicine.name,
                "facility": p.facility.name,
                "current_stock": p.current_stock,
                "daily_demand": p.predicted_daily_demand,
                "days_remaining": p.estimated_days_remaining,
                "risk_level": p.risk_level,
            }
            for p in preds
        ],
        "expiry_report": expiry_items,
        "redistribution_history": [
            {
                "code": r.proposal_code,
                "medicine": r.medicine.name,
                "source": r.source_facility.name,
                "destination": r.destination_facility.name,
                "quantity": r.suggested_quantity,
                "distance_km": r.estimated_distance_km,
                "status": r.status,
            }
            for r in redists
        ],
        "procurement_summary": [
            {
                "code": o.order_code,
                "medicine": o.medicine.name,
                "facility": o.facility.name,
                "supplier": o.supplier.name if o.supplier else "N/A",
                "suggested_quantity": o.suggested_quantity,
                "estimated_cost": o.estimated_cost,
                "priority": o.priority,
                "status": o.status,
            }
            for o in procs
        ],
        "facility_comparison": facility_comparison,
    }


@router.get("/export/{report_type}")
def export_csv_report(
    report_type: str,
    facility_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
):
    summary = get_reports_summary(facility_id=facility_id, db=db, _current_user=_current_user)
    output = io.StringIO()
    writer = csv.writer(output)

    if report_type == "stockout":
        writer.writerow(["Medicine", "Facility", "Current Stock", "Daily Demand", "Days Remaining", "Risk Level"])
        for row in summary["stockout_risk_report"]:
            writer.writerow([row["medicine"], row["facility"], row["current_stock"], row["daily_demand"], row["days_remaining"], row["risk_level"]])
    elif report_type == "expiry":
        writer.writerow(["Medicine", "Batch", "Facility", "Quantity", "Expiry Date", "Days Remaining", "Category", "Recommended Action"])
        for row in summary["expiry_report"]:
            writer.writerow([row["medicine_name"], row["batch_number"], row["facility_name"], row["available_quantity"], row["expiry_date"], row["days_remaining"], row["expiry_category"], row["recommended_action"]])
    elif report_type == "redistribution":
        writer.writerow(["Proposal Code", "Medicine", "Source Facility", "Destination Facility", "Quantity", "Distance (km)", "Status"])
        for row in summary["redistribution_history"]:
            writer.writerow([row["code"], row["medicine"], row["source"], row["destination"], row["quantity"], row["distance_km"], row["status"]])
    elif report_type == "procurement":
        writer.writerow(["Order Code", "Medicine", "Facility", "Supplier", "Suggested Qty", "Estimated Cost", "Priority", "Status"])
        for row in summary["procurement_summary"]:
            writer.writerow([row["code"], row["medicine"], row["facility"], row["supplier"], row["suggested_quantity"], row["estimated_cost"], row["priority"], row["status"]])
    elif report_type == "facilities":
        writer.writerow(["Code", "Facility Name", "Total Batches", "Total Units", "Inventory Value ($)", "At-Risk Items", "Expiring Soon"])
        for row in summary["facility_comparison"]:
            writer.writerow([row["facility_code"], row["facility_name"], row["total_batches"], row["total_units"], row["inventory_value"], row["at_risk_count"], row["expiring_soon_count"]])
    else:
        raise HTTPException(status_code=400, detail="Unsupported report type")

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=medsupply_{report_type}_report.csv"},
    )
