"""Farmer App extended API: farm records, reminders, harvests, schedules, receipts, market,
support, communication, inputs and machinery. All routes are scoped to the logged-in farmer."""
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai import agri_kb
from ..config import today
from ..db import get_db
from ..models import (CropIssue, CropRecord, Farmer, FarmPlot, FpoMessage, Harvest, InputOrder, InputProduct,
                      MachineryBooking, Reminder)
from ..security import Actor, require_farmer
from ..services import farmer_ops as ops
from .. import serializers as S

router = APIRouter(prefix="/api/farmer", tags=["farmer app"], dependencies=[Depends(require_farmer)])


# ------------------------------------------------------------------ serializers
def plot_d(p: FarmPlot) -> dict:
    return {"id": p.id, "name": p.name, "area_acres": p.area_acres, "irrigation": p.irrigation, "soil_type": p.soil_type}


def crop_rec_d(r: CropRecord) -> dict:
    return {"id": r.id, "crop_id": r.crop_id, "crop": r.crop.name_en, "crop_hi": r.crop.name_hi, "crop_code": r.crop.code,
            "plot_id": r.plot_id, "plot": r.plot.name if r.plot else None, "season": r.season, "year": r.year,
            "area_acres": r.area_acres, "sowing_date": r.sowing_date.isoformat() if r.sowing_date else None,
            "expected_harvest_date": r.expected_harvest_date.isoformat() if r.expected_harvest_date else None,
            "days_since_sowing": (today() - r.sowing_date).days if r.sowing_date else None,
            "days_to_harvest": (r.expected_harvest_date - today()).days if r.expected_harvest_date else None,
            "status": r.status, "notes": r.notes}


def reminder_d(r: Reminder) -> dict:
    return {"id": r.id, "kind": r.kind, "title": r.title, "due_date": r.due_date.isoformat(),
            "days_left": (r.due_date - today()).days, "crop_code": r.crop.code if r.crop else None,
            "crop": r.crop.name_en if r.crop else None, "crop_hi": r.crop.name_hi if r.crop else None,
            "done": r.done, "source": r.source}


def schedule_d(s) -> dict:
    return {"id": s.id, "village": s.village, "date": s.scheduled_date.isoformat(), "days_left": (s.scheduled_date - today()).days,
            "time_window": s.time_window, "location": s.location, "crops": s.crops, "vehicle": s.vehicle,
            "status": s.status, "notes": s.notes}


def harvest_d(h: Harvest) -> dict:
    return {"id": h.id, "code": h.code, "crop_id": h.crop_id, "crop": h.crop.name_en, "crop_hi": h.crop.name_hi,
            "crop_code": h.crop.code, "quantity_kg": h.quantity_kg, "harvest_date": h.harvest_date.isoformat(),
            "status": h.status, "needs_transport": h.needs_transport,
            "preferred_date": h.preferred_date.isoformat() if h.preferred_date else None,
            "schedule": schedule_d(h.schedule) if h.schedule else None, "source": h.source}


def announcement_d(a) -> dict:
    return {"id": a.id, "kind": a.kind, "title": a.title, "title_hi": a.title_hi, "body": a.body, "body_hi": a.body_hi,
            "crop_code": a.crop.code if a.crop else None, "event_date": a.event_date.isoformat() if a.event_date else None,
            "location": a.location, "created_at": a.created_at.isoformat(), "is_demo": a.is_demo}


def issue_d(i: CropIssue) -> dict:
    return {"id": i.id, "code": i.code, "crop_code": i.crop.code if i.crop else None,
            "crop": i.crop.name_en if i.crop else None, "crop_hi": i.crop.name_hi if i.crop else None,
            "description": i.description, "photo": i.photo, "status": i.status, "response": i.response,
            "responded_by": i.responded_by, "source": i.source, "created_at": i.created_at.isoformat()}


def message_d(m: FpoMessage) -> dict:
    return {"id": m.id, "subject": m.subject, "body": m.body, "status": m.status, "reply": m.reply,
            "replied_by": m.replied_by, "created_at": m.created_at.isoformat()}


