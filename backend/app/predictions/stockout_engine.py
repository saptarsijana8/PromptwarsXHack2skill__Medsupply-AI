from datetime import date, timedelta
from typing import Dict, List, Tuple
import numpy as np
from sklearn.linear_model import LinearRegression
from sqlalchemy.orm import Session, joinedload

from app.models.models import (
    ConsumptionHistory,
    Facility,
    InventoryBatch,
    Medicine,
    PredictionResult,
)


def _compute_demand_forecast(
    history_rows: List[ConsumptionHistory],
    fallback_adc: float,
) -> Tuple[float, float, str, List[str]]:
    """Compute daily demand forecast using Weighted Moving Average + Linear Regression trend
    when >= 14 days of history exist; otherwise fall back to batch average_daily_consumption.
    """
    factors: List[str] = []
    if len(history_rows) < 14:
        adc = max(0.1, float(fallback_adc))
        factors.append(f"Insufficient historical series ({len(history_rows)} days); using baseline ADC ({adc:.2f}/day).")
        return round(adc, 2), 0.60, "Baseline Average Daily Consumption", factors

    quantities = np.array([r.quantity_consumed for r in history_rows], dtype=float)
    recent_window = quantities[-30:] if len(quantities) >= 30 else quantities

    # Weighted Moving Average: last 7 days (65%) vs previous 7 days (35%)
    last_7 = float(np.mean(recent_window[-7:]))
    prev_7 = float(np.mean(recent_window[-14:-7])) if len(recent_window) >= 14 else last_7
    wma = 0.65 * last_7 + 0.35 * prev_7

    # Linear Regression trend over recent window
    x = np.arange(len(recent_window)).reshape(-1, 1)
    model = LinearRegression()
    model.fit(x, recent_window)
    slope = float(model.coef_[0])
    next_7_idx = np.arange(len(recent_window), len(recent_window) + 7).reshape(-1, 1)
    lr_7d_mean = float(np.mean(model.predict(next_7_idx)))

    # Blend WMA and Linear Regression, bounded to avoid unrealistic extrapolation
    predicted_daily = max(0.1, 0.6 * wma + 0.4 * max(0.1, lr_7d_mean))

    # Confidence based on coefficient of variation (bounded 0.58 - 0.92)
    std_dev = float(np.std(recent_window))
    mean_val = max(0.1, float(np.mean(recent_window)))
    cv = std_dev / mean_val
    confidence = round(max(0.58, min(0.92, 0.92 - cv * 0.35)), 2)

    if slope > 0.015:
        factors.append(f"Upward consumption trend detected (+{slope:.3f} units/day slope over {len(recent_window)} days).")
    elif slope < -0.015:
        factors.append(f"Downward consumption trend detected ({slope:.3f} units/day slope).")
    else:
        factors.append("Stable consumption velocity over the past 30 days.")

    factors.append(f"7-day recent average: {last_7:.2f}/day vs prior 7-day average: {prev_7:.2f}/day.")

    return round(predicted_daily, 2), confidence, "Weighted Moving Avg + Linear Regression", factors


def _classify_risk(days_remaining: float, current_stock: int, min_threshold: int) -> str:
    if current_stock == 0 or days_remaining <= 3 or current_stock <= max(1, int(min_threshold * 0.35)):
        return "Critical"
    if days_remaining <= 7 or current_stock <= int(min_threshold * 0.75):
        return "High"
    if days_remaining <= 14 or current_stock <= min_threshold:
        return "Moderate"
    return "Healthy"


