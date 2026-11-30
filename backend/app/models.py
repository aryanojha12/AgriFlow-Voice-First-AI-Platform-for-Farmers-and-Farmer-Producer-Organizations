"""AgriFlow data model. One shared schema for the Farmer App and the FPO Manager App.

Status lifecycles
-----------------
Collection:      submitted -> inspected -> accepted (stock added)   | rejected
DispatchProposal: proposed -> approved (stock deducted) -> in_transit -> delivered | rejected
Payment:         pending -> approved -> paid
BuyerOrder:      pending -> partially_allocated -> allocated -> dispatched -> delivered | cancelled
PendingAction:   pending -> confirmed | cancelled     (AI write-actions awaiting human confirmation)
"""
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Fpo(Base):
    __tablename__ = "fpos"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    district: Mapped[str] = mapped_column(String(100))
    state: Mapped[str] = mapped_column(String(100))


class Farmer(Base):
    __tablename__ = "farmers"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    fpo_id: Mapped[int] = mapped_column(ForeignKey("fpos.id"))
    name: Mapped[str] = mapped_column(String(120))
    name_hi: Mapped[str] = mapped_column(String(120), default="")
    phone: Mapped[str] = mapped_column(String(20), unique=True)
    village: Mapped[str] = mapped_column(String(100))
    land_acres: Mapped[float] = mapped_column(Float, default=0)
    primary_crops: Mapped[list] = mapped_column(JSON, default=list)
    language: Mapped[str] = mapped_column(String(10), default="hi")  # en | hi | hinglish
    bank_account_masked: Mapped[str] = mapped_column(String(30), default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    joined_on: Mapped[date] = mapped_column(Date)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class User(Base):
    """Login identity. role=farmer links to a Farmer row; role=manager/staff are FPO staff.
    supabase_user_id is filled when Supabase Auth is enabled."""
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(20))  # farmer | manager | staff
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20), unique=True)
    farmer_id: Mapped[int | None] = mapped_column(ForeignKey("farmers.id"), nullable=True)
    fpo_id: Mapped[int] = mapped_column(ForeignKey("fpos.id"))
    supabase_user_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    farmer: Mapped[Farmer | None] = relationship()


class Crop(Base):
    __tablename__ = "crops"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)  # soybean
    name_en: Mapped[str] = mapped_column(String(60))
    name_hi: Mapped[str] = mapped_column(String(60))
    aliases: Mapped[list] = mapped_column(JSON, default=list)  # spoken variants for the command parser
    base_rate_per_kg: Mapped[float] = mapped_column(Float)  # grade A rate; B = 92%, C = 80%


class Collection(Base):
    __tablename__ = "collections"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    declared_qty_kg: Mapped[float] = mapped_column(Float)
    collection_date: Mapped[date] = mapped_column(Date)
    source: Mapped[str] = mapped_column(String(20), default="form")  # voice | form | manager
    raw_command: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="submitted")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    accepted_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    harvest_id: Mapped[int | None] = mapped_column(ForeignKey("harvests.id"), nullable=True)
    schedule_id: Mapped[int | None] = mapped_column(ForeignKey("collection_schedules.id"), nullable=True)

    farmer: Mapped[Farmer] = relationship()
    crop: Mapped[Crop] = relationship()
    inspection: Mapped["QualityInspection | None"] = relationship(back_populates="collection", uselist=False)


class QualityInspection(Base):
    """Weighment + quality record for one collection."""
    __tablename__ = "quality_inspections"
    id: Mapped[int] = mapped_column(primary_key=True)
    collection_id: Mapped[int] = mapped_column(ForeignKey("collections.id"), unique=True)
    weighed_qty_kg: Mapped[float] = mapped_column(Float)
    moisture_pct: Mapped[float] = mapped_column(Float)
    foreign_matter_pct: Mapped[float] = mapped_column(Float)
    grade: Mapped[str] = mapped_column(String(2))  # A | B | C
    rate_per_kg: Mapped[float] = mapped_column(Float)
    inspected_by: Mapped[str] = mapped_column(String(120))
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    remarks: Mapped[str] = mapped_column(Text, default="")
    collection: Mapped[Collection] = relationship(back_populates="inspection")


