from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


# --- Auth & Users ---
class UserBase(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="facility_staff", pattern="^(admin|inventory_manager|facility_staff)$")
    facility_id: Optional[int] = None


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=100)
    # Public registration only ever creates facility_staff. The field is still accepted so older
    # clients do not fail schema validation, but any other value is rejected by the endpoint.
    role: Optional[str] = Field(default=None, max_length=40)
    facility_id: Optional[int] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=120)
    facility_id: Optional[int] = None
    notification_preferences: Optional[Dict[str, bool]] = None


class AdminUserUpdate(BaseModel):
    role: Optional[str] = Field(None, pattern="^(admin|inventory_manager|facility_staff)$")
    facility_id: Optional[int] = None
    is_active: Optional[bool] = None


class UserOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: str
    facility_id: Optional[int] = None
    facility_name: Optional[str] = None
    is_active: bool
    notification_preferences: Optional[Dict[str, bool]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Facilities & Suppliers ---
class FacilityOut(BaseModel):
    id: int
    code: str
    name: str
    facility_type: str
    city: str
    state: str
    address: Optional[str] = None
    latitude: float
    longitude: float
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    capacity_level: str

    model_config = {"from_attributes": True}


class FacilityUpdate(BaseModel):
    name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    capacity_level: Optional[str] = None


class SupplierOut(BaseModel):
    id: int
    code: str
    name: str
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    lead_time_days: int
    reliability_score: float
    city: Optional[str] = None

    model_config = {"from_attributes": True}


# --- Medicines & Inventory ---
class MedicineOut(BaseModel):
    id: int
    sku: str
    name: str
    generic_name: Optional[str] = None
    category: str
    dosage_form: str
    strength: Optional[str] = None
    unit: str
    unit_price: float
    is_essential: bool
    storage_condition: Optional[str] = None
    description: Optional[str] = None

    model_config = {"from_attributes": True}


class InventoryBatchCreate(BaseModel):
    facility_id: int
    medicine_id: int
    supplier_id: Optional[int] = None
    batch_number: str = Field(..., min_length=2, max_length=64)
    available_quantity: int = Field(..., ge=0)
    minimum_stock_threshold: int = Field(..., ge=0)
    average_daily_consumption: float = Field(..., ge=0)
    manufacturing_date: date
    expiry_date: date


class InventoryBatchUpdate(BaseModel):
    batch_number: Optional[str] = Field(None, min_length=2, max_length=64)
    available_quantity: Optional[int] = Field(None, ge=0)
    minimum_stock_threshold: Optional[int] = Field(None, ge=0)
    average_daily_consumption: Optional[float] = Field(None, ge=0)
    manufacturing_date: Optional[date] = None
    expiry_date: Optional[date] = None
    supplier_id: Optional[int] = None


class StockAdjustRequest(BaseModel):
    new_quantity: int = Field(..., ge=0)
    movement_type: str = Field(default="adjustment")
    notes: Optional[str] = Field(default=None, max_length=255)


class InventoryBatchOut(BaseModel):
    id: int
    facility_id: int
    facility_name: str
    facility_code: str
    medicine_id: int
    medicine_name: str
    medicine_sku: str
    category: str
    unit: str
    unit_price: float
    supplier_id: Optional[int] = None
    supplier_name: Optional[str] = None
    batch_number: str
    available_quantity: int
    minimum_stock_threshold: int
    average_daily_consumption: float
    manufacturing_date: date
    expiry_date: date
    days_until_expiry: int
    expiry_category: str
    inventory_status: str
    last_updated: datetime


class StockMovementOut(BaseModel):
    id: int
    batch_id: int
    change_amount: int
    previous_quantity: int
    new_quantity: int
    movement_type: str
    notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Predictions ---
class PredictionOut(BaseModel):
    id: int
    facility_id: int
    facility_name: str
    medicine_id: int
    medicine_name: str
    category: str
    unit: str
    current_stock: int
    minimum_stock_threshold: int
    predicted_daily_demand: float
    predicted_7d_demand: float
    predicted_30d_demand: float
    estimated_days_remaining: float
    estimated_stockout_date: Optional[date] = None
    risk_level: str
    confidence_score: float
    model_used: str
    explanation: str
    calculated_at: datetime


class PredictionDetailOut(PredictionOut):
    historical_consumption: List[Dict[str, Any]]
    forecast_series: List[Dict[str, Any]]
    contributing_factors: List[str]


# --- Redistribution ---
class RedistributionProposalOut(BaseModel):
    id: int
    proposal_code: str
    medicine_id: int
    medicine_name: str
    medicine_unit: str
    source_facility_id: int
    source_facility_name: str
    destination_facility_id: int
    destination_facility_name: str
    source_batch_id: Optional[int] = None
    batch_number: Optional[str] = None
    batch_expiry_date: Optional[date] = None
    suggested_quantity: int
    risk_addressed: str
    estimated_distance_km: float
    estimated_delivery_hours: float
    reason: str
    status: str
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class ProposalActionRequest(BaseModel):
    action: str = Field(..., pattern="^(approve|reject|complete)$")
    notes: Optional[str] = None


# --- Procurement ---
class ProcurementOrderOut(BaseModel):
    id: int
    order_code: str
    facility_id: int
    facility_name: str
    medicine_id: int
    medicine_name: str
    medicine_unit: str
    supplier_id: Optional[int] = None
    supplier_name: Optional[str] = None
    current_stock: int
    forecasted_demand: float
    suggested_quantity: int
    estimated_lead_time_days: int
    estimated_cost: float
    priority: str
    status: str
    reason: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


# --- AI Insights ---
class AIQueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)
    facility_id: Optional[int] = None
    medicine_id: Optional[int] = None