def run_stockout_predictions(db: Session) -> List[PredictionResult]:
    """Recalculate stockout predictions for every active (facility, medicine) pair."""
    today = date.today()
    batches = (
        db.query(InventoryBatch)
        .options(joinedload(InventoryBatch.facility), joinedload(InventoryBatch.medicine))
        .all()
    )

    # Group batches by (facility_id, medicine_id)
    grouped: Dict[Tuple[int, int], List[InventoryBatch]] = {}
    for b in batches:
        grouped.setdefault((b.facility_id, b.medicine_id), []).append(b)

    # Clear previous predictions
    db.query(PredictionResult).delete()

    results: List[PredictionResult] = []
    for (fac_id, med_id), fac_batches in grouped.items():
        # Only non-expired batches count toward usable stock
        usable_batches = [b for b in fac_batches if b.expiry_date >= today]
        current_stock = sum(b.available_quantity for b in usable_batches)
        min_threshold = max((b.minimum_stock_threshold for b in fac_batches), default=20)
        fallback_adc = max((b.average_daily_consumption for b in fac_batches), default=1.0)

        history = (
            db.query(ConsumptionHistory)
            .filter(
                ConsumptionHistory.facility_id == fac_id,
                ConsumptionHistory.medicine_id == med_id,
            )
            .order_by(ConsumptionHistory.date.asc())
            .all()
        )

        pred_daily, confidence, model_used, factors = _compute_demand_forecast(history, fallback_adc)
        days_remaining = round(current_stock / max(pred_daily, 0.1), 1)
        stockout_date = today + timedelta(days=int(round(days_remaining))) if days_remaining < 365 else None
        risk_level = _classify_risk(days_remaining, current_stock, min_threshold)

        fac_name = fac_batches[0].facility.name
        med_name = fac_batches[0].medicine.name
        explanation = (
            f"{med_name} at {fac_name} has {current_stock} usable units "
            f"(minimum threshold: {min_threshold}). At a forecasted demand of {pred_daily:.2f} units/day, "
            f"stock is estimated to last {days_remaining:.1f} days ({risk_level} risk). "
            + " ".join(factors)
        )

        pred = PredictionResult(
            facility_id=fac_id,
            medicine_id=med_id,
            current_stock=current_stock,
            predicted_daily_demand=pred_daily,
            predicted_7d_demand=round(pred_daily * 7, 1),
            predicted_30d_demand=round(pred_daily * 30, 1),
            estimated_days_remaining=days_remaining,
            estimated_stockout_date=stockout_date,
            risk_level=risk_level,
            confidence_score=confidence,
            model_used=model_used,
            explanation=explanation,
        )
        db.add(pred)
        results.append(pred)

    db.commit()
    return results


def get_prediction_detail(db: Session, prediction_id: int) -> Dict | None:
    pred = (
        db.query(PredictionResult)
        .options(joinedload(PredictionResult.facility), joinedload(PredictionResult.medicine))
        .filter(PredictionResult.id == prediction_id)
        .first()
    )
    if not pred:
        return None

    today = date.today()
    batches = (
        db.query(InventoryBatch)
        .filter(
            InventoryBatch.facility_id == pred.facility_id,
            InventoryBatch.medicine_id == pred.medicine_id,
        )
        .all()
    )
    min_threshold = max((b.minimum_stock_threshold for b in batches), default=20)

    history = (
        db.query(ConsumptionHistory)
        .filter(
            ConsumptionHistory.facility_id == pred.facility_id,
            ConsumptionHistory.medicine_id == pred.medicine_id,
        )
        .order_by(ConsumptionHistory.date.asc())
        .all()
    )

    historical_series = [
        {"date": h.date.isoformat(), "consumed": h.quantity_consumed}
        for h in history[-30:]
    ]

    # Build 14-day projected inventory curve
    forecast_series = []
    projected_stock = float(pred.current_stock)
    for day_i in range(0, 15):
        d = today + timedelta(days=day_i)
        forecast_series.append({
            "date": d.isoformat(),
            "projected_stock": round(max(0.0, projected_stock), 1),
            "min_threshold": min_threshold,
            "daily_demand": pred.predicted_daily_demand,
        })
        projected_stock -= pred.predicted_daily_demand

    factors = [
        f"Usable non-expired stock: {pred.current_stock} {pred.medicine.unit}",
        f"Safety minimum threshold: {min_threshold} {pred.medicine.unit}",
        f"Predicted daily demand: {pred.predicted_daily_demand:.2f} {pred.medicine.unit}/day",
        f"Forecast horizon confidence: {int(pred.confidence_score * 100)}% ({pred.model_used})",
    ]
    expired_batches = [b for b in batches if b.expiry_date < today and b.available_quantity > 0]
    if expired_batches:
        factors.append(
            f"Excluded {sum(b.available_quantity for b in expired_batches)} expired units from usable stock."
        )

    return {
        "id": pred.id,
        "facility_id": pred.facility_id,
        "facility_name": pred.facility.name,
        "medicine_id": pred.medicine_id,
        "medicine_name": pred.medicine.name,
        "category": pred.medicine.category,
        "unit": pred.medicine.unit,
        "current_stock": pred.current_stock,
        "minimum_stock_threshold": min_threshold,
        "predicted_daily_demand": pred.predicted_daily_demand,
        "predicted_7d_demand": pred.predicted_7d_demand,
        "predicted_30d_demand": pred.predicted_30d_demand,
        "estimated_days_remaining": pred.estimated_days_remaining,
        "estimated_stockout_date": pred.estimated_stockout_date,
        "risk_level": pred.risk_level,
        "confidence_score": pred.confidence_score,
        "model_used": pred.model_used,
        "explanation": pred.explanation,
        "calculated_at": pred.calculated_at,
        "historical_consumption": historical_series,
        "forecast_series": forecast_series,
        "contributing_factors": factors,
    }