def product_d(p: InputProduct) -> dict:
    return {"id": p.id, "name": p.name, "name_hi": p.name_hi, "category": p.category, "unit": p.unit,
            "price": p.price, "stock": p.stock, "in_stock": p.stock > 0, "description": p.description, "is_demo": p.is_demo}


def input_order_d(o: InputOrder) -> dict:
    return {"id": o.id, "code": o.code, "product": o.product.name, "product_hi": o.product.name_hi, "unit": o.product.unit,
            "category": o.product.category, "quantity": o.quantity, "amount": o.amount, "status": o.status,
            "note": o.note, "created_at": o.created_at.isoformat()}


def booking_d(b: MachineryBooking) -> dict:
    return {"id": b.id, "code": b.code, "equipment": b.equipment.name, "equipment_hi": b.equipment.name_hi,
            "booking_date": b.booking_date.isoformat(), "duration": b.duration, "rate_unit": b.equipment.rate_unit,
            "estimated_cost": b.estimated_cost, "status": b.status, "note": b.note, "created_at": b.created_at.isoformat()}


def _mine(db, model, actor, order):
    return db.scalars(select(model).where(model.farmer_id == actor.farmer_id).order_by(order))


# ------------------------------------------------------------------ profile & farm
class ProfileIn(BaseModel):
    name: str | None = Field(None, min_length=2)
    name_hi: str | None = None
    village: str | None = None
    land_acres: float | None = Field(None, ge=0, le=500)
    primary_crops: list[str] | None = None
    language: str | None = Field(None, pattern="^(en|hi|hinglish)$")


