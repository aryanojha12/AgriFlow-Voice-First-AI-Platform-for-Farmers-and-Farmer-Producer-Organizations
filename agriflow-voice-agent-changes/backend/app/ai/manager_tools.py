"""Manager voice-agent tools: reads over the live database, and "prepare" tools for changes.

Reads reuse the same services and serializers as the REST API. Prepare tools only store a
PendingAction describing exactly which records would change; manager_actions.py performs the change
after the manager confirms.
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import serializers as S
from ..config import today
from ..models import (BuyerOrder, Collection, CropIssue, DispatchProposal, Farmer, FpoMessage, Harvest, InputOrder,
                      MachineryBooking, Payment, PendingAction, Vehicle)
from ..security import Actor
from ..services import dispatch as dsp_svc
from ..services.common import GRADE_RATE_FACTOR, ServiceError, suggest_grade
from ..services.matching import available_stock, match_orders, order_remaining

OPEN_ORDERS = ("pending", "partially_allocated")


def _all(db: Session, model, *conds) -> list:
    q = select(model).order_by(model.id)
    if conds:
        q = q.where(*conds)
    return list(db.scalars(q))


def _accepted_kg(cols) -> float:
    return round(sum(c.inspection.weighed_qty_kg for c in cols if c.status == "accepted" and c.inspection), 2)


# ------------------------------------------------------------------ farmers
def farmer_profile(db: Session, actor: Actor, args: dict) -> dict:
    f = db.get(Farmer, int(args["farmer_id"]))
    if not f:
        raise ServiceError("Farmer not found", 404)
    cols = sorted(_all(db, Collection, Collection.farmer_id == f.id), key=lambda c: (c.collection_date, c.id), reverse=True)
    pays = _all(db, Payment, Payment.farmer_id == f.id)[::-1]
    harvests = _all(db, Harvest, Harvest.farmer_id == f.id)[::-1]
    total = lambda s: round(sum(p.amount for p in pays if p.status == s), 2)  # noqa: E731
    return {
        "farmer": S.farmer(f),
        "missing_fields": missing_fields(f),
        "collections": [S.collection(c) for c in cols],
        "harvests": [{"code": h.code, "crop": h.crop.name_en, "crop_hi": h.crop.name_hi, "quantity_kg": h.quantity_kg,
                      "harvest_date": h.harvest_date.isoformat(), "status": h.status} for h in harvests],
        "payments": [S.payment(p) for p in pays],
        "totals": {"collections": len(cols), "accepted_kg": _accepted_kg(cols), "pending": total("pending"),
                   "approved": total("approved"), "paid": total("paid")},
    }


def missing_fields(f: Farmer) -> list[str]:
    out = []
    if not (f.bank_account_masked or "").strip():
        out.append("bank_account")
    if not (f.name_hi or "").strip():
        out.append("hindi_name")
    if not f.primary_crops:
        out.append("crops")
    if not f.land_acres:
        out.append("land")
    return out


def farmers_list(db: Session, actor: Actor, args: dict) -> dict:
    rows = _all(db, Farmer, Farmer.active.is_(True))
    if args.get("village"):
        rows = [f for f in rows if f.village == args["village"]]
    if args.get("crop_code"):
        rows = [f for f in rows if args["crop_code"] in f.primary_crops]
    if args.get("new_only"):
        rows = [f for f in rows if not f.is_demo]
    villages: dict[str, int] = {}
    for f in rows:
        villages[f.village] = villages.get(f.village, 0) + 1
    return {"farmers": [S.farmer(f) for f in rows], "villages": villages}


def farmers_pending_info(db: Session, actor: Actor, args: dict) -> dict:
    farmers = _all(db, Farmer, Farmer.active.is_(True))
    incomplete = [{**S.farmer(f), "missing": missing_fields(f)} for f in farmers if missing_fields(f)]
    open_cols = _all(db, Collection, Collection.status.in_(("submitted", "inspected")))
    return {"total_farmers": len(farmers), "incomplete": incomplete,
            "open_records": [S.collection(c) for c in open_cols]}


# ------------------------------------------------------------------ collections & grading
def collection_summary(db: Session, actor: Actor, args: dict) -> dict:
    d_from = date.fromisoformat(args["date_from"]) if args.get("date_from") else None
    d_to = date.fromisoformat(args["date_to"]) if args.get("date_to") else None
    everything = [c for c in _all(db, Collection) if c.status != "rejected"]
    if args.get("crop_id"):
        everything = [c for c in everything if c.crop_id == args["crop_id"]]
    if args.get("farmer_id"):
        everything = [c for c in everything if c.farmer_id == args["farmer_id"]]
    if args.get("village"):
        everything = [c for c in everything if c.farmer.village == args["village"]]
    cols = [c for c in everything if (not d_from or c.collection_date >= d_from) and (not d_to or c.collection_date <= d_to)]
    cols.sort(key=lambda c: (c.collection_date, c.id), reverse=True)

    def group(key):
        out: dict = {}
        for c in cols:
            k = key(c)
            g = out.setdefault(k, {"count": 0, "declared_kg": 0.0, "accepted_kg": 0.0, "sample": c})
            g["count"] += 1
            g["declared_kg"] = round(g["declared_kg"] + c.declared_qty_kg, 2)
            if c.status == "accepted" and c.inspection:
                g["accepted_kg"] = round(g["accepted_kg"] + c.inspection.weighed_qty_kg, 2)
        return out

    by_crop = [{"crop": v["sample"].crop.name_en, "crop_hi": v["sample"].crop.name_hi, "count": v["count"],
                "declared_kg": v["declared_kg"], "accepted_kg": v["accepted_kg"]} for v in group(lambda c: c.crop_id).values()]
    by_farmer = [{"farmer": v["sample"].farmer.name, "farmer_hi": v["sample"].farmer.name_hi,
                  "farmer_code": v["sample"].farmer.code, "village": v["sample"].farmer.village, "count": v["count"],
                  "declared_kg": v["declared_kg"], "accepted_kg": v["accepted_kg"]} for v in group(lambda c: c.farmer_id).values()]
    last = None
    if not cols and everything:
        day = max(c.collection_date for c in everything)
        same = [c for c in everything if c.collection_date == day]
        last = {"date": day.isoformat(), "count": len(same), "declared_kg": round(sum(c.declared_qty_kg for c in same), 2)}
    return {
        "count": len(cols), "declared_kg": round(sum(c.declared_qty_kg for c in cols), 2), "accepted_kg": _accepted_kg(cols),
        "awaiting_weighment": sum(c.status == "submitted" for c in cols),
        "awaiting_acceptance": sum(c.status == "inspected" for c in cols),
        "by_crop": sorted(by_crop, key=lambda r: -r["declared_kg"]),
        "by_farmer": sorted(by_farmer, key=lambda r: -r["declared_kg"]),
        "records": [S.collection(c) for c in cols], "last_collection": last,
    }


def quality_records(db: Session, actor: Actor, args: dict) -> dict:
    cols = _all(db, Collection)[::-1]
    for key in ("crop_id", "farmer_id"):
        if args.get(key):
            cols = [c for c in cols if getattr(c, key) == args[key]]
    if args.get("date_from"):
        cols = [c for c in cols if args["date_from"] <= c.collection_date.isoformat() <= args["date_to"]]
    awaiting = [c for c in cols if c.status == "submitted"]
    graded = [c for c in cols if c.inspection and c.status != "rejected"]
    grades = {g: {"count": 0, "kg": 0.0} for g in "ABC"}
    for c in graded:
        g = grades[c.inspection.grade]
        g["count"] += 1
        g["kg"] = round(g["kg"] + c.inspection.weighed_qty_kg, 2)
    if args.get("grade"):
        graded = [c for c in graded if c.inspection.grade == args["grade"]]
    if args.get("only") == "awaiting_weighment":
        rows = awaiting
    elif args.get("only") == "awaiting_acceptance":
        rows = [c for c in cols if c.status == "inspected"]
    else:
        rows = graded
    return {"records": [S.collection(c) for c in rows], "grades": grades,
            "awaiting_weighment": [S.collection(c) for c in awaiting],
            "awaiting_acceptance": [S.collection(c) for c in cols if c.status == "inspected"]}


def by_code(db: Session, model, code: str):
    row = db.scalar(select(model).where(model.code == code))
    if not row:
        raise ServiceError(f"{code} was not found", 404)
    return row


def collection_record(db: Session, actor: Actor, args: dict) -> dict:
    return {"collection": S.collection(by_code(db, Collection, args["code"]))}


# ------------------------------------------------------------------ stock, orders, dispatch
def stock_vs_orders(db: Session, actor: Actor, args: dict) -> dict:
    result = match_orders(db, args.get("crop_id"))
    crops: dict[str, dict] = {}
    for s in result["stock"]:
        crops.setdefault(s["crop"], {"crop": s["crop"], "available_kg": 0.0, "demand_kg": 0.0, "allocatable_kg": 0.0, "orders": 0})
        crops[s["crop"]]["available_kg"] = round(crops[s["crop"]]["available_kg"] + s["available_kg"], 2)
    orders = []
    for m in result["matches"]:
        row = crops.setdefault(m["crop"], {"crop": m["crop"], "available_kg": 0.0, "demand_kg": 0.0, "allocatable_kg": 0.0, "orders": 0})
        short = round(max(0.0, m["remaining_kg"] - m["allocated_kg"]), 2)
        row["orders"] += 1
        row["demand_kg"] = round(row["demand_kg"] + m["remaining_kg"], 2)
        row["allocatable_kg"] = round(row["allocatable_kg"] + m["allocated_kg"], 2)
        orders.append({**m, "shortage_kg": short})
    for row in crops.values():
        row["shortage_kg"] = round(max(0.0, row["demand_kg"] - row["allocatable_kg"]), 2)
    return {"crops": [r for r in crops.values() if r["orders"]], "orders": orders,
            "total_shortage_kg": round(sum(r["shortage_kg"] for r in crops.values()), 2)}


def buyer_orders(db: Session, actor: Actor, args: dict) -> dict:
    rows = sorted(_all(db, BuyerOrder), key=lambda o: (o.required_by, o.id))
    if args.get("code"):
        rows = [by_code(db, BuyerOrder, args["code"])]
    else:
        if args.get("crop_id"):
            rows = [o for o in rows if o.crop_id == args["crop_id"]]
        if args.get("buyer_id"):
            rows = [o for o in rows if o.buyer_id == args["buyer_id"]]
        if not args.get("include_closed"):
            rows = [o for o in rows if o.status in OPEN_ORDERS]
    return {"orders": [{**S.order(o, order_remaining(db, o)), "days_left": (o.required_by - today()).days} for o in rows]}


def dispatch_list(db: Session, actor: Actor, args: dict) -> dict:
    rows = _all(db, DispatchProposal)[::-1]
    if args.get("code"):
        rows = [by_code(db, DispatchProposal, args["code"])]
    if args.get("crop_id"):
        rows = [p for p in rows if p.inventory.crop_id == args["crop_id"]]
    if args.get("buyer_id"):
        rows = [p for p in rows if p.order.buyer_id == args["buyer_id"]]
    counts: dict[str, int] = {}
    for p in rows:
        counts[p.status] = counts.get(p.status, 0) + 1
    return {"dispatches": [S.dispatch(p) for p in rows], "counts": counts}


def propose_for_orders(db: Session, actor: Actor, args: dict) -> dict:
    """DRAFT proposals for specific orders only (one order or one buyer). No stock moves."""
    wanted = set(args["order_ids"])
    made, used = [], set()
    for m in match_orders(db, args.get("crop_id"))["matches"]:
        if m["order_id"] not in wanted:
            continue
        for a in m["allocations"]:
            p = dsp_svc.create_proposal(db, actor, m["order_id"], a["inventory_id"], a["quantity_kg"],
                                        reasoning=f"Match for {m['order_code']} ({m['buyer']}): " + " ".join(m["reasons"]),
                                        via="ai_mock", exclude_vehicles=used, commit=False)
            if p.vehicle_id:
                used.add(p.vehicle_id)
            made.append(p)
    db.commit()
    return {"proposals": [S.dispatch(p) for p in made]}


# ------------------------------------------------------------------ payments & requests
def payment_list(db: Session, actor: Actor, args: dict) -> dict:
    rows = _all(db, Payment)
    if args.get("code"):
        rows = [by_code(db, Payment, args["code"])]
    if args.get("farmer_id"):
        rows = [p for p in rows if p.farmer_id == args["farmer_id"]]
    totals = {s: {"count": 0, "amount": 0.0} for s in ("pending", "approved", "paid")}
    for p in rows:
        t = totals.setdefault(p.status, {"count": 0, "amount": 0.0})
        t["count"] += 1
        t["amount"] = round(t["amount"] + p.amount, 2)
    if args.get("statuses"):
        rows = [p for p in rows if p.status in args["statuses"]]
    if args.get("date_from"):
        def when(p):
            return (p.paid_at or p.created_at).date().isoformat()
        rows = [p for p in rows if args["date_from"] <= when(p) <= args["date_to"]]
    rows.sort(key=lambda p: p.id, reverse=True)
    return {"payments": [S.payment(p) for p in rows], "totals": totals,
            "farmers": len({p.farmer_id for p in rows}), "amount": round(sum(p.amount for p in rows), 2)}


def farmer_requests(db: Session, actor: Actor, args: dict) -> dict:
    def row(kind, o, detail, detail_hi=None):
        return {"kind": kind, "id": o.id, "code": getattr(o, "code", f"MSG-{o.id}"), "farmer": o.farmer.name,
                "farmer_hi": o.farmer.name_hi, "village": o.farmer.village, "status": o.status, "detail": detail}

    rows = []
    rows += [row("pickup", h, f"{h.quantity_kg:g} kg {h.crop.name_en}") for h in _all(db, Harvest, Harvest.status.in_(("collection_requested", "scheduled")))]
    rows += [row("input", o, f"{o.quantity:g} {o.product.unit} {o.product.name}") for o in _all(db, InputOrder, InputOrder.status.in_(("requested", "approved", "ready")))]
    rows += [row("booking", b, f"{b.equipment.name}, {b.booking_date:%d %b}") for b in _all(db, MachineryBooking, MachineryBooking.status.in_(("requested", "confirmed")))]
    rows += [row("issue", i, i.description[:80]) for i in _all(db, CropIssue, CropIssue.status == "open")]
    rows += [row("message", m, m.body[:80]) for m in _all(db, FpoMessage, FpoMessage.status == "open")]
    return {"requests": rows}


# ------------------------------------------------------------------ prepare (nothing is changed here)
def _pending(db: Session, actor: Actor, action_type: str, payload: dict, summary: str) -> dict:
    supersede_pending(db, actor)
    a = PendingAction(user_id=actor.user.id, action_type=action_type, payload=payload, summary=summary)
    db.add(a)
    db.commit()
    return S.pending_action(a)


def supersede_pending(db: Session, actor: Actor) -> int:
    """Only one action may await confirmation, so a later 'confirm' can never hit an older one."""
    old = list(db.scalars(select(PendingAction).where(PendingAction.user_id == actor.user.id,
                                                      PendingAction.status == "pending")))
    for a in old:
        a.status = "cancelled"
    if old:
        db.commit()
    return len(old)


def _manager_only(actor: Actor) -> None:
    if actor.role != "manager":
        raise ServiceError("Only an FPO manager can approve or release this. You are signed in as staff.", 403)


def prepare_payments(db: Session, actor: Actor, args: dict) -> dict:
    _manager_only(actor)
    op = args["operation"]  # approve | release
    rows = [db.get(Payment, int(i)) for i in args["payment_ids"]]
    need = "pending" if op == "approve" else "approved"
    rows = [p for p in rows if p and p.status == need]
    if not rows:
        raise ServiceError(f"There is no {need} payment to {op}")
    items = [{"id": p.id, "ref": p.code, "farmer": p.farmer.name, "farmer_hi": p.farmer.name_hi, "amount": p.amount,
              "detail": f"{p.quantity_kg:g} kg {p.collection.crop.name_en}"} for p in rows]
    total = round(sum(p.amount for p in rows), 2)
    return {"pending_action": _pending(db, actor, f"payment_{op}", {"items": items, "total": total},
                                       f"{op.title()} {len(items)} payment(s), Rs {total:,.2f}")}


def prepare_dispatch(db: Session, actor: Actor, args: dict) -> dict:
    op = args["operation"]  # approve | reject | in_transit | delivered
    if op == "approve":
        _manager_only(actor)
    need = {"approve": "proposed", "reject": "proposed", "in_transit": "approved", "delivered": "in_transit"}[op]
    rows = [db.get(DispatchProposal, int(i)) for i in args["proposal_ids"]]
    rows = [p for p in rows if p and p.status == need]
    if not rows:
        raise ServiceError(f"There is no {need} dispatch for this")
    vehicle = db.get(Vehicle, args["vehicle_id"]) if args.get("vehicle_id") else None
    items, skipped, used = [], [], set()
    for p in rows:
        v = vehicle or p.vehicle
        item = {"id": p.id, "ref": p.code, "order": p.order.code, "buyer": p.order.buyer.name, "quantity_kg": p.quantity_kg,
                "crop": p.inventory.crop.name_en, "crop_hi": p.inventory.crop.name_hi, "grade": p.inventory.grade,
                "vehicle": v.registration if v else None, "vehicle_id": v.id if v else None}
        if op == "approve" and (not v or v.status != "available" or v.id in used):
            reason = "no vehicle assigned" if not v else (
                f"vehicle {v.registration} is {v.status}" if v.status != "available" else
                f"vehicle {v.registration} is already used by another proposal in this request")
            skipped.append({**item, "reason": reason})
            continue
        if v:
            used.add(v.id)
        items.append(item)
    if not items:
        raise ServiceError("Cannot approve: " + "; ".join(f"{s['ref']}: {s['reason']}" for s in skipped))
    total = round(sum(i["quantity_kg"] for i in items), 2)
    return {"pending_action": _pending(db, actor, f"dispatch_{op}", {"items": items, "skipped": skipped, "total_kg": total},
                                       f"{op} {len(items)} dispatch(es), {total:g} kg")}


def _collection_item(c: Collection) -> dict:
    i = c.inspection
    return {"id": c.id, "ref": c.code, "farmer": c.farmer.name, "farmer_hi": c.farmer.name_hi, "crop": c.crop.name_en,
            "crop_hi": c.crop.name_hi, "declared_kg": c.declared_qty_kg,
            "quantity_kg": i.weighed_qty_kg if i else c.declared_qty_kg, "grade": i.grade if i else None,
            "amount": round(i.weighed_qty_kg * i.rate_per_kg, 2) if i else None}


def prepare_collection_decision(db: Session, actor: Actor, args: dict) -> dict:
    op = args["operation"]  # accept | reject
    allowed = ("inspected",) if op == "accept" else ("submitted", "inspected")
    rows = [db.get(Collection, int(i)) for i in args["collection_ids"]]
    rows = [c for c in rows if c and c.status in allowed]
    if not rows:
        raise ServiceError("No weighed collection is waiting to be accepted" if op == "accept"
                           else "This collection can no longer be rejected")
    payload = {"items": [_collection_item(c) for c in rows], "reason": args.get("reason", "")}
    if op == "reject" and len(payload["reason"].strip()) < 3:
        raise ServiceError("A reason is required to reject a collection")
    return {"pending_action": _pending(db, actor, f"collection_{op}", payload, f"{op.title()} {len(rows)} collection(s)")}


def prepare_weighment(db: Session, actor: Actor, args: dict) -> dict:
    c = db.get(Collection, int(args["collection_id"]))
    if not c or c.status not in ("submitted", "inspected"):
        raise ServiceError("This collection is not waiting for weighment")
    weighed = float(args["weighed_qty_kg"])
    moisture, foreign = float(args["moisture_pct"]), float(args["foreign_matter_pct"])
    if weighed <= 0 or weighed > 50000:
        raise ServiceError("Weighed quantity must be between 0 and 50,000 kg")
    if not (0 <= moisture <= 40 and 0 <= foreign <= 30):
        raise ServiceError("Moisture must be 0-40% and foreign matter 0-30%")
    grade = suggest_grade(moisture, foreign)
    rate = round(c.crop.base_rate_per_kg * GRADE_RATE_FACTOR[grade], 2)
    item = {**_collection_item(c), "quantity_kg": weighed, "grade": grade, "amount": round(weighed * rate, 2),
            "moisture_pct": moisture, "foreign_matter_pct": foreign, "rate_per_kg": rate}
    accept = bool(args.get("accept"))
    return {"pending_action": _pending(db, actor, "collection_weigh", {"items": [item], "accept": accept},
                                       f"Weighment for {c.code}" + (" and accept into stock" if accept else ""))}


REQUEST_MODELS = {"input_status": InputOrder, "booking_status": MachineryBooking, "harvest_receive": Harvest}


def prepare_request(db: Session, actor: Actor, args: dict) -> dict:
    kind, code, status = args["kind"], args["code"], args.get("status", "")
    o = by_code(db, REQUEST_MODELS[kind], code)
    if kind == "harvest_receive":
        if o.status in ("collected", "cancelled"):
            raise ServiceError(f"{code} is already {o.status}")
        detail = f"{o.quantity_kg:g} kg {o.crop.name_en}"
    else:
        from ..services.fpo_ops import BOOKING_FLOW, INPUT_FLOW
        flow = INPUT_FLOW if kind == "input_status" else BOOKING_FLOW
        if status not in flow.get(o.status, set()):
            raise ServiceError(f"{code} cannot change from {o.status} to {status}")
        detail = (f"{o.quantity:g} {o.product.unit} {o.product.name}" if kind == "input_status"
                  else f"{o.equipment.name}, {o.booking_date:%d %b}")
    item = {"id": o.id, "ref": code, "farmer": o.farmer.name, "farmer_hi": o.farmer.name_hi, "detail": detail,
            "from_status": o.status}
    return {"pending_action": _pending(db, actor, kind, {"items": [item], "status": status}, f"{code}: {status or 'receive'}")}


READ_TOOLS = {
    "get_farmer": farmer_profile, "list_farmers": farmers_list, "farmers_pending_info": farmers_pending_info,
    "collection_summary": collection_summary, "quality_records": quality_records, "get_collection": collection_record,
    "stock_vs_orders": stock_vs_orders, "get_orders": buyer_orders, "get_dispatches": dispatch_list,
    "get_payments": payment_list, "get_farmer_requests": farmer_requests,
}
DRAFT_TOOLS = {"propose_for_orders": propose_for_orders}
PREPARE_TOOLS = {
    "prepare_payments": prepare_payments, "prepare_dispatch": prepare_dispatch,
    "prepare_collection_decision": prepare_collection_decision, "prepare_weighment": prepare_weighment,
    "prepare_request": prepare_request,
}

_INT, _STR = {"type": "integer"}, {"type": "string"}
_IDS = {"type": "array", "items": _INT}


def _spec(name, description, required=(), **props):
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "required": list(required), "properties": props}}


SPECS = [
    _spec("get_farmer", "Profile, collections, harvests and payments of one farmer.", ["farmer_id"], farmer_id=_INT),
    _spec("list_farmers", "Registered farmers, optionally by village or crop.", village=_STR, crop_code=_STR),
    _spec("farmers_pending_info", "Farmers with incomplete profiles and records awaiting action."),
    _spec("collection_summary", "Collections for a period, by crop and farmer.", date_from=_STR, date_to=_STR, crop_id=_INT, farmer_id=_INT),
    _spec("quality_records", "Weighment and grading records.", crop_id=_INT, farmer_id=_INT, grade=_STR),
    _spec("get_collection", "One collection record by code.", ["code"], code=_STR),
    _spec("stock_vs_orders", "Compare available stock with open buyer orders and find shortages.", crop_id=_INT),
    _spec("get_orders", "Buyer orders.", code=_STR, crop_id=_INT, buyer_id=_INT),
    _spec("get_dispatches", "Dispatch proposals and shipments with status.", code=_STR, crop_id=_INT),
    _spec("get_payments", "Farmer payments and transaction records.", code=_STR, farmer_id=_INT),
    _spec("get_farmer_requests", "Pickup, input, machinery requests, crop issues and messages."),
    _spec("propose_for_orders", "DRAFT dispatch proposals for specific orders.", ["order_ids"], order_ids=_IDS),
    _spec("prepare_payments", "Prepare (NOT execute) payment approval or release.", ["operation", "payment_ids"], operation=_STR, payment_ids=_IDS),
    _spec("prepare_dispatch", "Prepare (NOT execute) a dispatch decision.", ["operation", "proposal_ids"], operation=_STR, proposal_ids=_IDS),
    _spec("prepare_collection_decision", "Prepare (NOT execute) accepting or rejecting collections.", ["operation", "collection_ids"], operation=_STR, collection_ids=_IDS),
    _spec("prepare_weighment", "Prepare (NOT save) weighment and grading.", ["collection_id", "weighed_qty_kg", "moisture_pct", "foreign_matter_pct"], collection_id=_INT),
    _spec("prepare_request", "Prepare (NOT execute) a farmer request status change.", ["kind", "code"], kind=_STR, code=_STR, status=_STR),
]
