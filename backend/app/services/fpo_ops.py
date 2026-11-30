"""FPO-side handling of farmer requests: pickups & schedules, input orders, machinery bookings,
crop issues, messages and announcements. Every decision is a human manager/staff action."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import today
from ..models import (Announcement, Collection, CollectionSchedule, CropIssue, Farmer, FpoMessage, Harvest,
                      InputOrder, MachineryBooking, utcnow)
from ..security import Actor
from .common import ServiceError, audit, next_code, notify


# ------------------------------------------------------------------ schedules & pickups
def create_schedule(db: Session, actor: Actor, village: str, scheduled_date: date, time_window: str, location: str,
                    crops: list[str], vehicle: str = "", notes: str = "") -> CollectionSchedule:
    if scheduled_date < today():
        raise ServiceError("Schedule date cannot be in the past")
    if not village.strip() or not location.strip():
        raise ServiceError("Village and location are required")
    s = CollectionSchedule(village=village.strip(), scheduled_date=scheduled_date, time_window=time_window,
                           location=location.strip(), crops=crops, vehicle=vehicle, notes=notes)
    db.add(s)
    db.flush()
    # attach open pickup requests from that village whose preferred date is within 3 days
    attached = 0
    for h in db.scalars(select(Harvest).join(Farmer).where(Farmer.village == s.village, Harvest.status == "collection_requested")):
        if h.preferred_date and abs((h.preferred_date - scheduled_date).days) <= 3:
            h.status, h.schedule_id = "scheduled", s.id
            attached += 1
            notify(db, h.farmer_id, "collection",
                   f"{h.code}: pickup on {scheduled_date:%d %b}, {time_window} at {s.location}",
                   f"{h.code}: {scheduled_date:%d %b} को {time_window}, {s.location} पर उठाई जाएगी")
    for f in db.scalars(select(Farmer).where(Farmer.village == s.village, Farmer.active.is_(True))):
        notify(db, f.id, "collection", f"FPO pickup in {s.village}: {scheduled_date:%d %b}, {time_window} at {s.location}",
               f"{s.village} में FPO गाड़ी: {scheduled_date:%d %b}, {time_window}, {s.location}")
    audit(db, actor, "schedule.created", "schedule", s.id, {"village": s.village, "date": scheduled_date.isoformat(), "attached": attached})
    db.commit()
    return s


def assign_schedule(db: Session, actor: Actor, harvest_id: int, schedule_id: int) -> Harvest:
    h, s = db.get(Harvest, harvest_id), db.get(CollectionSchedule, schedule_id)
    if not h or not s:
        raise ServiceError("Harvest or schedule not found", 404)
    if h.status not in ("available", "collection_requested", "scheduled"):
        raise ServiceError(f"Harvest is already {h.status}")
    h.status, h.schedule_id = "scheduled", s.id
    notify(db, h.farmer_id, "collection", f"{h.code}: pickup on {s.scheduled_date:%d %b}, {s.time_window} at {s.location}",
           f"{h.code}: {s.scheduled_date:%d %b} को {s.time_window}, {s.location} पर उठाई जाएगी")
    audit(db, actor, "harvest.scheduled", "harvest", h.id, {"schedule_id": s.id})
    db.commit()
    return h


def receive_harvest(db: Session, actor: Actor, harvest_id: int) -> Collection:
    """Produce physically picked up -> becomes a collection awaiting weighment (normal QC flow follows)."""
    h = db.get(Harvest, harvest_id)
    if not h:
        raise ServiceError("Harvest not found", 404)
    if h.status in ("collected", "cancelled"):
        raise ServiceError(f"Harvest is already {h.status}")
    c = Collection(code=next_code(db, Collection, "COL"), farmer_id=h.farmer_id, crop_id=h.crop_id,
                   declared_qty_kg=h.quantity_kg, collection_date=today(), source="pickup",
                   raw_command=h.raw_command, harvest_id=h.id, schedule_id=h.schedule_id,
                   notes=f"Picked up from {h.code}")
    db.add(c)
    h.status = "collected"
    db.flush()
    notify(db, h.farmer_id, "collection", f"{h.code} collected by FPO as {c.code}. Weighment next.",
           f"{h.code} FPO ने उठा लिया ({c.code})। अब तौल होगी।")
    audit(db, actor, "harvest.collected", "harvest", h.id, {"collection": c.code})
    db.commit()
    return c


# ------------------------------------------------------------------ input orders & machinery
INPUT_FLOW = {"requested": {"approved", "rejected"}, "approved": {"ready", "rejected"}, "ready": {"delivered"}}
BOOKING_FLOW = {"requested": {"confirmed", "rejected"}, "confirmed": {"completed", "cancelled"}}
STATUS_HI = {"approved": "मंज़ूर", "rejected": "अस्वीकार", "ready": "लेने को तैयार", "delivered": "दे दिया",
             "confirmed": "पक्की", "completed": "पूरी", "cancelled": "रद्द"}


def set_input_order_status(db: Session, actor: Actor, order_id: int, status: str, note: str = "") -> InputOrder:
    o = db.get(InputOrder, order_id)
    if not o:
        raise ServiceError("Order not found", 404)
    if status not in INPUT_FLOW.get(o.status, set()):
        raise ServiceError(f"Cannot change order from {o.status} to {status}")
    if status == "approved":
        if o.product.stock < o.quantity:
            raise ServiceError(f"Only {o.product.stock:g} {o.product.unit} in stock")
        o.product.stock -= o.quantity  # reserve stock on approval
    if status == "rejected" and o.status == "approved":
        o.product.stock += o.quantity
    o.status = status
    if note:
        o.note = note
    notify(db, o.farmer_id, "input", f"Order {o.code} ({o.product.name}): {status}{' - ' + note if note else ''}",
           f"ऑर्डर {o.code} ({o.product.name_hi}): {STATUS_HI.get(status, status)}{' - ' + note if note else ''}")
    audit(db, actor, f"input.{status}", "input_order", o.id, {"note": note})
    db.commit()
    return o


def set_booking_status(db: Session, actor: Actor, booking_id: int, status: str, note: str = "") -> MachineryBooking:
    b = db.get(MachineryBooking, booking_id)
    if not b:
        raise ServiceError("Booking not found", 404)
    if status not in BOOKING_FLOW.get(b.status, set()):
        raise ServiceError(f"Cannot change booking from {b.status} to {status}")
    b.status = status
    if note:
        b.note = note
    notify(db, b.farmer_id, "machinery", f"Booking {b.code} ({b.equipment.name}, {b.booking_date:%d %b}): {status}",
           f"बुकिंग {b.code} ({b.equipment.name_hi}, {b.booking_date:%d %b}): {STATUS_HI.get(status, status)}")
    audit(db, actor, f"machinery.{status}", "machinery_booking", b.id, {"note": note})
    db.commit()
    return b


# ------------------------------------------------------------------ support & communication
def respond_issue(db: Session, actor: Actor, issue_id: int, response: str) -> CropIssue:
    i = db.get(CropIssue, issue_id)
    if not i:
        raise ServiceError("Issue not found", 404)
    if len(response.strip()) < 3:
        raise ServiceError("Please write a response")
    i.response, i.responded_by, i.status = response.strip(), actor.name, "answered"
    notify(db, i.farmer_id, "issue", f"Agronomist replied to {i.code}: {response[:80]}", f"{i.code} पर विशेषज्ञ का जवाब: {response[:80]}")
    audit(db, actor, "issue.answered", "crop_issue", i.id, {})
    db.commit()
    return i


def reply_message(db: Session, actor: Actor, message_id: int, reply: str) -> FpoMessage:
    m = db.get(FpoMessage, message_id)
    if not m:
        raise ServiceError("Message not found", 404)
    if len(reply.strip()) < 2:
        raise ServiceError("Reply is empty")
    m.reply, m.replied_by, m.status = reply.strip(), actor.name, "replied"
    notify(db, m.farmer_id, "message", f"FPO replied: {reply[:80]}", f"FPO का जवाब: {reply[:80]}")
    audit(db, actor, "message.replied", "fpo_message", m.id, {})
    db.commit()
    return m


ANN_KINDS = {"announcement", "meeting", "opportunity", "buyer_update", "advisory"}


def create_announcement(db: Session, actor: Actor, kind: str, title: str, body: str, title_hi: str = "", body_hi: str = "",
                        village: str | None = None, event_date: date | None = None, location: str = "",
                        crop_id: int | None = None) -> Announcement:
    if kind not in ANN_KINDS:
        raise ServiceError("Unknown announcement type")
    if len(title.strip()) < 3:
        raise ServiceError("Title is required")
    a = Announcement(kind=kind, title=title.strip(), title_hi=title_hi.strip(), body=body.strip(), body_hi=body_hi.strip(),
                     village=village or None, event_date=event_date, location=location, crop_id=crop_id,
                     created_at=utcnow(), is_demo=False)
    db.add(a)
    db.flush()
    q = select(Farmer).where(Farmer.active.is_(True))
    if village:
        q = q.where(Farmer.village == village)
    for f in db.scalars(q):
        notify(db, f.id, "announcement", a.title, a.title_hi or a.title)
    audit(db, actor, "announcement.created", "announcement", a.id, {"kind": kind, "village": village})
    db.commit()
    return a