class InventoryItem(Base):
    """Aggregated stock per crop + grade + warehouse."""
    __tablename__ = "inventory"
    __table_args__ = (UniqueConstraint("crop_id", "grade", "warehouse"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    grade: Mapped[str] = mapped_column(String(2))
    warehouse: Mapped[str] = mapped_column(String(80), default="Main Godown")
    quantity_kg: Mapped[float] = mapped_column(Float, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    crop: Mapped[Crop] = relationship()


class StockMovement(Base):
    __tablename__ = "stock_movements"
    id: Mapped[int] = mapped_column(primary_key=True)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.id"))
    movement_type: Mapped[str] = mapped_column(String(10))  # in | out | adjust
    quantity_kg: Mapped[float] = mapped_column(Float)
    ref_type: Mapped[str] = mapped_column(String(30))  # collection | dispatch | adjustment
    ref_id: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[str] = mapped_column(String(120))


class Buyer(Base):
    __tablename__ = "buyers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    buyer_type: Mapped[str] = mapped_column(String(40))  # processor | trader | retailer | exporter
    location: Mapped[str] = mapped_column(String(120))
    contact_person: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20))
    rating: Mapped[float] = mapped_column(Float, default=4.0)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class BuyerOrder(Base):
    __tablename__ = "buyer_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("buyers.id"))
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    min_grade: Mapped[str] = mapped_column(String(2))  # A accepts A only; B accepts A,B; C accepts all
    quantity_kg: Mapped[float] = mapped_column(Float)
    allocated_kg: Mapped[float] = mapped_column(Float, default=0)
    price_per_kg: Mapped[float] = mapped_column(Float)
    required_by: Mapped[date] = mapped_column(Date)
    delivery_location: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(25), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    buyer: Mapped[Buyer] = relationship()
    crop: Mapped[Crop] = relationship()


class Vehicle(Base):
    __tablename__ = "vehicles"
    id: Mapped[int] = mapped_column(primary_key=True)
    registration: Mapped[str] = mapped_column(String(20), unique=True)
    vehicle_type: Mapped[str] = mapped_column(String(40))
    capacity_kg: Mapped[float] = mapped_column(Float)
    driver_name: Mapped[str] = mapped_column(String(120))
    driver_phone: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="available")  # available | on_trip | maintenance
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class DispatchProposal(Base):
    __tablename__ = "dispatch_proposals"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("buyer_orders.id"))
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"), nullable=True)
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventory.id"))
    quantity_kg: Mapped[float] = mapped_column(Float)
    planned_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="proposed")
    reasoning: Mapped[str] = mapped_column(Text, default="")
    proposed_by: Mapped[str] = mapped_column(String(120))
    proposed_via: Mapped[str] = mapped_column(String(30), default="manual")  # manual | ai_mock | ai_claude
    decided_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    order: Mapped[BuyerOrder] = relationship()
    vehicle: Mapped[Vehicle | None] = relationship()
    inventory: Mapped[InventoryItem] = relationship()


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    collection_id: Mapped[int] = mapped_column(ForeignKey("collections.id"), unique=True)
    quantity_kg: Mapped[float] = mapped_column(Float)
    rate_per_kg: Mapped[float] = mapped_column(Float)
    amount: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reference: Mapped[str | None] = mapped_column(String(40), nullable=True)  # simulated UTR
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    farmer: Mapped[Farmer] = relationship()
    collection: Mapped[Collection] = relationship()


