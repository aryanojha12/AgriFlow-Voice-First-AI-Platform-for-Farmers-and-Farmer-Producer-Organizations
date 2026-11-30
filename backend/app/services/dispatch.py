from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import today
from ..models import BuyerOrder, DispatchProposal, InventoryItem, Vehicle, utcnow
from ..security import Actor
from .common import ServiceError, audit, grade_satisfies, next_code, notify
from .inventory import held_by_proposals, remove_stock
from .matching import match_orders, order_remaining


def _busy_vehicle_ids(db: Session) -> set[int]:
    return set(db.scalars(select(DispatchProposal.vehicle_id).where(
        DispatchProposal.status.in_(("proposed", "approved", "in_transit")),
        DispatchProposal.vehicle_id.is_not(None))))


def pick_vehicle(db: Session, qty_kg: float, exclude: set[int]) -> tuple[Vehicle | None, str]:
    vehicles = [v for v in db.scalars(select(Vehicle).where(Vehicle.status == "available"))
                if v.id not in exclude]
    if not vehicles:
        return None, "No vehicle is free; assign one before approval."
    fitting = sorted((v for v in vehicles if v.capacity_kg >= qty_kg), key=lambda v: v.capacity_kg)
    if fitting:
        v = fitting[0]
        return v, f"Vehicle {v.registration} ({v.vehicle_type}, {v.capacity_kg:g} kg) is the smallest free vehicle that fits."
    v = max(vehicles, key=lambda v: v.capacity_kg)
    trips = -(-qty_kg // v.capacity_kg)
    return v, f"No single free vehicle fits {qty_kg:g} kg; {v.registration} ({v.capacity_kg:g} kg) needs {trips:g} trips."


def planned_date_for(order: BuyerOrder) -> date:
    return max(today(), min(order.required_by - timedelta(days=1), today() + timedelta(days=1)))


def create_proposal(db: Session, actor: Actor, order_id: int, inventory_id: int, qty_kg: float,
                    vehicle_id: int | None = None, planned_date: date | None = None,
                    reasoning: str = "", via: str = "manual", exclude_vehicles: set[int] | None = None,
                    commit: bool = True) -> DispatchProposal:
    order = db.get(BuyerOrder, order_id)
    item = db.get(InventoryItem, inventory_id)
    if not order or not item:
        raise ServiceError("Order or inventory item not found", 404)
    if order.status not in ("pending", "partially_allocated"):
        raise ServiceError(f"Order {order.code} is {order.status}; no new dispatch can be proposed")
    if item.crop_id != order.crop_id or not grade_satisfies(item.grade, order.min_grade):
        raise ServiceError("This stock does not meet the order's crop or grade requirement")
    if qty_kg <= 0:
        raise ServiceError("Quantity must be positive")
    if qty_kg > order_remaining(db, order) + 1e-6:
        raise ServiceError(f"Order {order.code} only needs {order_remaining(db, order):g} kg more")
    free = item.quantity_kg - held_by_proposals(db).get(item.id, 0.0)
    if qty_kg > free + 1e-6:
        raise ServiceError(f"Only {free:g} kg of this stock is free to propose")
    notes = [reasoning] if reasoning else []
    if vehicle_id:
        vehicle = db.get(Vehicle, vehicle_id)
        if not vehicle or vehicle.status != "available":
            raise ServiceError("Selected vehicle is not available")
    else:
        vehicle, why = pick_vehicle(db, qty_kg, _busy_vehicle_ids(db) | (exclude_vehicles or set()))
        notes.append(why)
    p = DispatchProposal(code=next_code(db, DispatchProposal, "DSP"), order_id=order.id,
                         vehicle_id=vehicle.id if vehicle else None, inventory_id=item.id,
                         quantity_kg=round(qty_kg, 2), planned_date=planned_date or planned_date_for(order),
                         reasoning=" ".join(notes), proposed_by=actor.name, proposed_via=via)
    db.add(p)
    db.flush()
    audit(db, actor, "dispatch.proposed", "dispatch", p.id,
          {"order": order.code, "qty_kg": qty_kg, "vehicle_id": p.vehicle_id}, via=via)
    if commit:
        db.commit()
    return p


def propose_from_matches(db: Session, actor: Actor, crop_id: int | None = None, via: str = "manual") -> list[DispatchProposal]:
    """Turn the current match results into dispatch proposals (status=proposed, awaiting approval)."""
    result = match_orders(db, crop_id)
    created, used_vehicles = [], set()
    for m in result["matches"]:
        for a in m["allocations"]:
            reasoning = f"Match for {m['order_code']} ({m['buyer']}): " + " ".join(m["reasons"])
            p = create_proposal(db, actor, m["order_id"], a["inventory_id"], a["quantity_kg"],
                                reasoning=reasoning, via=via, exclude_vehicles=used_vehicles, commit=False)
            if p.vehicle_id:
                used_vehicles.add(p.vehicle_id)
            created.append(p)
    if created:
        notify(db, None, "dispatch", f"{len(created)} dispatch proposal(s) awaiting approval",
               f"{len(created)} डिस्पैच प्रस्ताव मंज़ूरी के लिए")
    db.commit()
    return created


def approve_proposal(db: Session, actor: Actor, proposal_id: int, vehicle_id: int | None = None) -> DispatchProposal:
    if actor.role != "manager":
        raise ServiceError("Only an FPO manager can approve dispatch", 403)
    p = db.get(DispatchProposal, proposal_id)
    if not p:
        raise ServiceError("Proposal not found", 404)
    if p.status != "proposed":
        raise ServiceError(f"Proposal is already {p.status}")
    if vehicle_id:
        v = db.get(Vehicle, vehicle_id)
        if not v or v.status != "available":
            raise ServiceError("Selected vehicle is not available")
        p.vehicle_id = vehicle_id
    if not p.vehicle_id:
        raise ServiceError("Assign a vehicle before approving")
    vehicle = db.get(Vehicle, p.vehicle_id)
    if vehicle.status != "available":
        raise ServiceError(f"Vehicle {vehicle.registration} is no longer available; choose another")
    order = p.order
    remove_stock(db, p.inventory, p.quantity_kg, "dispatch", p.id, actor)
    order.allocated_kg = round(order.allocated_kg + p.quantity_kg, 2)
    order.status = "allocated" if order.allocated_kg + 1e-6 >= order.quantity_kg else "partially_allocated"
    vehicle.status = "assigned"
    p.status = "approved"
    p.decided_by = actor.name
    p.decided_at = utcnow()
    audit(db, actor, "dispatch.approved", "dispatch", p.id,
          {"order": order.code, "qty_kg": p.quantity_kg, "vehicle": vehicle.registration})
    db.commit()
    return p


def reject_proposal(db: Session, actor: Actor, proposal_id: int, reason: str = "") -> DispatchProposal:
    p = db.get(DispatchProposal, proposal_id)
    if not p:
        raise ServiceError("Proposal not found", 404)
    if p.status != "proposed":
        raise ServiceError(f"Proposal is already {p.status}")
    p.status = "rejected"
    p.decided_by = actor.name
    p.decided_at = utcnow()
    audit(db, actor, "dispatch.rejected", "dispatch", p.id, {"reason": reason})
    db.commit()
    return p


def advance_proposal(db: Session, actor: Actor, proposal_id: int, new_status: str) -> DispatchProposal:
    p = db.get(DispatchProposal, proposal_id)
    if not p:
        raise ServiceError("Proposal not found", 404)
    allowed = {"approved": "in_transit", "in_transit": "delivered"}
    if allowed.get(p.status) != new_status:
        raise ServiceError(f"Cannot move dispatch from {p.status} to {new_status}")
    p.status = new_status
    order = p.order
    if p.vehicle:
        p.vehicle.status = "on_trip" if new_status == "in_transit" else "available"
    siblings = [d for d in db.scalars(select(DispatchProposal).where(
        DispatchProposal.order_id == order.id, DispatchProposal.status.in_(("approved", "in_transit", "delivered"))))]
    fully = order.allocated_kg + 1e-6 >= order.quantity_kg
    if fully and all(d.status == "delivered" for d in siblings):
        order.status = "delivered"
    elif fully and all(d.status in ("in_transit", "delivered") for d in siblings):
        order.status = "dispatched"
    audit(db, actor, f"dispatch.{new_status}", "dispatch", p.id, {"order": order.code})
    db.commit()
    return p
