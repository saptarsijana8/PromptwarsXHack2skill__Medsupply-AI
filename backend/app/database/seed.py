from datetime import date, timedelta
import math
import random
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import get_password_hash
from app.models.models import (
    ConsumptionHistory,
    Facility,
    InventoryBatch,
    Medicine,
    Notification,
    PredictionResult,
    ProcurementOrder,
    RedistributionProposal,
    SimulationAdjustment,
    StockMovement,
    Supplier,
    User,
)


def seed_database(db: Session, force_reset: bool = False) -> dict:
    """Seed realistic simulated healthcare network data.
    Includes 5 facilities, 10 medicines, multiple batches, 75 days of consumption history,
    and the predefined demonstration scenario (Medicine X/Y/Z across Facilities A/B/C).
    """
    existing_facilities = db.query(Facility).count()
    if existing_facilities > 0 and not force_reset:
        return {"status": "already_seeded", "facilities": existing_facilities}

    if force_reset:
        db.query(SimulationAdjustment).delete()
        db.query(Notification).delete()
        db.query(PredictionResult).delete()
        db.query(RedistributionProposal).delete()
        db.query(ProcurementOrder).delete()
        db.query(StockMovement).delete()
        db.query(ConsumptionHistory).delete()
        db.query(InventoryBatch).delete()
        db.query(Medicine).delete()
        db.query(Supplier).delete()
        db.query(User).delete()
        db.query(Facility).delete()
        db.commit()

    today = date.today()
    rng = random.Random(42)

    # 1. Facilities (5 realistic regional healthcare facilities with coordinates)
    facilities_data = [
        {
            "code": "FAC-A",
            "name": "Facility A - Metro Central Hospital",
            "facility_type": "Tertiary Referral Hospital",
            "city": "Boston",
            "state": "MA",
            "address": "450 Brookline Ave, Boston, MA",
            "latitude": 42.3388,
            "longitude": -71.1066,
            "contact_email": "pharmacy@metrocentral.demo",
            "contact_phone": "+1 (617) 555-0101",
            "capacity_level": "High Volume",
        },
        {
            "code": "FAC-B",
            "name": "Facility B - Northside Medical Center",
            "facility_type": "Regional Medical Center",
            "city": "Cambridge",
            "state": "MA",
            "address": "1493 Cambridge St, Cambridge, MA",
            "latitude": 42.3744,
            "longitude": -71.1047,
            "contact_email": "supply@northsidemed.demo",
            "contact_phone": "+1 (617) 555-0102",
            "capacity_level": "Regional Hub",
        },
        {
            "code": "FAC-C",
            "name": "Facility C - Harborview Community Clinic",
            "facility_type": "Community Hospital",
            "city": "Quincy",
            "state": "MA",
            "address": "114 Whitwell St, Quincy, MA",
            "latitude": 42.2529,
            "longitude": -71.0023,
            "contact_email": "rx@harborview.demo",
            "contact_phone": "+1 (617) 555-0103",
            "capacity_level": "Standard",
        },
        {
            "code": "FAC-D",
            "name": "Facility D - Westgate General Hospital",
            "facility_type": "General Hospital",
            "city": "Newton",
            "state": "MA",
            "address": "2014 Washington St, Newton, MA",
            "latitude": 42.3318,
            "longitude": -71.2465,
            "contact_email": "inventory@westgategen.demo",
            "contact_phone": "+1 (617) 555-0104",
            "capacity_level": "Standard",
        },
        {
            "code": "FAC-E",
            "name": "Facility E - Southpoint Urgent Care",
            "facility_type": "Urgent Care & Trauma Center",
            "city": "Dedham",
            "state": "MA",
            "address": "780 Providence Hwy, Dedham, MA",
            "latitude": 42.2415,
            "longitude": -71.1662,
            "contact_email": "ops@southpointcare.demo",
            "contact_phone": "+1 (617) 555-0105",
            "capacity_level": "Compact",
        },
    ]
    facilities = []
    for f in facilities_data:
        obj = Facility(**f)
        db.add(obj)
        facilities.append(obj)
    db.flush()

    # 2. Users
    # Demo accounts (with the publicly documented passwords) exist ONLY in DEMO_MODE.
    # A non-demo deployment can bootstrap one administrator via SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD.
    cfg = get_settings()
    users_data = []
    if cfg.DEMO_MODE:
        users_data = [
            {
                "email": "admin@medsupply.ai",
                "full_name": "Dr. Elena Vance",
                "hashed_password": get_password_hash("Admin@2026"),
                "role": "admin",
                "facility_id": facilities[0].id,
            },
            {
                "email": "manager@medsupply.ai",
                "full_name": "Marcus Chen",
                "hashed_password": get_password_hash("Manager@2026"),
                "role": "inventory_manager",
                "facility_id": facilities[1].id,
            },
            {
                "email": "staff@medsupply.ai",
                "full_name": "Priya Nair",
                "hashed_password": get_password_hash("Staff@2026"),
                "role": "facility_staff",
                "facility_id": facilities[0].id,
            },
        ]
    elif cfg.SEED_ADMIN_EMAIL and cfg.SEED_ADMIN_PASSWORD:
        users_data = [
            {
                "email": cfg.SEED_ADMIN_EMAIL.lower().strip(),
                "full_name": "Administrator",
                "hashed_password": get_password_hash(cfg.SEED_ADMIN_PASSWORD),
                "role": "admin",
                "facility_id": facilities[0].id,
            }
        ]
    for u in users_data:
        db.add(User(**u))
    db.flush()

    # 3. Suppliers
    suppliers_data = [
        {
            "code": "SUP-01",
            "name": "MedCore BioPharma Distribution",
            "contact_email": "orders@medcore.demo",
            "contact_phone": "+1 (800) 555-2210",
            "lead_time_days": 4,
            "reliability_score": 0.96,
            "city": "Boston, MA",
        },
        {
            "code": "SUP-02",
            "name": "Atlantic Cold-Chain Logistics",
            "contact_email": "dispatch@atlanticcc.demo",
            "contact_phone": "+1 (800) 555-4430",
            "lead_time_days": 6,
            "reliability_score": 0.92,
            "city": "Worcester, MA",
        },
        {
            "code": "SUP-03",
            "name": "Apex Generic Therapeutics",
            "contact_email": "fulfillment@apexrx.demo",
            "contact_phone": "+1 (800) 555-7790",
            "lead_time_days": 3,
            "reliability_score": 0.98,
            "city": "Providence, RI",
        },
    ]
    suppliers = []
    for s in suppliers_data:
        obj = Supplier(**s)
        db.add(obj)
        suppliers.append(obj)
    db.flush()

    # 4. Medicines (10 essential medicines; first 3 represent Medicine X, Y, Z)
    medicines_data = [
        {
            "sku": "MED-X-001",
            "name": "Amoxicillin 500mg (Medicine X)",
            "generic_name": "Amoxicillin Trihydrate",
            "category": "Antibiotics",
            "dosage_form": "Capsule Pack",
            "strength": "500mg",
            "unit": "packs",
            "unit_price": 12.50,
            "is_essential": True,
            "storage_condition": "Room Temperature (15-25°C)",
            "description": "Broad-spectrum beta-lactam antibiotic for acute bacterial infections.",
        },
        {
            "sku": "MED-Y-002",
            "name": "Insulin Glargine 100U/mL (Medicine Y)",
            "generic_name": "Insulin Glargine",
            "category": "Endocrine & Diabetes",
            "dosage_form": "Pre-filled Pen",
            "strength": "100U/mL",
            "unit": "pens",
            "unit_price": 42.00,
            "is_essential": True,
            "storage_condition": "Refrigerated (2-8°C)",
            "description": "Long-acting basal insulin analog requiring cold-chain storage.",
        },
        {
            "sku": "MED-Z-003",
            "name": "Ceftriaxone 1g IV (Medicine Z)",
            "generic_name": "Ceftriaxone Sodium",
            "category": "Antibiotics",
            "dosage_form": "IV Vial",
            "strength": "1g",
            "unit": "vials",
            "unit_price": 18.75,
            "is_essential": True,
            "storage_condition": "Room Temperature (15-25°C)",
            "description": "Third-generation cephalosporin for severe inpatient infections.",
        },
        {
            "sku": "MED-004",
            "name": "Epinephrine 1mg/mL Auto-Injector",
            "generic_name": "Epinephrine",
            "category": "Emergency & Critical Care",
            "dosage_form": "Auto-Injector",
            "strength": "1mg/mL",
            "unit": "units",
            "unit_price": 65.00,
            "is_essential": True,
            "storage_condition": "Room Temperature (15-25°C)",
            "description": "First-line emergency treatment for anaphylaxis and cardiac arrest.",
        },
        {
            "sku": "MED-005",
            "name": "Paracetamol 500mg",
            "generic_name": "Acetaminophen",
            "category": "Analgesics",
            "dosage_form": "Tablet Strip",
            "strength": "500mg",
            "unit": "strips",
            "unit_price": 4.20,
            "is_essential": True,
            "storage_condition": "Room Temperature (15-25°C)",
            "description": "Standard antipyretic and analgesic for inpatient and outpatient care.",
        },
        {
            "sku": "MED-006",
            "name": "Salbutamol 100mcg Inhaler",
            "generic_name": "Albuterol Sulfate",
            "category": "Respiratory",
            "dosage_form": "Metered Dose Inhaler",
            "strength": "100mcg",
            "unit": "inhalers",
            "unit_price": 16.40,
            "is_essential": True,
            "storage_condition": "Room Temperature (15-25°C)",
            "description": "Short-acting bronchodilator for acute asthma and COPD.",
        },
        {
            "sku": "MED-007",
            "name": "Enoxaparin 40mg/0.4mL",
            "generic_name": "Enoxaparin Sodium",
            "category": "Cardiovascular",
            "dosage_form": "Pre-filled Syringe",
            "strength": "40mg",
            "unit": "syringes",
            "unit_price": 24.80,
            "is_essential": True,
            "storage_condition": "Room Temperature (15-25°C)",
            "description": "Low-molecular-weight heparin for DVT prophylaxis.",
        },
        {
            "sku": "MED-008",
            "name": "Metformin 500mg XR",
            "generic_name": "Metformin Hydrochloride",
            "category": "Endocrine & Diabetes",
            "dosage_form": "Tablet Bottle",
            "strength": "500mg",
            "unit": "bottles",
            "unit_price": 8.90,
            "is_essential": True,
            "storage_condition": "Room Temperature (15-25°C)",
            "description": "First-line oral antihyperglycemic agent.",
        },
        {
            "sku": "MED-009",
            "name": "Ondansetron 4mg/2mL",
            "generic_name": "Ondansetron Hydrochloride",
            "category": "Gastrointestinal",
            "dosage_form": "IV Ampoule",
            "strength": "4mg",
            "unit": "ampoules",
            "unit_price": 9.50,
            "is_essential": False,
            "storage_condition": "Room Temperature (15-25°C)",
            "description": "5-HT3 antagonist for post-operative and chemotherapy-induced nausea.",
        },
        {
            "sku": "MED-010",
            "name": "Azithromycin 250mg",
            "generic_name": "Azithromycin Dihydrate",
            "category": "Antibiotics",
            "dosage_form": "Tablet Pack",
            "strength": "250mg",
            "unit": "packs",
            "unit_price": 14.00,
            "is_essential": True,
            "storage_condition": "Room Temperature (15-25°C)",
            "description": "Macrolide antibiotic for respiratory and community-acquired infections.",
        },
    ]
    medicines = []
    for m in medicines_data:
        obj = Medicine(**m)
        db.add(obj)
        medicines.append(obj)
    db.flush()

    # 5. Inventory Batches
    # Format: (fac_idx, med_idx, sup_idx, batch_no, qty, min_thresh, adc, mfg_days_ago, exp_days_from_now)
    batch_specs = [
        # --- Medicine X (Amoxicillin 500mg) scenario ---
        (0, 0, 0, "AMX-26A1", 5, 25, 4.5, 180, 145),     # Fac A: 5 units (CRITICAL SHORTAGE)
        (1, 0, 0, "AMX-26B1", 100, 20, 3.0, 120, 210),   # Fac B: 100 units (SURPLUS -> transferable)
        (2, 0, 2, "AMX-26C1", 20, 15, 2.0, 90, 180),     # Fac C: 20 units
        (3, 0, 0, "AMX-26D1", 55, 20, 2.5, 100, 195),    # Fac D: 55 units
        (4, 0, 2, "AMX-26E1", 14, 15, 1.8, 140, 24),     # Fac E: 14 units, expiring in 24 days

        # --- Medicine Y (Insulin Glargine) scenario ---
        (0, 1, 1, "INS-26A1", 80, 20, 2.5, 90, 160),     # Fac A: 80 units (SURPLUS)
        (1, 1, 1, "INS-26B1", 10, 20, 3.2, 110, 140),    # Fac B: 10 units (HIGH/CRITICAL SHORTAGE)
        (2, 1, 1, "INS-26C1", 15, 18, 2.4, 100, 130),    # Fac C: 15 units (MODERATE/HIGH)
        (3, 1, 1, "INS-26D1", 45, 15, 2.0, 60, 220),     # Fac D: 45 units
        (4, 1, 1, "INS-26E1", 28, 12, 1.2, 200, 6),      # Fac E: 28 units, EXPIRING IN 6 DAYS!

        # --- Medicine Z (Ceftriaxone 1g IV) scenario ---
        (0, 2, 0, "CEF-26A1", 20, 25, 3.5, 150, 175),    # Fac A: 20 units (HIGH RISK)
        (1, 2, 0, "CEF-26B1", 15, 20, 2.8, 130, 190),    # Fac B: 15 units (HIGH RISK)
        (2, 2, 2, "CEF-26C1", 120, 20, 2.5, 80, 230),    # Fac C: 120 units (SURPLUS -> transferable)
        (3, 2, 0, "CEF-26D1", 40, 18, 2.0, 95, 165),     # Fac D: 40 units

        # --- Additional realistic batches across the network ---
        (0, 3, 0, "EPI-26A1", 8, 15, 1.8, 210, 110),     # Fac A Epinephrine: low stock
        (1, 3, 0, "EPI-26B1", 48, 15, 1.2, 110, 240),    # Fac B Epinephrine: surplus
        (3, 3, 2, "EPI-26D1", 22, 12, 1.0, 300, -4),     # Fac D Epinephrine: EXPIRED 4 days ago (never redistribute!)

        (0, 4, 2, "PCM-26A1", 180, 50, 8.0, 60, 320),    # Fac A Paracetamol: healthy
        (2, 4, 2, "PCM-26C1", 95, 40, 5.5, 190, 48),     # Fac C Paracetamol: expiring within 60 days
        (4, 4, 2, "PCM-26E1", 110, 35, 4.5, 70, 290),

        (0, 5, 0, "SAL-26A1", 34, 15, 2.0, 100, 210),
        (1, 5, 0, "SAL-26B1", 12, 18, 2.6, 130, 150),    # Fac B Salbutamol: low
        (3, 5, 2, "SAL-26D1", 64, 15, 1.8, 80, 260),     # Fac D Salbutamol: surplus

        (0, 6, 1, "ENX-26A1", 42, 20, 2.2, 160, 19),     # Fac A Enoxaparin: expiring in 19 days
        (2, 6, 1, "ENX-26C1", 55, 20, 1.8, 70, 220),

        (1, 7, 2, "MET-26B1", 140, 40, 5.0, 50, 350),
        (3, 7, 2, "MET-26D1", 75, 30, 3.2, 90, 280),

        (0, 8, 0, "OND-26A1", 60, 20, 2.5, 110, 200),
        (4, 8, 0, "OND-26E1", 9, 15, 2.2, 120, 135),     # Fac E Ondansetron: low

        (2, 9, 2, "AZM-26C1", 85, 25, 3.0, 85, 215),
        (4, 9, 2, "AZM-26E1", 30, 20, 2.4, 175, 28),     # Fac E Azithromycin: expiring in 28 days
    ]

    batches = []
    for fac_idx, med_idx, sup_idx, batch_no, qty, min_t, adc, mfg_ago, exp_in in batch_specs:
        b = InventoryBatch(
            facility_id=facilities[fac_idx].id,
            medicine_id=medicines[med_idx].id,
            supplier_id=suppliers[sup_idx].id,
            batch_number=batch_no,
            available_quantity=qty,
            minimum_stock_threshold=min_t,
            average_daily_consumption=adc,
            manufacturing_date=today - timedelta(days=mfg_ago),
            expiry_date=today + timedelta(days=exp_in),
        )
        db.add(b)
        batches.append(b)
    db.flush()

    for b in batches:
        db.add(
            StockMovement(
                batch_id=b.id,
                facility_id=b.facility_id,
                medicine_id=b.medicine_id,
                change_amount=b.available_quantity,
                previous_quantity=0,
                new_quantity=b.available_quantity,
                movement_type="initial_seed",
                notes=f"Initial simulated batch {b.batch_number}",
            )
        )

    # 6. 75 days of simulated consumption history per (facility, medicine) pair in batches
    seen_pairs = set()
    consumption_rows = []
    for b in batches:
        pair = (b.facility_id, b.medicine_id)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        base_adc = b.average_daily_consumption
        # Add realistic slight upward demand trend for critical items
        is_rising = b.available_quantity <= b.minimum_stock_threshold
        for day_offset in range(75, 0, -1):
            d = today - timedelta(days=day_offset)
            weekday_factor = 1.12 if d.weekday() < 5 else 0.78
            trend_factor = 1.0 + ((75 - day_offset) / 75.0) * (0.22 if is_rising else 0.04)
            noise = rng.uniform(0.82, 1.18)
            qty = round(max(0.2, base_adc * weekday_factor * trend_factor * noise), 2)
            consumption_rows.append(
                ConsumptionHistory(
                    facility_id=b.facility_id,
                    medicine_id=b.medicine_id,
                    date=d,
                    quantity_consumed=qty,
                )
            )
    db.bulk_save_objects(consumption_rows)
    db.commit()

    return {
        "status": "seeded",
        "facilities": len(facilities),
        "medicines": len(medicines),
        "batches": len(batches),
        "consumption_records": len(consumption_rows),
    }