class AIStructuredResponse(BaseModel):
    question: str
    engine: str  # "gemini" or "deterministic_fallback"
    problem_identified: str
    relevant_evidence: List[str]
    affected_facilities: List[str]
    suggested_action: str
    reasoning: str
    limitations_or_uncertainty: str
    generated_at: datetime


# --- Notifications ---
class NotificationOut(BaseModel):
    id: int
    title: str
    message: str
    severity: str
    category: str
    is_read: bool
    link: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Simulation (what-if analysis; never modifies operational data) ---
class SimulationAdjustmentCreate(BaseModel):
    type: str = Field(..., pattern="^(consumption_increase|stock_reduction|procurement_delay)$")
    facility_id: Optional[int] = None  # None = all facilities
    medicine_id: Optional[int] = None  # None = all medicines
    value: float = Field(..., gt=0)  # % for consumption/stock, days for delay


class SimulationAdjustmentOut(BaseModel):
    id: int
    type: str
    facility_id: Optional[int] = None
    facility_name: Optional[str] = None
    medicine_id: Optional[int] = None
    medicine_name: Optional[str] = None
    value: float
    description: str
    created_at: Optional[datetime] = None


class SimulationSummary(BaseModel):
    critical: int
    high: int
    moderate: int
    healthy: int
    at_risk_pairs: int
    stockouts_within_7_days: int
    total_usable_stock: int
    redistribution_transfers: int
    redistribution_units: int
    procurement_orders: int
    procurement_units: int
    projected_shortfall_units: int
    pairs_stocking_out_before_delivery: int


class SimulationItem(BaseModel):
    facility_id: int
    facility_name: str
    medicine_id: int
    medicine_name: str
    unit: str
    is_simulated: bool
    changed: bool
    applied_adjustments: List[str]
    baseline_stock: int
    simulated_stock: int
    baseline_daily_demand: float
    simulated_daily_demand: float
    baseline_days_remaining: float
    simulated_days_remaining: float
    baseline_stockout_date: Optional[date] = None
    simulated_stockout_date: Optional[date] = None
    baseline_risk: str
    simulated_risk: str
    risk_escalated_by_delay: bool
    procurement_lead_time_days: int
    procurement_delay_days: int
    effective_lead_time_days: int
    stockout_before_delivery: bool
    uncovered_days: float
    projected_shortfall_units: int


class SimulationTransfer(BaseModel):
    medicine_id: int
    medicine_name: str
    unit: str
    source_facility_id: int
    source_facility_name: str
    destination_facility_id: int
    destination_facility_name: str
    batch_number: Optional[str] = None
    risk_addressed: str
    distance_km: float
    delivery_hours: float
    reason: str
    baseline_quantity: Optional[int] = None
    simulated_quantity: Optional[int] = None
    change: str  # new | changed | removed | unchanged
    is_simulated: bool


class SimulationState(BaseModel):
    is_simulation: bool = True
    original_data_modified: bool = False
    notice: str
    adjustments: List[SimulationAdjustmentOut]
    baseline_summary: SimulationSummary
    simulated_summary: SimulationSummary
    items: List[SimulationItem]
    redistribution: List[SimulationTransfer]