@router.post("/profile")
def update_profile(body: ProfileIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return S.farmer(ops.update_profile(db, actor, body.model_dump(exclude_none=True)))


@router.get("/farm")
def farm(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    plots = [plot_d(p) for p in _mine(db, FarmPlot, actor, FarmPlot.id)]
    crops = [crop_rec_d(r) for r in _mine(db, CropRecord, actor, CropRecord.sowing_date.desc())]
    return {"plots": plots, "crop_records": crops, "total_acres": round(sum(p["area_acres"] for p in plots), 2)}


class PlotIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    area_acres: float = Field(gt=0)
    irrigation: str = Field("rainfed", pattern="^(rainfed|borewell|canal|well)$")
    soil_type: str = ""


@router.post("/plots", status_code=201)
def add_plot(body: PlotIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return plot_d(ops.add_plot(db, actor, body.name, body.area_acres, body.irrigation, body.soil_type))


class CropRecordIn(BaseModel):
    crop_id: int
    season: str
    area_acres: float = Field(gt=0, le=500)
    plot_id: int | None = None
    sowing_date: date | None = None
    expected_harvest_date: date | None = None
    notes: str = ""


@router.post("/crop-records", status_code=201)
def add_crop_record(body: CropRecordIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return crop_rec_d(ops.add_crop_record(db, actor, body.crop_id, body.season, body.area_acres, body.plot_id,
                                          body.sowing_date, body.expected_harvest_date, body.notes))


@router.get("/history")
def history(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return ops.activity_history(db, actor)


# ------------------------------------------------------------------ reminders
@router.get("/reminders")
def reminders(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return [reminder_d(r) for r in _mine(db, Reminder, actor, Reminder.due_date)]


class ReminderIn(BaseModel):
    kind: str
    title: str = ""
    due_date: date
    crop_id: int | None = None


@router.post("/reminders", status_code=201)
def add_reminder(body: ReminderIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return reminder_d(ops.add_reminder(db, actor, body.kind, body.title, body.due_date, body.crop_id))


class DoneIn(BaseModel):
    done: bool = True


@router.post("/reminders/{rid}/done")
def reminder_done(rid: int, body: DoneIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return reminder_d(ops.set_reminder_done(db, actor, rid, body.done))


# ------------------------------------------------------------------ harvests & collection
@router.get("/harvests")
def harvests(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return [harvest_d(h) for h in _mine(db, Harvest, actor, Harvest.id.desc())]


class HarvestIn(BaseModel):
    crop_id: int
    quantity_kg: float = Field(gt=0)
    harvest_date: date | None = None
    crop_record_id: int | None = None
    request_pickup: bool = False
    preferred_date: date | None = None
    needs_transport: bool = True


@router.post("/harvests", status_code=201)
def add_harvest(body: HarvestIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    h = ops.register_harvest(db, actor, body.crop_id, body.quantity_kg, body.harvest_date, body.crop_record_id,
                             body.request_pickup, body.preferred_date, body.needs_transport)
    db.refresh(h)
    return harvest_d(h)


class PickupIn(BaseModel):
    preferred_date: date | None = None
    needs_transport: bool = True


@router.post("/harvests/{hid}/request-collection")
def pickup(hid: int, body: PickupIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return harvest_d(ops.request_collection(db, actor, hid, body.preferred_date, body.needs_transport))


@router.post("/harvests/{hid}/cancel-request")
def cancel_pickup(hid: int, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return harvest_d(ops.cancel_harvest_request(db, actor, hid))


@router.get("/schedules")
def schedules(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return [schedule_d(s) for s in ops.schedules_for(db, db.get(Farmer, actor.farmer_id).village)]


@router.get("/collections/{cid}/receipt")
def receipt(cid: int, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return ops.receipt(db, actor, cid)


@router.get("/transactions")
def transactions(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return ops.transactions(db, actor)


# ------------------------------------------------------------------ market & FPO updates
@router.get("/market")
def market(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    f = db.get(Farmer, actor.farmer_id)
    return {"prices": ops.market_summary(db),
            "opportunities": [announcement_d(a) for a in ops.announcements_for(db, f.village, ("opportunity", "buyer_update"))],
            "note": "Indicative demo prices (Rs/quintal). Not live mandi data."}


@router.get("/announcements")
def announcements(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    f = db.get(Farmer, actor.farmer_id)
    return [announcement_d(a) for a in ops.announcements_for(db, f.village)]


# ------------------------------------------------------------------ support
@router.get("/support")
def support(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    f = db.get(Farmer, actor.farmer_id)
    return {"advisories": [announcement_d(a) for a in ops.announcements_for(db, f.village, ("advisory",))],
            "issues": [issue_d(i) for i in _mine(db, CropIssue, actor, CropIssue.id.desc())],
            "topics": agri_kb.topic_list()}


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    language: str = "hinglish"


@router.post("/support/ask")
def ask(body: AskIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return agri_kb.answer(body.question, body.language)


class IssueIn(BaseModel):
    description: str = Field(min_length=3, max_length=1000)
    crop_id: int | None = None
    photo: str | None = None


@router.post("/issues", status_code=201)
def issue(body: IssueIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return issue_d(ops.report_issue(db, actor, body.description, body.crop_id, body.photo))


@router.get("/messages")
def messages(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return [message_d(m) for m in _mine(db, FpoMessage, actor, FpoMessage.id.desc())]


class MessageIn(BaseModel):
    subject: str = ""
    body: str = Field(min_length=2, max_length=1000)


@router.post("/messages", status_code=201)
def message(body: MessageIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return message_d(ops.send_message(db, actor, body.subject, body.body))


# ------------------------------------------------------------------ inputs & machinery
@router.get("/inputs")
def inputs(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return {"products": [product_d(p) for p in db.scalars(select(InputProduct).order_by(InputProduct.category, InputProduct.name))],
            "orders": [input_order_d(o) for o in _mine(db, InputOrder, actor, InputOrder.id.desc())]}


class InputOrderIn(BaseModel):
    product_id: int
    quantity: float = Field(gt=0)
    note: str = ""


@router.post("/input-orders", status_code=201)
def input_order(body: InputOrderIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return input_order_d(ops.order_input(db, actor, body.product_id, body.quantity, body.note))


@router.get("/machinery")
def machinery(on: date | None = None, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    d = on or today()
    return {"date": d.isoformat(), "equipment": ops.equipment_availability(db, d),
            "bookings": [booking_d(b) for b in _mine(db, MachineryBooking, actor, MachineryBooking.booking_date.desc())]}


class BookingIn(BaseModel):
    equipment_id: int
    booking_date: date
    duration: float = Field(1, gt=0)
    note: str = ""


@router.post("/machinery-bookings", status_code=201)
def book(body: BookingIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return booking_d(ops.book_machinery(db, actor, body.equipment_id, body.booking_date, body.duration, body.note))
