"""Deterministic stock-to-order matching. Used by the Manager UI and by the AI assistant tools.

Rules (explained back to the user in `reasons`):
1. Only orders with status pending / partially_allocated and remaining quantity > 0.
2. Orders are served earliest `required_by` first, then higher price.
3. A lot is eligible if crop matches and grade >= order's minimum grade.
4. Exact-grade stock is used before higher grades, so premium stock is not given away cheaply.
   Substitution is limited to ONE grade up (A for a B order, B for a C order) - never A for C.
5. Stock already earmarked by unapproved dispatch proposals is not offered twice.
"""
MAX_GRADE_UPGRADE = 1
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import today
from ..models import BuyerOrder, Crop, DispatchProposal, InventoryItem
from .common import GRADE_RANK, grade_satisfies
from .inventory import held_by_proposals

OPEN_ORDER_STATUSES = ("pending", "partially_allocated")


def order_remaining(db: Session, order: BuyerOrder) -> float:
    proposed = db.scalar(select(func.coalesce(func.sum(DispatchProposal.quantity_kg), 0))
                         .where(DispatchProposal.order_id == order.id, DispatchProposal.status == "proposed"))
    return max(0.0, round(order.quantity_kg - order.allocated_kg - float(proposed), 2))


def available_stock(db: Session, crop_id: int | None = None) -> list[dict]:
    held = held_by_proposals(db)
    q = select(InventoryItem).where(InventoryItem.quantity_kg > 0)
    if crop_id:
        q = q.where(InventoryItem.crop_id == crop_id)
    out = []
    for it in db.scalars(q):
        avail = round(it.quantity_kg - held.get(it.id, 0.0), 2)
        out.append({"inventory_id": it.id, "crop_id": it.crop_id, "crop": it.crop.name_en, "grade": it.grade,
                    "warehouse": it.warehouse, "on_hand_kg": it.quantity_kg,
                    "held_kg": held.get(it.id, 0.0), "available_kg": max(0.0, avail)})
    return out


