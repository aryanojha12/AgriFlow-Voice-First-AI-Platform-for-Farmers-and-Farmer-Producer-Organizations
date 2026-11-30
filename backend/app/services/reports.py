from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import today
from ..models import BuyerOrder, Collection, DispatchProposal, Payment
from .matching import available_stock, order_remaining


def daily_report(db: Session, day: date | None = None) -> dict:
    d = day or today()
    cols = list(db.scalars(select(Collection).where(Collection.collection_date == d)
                           .where(Collection.status != "rejected")))
    per_farmer: dict[str, dict] = defaultdict(lambda: {"collections": 0, "declared_kg": 0.0, "accepted_kg": 0.0})
    per_crop: dict[str, float] = defaultdict(float)
    for c in cols:
        f = per_farmer[c.farmer.name]
        f["farmer_code"] = c.farmer.code
        f["village"] = c.farmer.village
        f["collections"] += 1
        f["declared_kg"] += c.declared_qty_kg
        if c.status == "accepted" and c.inspection:
            f["accepted_kg"] += c.inspection.weighed_qty_kg
        per_crop[c.crop.name_en] += c.declared_qty_kg

    orders = [o for o in db.scalars(select(BuyerOrder).where(
        BuyerOrder.status.in_(("pending", "partially_allocated"))))]
    dispatches = list(db.scalars(select(DispatchProposal).where(
        DispatchProposal.status.in_(("proposed", "approved", "in_transit")) | (DispatchProposal.planned_date == d))))
    pending_pay = list(db.scalars(select(Payment).where(Payment.status.in_(("pending", "approved")))))

    missing = []
    for c in db.scalars(select(Collection).where(Collection.status == "submitted")):
        missing.append({"type": "weighment_missing", "ref": c.code,
                        "detail": f"{c.farmer.name}: {c.declared_qty_kg:g} kg {c.crop.name_en} awaiting weighment/quality"})
    for c in db.scalars(select(Collection).where(Collection.status == "inspected")):
        missing.append({"type": "acceptance_pending", "ref": c.code,
                        "detail": f"{c.farmer.name}: inspected but not yet accepted into inventory"})
    open_inspected = list(db.scalars(select(Collection).where(Collection.status == "inspected")))
    for c in {x.id: x for x in cols + open_inspected}.values():
        if c.inspection and abs(c.inspection.weighed_qty_kg - c.declared_qty_kg) / c.declared_qty_kg > 0.05:
            missing.append({"type": "weight_mismatch", "ref": c.code,
                            "detail": f"Declared {c.declared_qty_kg:g} kg vs weighed {c.inspection.weighed_qty_kg:g} kg (>5% difference)"})
    for p in dispatches:
        if p.status == "proposed" and not p.vehicle_id:
            missing.append({"type": "vehicle_missing", "ref": p.code, "detail": "Dispatch proposal has no vehicle"})
    for o in orders:
        if o.required_by < d:
            missing.append({"type": "order_overdue", "ref": o.code,
                            "detail": f"{o.buyer.name}: required by {o.required_by.isoformat()}, still {o.status}"})

    stock = available_stock(db)
    return {
        "date": d.isoformat(),
        "collections": {
            "count": len(cols),
            "total_declared_kg": round(sum(c.declared_qty_kg for c in cols), 2),
            "total_accepted_kg": round(sum(c.inspection.weighed_qty_kg for c in cols
                                           if c.status == "accepted" and c.inspection), 2),
            "by_crop": [{"crop": k, "kg": round(v, 2)} for k, v in sorted(per_crop.items())],
            "by_farmer": sorted(({"farmer": k, **{kk: (round(vv, 2) if isinstance(vv, float) else vv)
                                                   for kk, vv in v.items()}} for k, v in per_farmer.items()),
                                key=lambda r: -r["declared_kg"]),
        },
        "inventory": stock,
        "pending_orders": [{"code": o.code, "buyer": o.buyer.name, "crop": o.crop.name_en, "min_grade": o.min_grade,
                            "quantity_kg": o.quantity_kg, "remaining_kg": order_remaining(db, o),
                            "required_by": o.required_by.isoformat(), "status": o.status} for o in orders],
        "dispatches": [{"code": p.code, "order": p.order.code, "buyer": p.order.buyer.name,
                        "quantity_kg": p.quantity_kg, "status": p.status,
                        "vehicle": p.vehicle.registration if p.vehicle else None,
                        "planned_date": p.planned_date.isoformat()} for p in dispatches],
        "pending_payments": {
            "count": len(pending_pay),
            "total_amount": round(sum(p.amount for p in pending_pay), 2),
            "items": [{"code": p.code, "farmer": p.farmer.name, "amount": p.amount, "status": p.status}
                      for p in pending_pay],
        },
        "missing_records": missing,
    }
