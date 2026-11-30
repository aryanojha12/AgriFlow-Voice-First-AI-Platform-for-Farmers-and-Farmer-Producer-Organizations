"""Model -> JSON dict helpers (kept explicit so API responses are stable for both frontends)."""
from .models import (BuyerOrder, Collection, Crop, DiaryEntry, DispatchProposal, Farmer, InventoryItem,
                     Notification, Payment, PendingAction, Vehicle, Buyer, QualityInspection)


def crop(c: Crop) -> dict:
    return {"id": c.id, "code": c.code, "name_en": c.name_en, "name_hi": c.name_hi,
            "base_rate_per_kg": c.base_rate_per_kg}


def farmer(f: Farmer) -> dict:
    return {"id": f.id, "code": f.code, "name": f.name, "name_hi": f.name_hi, "phone": f.phone,
            "village": f.village, "land_acres": f.land_acres, "primary_crops": f.primary_crops,
            "language": f.language, "bank_account_masked": f.bank_account_masked, "active": f.active,
            "joined_on": f.joined_on.isoformat(), "is_demo": f.is_demo}


def inspection(i: QualityInspection | None) -> dict | None:
    if not i:
        return None
    return {"weighed_qty_kg": i.weighed_qty_kg, "moisture_pct": i.moisture_pct,
            "foreign_matter_pct": i.foreign_matter_pct, "grade": i.grade, "rate_per_kg": i.rate_per_kg,
            "amount": round(i.weighed_qty_kg * i.rate_per_kg, 2), "inspected_by": i.inspected_by,
            "inspected_at": i.inspected_at.isoformat(), "remarks": i.remarks}


def collection(c: Collection) -> dict:
    return {"id": c.id, "code": c.code, "farmer_id": c.farmer_id, "farmer_name": c.farmer.name,
            "farmer_name_hi": c.farmer.name_hi, "farmer_code": c.farmer.code, "village": c.farmer.village,
            "crop_id": c.crop_id, "crop": c.crop.name_en, "crop_hi": c.crop.name_hi, "crop_code": c.crop.code,
            "declared_qty_kg": c.declared_qty_kg, "collection_date": c.collection_date.isoformat(),
            "source": c.source, "raw_command": c.raw_command, "status": c.status, "notes": c.notes,
            "created_at": c.created_at.isoformat(), "accepted_by": c.accepted_by,
            "inspection": inspection(c.inspection), "is_demo": c.is_demo}


def inventory_item(i: InventoryItem, held: float = 0.0) -> dict:
    return {"id": i.id, "crop_id": i.crop_id, "crop": i.crop.name_en, "crop_hi": i.crop.name_hi,
            "grade": i.grade, "warehouse": i.warehouse, "quantity_kg": i.quantity_kg,
            "held_kg": held, "available_kg": round(max(0.0, i.quantity_kg - held), 2),
            "updated_at": i.updated_at.isoformat() if i.updated_at else None}


def buyer(b: Buyer) -> dict:
    return {"id": b.id, "name": b.name, "buyer_type": b.buyer_type, "location": b.location,
            "contact_person": b.contact_person, "phone": b.phone, "rating": b.rating, "is_demo": b.is_demo}


def order(o: BuyerOrder, remaining: float | None = None) -> dict:
    return {"id": o.id, "code": o.code, "buyer_id": o.buyer_id, "buyer": o.buyer.name, "crop_id": o.crop_id,
            "crop": o.crop.name_en, "min_grade": o.min_grade, "quantity_kg": o.quantity_kg,
            "allocated_kg": o.allocated_kg, "remaining_kg": remaining, "price_per_kg": o.price_per_kg,
            "required_by": o.required_by.isoformat(), "delivery_location": o.delivery_location,
            "status": o.status, "is_demo": o.is_demo}


def vehicle(v: Vehicle) -> dict:
    return {"id": v.id, "registration": v.registration, "vehicle_type": v.vehicle_type,
            "capacity_kg": v.capacity_kg, "driver_name": v.driver_name, "driver_phone": v.driver_phone,
            "status": v.status, "is_demo": v.is_demo}


def dispatch(p: DispatchProposal) -> dict:
    return {"id": p.id, "code": p.code, "order_id": p.order_id, "order_code": p.order.code,
            "buyer": p.order.buyer.name, "delivery_location": p.order.delivery_location,
            "crop": p.inventory.crop.name_en, "grade": p.inventory.grade, "inventory_id": p.inventory_id,
            "quantity_kg": p.quantity_kg, "value": round(p.quantity_kg * p.order.price_per_kg, 2),
            "vehicle": vehicle(p.vehicle) if p.vehicle else None,
            "planned_date": p.planned_date.isoformat(), "status": p.status, "reasoning": p.reasoning,
            "proposed_by": p.proposed_by, "proposed_via": p.proposed_via, "decided_by": p.decided_by,
            "decided_at": p.decided_at.isoformat() if p.decided_at else None, "created_at": p.created_at.isoformat()}


def payment(p: Payment) -> dict:
    return {"id": p.id, "code": p.code, "farmer_id": p.farmer_id, "farmer_name": p.farmer.name,
            "farmer_name_hi": p.farmer.name_hi, "collection_code": p.collection.code,
            "crop": p.collection.crop.name_en, "crop_hi": p.collection.crop.name_hi,
            "crop_code": p.collection.crop.code, "quantity_kg": p.quantity_kg, "rate_per_kg": p.rate_per_kg, "amount": p.amount, "status": p.status,
            "approved_by": p.approved_by, "approved_at": p.approved_at.isoformat() if p.approved_at else None,
            "paid_at": p.paid_at.isoformat() if p.paid_at else None, "reference": p.reference,
            "created_at": p.created_at.isoformat()}


def diary(e: DiaryEntry) -> dict:
    return {"id": e.id, "entry_date": e.entry_date.isoformat(), "activity": e.activity,
            "crop": e.crop.name_en if e.crop else None, "crop_hi": e.crop.name_hi if e.crop else None,
            "crop_code": e.crop.code if e.crop else None,
            "note": e.note, "source": e.source, "created_at": e.created_at.isoformat()}


def notification(n: Notification) -> dict:
    return {"id": n.id, "kind": n.kind, "title": n.title, "title_hi": n.title_hi, "body": n.body,
            "body_hi": n.body_hi, "read": n.read, "created_at": n.created_at.isoformat()}


def pending_action(a: PendingAction) -> dict:
    return {"id": a.id, "action_type": a.action_type, "payload": a.payload, "summary": a.summary,
            "status": a.status, "result": a.result, "created_at": a.created_at.isoformat()}
