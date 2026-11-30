"""Manager API for farmer-originated requests (pickups, schedules, inputs, machinery, issues, messages, announcements)."""
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import serializers as S
from ..config import today
from ..db import get_db
from ..models import (Announcement, CollectionSchedule, CropIssue, Equipment, Farmer, FpoMessage, Harvest, InputOrder,
                      InputProduct, MachineryBooking)
from ..security import Actor, require_manager
from ..services import fpo_ops as ops
from .farmer_services import announcement_d, booking_d, harvest_d, input_order_d, issue_d, message_d, product_d, schedule_d

router = APIRouter(prefix="/api", tags=["fpo manager app"], dependencies=[Depends(require_manager)])


def _farmer_bits(f: Farmer) -> dict:
    return {"farmer_id": f.id, "farmer_name": f.name, "farmer_code": f.code, "village": f.village, "phone": f.phone}


@router.get("/requests/summary")
def summary(db: Session = Depends(get_db)):
    count = lambda m, col, val: db.query(m).filter(col == val).count()  # noqa: E731
    return {
        "pickups_requested": count(Harvest, Harvest.status, "collection_requested"),
        "pickups_scheduled": count(Harvest, Harvest.status, "scheduled"),
        "inputs_requested": count(InputOrder, InputOrder.status, "requested"),
        "bookings_requested": count(MachineryBooking, MachineryBooking.status, "requested"),
        "issues_open": count(CropIssue, CropIssue.status, "open"),
        "messages_open": count(FpoMessage, FpoMessage.status, "open"),
    }


# ------------------------------------------------------------------ harvests / pickups / schedules
@router.get("/harvests")
def harvests(status: str = "", db: Session = Depends(get_db)):
    q = select(Harvest).order_by(Harvest.id.desc())
    if status:
        q = q.where(Harvest.status.in_(status.split(",")))
    return [{**harvest_d(h), **_farmer_bits(h.farmer)} for h in db.scalars(q)]


class AssignIn(BaseModel):
    schedule_id: int


@router.post("/harvests/{hid}/schedule")
def assign(hid: int, body: AssignIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    h = ops.assign_schedule(db, actor, hid, body.schedule_id)
    return {**harvest_d(h), **_farmer_bits(h.farmer)}


@router.post("/harvests/{hid}/receive")
def receive(hid: int, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    return S.collection(ops.receive_harvest(db, actor, hid))


@router.get("/schedules")
def schedules(db: Session = Depends(get_db)):
    q = select(CollectionSchedule).where(CollectionSchedule.scheduled_date >= today()).order_by(CollectionSchedule.scheduled_date)
    out = []
    for s in db.scalars(q):
        hs = list(db.scalars(select(Harvest).where(Harvest.schedule_id == s.id)))
        out.append({**schedule_d(s), "pickups": len(hs), "pickup_kg": round(sum(h.quantity_kg for h in hs), 2)})
    return out


class ScheduleIn(BaseModel):
    village: str
    scheduled_date: date
    time_window: str = "8:00-11:00 AM"
    location: str
    crops: list[str] = []
    vehicle: str = ""
    notes: str = ""


@router.post("/schedules", status_code=201)
def create_schedule(body: ScheduleIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    s = ops.create_schedule(db, actor, body.village, body.scheduled_date, body.time_window, body.location, body.crops,
                            body.vehicle, body.notes)
    return schedule_d(s)


# ------------------------------------------------------------------ input orders & machinery
@router.get("/input-orders")
def input_orders(db: Session = Depends(get_db)):
    return {"orders": [{**input_order_d(o), **_farmer_bits(o.farmer)} for o in db.scalars(select(InputOrder).order_by(InputOrder.id.desc()))],
            "products": [product_d(p) for p in db.scalars(select(InputProduct).order_by(InputProduct.category))]}


class StatusIn(BaseModel):
    status: str
    note: str = ""


@router.post("/input-orders/{oid}/status")
def input_status(oid: int, body: StatusIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    o = ops.set_input_order_status(db, actor, oid, body.status, body.note)
    return {**input_order_d(o), **_farmer_bits(o.farmer)}


@router.get("/machinery-bookings")
def bookings(db: Session = Depends(get_db)):
    return {"bookings": [{**booking_d(b), **_farmer_bits(b.farmer)} for b in db.scalars(select(MachineryBooking).order_by(MachineryBooking.booking_date.desc()))],
            "equipment": [{"id": e.id, "name": e.name, "units": e.units, "rate": e.rate, "rate_unit": e.rate_unit} for e in db.scalars(select(Equipment))]}


@router.post("/machinery-bookings/{bid}/status")
def booking_status(bid: int, body: StatusIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    b = ops.set_booking_status(db, actor, bid, body.status, body.note)
    return {**booking_d(b), **_farmer_bits(b.farmer)}


# ------------------------------------------------------------------ issues, messages, announcements
@router.get("/issues")
def issues(db: Session = Depends(get_db)):
    return [{**issue_d(i), **_farmer_bits(i.farmer)} for i in db.scalars(select(CropIssue).order_by(CropIssue.id.desc()))]


class TextIn(BaseModel):
    text: str = Field(min_length=2, max_length=2000)


@router.post("/issues/{iid}/respond")
def respond(iid: int, body: TextIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    i = ops.respond_issue(db, actor, iid, body.text)
    return {**issue_d(i), **_farmer_bits(i.farmer)}


@router.get("/messages")
def messages(db: Session = Depends(get_db)):
    return [{**message_d(m), **_farmer_bits(m.farmer)} for m in db.scalars(select(FpoMessage).order_by(FpoMessage.id.desc()))]


@router.post("/messages/{mid}/reply")
def reply(mid: int, body: TextIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    m = ops.reply_message(db, actor, mid, body.text)
    return {**message_d(m), **_farmer_bits(m.farmer)}


@router.get("/announcements")
def announcements(db: Session = Depends(get_db)):
    return [{**announcement_d(a), "village": a.village} for a in db.scalars(select(Announcement).order_by(Announcement.id.desc()))]


class AnnouncementIn(BaseModel):
    kind: str
    title: str
    title_hi: str = ""
    body: str = ""
    body_hi: str = ""
    village: str | None = None
    event_date: date | None = None
    location: str = ""
    crop_id: int | None = None


@router.post("/announcements", status_code=201)
def create_announcement(body: AnnouncementIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    a = ops.create_announcement(db, actor, **body.model_dump())
    return {**announcement_d(a), "village": a.village}
