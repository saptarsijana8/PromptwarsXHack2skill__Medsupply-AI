from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.models import (
    InventoryBatch,
    PredictionResult,
    ProcurementOrder,
    RedistributionProposal,
)
from app.services.expiry_service import analyze_expiry_batches


def _build_backend_context(
    db: Session,
    facility_id: Optional[int] = None,
    medicine_id: Optional[int] = None,
) -> Dict[str, Any]:
    pred_q = db.query(PredictionResult).options(
        joinedload(PredictionResult.facility),
        joinedload(PredictionResult.medicine),
    )
    if facility_id:
        pred_q = pred_q.filter(PredictionResult.facility_id == facility_id)
    if medicine_id:
        pred_q = pred_q.filter(PredictionResult.medicine_id == medicine_id)
    preds = pred_q.order_by(PredictionResult.estimated_days_remaining.asc()).all()

    redist_q = db.query(RedistributionProposal).options(
        joinedload(RedistributionProposal.medicine),
        joinedload(RedistributionProposal.source_facility),
        joinedload(RedistributionProposal.destination_facility),
    )
    if medicine_id:
        redist_q = redist_q.filter(RedistributionProposal.medicine_id == medicine_id)
    redists = redist_q.all()

    proc_q = db.query(ProcurementOrder).options(
        joinedload(ProcurementOrder.facility),
        joinedload(ProcurementOrder.medicine),
        joinedload(ProcurementOrder.supplier),
    )
    if facility_id:
        proc_q = proc_q.filter(ProcurementOrder.facility_id == facility_id)
    if medicine_id:
        proc_q = proc_q.filter(ProcurementOrder.medicine_id == medicine_id)
    procs = proc_q.all()

    expiry_list = analyze_expiry_batches(db, facility_id=facility_id)
    if medicine_id:
        expiry_list = [e for e in expiry_list if e["medicine_id"] == medicine_id]

    batches_q = db.query(InventoryBatch).options(
        joinedload(InventoryBatch.facility),
        joinedload(InventoryBatch.medicine),
    )
    if facility_id:
        batches_q = batches_q.filter(InventoryBatch.facility_id == facility_id)
    if medicine_id:
        batches_q = batches_q.filter(InventoryBatch.medicine_id == medicine_id)
    batches = batches_q.all()

    return {
        "predictions": [
            {
                "medicine": p.medicine.name,
                "facility": p.facility.name,
                "current_stock": p.current_stock,
                "predicted_daily_demand": p.predicted_daily_demand,
                "days_remaining": p.estimated_days_remaining,
                "risk_level": p.risk_level,
                "confidence": p.confidence_score,
            }
            for p in preds[:15]
        ],
        "expiry_alerts": [
            {
                "medicine": e["medicine_name"],
                "batch": e["batch_number"],
                "facility": e["facility_name"],
                "qty": e["available_quantity"],
                "days_remaining": e["days_remaining"],
                "category": e["expiry_category"],
                "potential_waste": e["potential_waste_units"],
            }
            for e in expiry_list
            if e["days_remaining"] <= 60
        ][:12],
        "redistribution_proposals": [
            {
                "code": r.proposal_code,
                "medicine": r.medicine.name,
                "from": r.source_facility.name,
                "to": r.destination_facility.name,
                "qty": r.suggested_quantity,
                "distance_km": r.estimated_distance_km,
                "eta_hours": r.estimated_delivery_hours,
                "status": r.status,
            }
            for r in redists[:10]
        ],
        "procurement_orders": [
            {
                "code": o.order_code,
                "medicine": o.medicine.name,
                "facility": o.facility.name,
                "suggested_qty": o.suggested_quantity,
                "priority": o.priority,
                "lead_time_days": o.estimated_lead_time_days,
                "status": o.status,
            }
            for o in procs[:10]
        ],
        "surplus_batches": [
            {
                "medicine": b.medicine.name,
                "facility": b.facility.name,
                "qty": b.available_quantity,
                "min_threshold": b.minimum_stock_threshold,
            }
            for b in batches
            if b.available_quantity >= b.minimum_stock_threshold * 2
        ][:10],
    }


