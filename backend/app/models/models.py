from datetime import date, datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Index,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    JSON,
    text,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


class Facility(Base):
    __tablename__ = "facilities"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    facility_type = Column(String(80), nullable=False, default="Regional Hospital")
    city = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    address = Column(String(255), nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    contact_email = Column(String(160), nullable=True)
    contact_phone = Column(String(40), nullable=True)
    capacity_level = Column(String(40), default="Standard")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    users = relationship("User", back_populates="facility")
    batches = relationship("InventoryBatch", back_populates="facility", cascade="all, delete-orphan")
    consumption_records = relationship("ConsumptionHistory", back_populates="facility", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(160), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(40), nullable=False, default="facility_staff")  # admin, inventory_manager, facility_staff
    facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    notification_preferences = Column(
        JSON,
        default=lambda: {
            "stockout_alerts": True,
            "expiry_alerts": True,
            "redistribution_updates": True,
            "procurement_updates": True,
        },
    )
    created_at = Column(DateTime(timezone=True), default=utcnow)

    facility = relationship("Facility", back_populates="users")


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False)
    contact_email = Column(String(160), nullable=True)
    contact_phone = Column(String(40), nullable=True)
    lead_time_days = Column(Integer, nullable=False, default=5)
    reliability_score = Column(Float, nullable=False, default=0.95)
    city = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    batches = relationship("InventoryBatch", back_populates="supplier")
    procurement_orders = relationship("ProcurementOrder", back_populates="supplier")


class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(160), nullable=False, index=True)
    generic_name = Column(String(160), nullable=True)
    category = Column(String(80), nullable=False, index=True)
    dosage_form = Column(String(60), nullable=False, default="Tablet")
    strength = Column(String(60), nullable=True)
    unit = Column(String(40), nullable=False, default="units")
    unit_price = Column(Float, nullable=False, default=1.0)
    is_essential = Column(Boolean, default=True, nullable=False)
    storage_condition = Column(String(120), default="Room Temperature (15-25°C)")
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    batches = relationship("InventoryBatch", back_populates="medicine", cascade="all, delete-orphan")
    consumption_records = relationship("ConsumptionHistory", back_populates="medicine", cascade="all, delete-orphan")