def match_orders(db: Session, crop_id: int | None = None) -> dict:
    crop = db.get(Crop, crop_id) if crop_id else None
    stock = available_stock(db, crop_id)
    pool = {s["inventory_id"]: s["available_kg"] for s in stock}
    grade_of = {s["inventory_id"]: s["grade"] for s in stock}
    crop_of = {s["inventory_id"]: s["crop_id"] for s in stock}

    q = select(BuyerOrder).where(BuyerOrder.status.in_(OPEN_ORDER_STATUSES))
    if crop_id:
        q = q.where(BuyerOrder.crop_id == crop_id)
    orders = sorted(db.scalars(q), key=lambda o: (o.required_by, -o.price_per_kg))

    # Pass 1: every order takes exact-grade stock (earliest deadline first).
    # Pass 2: remaining gaps are filled with higher-grade stock, lowest surplus grade first.
    # This keeps premium (grade A) stock for buyers who actually require it.
    state = {o.id: {"need": order_remaining(db, o), "allocations": [], "reasons": []} for o in orders}
    for exact_pass in (True, False):
        for o in orders:
            st = state[o.id]
            if st["need"] <= 0:
                continue
            eligible = [i for i, a in pool.items() if crop_of[i] == o.crop_id and a > 0 and (
                grade_of[i] == o.min_grade if exact_pass
                else GRADE_RANK[grade_of[i]] - GRADE_RANK[o.min_grade] == MAX_GRADE_UPGRADE)]
            eligible.sort(key=lambda i: (GRADE_RANK[grade_of[i]], -pool[i]))
            for i in eligible:
                if st["need"] <= 0:
                    break
                take = round(min(st["need"], pool[i]), 2)
                pool[i] = round(pool[i] - take, 2)
                st["need"] = round(st["need"] - take, 2)
                st["allocations"].append({"inventory_id": i, "grade": grade_of[i], "quantity_kg": take})
                st["reasons"].append(
                    f"Allocating {take:g} kg of grade {grade_of[i]} (exact grade match)." if exact_pass else
                    f"Using {take:g} kg of higher grade {grade_of[i]}: grade {o.min_grade} stock ran out, "
                    f"and no earlier order needed this premium stock.")

    matches = []
    for o in orders:
        remaining = order_remaining(db, o)
        days_left = (o.required_by - today()).days
        if remaining <= 0:
            reasons = [f"{o.quantity_kg:g} kg of {o.crop.name_en} is fully covered by approved or draft dispatches "
                       f"(due {o.required_by.isoformat()}). Nothing more to allocate."]
            matches.append(_row(o, remaining, [], "covered", reasons, days_left))
            continue
        reasons = [f"Needs {remaining:g} kg of {o.crop.name_en}, grade {o.min_grade} or better, "
                   f"by {o.required_by.isoformat()} ({days_left} day(s) left)."]
        st = state[o.id]
        allocations, need = st["allocations"], st["need"]
        reasons += st["reasons"]
        if not allocations:
            same_crop = [s for s in stock if s["crop_id"] == o.crop_id and s["available_kg"] > 0]
            suitable = [s for s in same_crop if grade_satisfies(s["grade"], o.min_grade)]
            held = sum(s["held_kg"] for s in stock if s["crop_id"] == o.crop_id
                       and 0 <= GRADE_RANK[s["grade"]] - GRADE_RANK[o.min_grade] <= MAX_GRADE_UPGRADE)
            if held > 0:
                reasons.append(f"{held:g} kg of suitable stock is earmarked by draft proposals awaiting approval; "
                               "approve or reject those first.")
            if any(GRADE_RANK[s["grade"]] - GRADE_RANK[o.min_grade] > MAX_GRADE_UPGRADE for s in suitable):
                reasons.append("Only much higher-grade stock is left; it is held back for premium buyers.")
            elif suitable:
                reasons.append("Suitable stock exists but is already allocated to orders with earlier deadlines.")
            elif same_crop:
                reasons.append("Stock exists but its grade is below the buyer's minimum: "
                               + ", ".join(f"grade {s['grade']} {s['available_kg']:g} kg" for s in same_crop) + ".")
            else:
                reasons.append("No available stock of this crop.")
        status = "full" if need <= 0 else ("partial" if allocations else "none")
        if status == "partial":
            reasons.append(f"Short by {need:g} kg; propose partial dispatch or wait for more collections."
                           + (" Grade A stock is not offered to grade C orders to protect premium value."
                              if o.min_grade == "C" else ""))
        if days_left < 0:
            reasons.append("Warning: the required-by date has already passed.")
        elif days_left <= 2:
            reasons.append("Urgent: delivery due within 2 days.")
        matches.append(_row(o, remaining, allocations, status, reasons, days_left))

    total_avail = sum(s["available_kg"] for s in stock)
    return {
        "crop": crop.name_en if crop else None,
        "stock": stock,
        "matches": matches,
        "summary": {
            "orders_considered": len(orders),
            "full": sum(1 for m in matches if m["fulfilment"] == "full"),
            "partial": sum(1 for m in matches if m["fulfilment"] == "partial"),
            "unmatched": sum(1 for m in matches if m["fulfilment"] == "none"),
            "available_kg": round(total_avail, 2),
            "allocatable_kg": round(sum(a["quantity_kg"] for m in matches for a in m["allocations"]), 2),
        },
    }


def _row(o: BuyerOrder, remaining: float, allocations: list, status: str, reasons: list, days_left: int) -> dict:
    alloc_kg = round(sum(a["quantity_kg"] for a in allocations), 2)
    return {
        "order_id": o.id, "order_code": o.code, "buyer": o.buyer.name, "buyer_id": o.buyer_id,
        "crop": o.crop.name_en, "min_grade": o.min_grade, "order_qty_kg": o.quantity_kg,
        "remaining_kg": remaining, "allocations": allocations, "allocated_kg": alloc_kg,
        "price_per_kg": o.price_per_kg, "value": round(alloc_kg * o.price_per_kg, 2),
        "required_by": o.required_by.isoformat(), "days_left": days_left,
        "fulfilment": status, "reasons": reasons,
    }