def _deterministic_fallback(question: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
    q_lower = question.lower()
    preds = ctx["predictions"]
    expiries = ctx["expiry_alerts"]
    redists = ctx["redistribution_proposals"]
    procs = ctx["procurement_orders"]
    surplus = ctx["surplus_batches"]

    # Check if user is asking about a specific medicine name or keyword
    matched_preds = [
        p for p in preds
        if any(tok in p["medicine"].lower() for tok in q_lower.split() if len(tok) > 3)
        or ("medicine x" in q_lower and "medicine x" in p["medicine"].lower())
        or ("medicine y" in q_lower and "medicine y" in p["medicine"].lower())
        or ("medicine z" in q_lower and "medicine z" in p["medicine"].lower())
    ]

    if "expir" in q_lower:
        if expiries:
            top = expiries[0]
            evidence = [
                f"{e['medicine']} (Batch {e['batch']}) at {e['facility']}: {e['qty']} units, {e['days_remaining']} days remaining ({e['category']})."
                for e in expiries[:4]
            ]
            facilities = list({e["facility"] for e in expiries[:4]})
            return {
                "problem_identified": f"{len(expiries)} medicine batches are expired or approaching expiry within 60 days.",
                "relevant_evidence": evidence,
                "affected_facilities": facilities,
                "suggested_action": (
                    f"Quarantine any already-expired batches immediately. Prioritize FEFO dispensing or transfer for "
                    f"{top['medicine']} at {top['facility']} ({top['days_remaining']} days remaining)."
                ),
                "reasoning": "Batches with available stock exceeding expected consumption before their expiry date risk preventable wastage.",
                "limitations_or_uncertainty": "Generated by MedSupply AI deterministic analytics engine. Expiry impact assumes current daily consumption rates remain steady.",
            }

    if "surplus" in q_lower:
        if surplus:
            evidence = [
                f"{s['medicine']} at {s['facility']}: {s['qty']} units available (min threshold: {s['min_threshold']})."
                for s in surplus[:5]
            ]
            facilities = list({s["facility"] for s in surplus[:5]})
            return {
                "problem_identified": f"Identified {len(surplus)} surplus inventory positions across the network.",
                "relevant_evidence": evidence,
                "affected_facilities": facilities,
                "suggested_action": "Review pending redistribution proposals to reallocate excess stock from surplus hubs to shortage-risk facilities.",
                "reasoning": "Surplus is calculated only above each facility's protected minimum stock threshold and 7-day demand buffer.",
                "limitations_or_uncertainty": "Generated by deterministic fallback engine. Verify physical batch condition before approving simulated transfers.",
            }

    if "redistribut" in q_lower or "priorit" in q_lower or "transfer" in q_lower:
        pending_r = [r for r in redists if r["status"] == "pending"] or redists
        if pending_r:
            top = pending_r[0]
            evidence = [
                f"{r['code']}: Move {r['qty']} units of {r['medicine']} from {r['from']} to {r['to']} ({r['distance_km']} km, ~{r['eta_hours']}h)."
                for r in pending_r[:4]
            ]
            facilities = list({r["from"] for r in pending_r[:3]} | {r["to"] for r in pending_r[:3]})
            return {
                "problem_identified": f"{len(pending_r)} redistribution opportunities identified to mitigate predicted stockouts.",
                "relevant_evidence": evidence,
                "affected_facilities": facilities,
                "suggested_action": f"Prioritize proposal {top['code']}: transfer {top['qty']} units of {top['medicine']} from {top['from']} to {top['to']}.",
                "reasoning": "Prioritization ranks critical stockout destinations matched with the nearest non-expired surplus hub.",
                "limitations_or_uncertainty": "Generated by deterministic fallback engine. Transit times are distance-based estimates and require human authorization.",
            }

    if "procure" in q_lower or "order" in q_lower or "buy" in q_lower:
        if procs:
            top = procs[0]
            evidence = [
                f"{o['code']}: {o['medicine']} at {o['facility']} — suggest {o['suggested_qty']} units ({o['priority']} priority, {o['lead_time_days']}d lead time)."
                for o in procs[:4]
            ]
            facilities = list({o["facility"] for o in procs[:4]})
            return {
                "problem_identified": f"{len(procs)} procurement recommendations require review to cover 30-day demand.",
                "relevant_evidence": evidence,
                "affected_facilities": facilities,
                "suggested_action": f"Review and approve simulated order {top['code']} for {top['suggested_qty']} units of {top['medicine']} at {top['facility']}.",
                "reasoning": "Procurement quantities account for 30-day forecasted consumption plus safety stock minus usable inventory and incoming transfers.",
                "limitations_or_uncertainty": "Generated by deterministic fallback engine. Supplier lead times are historical averages.",
            }

    # Default: Stockout risk summary (or matched medicine)
    target_preds = matched_preds or [p for p in preds if p["risk_level"] in ("Critical", "High")] or preds
    if not target_preds:
        return {
            "problem_identified": "No critical stockout risks detected in the current filter.",
            "relevant_evidence": ["All monitored facility-medicine pairs currently meet safety thresholds."],
            "affected_facilities": [],
            "suggested_action": "Continue routine monitoring and FEFO inventory rotation.",
            "reasoning": "Current usable stock covers projected near-term demand.",
            "limitations_or_uncertainty": "Deterministic fallback engine; predictions depend on recorded consumption history.",
        }

    top = target_preds[0]
    evidence = [
        f"{p['medicine']} at {p['facility']}: {p['current_stock']} units left, ~{p['days_remaining']} days remaining ({p['risk_level']} risk, demand {p['predicted_daily_demand']}/day)."
        for p in target_preds[:4]
    ]
    facilities = list({p["facility"] for p in target_preds[:4]})
    matching_redist = [r for r in redists if r["medicine"] == top["medicine"]]
    action = (
        f"Approve redistribution {matching_redist[0]['code']} ({matching_redist[0]['qty']} units from {matching_redist[0]['from']} to {matching_redist[0]['to']})"
        if matching_redist
        else f"Initiate procurement review for {top['medicine']} at {top['facility']}."
    )

    return {
        "problem_identified": f"{top['medicine']} at {top['facility']} is at {top['risk_level']} risk of stockout (~{top['days_remaining']} days remaining).",
        "relevant_evidence": evidence,
        "affected_facilities": facilities,
        "suggested_action": action,
        "reasoning": "Usable non-expired stock is below safety coverage relative to recent weighted moving average and linear consumption trend.",
        "limitations_or_uncertainty": f"Generated by deterministic fallback engine (model confidence ~{int(top['confidence'] * 100)}%). Human pharmacist/manager authorization required.",
    }


def answer_supply_question(
    db: Session,
    question: str,
    facility_id: Optional[int] = None,
    medicine_id: Optional[int] = None,
) -> Dict[str, Any]:
    ctx = _build_backend_context(db, facility_id=facility_id, medicine_id=medicine_id)
    settings = get_settings()

    if settings.GEMINI_API_KEY:
        try:
            from google import genai

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                "You are MedSupply AI, a healthcare supply-chain intelligence assistant. "
                "Answer the user's question ONLY using the verified JSON backend data below. "
                "NEVER invent medicine quantities, batch numbers, expiry dates, or facilities. "
                "Return valid JSON with exact keys: "
                "problem_identified (string), relevant_evidence (list of strings), "
                "affected_facilities (list of strings), suggested_action (string), "
                "reasoning (string), limitations_or_uncertainty (string).\n\n"
                f"USER QUESTION: {question}\n\n"
                f"VERIFIED BACKEND CONTEXT:\n{json.dumps(ctx, indent=2)}"
            )
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
            parsed = json.loads(response.text)
            required_keys = {
                "problem_identified",
                "relevant_evidence",
                "affected_facilities",
                "suggested_action",
                "reasoning",
                "limitations_or_uncertainty",
            }
            if required_keys.issubset(parsed.keys()):
                return {
                    "question": question,
                    "engine": "gemini",
                    **{k: parsed[k] for k in required_keys},
                    "generated_at": datetime.now(timezone.utc),
                }
        except Exception:
            pass  # Gracefully fall back to deterministic engine

    fallback = _deterministic_fallback(question, ctx)
    return {
        "question": question,
        "engine": "deterministic_fallback",
        **fallback,
        "generated_at": datetime.now(timezone.utc),
    }