class InventoryBatch(Base):
    __tablename__ = "inventory_batches"
    __table_args__ = (
        CheckConstraint("available_quantity >= 0", name="ck_batch_qty_non_negative"),
        CheckConstraint("minimum_stock_threshold >= 0", name="ck_batch_min_non_negative"),
        CheckConstraint("average_daily_consumption >= 0", name="ck_batch_adc_non_negative"),
    )

    id = Column(Integer, primary_key=True, index=True)
    facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True)
    batch_number = Column(String(64), nullable=False, index=True)
    available_quantity = Column(Integer, nullable=False, default=0)
    minimum_stock_threshold = Column(Integer, nullable=False, default=20)
    average_daily_consumption = Column(Float, nullable=False, default=1.0)
    manufacturing_date = Column(Date, nullable=False)
    expiry_date = Column(Date, nullable=False, index=True)
    last_updated = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    facility = relationship("Facility", back_populates="batches")
    medicine = relationship("Medicine", back_populates="batches")
    supplier = relationship("Supplier", back_populates="batches")
    movements = relationship("StockMovement", back_populates="batch", cascade="all, delete-orphan")


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("inventory_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False)
    change_amount = Column(Integer, nullable=False)
    previous_quantity = Column(Integer, nullable=False)
    new_quantity = Column(Integer, nullable=False)
    movement_type = Column(String(40), nullable=False)  # initial_seed, adjustment, consumption, replenishment, transfer_sim
    notes = Column(String(255), nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    batch = relationship("InventoryBatch", back_populates="movements")


class ConsumptionHistory(Base):
    __tablename__ = "consumption_history"
    __table_args__ = (
        CheckConstraint("quantity_consumed >= 0", name="ck_consumption_non_negative"),
    )

    id = Column(Integer, primary_key=True, index=True)
    facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    quantity_consumed = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    facility = relationship("Facility", back_populates="consumption_records")
    medicine = relationship("Medicine", back_populates="consumption_records")


class ProcurementOrder(Base):
    __tablename__ = "procurement_orders"
    __table_args__ = (
        CheckConstraint("suggested_quantity > 0", name="ck_procurement_qty_positive"),
    )

    id = Column(Integer, primary_key=True, index=True)
    order_code = Column(String(40), unique=True, nullable=False, index=True)
    facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True)
    current_stock = Column(Integer, nullable=False)
    forecasted_demand = Column(Float, nullable=False)
    suggested_quantity = Column(Integer, nullable=False)
    estimated_lead_time_days = Column(Integer, nullable=False, default=5)
    estimated_cost = Column(Float, nullable=False, default=0.0)
    priority = Column(String(20), nullable=False, default="High")  # Critical, High, Moderate, Low
    status = Column(String(20), nullable=False, default="pending")  # pending, approved, rejected, completed
    reason = Column(Text, nullable=True)
    reviewed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    facility = relationship("Facility")
    medicine = relationship("Medicine")
    supplier = relationship("Supplier", back_populates="procurement_orders")


class RedistributionProposal(Base):
    __tablename__ = "redistribution_proposals"
    __table_args__ = (
        CheckConstraint("suggested_quantity > 0", name="ck_redistribution_qty_positive"),
        # Hard guarantee: at most ONE pending transfer per (destination facility, medicine).
        Index(
            "uq_redistribution_pending_dest_medicine",
            "destination_facility_id",
            "medicine_id",
            unique=True,
            sqlite_where=text("status = 'pending'"),
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    proposal_code = Column(String(40), unique=True, nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    source_facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True)
    destination_facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True)
    source_batch_id = Column(Integer, ForeignKey("inventory_batches.id", ondelete="SET NULL"), nullable=True)
    suggested_quantity = Column(Integer, nullable=False)
    risk_addressed = Column(String(40), nullable=False, default="Critical Stockout")
    estimated_distance_km = Column(Float, nullable=False, default=0.0)
    estimated_delivery_hours = Column(Float, nullable=False, default=1.0)
    reason = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="pending")  # pending, approved, rejected, completed
    reviewed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    medicine = relationship("Medicine")
    source_facility = relationship("Facility", foreign_keys=[source_facility_id])
    destination_facility = relationship("Facility", foreign_keys=[destination_facility_id])
    source_batch = relationship("InventoryBatch")


class PredictionResult(Base):
    __tablename__ = "prediction_results"

    id = Column(Integer, primary_key=True, index=True)
    facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=False, index=True)
    current_stock = Column(Integer, nullable=False)
    predicted_daily_demand = Column(Float, nullable=False)
    predicted_7d_demand = Column(Float, nullable=False)
    predicted_30d_demand = Column(Float, nullable=False)
    estimated_days_remaining = Column(Float, nullable=False)
    estimated_stockout_date = Column(Date, nullable=True)
    risk_level = Column(String(20), nullable=False)  # Critical, High, Moderate, Healthy
    confidence_score = Column(Float, nullable=False, default=0.8)
    model_used = Column(String(60), nullable=False, default="Weighted Moving Average + Linear Trend")
    explanation = Column(Text, nullable=True)
    calculated_at = Column(DateTime(timezone=True), default=utcnow)

    facility = relationship("Facility")
    medicine = relationship("Medicine")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="CASCADE"), nullable=True)
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(20), nullable=False, default="info")  # critical, warning, info, success
    category = Column(String(40), nullable=False, default="system")  # stockout, expiry, redistribution, procurement, system
    is_read = Column(Boolean, default=False, nullable=False)
    link = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class SimulationAdjustment(Base):
    """A what-if change layered on top of the real dataset by one user.

    These rows live in their own table and are applied to a throw-away in-memory copy of the data
    when a simulation runs, so the original inventory / consumption records are never modified.
    """

    __tablename__ = "simulation_adjustments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    adjustment_type = Column(String(40), nullable=False)  # consumption_increase, stock_reduction, procurement_delay
    facility_id = Column(Integer, ForeignKey("facilities.id", ondelete="CASCADE"), nullable=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id", ondelete="CASCADE"), nullable=True)
    value = Column(Float, nullable=False)  # percent for consumption/stock, days for procurement delay
    created_at = Column(DateTime(timezone=True), default=utcnow)

    facility = relationship("Facility")
    medicine = relationship("Medicine")