class DiaryEntry(Base):
    __tablename__ = "diary_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    entry_date: Mapped[date] = mapped_column(Date)
    activity: Mapped[str] = mapped_column(String(40))  # sowing | irrigation | fertilizer | spraying | harvest | other
    crop_id: Mapped[int | None] = mapped_column(ForeignKey("crops.id"), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(20), default="form")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    crop: Mapped[Crop | None] = relationship()


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int | None] = mapped_column(ForeignKey("farmers.id"), nullable=True)  # null = for managers
    kind: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(200))
    title_hi: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    body_hi: Mapped[str] = mapped_column(Text, default="")
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PendingAction(Base):
    """A write the AI assistant has prepared but a human has not yet confirmed."""
    __tablename__ = "pending_actions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action_type: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSON)
    summary: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(120))
    actor_role: Mapped[str] = mapped_column(String(20))
    via: Mapped[str] = mapped_column(String(20), default="ui")  # ui | ai_mock | ai_claude | system
    action: Mapped[str] = mapped_column(String(60))
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ============================================================== farmer-side extensions
class FarmPlot(Base):
    __tablename__ = "farm_plots"
    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    name: Mapped[str] = mapped_column(String(80))
    area_acres: Mapped[float] = mapped_column(Float)
    irrigation: Mapped[str] = mapped_column(String(20), default="rainfed")  # rainfed | borewell | canal | well
    soil_type: Mapped[str] = mapped_column(String(30), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CropRecord(Base):
    """A crop grown on a plot in a season (crop-wise farming record)."""
    __tablename__ = "crop_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    plot_id: Mapped[int | None] = mapped_column(ForeignKey("farm_plots.id"), nullable=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    season: Mapped[str] = mapped_column(String(10))  # kharif | rabi | zaid
    year: Mapped[int] = mapped_column(Integer)
    area_acres: Mapped[float] = mapped_column(Float)
    sowing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_harvest_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(15), default="growing")  # growing | harvested
    notes: Mapped[str] = mapped_column(Text, default="")
    crop: Mapped[Crop] = relationship()
    plot: Mapped[FarmPlot | None] = relationship()


class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    kind: Mapped[str] = mapped_column(String(20))  # irrigation | fertilizer | spraying | harvest | sowing | collection | meeting | other
    title: Mapped[str] = mapped_column(String(200))
    due_date: Mapped[date] = mapped_column(Date)
    crop_id: Mapped[int | None] = mapped_column(ForeignKey("crops.id"), nullable=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(20), default="form")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    crop: Mapped[Crop | None] = relationship()


class CollectionSchedule(Base):
    """FPO pickup plan: when and where produce is collected in a village."""
    __tablename__ = "collection_schedules"
    id: Mapped[int] = mapped_column(primary_key=True)
    village: Mapped[str] = mapped_column(String(100))
    scheduled_date: Mapped[date] = mapped_column(Date)
    time_window: Mapped[str] = mapped_column(String(40))
    location: Mapped[str] = mapped_column(String(160))
    crops: Mapped[list] = mapped_column(JSON, default=list)
    vehicle: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(15), default="planned")  # planned | completed | cancelled
    notes: Mapped[str] = mapped_column(Text, default="")


class Harvest(Base):
    """Produce a farmer has harvested and has available (before it reaches the FPO)."""
    __tablename__ = "harvests"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    crop_record_id: Mapped[int | None] = mapped_column(ForeignKey("crop_records.id"), nullable=True)
    quantity_kg: Mapped[float] = mapped_column(Float)
    harvest_date: Mapped[date] = mapped_column(Date)
    # available -> collection_requested -> scheduled -> collected | cancelled
    status: Mapped[str] = mapped_column(String(25), default="available")
    needs_transport: Mapped[bool] = mapped_column(Boolean, default=False)
    preferred_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    schedule_id: Mapped[int | None] = mapped_column(ForeignKey("collection_schedules.id"), nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="form")
    raw_command: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    crop: Mapped[Crop] = relationship()
    farmer: Mapped[Farmer] = relationship()
    schedule: Mapped[CollectionSchedule | None] = relationship()


