from datetime import date

from sqlalchemy.orm import Session

from ..config import today
from ..models import Collection, Crop, Farmer, Payment, QualityInspection, utcnow
from ..security import Actor
from .common import GRADE_RATE_FACTOR, ServiceError, audit, next_code, notify, suggest_grade
from .inventory import add_stock, get_or_create_item


def create_collection(db: Session, actor: Actor, farmer_id: int, crop_id: int, qty_kg: float,
                      collection_date: date | None = None, source: str = "form",
                      raw_command: str | None = None, notes: str = "", via: str = "ui") -> Collection:
    farmer = db.get(Farmer, farmer_id)
    crop = db.get(Crop, crop_id)
    if not farmer or not farmer.active:
        raise ServiceError("Farmer not found or inactive", 404)
    if not crop:
        raise ServiceError("Crop not found", 404)
    if qty_kg <= 0 or qty_kg > 50000:
        raise ServiceError("Quantity must be between 0 and 50,000 kg")
    d = collection_date or today()
    if d > today():
        raise ServiceError("Collection date cannot be in the future")
    col = Collection(code=next_code(db, Collection, "COL"), farmer_id=farmer_id, crop_id=crop_id,
                     declared_qty_kg=round(qty_kg, 2), collection_date=d, source=source,
                     raw_command=raw_command, notes=notes)
    db.add(col)
    db.flush()
    audit(db, actor, "collection.submitted", "collection", col.id,
          {"qty_kg": qty_kg, "crop": crop.code, "source": source}, via=via)
    notify(db, None, "collection", f"New collection {col.code}: {farmer.name}, {qty_kg:g} kg {crop.name_en}",
           f"नई जमा {col.code}: {farmer.name_hi or farmer.name}, {qty_kg:g} किलो {crop.name_hi}")
    db.commit()
    return col


def record_inspection(db: Session, actor: Actor, collection_id: int, weighed_qty_kg: float,
                      moisture_pct: float, foreign_matter_pct: float, grade: str | None = None,
                      remarks: str = "") -> QualityInspection:
    col = db.get(Collection, collection_id)
    if not col:
        raise ServiceError("Collection not found", 404)
    if col.status not in ("submitted", "inspected"):
        raise ServiceError(f"Collection is already {col.status}; inspection cannot be changed")
    if weighed_qty_kg <= 0:
        raise ServiceError("Weighed quantity must be positive")
    if not (0 <= moisture_pct <= 40 and 0 <= foreign_matter_pct <= 30):
        raise ServiceError("Moisture must be 0-40% and foreign matter 0-30%")
    grade = (grade or suggest_grade(moisture_pct, foreign_matter_pct)).upper()
    if grade not in GRADE_RATE_FACTOR:
        raise ServiceError("Grade must be A, B or C")
    rate = round(col.crop.base_rate_per_kg * GRADE_RATE_FACTOR[grade], 2)
    insp = col.inspection or QualityInspection(collection_id=col.id)
    insp.weighed_qty_kg = round(weighed_qty_kg, 2)
    insp.moisture_pct = moisture_pct
    insp.foreign_matter_pct = foreign_matter_pct
    insp.grade = grade
    insp.rate_per_kg = rate
    insp.inspected_by = actor.name
    insp.inspected_at = utcnow()
    insp.remarks = remarks
    col.inspection = insp  # link via the relationship so this session sees it immediately
    col.status = "inspected"
    db.flush()
    audit(db, actor, "collection.inspected", "collection", col.id,
          {"weighed_kg": weighed_qty_kg, "grade": grade, "moisture": moisture_pct})
    db.commit()
    return insp


def accept_collection(db: Session, actor: Actor, collection_id: int) -> Collection:
    """Authorised confirmation: adds the weighed quantity to inventory and creates a pending payment."""
    col = db.get(Collection, collection_id)
    if not col:
        raise ServiceError("Collection not found", 404)
    if col.status != "inspected" or not col.inspection:
        raise ServiceError("Record weighment and quality before accepting this collection")
    insp = col.inspection
    item = get_or_create_item(db, col.crop_id, insp.grade)
    add_stock(db, item, insp.weighed_qty_kg, "collection", col.id, actor)
    col.status = "accepted"
    col.accepted_by = actor.name
    col.accepted_at = utcnow()
    amount = round(insp.weighed_qty_kg * insp.rate_per_kg, 2)
    pay = Payment(code=next_code(db, Payment, "PAY"), farmer_id=col.farmer_id, collection_id=col.id,
                  quantity_kg=insp.weighed_qty_kg, rate_per_kg=insp.rate_per_kg, amount=amount)
    db.add(pay)
    db.flush()
    audit(db, actor, "collection.accepted", "collection", col.id,
          {"inventory_id": item.id, "added_kg": insp.weighed_qty_kg, "payment": pay.code})
    notify(db, col.farmer_id, "collection",
           f"{col.code} accepted: {insp.weighed_qty_kg:g} kg, Grade {insp.grade}. Payment Rs {amount:,.0f} pending.",
           f"{col.code} स्वीकार: {insp.weighed_qty_kg:g} किलो, ग्रेड {insp.grade}। भुगतान ₹{amount:,.0f} बाकी है।")
    db.commit()
    return col


def reject_collection(db: Session, actor: Actor, collection_id: int, reason: str) -> Collection:
    col = db.get(Collection, collection_id)
    if not col:
        raise ServiceError("Collection not found", 404)
    if col.status == "accepted":
        raise ServiceError("Accepted collections cannot be rejected")
    if not reason.strip():
        raise ServiceError("A reason is required to reject a collection")
    col.status = "rejected"
    col.notes = reason
    audit(db, actor, "collection.rejected", "collection", col.id, {"reason": reason})
    notify(db, col.farmer_id, "collection", f"{col.code} was not accepted: {reason}",
           f"{col.code} स्वीकार नहीं हुआ: {reason}")
    db.commit()
    return col
