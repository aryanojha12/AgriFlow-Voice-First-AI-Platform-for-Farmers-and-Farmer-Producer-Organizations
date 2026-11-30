"""Assistant tools = thin wrappers over the SAME service layer the REST API uses.

kind="read"    -> executed immediately (no data changes)
kind="prepare" -> only creates a PendingAction; the real write happens when a human confirms it
                  (see actions.py). The assistant can never write business records directly.

TOOL_SPECS carries JSON-schema input definitions so a Claude provider can expose the same tools
later without changing business logic. Role scoping is enforced in `run_tool`, not by the model.
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import serializers as S
from ..config import today
from ..models import (Collection, Crop, Equipment, Farmer, Harvest, InputProduct, Notification, Payment,
                      PendingAction)
from ..security import Actor
from ..services import farmer_ops
from ..services.common import ServiceError
from ..services.diary import ACTIVITIES
from . import agri_kb, manager_tools

FARMER, STAFF = ("farmer",), ("manager", "staff")


def _crop(db: Session, crop_id: int) -> Crop:
    c = db.get(Crop, crop_id)
    if not c:
        raise ServiceError("Unknown crop", 404)
    return c


# ----------------------------------------------------------------- farmer read tools
def get_my_collections(db: Session, actor: Actor, args: dict) -> dict:
    q = (select(Collection).where(Collection.farmer_id == actor.farmer_id)
         .order_by(Collection.collection_date.desc(), Collection.id.desc()).limit(int(args.get("limit", 5))))
    return {"collections": [S.collection(c) for c in db.scalars(q)]}


def get_my_payments(db: Session, actor: Actor, args: dict) -> dict:
    pays = [S.payment(p) for p in db.scalars(
        select(Payment).where(Payment.farmer_id == actor.farmer_id).order_by(Payment.id.desc()))]
    return {"payments": pays,
            "pending_amount": round(sum(p["amount"] for p in pays if p["status"] == "pending"), 2),
            "approved_amount": round(sum(p["amount"] for p in pays if p["status"] == "approved"), 2),
            "paid_amount": round(sum(p["amount"] for p in pays if p["status"] == "paid"), 2)}


def get_my_notifications(db: Session, actor: Actor, args: dict) -> dict:
    q = (select(Notification).where(Notification.farmer_id == actor.farmer_id)
         .order_by(Notification.id.desc()).limit(5))
    return {"notifications": [S.notification(n) for n in db.scalars(q)]}


# ----------------------------------------------------------------- farmer prepare tools
def prepare_collection(db: Session, actor: Actor, args: dict) -> dict:
    crop = _crop(db, int(args["crop_id"]))
    qty = float(args["quantity_kg"])
    d = date.fromisoformat(args["collection_date"]) if args.get("collection_date") else today()
    if qty <= 0 or qty > 50000:
        raise ServiceError("Quantity must be between 0 and 50,000 kg")
    if d > today():
        raise ServiceError("Collection date cannot be in the future")
    payload = {"farmer_id": actor.farmer_id, "crop_id": crop.id, "crop": crop.name_en, "crop_hi": crop.name_hi,
               "crop_code": crop.code,
               "quantity_kg": round(qty, 2), "collection_date": d.isoformat(),
               "raw_command": args.get("raw_command"), "source": args.get("source", "voice")}
    summary = f"Submit {qty:g} kg {crop.name_en} on {d.isoformat()} for {actor.name}"
    return {"pending_action": _pending(db, actor, "create_collection", payload, summary)}


def prepare_diary(db: Session, actor: Actor, args: dict) -> dict:
    activity = args["activity"]
    if activity not in ACTIVITIES:
        raise ServiceError("Unknown activity")
    crop = _crop(db, int(args["crop_id"])) if args.get("crop_id") else None
    d = date.fromisoformat(args["entry_date"]) if args.get("entry_date") else today()
    payload = {"activity": activity, "crop_id": crop.id if crop else None,
               "crop": crop.name_en if crop else None, "crop_hi": crop.name_hi if crop else None,
               "crop_code": crop.code if crop else None,
               "note": args.get("note", ""), "entry_date": d.isoformat()}
    summary = f"Diary: {activity}{' (' + crop.name_en + ')' if crop else ''} on {d.isoformat()}"
    return {"pending_action": _pending(db, actor, "create_diary_entry", payload, summary)}


def prepare_harvest(db: Session, actor: Actor, args: dict) -> dict:
    crop = _crop(db, int(args["crop_id"]))
    qty = float(args["quantity_kg"])
    d = date.fromisoformat(args["harvest_date"]) if args.get("harvest_date") else today()
    if qty <= 0 or qty > 100000:
        raise ServiceError("Quantity must be between 0 and 100,000 kg")
    if d > today():
        raise ServiceError("Harvest date cannot be in the future")
    pref = args.get("preferred_date")
    payload = {"crop_id": crop.id, "crop": crop.name_en, "crop_hi": crop.name_hi, "crop_code": crop.code,
               "quantity_kg": round(qty, 2), "harvest_date": d.isoformat(), "request_pickup": bool(args.get("request_pickup")),
               "preferred_date": pref, "raw_command": args.get("raw_command"), "source": args.get("source", "voice")}
    summary = f"Register harvest {qty:g} kg {crop.name_en} ({d.isoformat()})" + (" and request pickup" if payload["request_pickup"] else "")
    return {"pending_action": _pending(db, actor, "create_harvest", payload, summary)}


def prepare_pickup(db: Session, actor: Actor, args: dict) -> dict:
    h = db.get(Harvest, int(args["harvest_id"]))
    if not h or h.farmer_id != actor.farmer_id or h.status != "available":
        raise ServiceError("No available harvest to request pickup for")
    payload = {"harvest_id": h.id, "harvest_code": h.code, "crop": h.crop.name_en, "crop_hi": h.crop.name_hi,
               "crop_code": h.crop.code, "quantity_kg": h.quantity_kg, "preferred_date": args.get("preferred_date")}
    return {"pending_action": _pending(db, actor, "request_collection", payload, f"Request pickup for {h.code}")}


def prepare_reminder(db: Session, actor: Actor, args: dict) -> dict:
    crop = _crop(db, int(args["crop_id"])) if args.get("crop_id") else None
    d = date.fromisoformat(args["due_date"])
    if d < today():
        raise ServiceError("Reminder date cannot be in the past")
    payload = {"kind": args["kind"], "title": args.get("title", ""), "due_date": d.isoformat(),
               "crop_id": crop.id if crop else None, "crop": crop.name_en if crop else None,
               "crop_hi": crop.name_hi if crop else None, "crop_code": crop.code if crop else None}
    return {"pending_action": _pending(db, actor, "create_reminder", payload, f"Reminder: {args['kind']} on {d}")}


def prepare_issue(db: Session, actor: Actor, args: dict) -> dict:
    crop = _crop(db, int(args["crop_id"])) if args.get("crop_id") else None
    payload = {"description": args["description"], "crop_id": crop.id if crop else None,
               "crop": crop.name_en if crop else None, "crop_hi": crop.name_hi if crop else None,
               "crop_code": crop.code if crop else None}
    return {"pending_action": _pending(db, actor, "report_issue", payload, "Report crop problem to FPO")}


def prepare_message(db: Session, actor: Actor, args: dict) -> dict:
    payload = {"subject": args.get("subject") or "Voice message", "body": args["body"]}
    return {"pending_action": _pending(db, actor, "send_message", payload, "Send message to FPO")}


def prepare_input_order(db: Session, actor: Actor, args: dict) -> dict:
    p = db.get(InputProduct, int(args["product_id"]))
    if not p:
        raise ServiceError("Product not found", 404)
    qty = float(args["quantity"])
    if qty > p.stock:
        raise ServiceError(f"Only {p.stock:g} {p.unit} of {p.name} in stock")
    payload = {"product_id": p.id, "product": p.name, "product_hi": p.name_hi, "unit": p.unit, "quantity": qty,
               "price": p.price, "amount": round(qty * p.price, 2)}
    return {"pending_action": _pending(db, actor, "order_input", payload, f"Order {qty:g} {p.unit} {p.name}")}


def prepare_booking(db: Session, actor: Actor, args: dict) -> dict:
    e = db.get(Equipment, int(args["equipment_id"]))
    if not e:
        raise ServiceError("Equipment not found", 404)
    d = date.fromisoformat(args["booking_date"])
    avail = next(a for a in farmer_ops.equipment_availability(db, d) if a["id"] == e.id)
    if not avail["available"]:
        raise ServiceError(f"{e.name} is fully booked on {d:%d %b}")
    dur = float(args.get("duration") or 1)
    payload = {"equipment_id": e.id, "equipment": e.name, "equipment_hi": e.name_hi, "booking_date": d.isoformat(),
               "duration": dur, "rate": e.rate, "rate_unit": e.rate_unit, "estimated_cost": round(dur * e.rate, 2)}
    return {"pending_action": _pending(db, actor, "book_machinery", payload, f"Book {e.name} on {d}")}


# ----------------------------------------------------------------- farmer read tools (extended)
def get_available_harvests(db: Session, actor: Actor, args: dict) -> dict:
    q = select(Harvest).where(Harvest.farmer_id == actor.farmer_id).order_by(Harvest.id.desc())
    hs = list(db.scalars(q))
    return {"harvests": [{"id": h.id, "code": h.code, "crop_id": h.crop_id, "crop": h.crop.name_en, "crop_hi": h.crop.name_hi,
                          "crop_code": h.crop.code, "quantity_kg": h.quantity_kg, "status": h.status,
                          "schedule": {"date": h.schedule.scheduled_date.isoformat(), "time_window": h.schedule.time_window,
                                       "location": h.schedule.location} if h.schedule else None} for h in hs]}


def get_schedules(db: Session, actor: Actor, args: dict) -> dict:
    f = db.get(Farmer, actor.farmer_id)
    return {"village": f.village, "schedules": [
        {"date": s.scheduled_date.isoformat(), "time_window": s.time_window, "location": s.location, "crops": s.crops}
        for s in farmer_ops.schedules_for(db, f.village)]}


def get_market_prices(db: Session, actor: Actor, args: dict) -> dict:
    return {"prices": farmer_ops.market_summary(db, args.get("crop_id"))}


def get_announcements(db: Session, actor: Actor, args: dict) -> dict:
    f = db.get(Farmer, actor.farmer_id)
    kinds = tuple(args["kinds"]) if args.get("kinds") else None
    return {"announcements": [{"kind": a.kind, "title": a.title, "title_hi": a.title_hi,
                               "event_date": a.event_date.isoformat() if a.event_date else None, "location": a.location}
                              for a in farmer_ops.announcements_for(db, f.village, kinds)[:5]]}


def get_inputs(db: Session, actor: Actor, args: dict) -> dict:
    return {"products": [{"id": p.id, "name": p.name, "name_hi": p.name_hi, "category": p.category, "unit": p.unit,
                          "price": p.price, "stock": p.stock} for p in db.scalars(select(InputProduct))]}


def get_machinery(db: Session, actor: Actor, args: dict) -> dict:
    d = date.fromisoformat(args["date"]) if args.get("date") else today()
    return {"date": d.isoformat(), "equipment": farmer_ops.equipment_availability(db, d)}


def crop_advice(db: Session, actor: Actor, args: dict) -> dict:
    return agri_kb.answer(args["question"], args.get("language", "hinglish"), args.get("crop_code"))


# ----------------------------------------------------------------- manager tools
def m_match_orders(db: Session, actor: Actor, args: dict) -> dict:
    from ..services.matching import match_orders
    return match_orders(db, args.get("crop_id"))


def m_propose_dispatch(db: Session, actor: Actor, args: dict) -> dict:
    """Creates DRAFT proposals (status=proposed). No stock moves until a manager presses Approve."""
    from ..services.dispatch import propose_from_matches
    props = propose_from_matches(db, actor, args.get("crop_id"), via="ai_mock")
    return {"proposals": [S.dispatch(p) for p in props]}


def m_daily_report(db: Session, actor: Actor, args: dict) -> dict:
    from ..services.reports import daily_report
    return daily_report(db, date.fromisoformat(args["date"]) if args.get("date") else None)


def m_inventory(db: Session, actor: Actor, args: dict) -> dict:
    from ..services.matching import available_stock
    return {"stock": available_stock(db, args.get("crop_id"))}


def m_pending_work(db: Session, actor: Actor, args: dict) -> dict:
    from ..models import CropIssue, DispatchProposal, FpoMessage, InputOrder, MachineryBooking
    c = lambda m, col, v: db.query(m).filter(col == v).count()  # noqa: E731
    return {"awaiting_weighment": c(Collection, Collection.status, "submitted"),
            "awaiting_acceptance": c(Collection, Collection.status, "inspected"),
            "dispatch_approvals": c(DispatchProposal, DispatchProposal.status, "proposed"),
            "payments_pending": c(Payment, Payment.status, "pending"),
            "payments_to_release": c(Payment, Payment.status, "approved"),
            "pickup_requests": c(Harvest, Harvest.status, "collection_requested"),
            "input_requests": c(InputOrder, InputOrder.status, "requested"),
            "machinery_requests": c(MachineryBooking, MachineryBooking.status, "requested"),
            "crop_issues": c(CropIssue, CropIssue.status, "open"), "messages": c(FpoMessage, FpoMessage.status, "open")}


def m_vehicles(db: Session, actor: Actor, args: dict) -> dict:
    from ..models import Vehicle
    return {"vehicles": [S.vehicle(v) for v in db.scalars(select(Vehicle).order_by(Vehicle.capacity_kg))]}


def m_prepare_collection(db: Session, actor: Actor, args: dict) -> dict:
    """Voice procurement entry by FPO staff for a named farmer. Saved only after confirmation."""
    f = db.get(Farmer, int(args["farmer_id"]))
    crop = _crop(db, int(args["crop_id"]))
    qty = float(args["quantity_kg"])
    if not f or qty <= 0 or qty > 50000:
        raise ServiceError("Farmer or quantity invalid")
    d = date.fromisoformat(args["collection_date"]) if args.get("collection_date") else today()
    payload = {"farmer_id": f.id, "farmer_name": f.name, "farmer_code": f.code, "village": f.village,
               "crop_id": crop.id, "crop": crop.name_en, "crop_hi": crop.name_hi, "crop_code": crop.code,
               "quantity_kg": round(qty, 2), "collection_date": d.isoformat(), "raw_command": args.get("raw_command"),
               "source": "manager"}
    manager_tools.supersede_pending(db, actor)  # only one manager action may await confirmation
    return {"pending_action": _pending(db, actor, "create_collection", payload,
                                       f"Record {qty:g} kg {crop.name_en} from {f.name} ({f.code})")}


def _pending(db: Session, actor: Actor, action_type: str, payload: dict, summary: str) -> dict:
    # supersede older unconfirmed actions of the same type from this user
    for old in db.scalars(select(PendingAction).where(PendingAction.user_id == actor.user.id,
                                                      PendingAction.action_type == action_type,
                                                      PendingAction.status == "pending")):
        old.status = "cancelled"
    a = PendingAction(user_id=actor.user.id, action_type=action_type, payload=payload, summary=summary)
    db.add(a)
    db.commit()
    return S.pending_action(a)


TOOLS = {
    "get_my_collections": (FARMER, "read", get_my_collections),
    "get_my_payments": (FARMER, "read", get_my_payments),
    "get_my_notifications": (FARMER, "read", get_my_notifications),
    "prepare_collection": (FARMER, "prepare", prepare_collection),
    "prepare_diary": (FARMER, "prepare", prepare_diary),
    "prepare_harvest": (FARMER, "prepare", prepare_harvest),
    "prepare_pickup": (FARMER, "prepare", prepare_pickup),
    "prepare_reminder": (FARMER, "prepare", prepare_reminder),
    "prepare_issue": (FARMER, "prepare", prepare_issue),
    "prepare_message": (FARMER, "prepare", prepare_message),
    "prepare_input_order": (FARMER, "prepare", prepare_input_order),
    "prepare_booking": (FARMER, "prepare", prepare_booking),
    "get_available_harvests": (FARMER, "read", get_available_harvests),
    "get_schedules": (FARMER, "read", get_schedules),
    "get_market_prices": (FARMER, "read", get_market_prices),
    "get_announcements": (FARMER, "read", get_announcements),
    "get_inputs": (FARMER, "read", get_inputs),
    "get_machinery": (FARMER, "read", get_machinery),
    "crop_advice": (FARMER, "read", crop_advice),
    "match_orders": (STAFF, "read", m_match_orders),
    "propose_dispatch": (STAFF, "draft", m_propose_dispatch),
    "daily_report": (STAFF, "read", m_daily_report),
    "get_inventory": (STAFF, "read", m_inventory),
    "get_pending_work": (STAFF, "read", m_pending_work),
    "get_vehicles": (STAFF, "read", m_vehicles),
    "prepare_manager_collection": (STAFF, "prepare", m_prepare_collection),
}

_D = {"type": "string", "format": "date"}
TOOL_SPECS_EXTRA = [
    {"name": "prepare_harvest", "description": "Prepare (NOT save) registration of harvested produce the farmer has "
     "available; optionally also request FPO pickup. Requires on-screen confirmation.",
     "input_schema": {"type": "object", "required": ["crop_id", "quantity_kg"], "properties": {
         "crop_id": {"type": "integer"}, "quantity_kg": {"type": "number"}, "harvest_date": _D,
         "request_pickup": {"type": "boolean"}, "preferred_date": _D}}},
    {"name": "prepare_pickup", "description": "Prepare a collection (pickup) request for an available harvest.",
     "input_schema": {"type": "object", "required": ["harvest_id"], "properties": {
         "harvest_id": {"type": "integer"}, "preferred_date": _D}}},
    {"name": "prepare_reminder", "description": "Prepare a farm reminder (irrigation, fertilizer, harvest, meeting...).",
     "input_schema": {"type": "object", "required": ["kind", "due_date"], "properties": {
         "kind": {"type": "string"}, "due_date": _D, "crop_id": {"type": "integer"}, "title": {"type": "string"}}}},
    {"name": "prepare_issue", "description": "Prepare a crop-problem report to the FPO agronomist.",
     "input_schema": {"type": "object", "required": ["description"], "properties": {
         "description": {"type": "string"}, "crop_id": {"type": "integer"}}}},
    {"name": "prepare_message", "description": "Prepare a message from the farmer to the FPO office.",
     "input_schema": {"type": "object", "required": ["body"], "properties": {"body": {"type": "string"}, "subject": {"type": "string"}}}},
    {"name": "prepare_input_order", "description": "Prepare an order for seeds/fertilizer/pesticide from the FPO store.",
     "input_schema": {"type": "object", "required": ["product_id", "quantity"], "properties": {
         "product_id": {"type": "integer"}, "quantity": {"type": "number"}}}},
    {"name": "prepare_booking", "description": "Prepare a machinery booking request after checking availability.",
     "input_schema": {"type": "object", "required": ["equipment_id", "booking_date"], "properties": {
         "equipment_id": {"type": "integer"}, "booking_date": _D, "duration": {"type": "number"}}}},
    {"name": "get_available_harvests", "description": "List the farmer's harvest records and their pickup status.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_schedules", "description": "Upcoming FPO collection schedules for the farmer's village.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_market_prices", "description": "Indicative mandi prices and FPO grade rates (demo data).",
     "input_schema": {"type": "object", "properties": {"crop_id": {"type": "integer"}}}},
    {"name": "get_announcements", "description": "FPO announcements, meetings, selling opportunities, advisories.",
     "input_schema": {"type": "object", "properties": {"kinds": {"type": "array", "items": {"type": "string"}}}}},
    {"name": "get_inputs", "description": "FPO input store catalogue with price and stock.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_machinery", "description": "Machinery list with availability on a date.",
     "input_schema": {"type": "object", "properties": {"date": _D}}},
    {"name": "crop_advice", "description": "General crop-care guidance from the curated library (with disclaimer).",
     "input_schema": {"type": "object", "required": ["question"], "properties": {
         "question": {"type": "string"}, "crop_code": {"type": "string"}}}},
    {"name": "match_orders", "description": "Match available stock to open buyer orders (crop, grade, quantity, deadline) with reasons.",
     "input_schema": {"type": "object", "properties": {"crop_id": {"type": "integer"}}}},
    {"name": "propose_dispatch", "description": "Create DRAFT dispatch proposals from current matches. Does not move stock; "
     "a manager must approve each proposal in the UI.", "input_schema": {"type": "object", "properties": {"crop_id": {"type": "integer"}}}},
    {"name": "daily_report", "description": "Daily operations report.", "input_schema": {"type": "object", "properties": {"date": _D}}},
    {"name": "get_inventory", "description": "Available stock by crop and grade.", "input_schema": {"type": "object", "properties": {"crop_id": {"type": "integer"}}}},
    {"name": "get_pending_work", "description": "Counts of pending tasks for FPO staff.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_vehicles", "description": "Vehicle list with availability.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "prepare_manager_collection", "description": "Prepare (NOT save) a procurement entry for a farmer.",
     "input_schema": {"type": "object", "required": ["farmer_id", "crop_id", "quantity_kg"], "properties": {
         "farmer_id": {"type": "integer"}, "crop_id": {"type": "integer"}, "quantity_kg": {"type": "number"}, "collection_date": _D}}},
]

TOOL_SPECS = [
    {"name": "get_my_collections", "description": "List the logged-in farmer's recent produce collections "
     "with status, weighment and grade.",
     "input_schema": {"type": "object", "properties": {"limit": {"type": "integer"}}}},
    {"name": "get_my_payments", "description": "Get the logged-in farmer's payments and totals by status.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_my_notifications", "description": "Latest notifications for the logged-in farmer.",
     "input_schema": {"type": "object", "properties": {}}},
    {"name": "prepare_collection", "description": "Prepare (NOT save) a produce submission. The farmer must "
     "confirm on screen before it is saved. Ask for crop and quantity if missing.",
     "input_schema": {"type": "object", "required": ["crop_id", "quantity_kg"], "properties": {
         "crop_id": {"type": "integer"}, "quantity_kg": {"type": "number"},
         "collection_date": {"type": "string", "format": "date"}, "raw_command": {"type": "string"}}}},
    {"name": "prepare_diary", "description": "Prepare (NOT save) a farm diary entry for confirmation.",
     "input_schema": {"type": "object", "required": ["activity"], "properties": {
         "activity": {"type": "string", "enum": sorted(ACTIVITIES)}, "crop_id": {"type": "integer"},
         "note": {"type": "string"}, "entry_date": {"type": "string", "format": "date"}}}},
]


# Manager voice-agent tools (reads, drafts and confirm-first actions); implementations in manager_tools.py
for _kind, _group in (("read", manager_tools.READ_TOOLS), ("draft", manager_tools.DRAFT_TOOLS),
                      ("prepare", manager_tools.PREPARE_TOOLS)):
    TOOLS.update({name: (STAFF, _kind, fn) for name, fn in _group.items()})
TOOL_SPECS_EXTRA += manager_tools.SPECS


def tools_for(role: str) -> list[dict]:
    return [s for s in TOOL_SPECS + TOOL_SPECS_EXTRA if role in TOOLS[s["name"]][0]]


def run_tool(db: Session, actor: Actor, name: str, args: dict) -> dict:
    if name not in TOOLS:
        raise ServiceError(f"Unknown tool {name}")
    roles, _kind, fn = TOOLS[name]
    if actor.role not in roles:
        raise ServiceError("This action is not permitted for your role", 403)
    return fn(db, actor, args)