class MarketPrice(Base):
    """Indicative mandi prices (Rs per quintal). Demo data unless loaded from a real source."""
    __tablename__ = "market_prices"
    id: Mapped[int] = mapped_column(primary_key=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey("crops.id"))
    market: Mapped[str] = mapped_column(String(80))
    price_date: Mapped[date] = mapped_column(Date)
    min_price: Mapped[float] = mapped_column(Float)
    max_price: Mapped[float] = mapped_column(Float)
    modal_price: Mapped[float] = mapped_column(Float)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    crop: Mapped[Crop] = relationship()


class Announcement(Base):
    """FPO -> farmers broadcast: announcement | meeting | opportunity | buyer_update | advisory."""
    __tablename__ = "announcements"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    title_hi: Mapped[str] = mapped_column(String(200), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    body_hi: Mapped[str] = mapped_column(Text, default="")
    crop_id: Mapped[int | None] = mapped_column(ForeignKey("crops.id"), nullable=True)
    village: Mapped[str | None] = mapped_column(String(100), nullable=True)  # null = all villages
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    location: Mapped[str] = mapped_column(String(160), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    crop: Mapped[Crop | None] = relationship()


class CropIssue(Base):
    """Crop problem reported by a farmer (voice/text + optional photo) for the FPO agronomist."""
    __tablename__ = "crop_issues"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    crop_id: Mapped[int | None] = mapped_column(ForeignKey("crops.id"), nullable=True)
    description: Mapped[str] = mapped_column(Text)
    photo: Mapped[str | None] = mapped_column(Text, nullable=True)  # small JPEG data URL (resized in browser)
    status: Mapped[str] = mapped_column(String(15), default="open")  # open | answered | closed
    response: Mapped[str | None] = mapped_column(Text, nullable=True)
    responded_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="form")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    crop: Mapped[Crop | None] = relationship()
    farmer: Mapped[Farmer] = relationship()


class FpoMessage(Base):
    __tablename__ = "fpo_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    subject: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(15), default="open")  # open | replied
    reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    replied_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="form")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    farmer: Mapped[Farmer] = relationship()


class InputProduct(Base):
    __tablename__ = "input_products"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    name_hi: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(20))  # seed | fertilizer | pesticide | other
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    unit: Mapped[str] = mapped_column(String(20))  # bag (50 kg), kg, litre, packet
    price: Mapped[float] = mapped_column(Float)
    stock: Mapped[float] = mapped_column(Float)
    description: Mapped[str] = mapped_column(Text, default="")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class InputOrder(Base):
    __tablename__ = "input_orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    product_id: Mapped[int] = mapped_column(ForeignKey("input_products.id"))
    quantity: Mapped[float] = mapped_column(Float)
    amount: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(15), default="requested")  # requested | approved | ready | delivered | rejected
    note: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(20), default="form")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    product: Mapped[InputProduct] = relationship()
    farmer: Mapped[Farmer] = relationship()


class Equipment(Base):
    __tablename__ = "equipment"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    name_hi: Mapped[str] = mapped_column(String(120))
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    rate: Mapped[float] = mapped_column(Float)
    rate_unit: Mapped[str] = mapped_column(String(10))  # hour | day | acre
    units: Mapped[int] = mapped_column(Integer, default=1)
    description: Mapped[str] = mapped_column(Text, default="")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)


class MachineryBooking(Base):
    __tablename__ = "machinery_bookings"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("farmers.id"))
    equipment_id: Mapped[int] = mapped_column(ForeignKey("equipment.id"))
    booking_date: Mapped[date] = mapped_column(Date)
    duration: Mapped[float] = mapped_column(Float, default=1)  # in equipment.rate_unit
    estimated_cost: Mapped[float] = mapped_column(Float, default=0)
    status: Mapped[str] = mapped_column(String(15), default="requested")  # requested | confirmed | completed | rejected | cancelled
    note: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(20), default="form")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    equipment: Mapped[Equipment] = relationship()
    farmer: Mapped[Farmer] = relationship()
