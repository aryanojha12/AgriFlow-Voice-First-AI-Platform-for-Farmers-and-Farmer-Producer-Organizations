"""Human confirmation of assistant-prepared actions. This is the ONLY path from the assistant to a write."""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .. import serializers as S
from ..models import PendingAction
from ..security import Actor
from ..services import collections as col_svc
from ..services import diary as diary_svc
from ..services import farmer_ops
from ..services.common import ServiceError
from . import manager_actions

EXPIRY = timedelta(minutes=30)


def _d(v: str | None) -> date | None:
    return date.fromisoformat(v) if v else None


def _harvest(h) -> dict:
    s = h.schedule
    return {"id": h.id, "code": h.code, "status": h.status, "quantity_kg": h.quantity_kg, "crop": h.crop.name_en,
            "preferred_date": h.preferred_date.isoformat() if h.preferred_date else None,
            "schedule": {"date": s.scheduled_date.isoformat(), "time_window": s.time_window, "location": s.location} if s else None}


def _load(db: Session, actor: Actor, action_id: int) -> PendingAction:
    a = db.get(PendingAction, action_id)
    if not a or a.user_id != actor.user.id:
        raise ServiceError("Action not found", 404)
    if a.status != "pending":
        raise ServiceError(f"This action is already {a.status}")
    created = a.created_at if a.created_at.tzinfo else a.created_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - created > EXPIRY:
        a.status = "cancelled"
        db.commit()
        raise ServiceError("This request expired. Please say it again.")
    return a


def confirm(db: Session, actor: Actor, action_id: int, via: str) -> dict:
    a = _load(db, actor, action_id)
    if actor.role != "farmer" and a.action_type in manager_actions.MANAGER_ACTIONS:
        return manager_actions.execute(db, actor, a, via)
    p = a.payload
    if a.action_type == "create_collection":
        if actor.role == "farmer" and actor.farmer_id != p["farmer_id"]:
            raise ServiceError("Not permitted", 403)
        c = col_svc.create_collection(db, actor, p["farmer_id"], p["crop_id"], p["quantity_kg"],
                                      date.fromisoformat(p["collection_date"]), source=p.get("source", "voice"),
                                      raw_command=p.get("raw_command"), via=via)
        result = {"collection": S.collection(c)}
    elif a.action_type == "create_diary_entry":
        e = diary_svc.create_diary_entry(db, actor, p["activity"], p.get("crop_id"), p.get("note", ""),
                                         date.fromisoformat(p["entry_date"]), source="voice", via=via)
        result = {"diary_entry": S.diary(e)}
    elif a.action_type == "create_harvest":
        h = farmer_ops.register_harvest(db, actor, p["crop_id"], p["quantity_kg"], date.fromisoformat(p["harvest_date"]),
                                        request_pickup=p.get("request_pickup", False),
                                        preferred_date=_d(p.get("preferred_date")), source="voice",
                                        raw_command=p.get("raw_command"), via=via)
        db.refresh(h)
        result = {"harvest": _harvest(h)}
    elif a.action_type == "request_collection":
        h = farmer_ops.request_collection(db, actor, p["harvest_id"], _d(p.get("preferred_date")), via=via)
        result = {"harvest": _harvest(h)}
    elif a.action_type == "create_reminder":
        r = farmer_ops.add_reminder(db, actor, p["kind"], p.get("title", ""), date.fromisoformat(p["due_date"]),
                                    p.get("crop_id"), source="voice", via=via)
        result = {"reminder": {"id": r.id, "kind": r.kind, "due_date": r.due_date.isoformat()}}
    elif a.action_type == "report_issue":
        i = farmer_ops.report_issue(db, actor, p["description"], p.get("crop_id"), source="voice", via=via)
        result = {"issue": {"id": i.id, "code": i.code}}
    elif a.action_type == "send_message":
        m = farmer_ops.send_message(db, actor, p["subject"], p["body"], source="voice", via=via)
        result = {"message": {"id": m.id}}
    elif a.action_type == "order_input":
        o = farmer_ops.order_input(db, actor, p["product_id"], p["quantity"], source="voice", via=via)
        result = {"input_order": {"id": o.id, "code": o.code, "amount": o.amount}}
    elif a.action_type == "book_machinery":
        b = farmer_ops.book_machinery(db, actor, p["equipment_id"], date.fromisoformat(p["booking_date"]),
                                      p.get("duration", 1), source="voice", via=via)
        result = {"booking": {"id": b.id, "code": b.code}}
    else:
        raise ServiceError(f"Unsupported action {a.action_type}")
    a.status = "confirmed"
    a.result = result
    db.commit()
    return {"action": S.pending_action(a), **result}


def cancel(db: Session, actor: Actor, action_id: int) -> dict:
    a = _load(db, actor, action_id)
    a.status = "cancelled"
    db.commit()
    return {"action": S.pending_action(a)}
