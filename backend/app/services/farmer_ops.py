"""Farmer-side operations: farm records, reminders, harvests & collection requests, support,
messages, input orders and machinery booking. Used by REST routes AND assistant tools."""
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import today
from ..models import (Announcement, Collection, CollectionSchedule, Crop, CropIssue, CropRecord, Equipment,
                      Farmer, FarmPlot, FpoMessage, Fpo, Harvest, InputOrder, InputProduct, MachineryBooking,
                      MarketPrice, Payment, Reminder, User)
from ..security import Actor
from .common import GRADE_RATE_FACTOR, ServiceError, audit, next_code, notify

REMINDER_KINDS = {"irrigation", "fertilizer", "spraying", "harvest", "sowing", "weeding", "collection", "meeting", "other"}
SEASONS = {"kharif", "rabi", "zaid"}


def _crop(db: Session, crop_id: int | None) -> Crop | None:
    if crop_id is None:
        return None
    c = db.get(Crop, crop_id)
    if not c:
        raise ServiceError("Crop not found", 404)
    return c


# ------------------------------------------------------------------ registration & profile
def register_farmer(db: Session, name: str, phone: str, village: str, land_acres: float, crops: list[str],
                    language: str, name_hi: str = "") -> User:
    if db.scalar(select(User).where(User.phone == phone)):
        raise ServiceError("This mobile number is already registered. Please log in.")
    known = {c.code for c in db.scalars(select(Crop))}
    bad = [c for c in crops if c not in known]
    if bad:
        raise ServiceError(f"Unknown crop(s): {', '.join(bad)}")
    fpo = db.scalar(select(Fpo))
    f = Farmer(code=next_code(db, Farmer, "F", 3), fpo_id=fpo.id, name=name.strip(), name_hi=name_hi.strip(),
               phone=phone, village=village.strip(), land_acres=land_acres, primary_crops=crops,
               language=language, joined_on=today(), is_demo=False)
    db.add(f)
    db.flush()
    u = User(role="farmer", name=f.name, phone=phone, farmer_id=f.id, fpo_id=fpo.id)
    db.add(u)
    db.flush()
    audit(db, Actor(u), "farmer.registered", "farmer", f.id, {"code": f.code, "village": f.village})
    notify(db, None, "farmer", f"New farmer registered: {f.name} ({f.village})", f"नया किसान जुड़ा: {f.name} ({f.village})")
    notify(db, f.id, "welcome", "Welcome to the FPO! Your member ID is " + f.code,
           "FPO में आपका स्वागत है! आपका सदस्य ID " + f.code + " है")
    db.commit()
    return u


def update_profile(db: Session, actor: Actor, fields: dict) -> Farmer:
    f = db.get(Farmer, actor.farmer_id)
    for k in ("name", "name_hi", "village", "land_acres", "primary_crops", "language"):
        if k in fields and fields[k] is not None:
            setattr(f, k, fields[k])
    if "name" in fields and fields["name"]:
        actor.user.name = fields["name"]
    audit(db, actor, "farmer.profile_updated", "farmer", f.id, {k: fields[k] for k in fields if k != "primary_crops"})
    db.commit()
    return f


# ------------------------------------------------------------------ plots & crop records
def add_plot(db: Session, actor: Actor, name: str, area_acres: float, irrigation: str, soil_type: str) -> FarmPlot:
    if area_acres <= 0 or area_acres > 200:
        raise ServiceError("Area must be between 0 and 200 acres")
    p = FarmPlot(farmer_id=actor.farmer_id, name=name.strip(), area_acres=area_acres, irrigation=irrigation,
                 soil_type=soil_type)
    db.add(p)
    db.flush()
    audit(db, actor, "plot.added", "plot", p.id, {"area": area_acres})
    db.commit()
    return p


def add_crop_record(db: Session, actor: Actor, crop_id: int, season: str, area_acres: float,
                    plot_id: int | None, sowing_date: date | None, expected_harvest_date: date | None,
                    notes: str = "") -> CropRecord:
    _crop(db, crop_id)
    if season not in SEASONS:
        raise ServiceError("Season must be kharif, rabi or zaid")
    if plot_id:
        plot = db.get(FarmPlot, plot_id)
        if not plot or plot.farmer_id != actor.farmer_id:
            raise ServiceError("Plot not found", 404)
    if sowing_date and expected_harvest_date and expected_harvest_date < sowing_date:
        raise ServiceError("Harvest date cannot be before sowing date")
    r = CropRecord(farmer_id=actor.farmer_id, plot_id=plot_id, crop_id=crop_id, season=season,
                   year=(sowing_date or today()).year, area_acres=area_acres, sowing_date=sowing_date,
                   expected_harvest_date=expected_harvest_date, notes=notes)
    db.add(r)
    db.flush()
    audit(db, actor, "crop_record.added", "crop_record", r.id, {"crop_id": crop_id, "season": season})
    db.commit()
    return r


# ------------------------------------------------------------------ reminders
def add_reminder(db: Session, actor: Actor, kind: str, title: str, due_date: date, crop_id: int | None = None,
                 source: str = "form", via: str = "ui") -> Reminder:
    if kind not in REMINDER_KINDS:
        raise ServiceError("Unknown reminder type")
    if due_date < today():
        raise ServiceError("Reminder date cannot be in the past")
    _crop(db, crop_id)
    r = Reminder(farmer_id=actor.farmer_id, kind=kind, title=title.strip() or kind.title(), due_date=due_date,
                 crop_id=crop_id, source=source)
    db.add(r)
    db.flush()
    audit(db, actor, "reminder.added", "reminder", r.id, {"kind": kind, "due": due_date.isoformat()}, via=via)
    db.commit()
    return r


def set_reminder_done(db: Session, actor: Actor, reminder_id: int, done: bool) -> Reminder:
    r = db.get(Reminder, reminder_id)
    if not r or r.farmer_id != actor.farmer_id:
        raise ServiceError("Reminder not found", 404)
    r.done = done
    db.commit()
    return r


# ------------------------------------------------------------------ harvests & collection requests
def register_harvest(db: Session, actor: Actor, crop_id: int, quantity_kg: float, harvest_date: date | None = None,
                     crop_record_id: int | None = None, request_pickup: bool = False,
                     preferred_date: date | None = None, needs_transport: bool = True, source: str = "form",
                     raw_command: str | None = None, via: str = "ui") -> Harvest:
    crop = _crop(db, crop_id)
    if quantity_kg <= 0 or quantity_kg > 100000:
        raise ServiceError("Quantity must be between 0 and 100,000 kg")
    d = harvest_date or today()
    if d > today():
        raise ServiceError("Harvest date cannot be in the future")
    if crop_record_id:
        rec = db.get(CropRecord, crop_record_id)
        if not rec or rec.farmer_id != actor.farmer_id:
            raise ServiceError("Crop record not found", 404)
        rec.status = "harvested"
    h = Harvest(code=next_code(db, Harvest, "HRV"), farmer_id=actor.farmer_id, crop_id=crop.id,
                crop_record_id=crop_record_id, quantity_kg=round(quantity_kg, 2), harvest_date=d, source=source,
                raw_command=raw_command)
    db.add(h)
    db.flush()
    audit(db, actor, "harvest.registered", "harvest", h.id, {"crop": crop.code, "qty_kg": quantity_kg}, via=via)
    notify(db, None, "harvest", f"{actor.name} has {quantity_kg:g} kg {crop.name_en} available ({h.code})",
           f"{actor.name} के पास {quantity_kg:g} किलो {crop.name_hi} उपलब्ध ({h.code})")
    db.commit()
    if request_pickup:
        request_collection(db, actor, h.id, preferred_date, needs_transport, via=via)
    return h


def request_collection(db: Session, actor: Actor, harvest_id: int, preferred_date: date | None = None,
                       needs_transport: bool = True, via: str = "ui") -> Harvest:
    h = db.get(Harvest, harvest_id)
    if not h or h.farmer_id != actor.farmer_id:
        raise ServiceError("Harvest record not found", 404)
    if h.status != "available":
        raise ServiceError(f"Collection already {h.status.replace('_', ' ')} for {h.code}")
    pref = preferred_date or (today() + timedelta(days=1))
    if pref < today():
        raise ServiceError("Preferred pickup date cannot be in the past")
    h.preferred_date = pref
    h.needs_transport = needs_transport
    farmer = db.get(Farmer, actor.farmer_id)
    sched = db.scalar(select(CollectionSchedule).where(
        CollectionSchedule.village == farmer.village, CollectionSchedule.status == "planned",
        CollectionSchedule.scheduled_date >= pref).order_by(CollectionSchedule.scheduled_date))
    if sched and (sched.scheduled_date - pref).days <= 3:
        h.status = "scheduled"
        h.schedule_id = sched.id
        msg_en = f"{h.code}: pickup scheduled on {sched.scheduled_date:%d %b}, {sched.time_window} at {sched.location}"
        msg_hi = f"{h.code}: {sched.scheduled_date:%d %b} को {sched.time_window}, {sched.location} पर उठाई जाएगी"
    else:
        h.status = "collection_requested"
        msg_en = f"{h.code}: collection request sent to FPO for {pref:%d %b}. You will be told the pickup time."
        msg_hi = f"{h.code}: {pref:%d %b} के लिए FPO को अनुरोध भेजा। समय की सूचना मिलेगी।"
    audit(db, actor, "harvest.collection_requested", "harvest", h.id,
          {"preferred": pref.isoformat(), "schedule_id": h.schedule_id, "transport": needs_transport}, via=via)
    notify(db, h.farmer_id, "collection", msg_en, msg_hi)
    notify(db, None, "collection", f"Pickup requested: {farmer.name}, {h.quantity_kg:g} kg {h.crop.name_en}, {farmer.village}",
           f"उठाने का अनुरोध: {farmer.name}, {h.quantity_kg:g} किलो {h.crop.name_hi}, {farmer.village}")
    db.commit()
    return h


def cancel_harvest_request(db: Session, actor: Actor, harvest_id: int) -> Harvest:
    h = db.get(Harvest, harvest_id)
    if not h or h.farmer_id != actor.farmer_id:
        raise ServiceError("Harvest record not found", 404)
    if h.status not in ("collection_requested", "scheduled"):
        raise ServiceError("There is no open collection request to cancel")
    h.status, h.schedule_id, h.preferred_date = "available", None, None
    audit(db, actor, "harvest.request_cancelled", "harvest", h.id, {})
    db.commit()
    return h


def schedules_for(db: Session, village: str, days: int = 14) -> list[CollectionSchedule]:
    return list(db.scalars(select(CollectionSchedule).where(
        CollectionSchedule.village == village, CollectionSchedule.status == "planned",
        CollectionSchedule.scheduled_date >= today(),
        CollectionSchedule.scheduled_date <= today() + timedelta(days=days)).order_by(CollectionSchedule.scheduled_date)))


# ------------------------------------------------------------------ receipts & transactions
def receipt(db: Session, actor: Actor, collection_id: int) -> dict:
    c = db.get(Collection, collection_id)
    if not c or c.farmer_id != actor.farmer_id:
        raise ServiceError("Receipt not found", 404)
    if not c.inspection:
        raise ServiceError("Receipt is available after weighment")
    i = c.inspection
    pay = db.scalar(select(Payment).where(Payment.collection_id == c.id))
    fpo = db.get(Fpo, c.farmer.fpo_id)
    return {
        "receipt_no": f"RCPT-{c.code}", "fpo": {"name": fpo.name, "district": fpo.district, "state": fpo.state},
        "farmer": {"name": c.farmer.name, "name_hi": c.farmer.name_hi, "code": c.farmer.code,
                   "village": c.farmer.village, "phone": c.farmer.phone},
        "collection": {"code": c.code, "date": c.collection_date.isoformat(), "crop": c.crop.name_en,
                       "crop_hi": c.crop.name_hi, "crop_code": c.crop.code, "declared_kg": c.declared_qty_kg,
                       "status": c.status},
        "weighment": {"weighed_kg": i.weighed_qty_kg, "moisture_pct": i.moisture_pct,
                      "foreign_matter_pct": i.foreign_matter_pct, "grade": i.grade, "rate_per_kg": i.rate_per_kg,
                      "gross_amount": round(i.weighed_qty_kg * i.rate_per_kg, 2), "inspected_by": i.inspected_by,
                      "inspected_at": i.inspected_at.isoformat(), "remarks": i.remarks},
        "payment": {"code": pay.code, "status": pay.status, "amount": pay.amount, "reference": pay.reference,
                    "paid_at": pay.paid_at.isoformat() if pay.paid_at else None} if pay else None,
        "is_demo": c.is_demo or c.farmer.is_demo,
    }


def transactions(db: Session, actor: Actor) -> dict:
    """Produce-sale history: every accepted collection with its payment."""
    rows = []
    for c in db.scalars(select(Collection).where(Collection.farmer_id == actor.farmer_id,
                                                 Collection.status == "accepted").order_by(Collection.collection_date.desc())):
        pay = db.scalar(select(Payment).where(Payment.collection_id == c.id))
        rows.append({"collection_id": c.id, "collection_code": c.code, "date": c.collection_date.isoformat(),
                     "crop": c.crop.name_en, "crop_hi": c.crop.name_hi, "crop_code": c.crop.code,
                     "quantity_kg": c.inspection.weighed_qty_kg, "grade": c.inspection.grade,
                     "rate_per_kg": c.inspection.rate_per_kg, "amount": pay.amount if pay else 0,
                     "payment_status": pay.status if pay else None, "reference": pay.reference if pay else None})
    by_crop = defaultdict(lambda: {"kg": 0.0, "amount": 0.0})
    for r in rows:
        by_crop[r["crop_code"]]["kg"] += r["quantity_kg"]
        by_crop[r["crop_code"]]["amount"] += r["amount"]
    return {"transactions": rows, "total_kg": round(sum(r["quantity_kg"] for r in rows), 2),
            "total_amount": round(sum(r["amount"] for r in rows), 2),
            "by_crop": [{"crop_code": k, "kg": round(v["kg"], 2), "amount": round(v["amount"], 2)} for k, v in by_crop.items()]}


# ------------------------------------------------------------------ market
def market_summary(db: Session, crop_id: int | None = None) -> list[dict]:
    out = []
    crops = [db.get(Crop, crop_id)] if crop_id else list(db.scalars(select(Crop).order_by(Crop.name_en)))
    for c in crops:
        prices = list(db.scalars(select(MarketPrice).where(MarketPrice.crop_id == c.id).order_by(MarketPrice.price_date)))
        if not prices:
            continue
        latest_day = prices[-1].price_date
        latest = [p for p in prices if p.price_date == latest_day]
        trend = defaultdict(list)
        for p in prices:
            trend[p.price_date].append(p.modal_price)
        series = [{"date": d.isoformat(), "modal": round(sum(v) / len(v))} for d, v in sorted(trend.items())]
        change = series[-1]["modal"] - series[0]["modal"] if len(series) > 1 else 0
        out.append({
            "crop_id": c.id, "crop_code": c.code, "crop": c.name_en, "crop_hi": c.name_hi,
            "date": latest_day.isoformat(), "change_7d": change, "trend": series,
            "markets": [{"market": p.market, "min": p.min_price, "max": p.max_price, "modal": p.modal_price} for p in latest],
            "fpo_rates": {g: round(c.base_rate_per_kg * f * 100) for g, f in GRADE_RATE_FACTOR.items()},  # Rs/quintal
            "is_demo": all(p.is_demo for p in latest),
        })
    return out


def announcements_for(db: Session, village: str, kinds: tuple[str, ...] | None = None) -> list[Announcement]:
    q = select(Announcement).where((Announcement.village.is_(None)) | (Announcement.village == village))
    if kinds:
        q = q.where(Announcement.kind.in_(kinds))
    return list(db.scalars(q.order_by(Announcement.created_at.desc(), Announcement.id.desc())))


# ------------------------------------------------------------------ support & communication
def report_issue(db: Session, actor: Actor, description: str, crop_id: int | None = None, photo: str | None = None,
                 source: str = "form", via: str = "ui") -> CropIssue:
    if len(description.strip()) < 3:
        raise ServiceError("Please describe the problem")
    if photo and (not photo.startswith("data:image/") or len(photo) > 1_500_000):
        raise ServiceError("Photo must be an image under ~1 MB")
    _crop(db, crop_id)
    i = CropIssue(code=next_code(db, CropIssue, "ISS"), farmer_id=actor.farmer_id, crop_id=crop_id,
                  description=description.strip(), photo=photo, source=source)
    db.add(i)
    db.flush()
    audit(db, actor, "issue.reported", "crop_issue", i.id, {"crop_id": crop_id, "photo": bool(photo)}, via=via)
    notify(db, None, "issue", f"Crop problem reported by {actor.name}: {description[:80]}",
           f"{actor.name} ने फसल समस्या बताई: {description[:80]}")
    db.commit()
    return i


def send_message(db: Session, actor: Actor, subject: str, body: str, source: str = "form", via: str = "ui") -> FpoMessage:
    if len(body.strip()) < 2:
        raise ServiceError("Message is empty")
    m = FpoMessage(farmer_id=actor.farmer_id, subject=(subject or "Message").strip()[:120], body=body.strip(), source=source)
    db.add(m)
    db.flush()
    audit(db, actor, "message.sent", "fpo_message", m.id, {"subject": m.subject}, via=via)
    notify(db, None, "message", f"Message from {actor.name}: {m.subject}", f"{actor.name} का संदेश: {m.subject}")
    db.commit()
    return m


# ------------------------------------------------------------------ inputs & machinery
def order_input(db: Session, actor: Actor, product_id: int, quantity: float, note: str = "",
                source: str = "form", via: str = "ui") -> InputOrder:
    p = db.get(InputProduct, product_id)
    if not p:
        raise ServiceError("Product not found", 404)
    if quantity <= 0 or quantity > 1000:
        raise ServiceError("Quantity must be between 0 and 1000")
    if quantity > p.stock:
        raise ServiceError(f"Only {p.stock:g} {p.unit} of {p.name} in stock")
    o = InputOrder(code=next_code(db, InputOrder, "INP"), farmer_id=actor.farmer_id, product_id=p.id,
                   quantity=quantity, amount=round(quantity * p.price, 2), note=note, source=source)
    db.add(o)
    db.flush()
    audit(db, actor, "input.requested", "input_order", o.id, {"product": p.name, "qty": quantity}, via=via)
    notify(db, None, "input", f"Input request {o.code}: {actor.name}, {quantity:g} {p.unit} {p.name}",
           f"इनपुट अनुरोध {o.code}: {actor.name}, {quantity:g} {p.unit} {p.name_hi}")
    db.commit()
    return o


def equipment_availability(db: Session, on: date) -> list[dict]:
    booked = dict(db.execute(select(MachineryBooking.equipment_id, func.count(MachineryBooking.id)).where(
        MachineryBooking.booking_date == on, MachineryBooking.status.in_(("requested", "confirmed"))
    ).group_by(MachineryBooking.equipment_id)).all())
    out = []
    for e in db.scalars(select(Equipment).order_by(Equipment.name)):
        free = max(0, e.units - booked.get(e.id, 0))
        out.append({"id": e.id, "name": e.name, "name_hi": e.name_hi, "rate": e.rate, "rate_unit": e.rate_unit,
                    "units": e.units, "free_units": free, "available": free > 0, "description": e.description,
                    "date": on.isoformat(), "is_demo": e.is_demo})
    return out


def book_machinery(db: Session, actor: Actor, equipment_id: int, booking_date: date, duration: float = 1,
                   note: str = "", source: str = "form", via: str = "ui") -> MachineryBooking:
    e = db.get(Equipment, equipment_id)
    if not e:
        raise ServiceError("Equipment not found", 404)
    if booking_date < today():
        raise ServiceError("Booking date cannot be in the past")
    if duration <= 0 or duration > 30:
        raise ServiceError("Duration must be between 0 and 30")
    avail = next(a for a in equipment_availability(db, booking_date) if a["id"] == e.id)
    if not avail["available"]:
        raise ServiceError(f"{e.name} is fully booked on {booking_date:%d %b}. Please choose another date.")
    b = MachineryBooking(code=next_code(db, MachineryBooking, "MCH"), farmer_id=actor.farmer_id, equipment_id=e.id,
                         booking_date=booking_date, duration=duration, estimated_cost=round(duration * e.rate, 2),
                         note=note, source=source)
    db.add(b)
    db.flush()
    audit(db, actor, "machinery.requested", "machinery_booking", b.id,
          {"equipment": e.name, "date": booking_date.isoformat()}, via=via)
    notify(db, None, "machinery", f"Machinery request {b.code}: {actor.name}, {e.name} on {booking_date:%d %b}",
           f"मशीन अनुरोध {b.code}: {actor.name}, {e.name_hi}, {booking_date:%d %b}")
    db.commit()
    return b


def activity_history(db: Session, actor: Actor, limit: int = 40) -> list[dict]:
    """One timeline across diary, harvests, collections, payments, requests and reports."""
    from ..models import DiaryEntry
    fid, ev = actor.farmer_id, []
    for e in db.scalars(select(DiaryEntry).where(DiaryEntry.farmer_id == fid)):
        ev.append({"date": e.entry_date.isoformat(), "type": "diary", "key": e.activity, "crop_code": e.crop.code if e.crop else None, "text": e.note})
    for h in db.scalars(select(Harvest).where(Harvest.farmer_id == fid)):
        ev.append({"date": h.harvest_date.isoformat(), "type": "harvest", "key": h.status, "crop_code": h.crop.code, "qty": h.quantity_kg, "ref": h.code})
    for c in db.scalars(select(Collection).where(Collection.farmer_id == fid)):
        ev.append({"date": c.collection_date.isoformat(), "type": "collection", "key": c.status, "crop_code": c.crop.code, "qty": c.declared_qty_kg, "ref": c.code})
    for p in db.scalars(select(Payment).where(Payment.farmer_id == fid, Payment.paid_at.is_not(None))):
        ev.append({"date": p.paid_at.date().isoformat(), "type": "payment", "key": "paid", "amount": p.amount, "ref": p.code})
    for o in db.scalars(select(InputOrder).where(InputOrder.farmer_id == fid)):
        ev.append({"date": o.created_at.date().isoformat(), "type": "input", "key": o.status, "text": o.product.name, "ref": o.code})
    for b in db.scalars(select(MachineryBooking).where(MachineryBooking.farmer_id == fid)):
        ev.append({"date": b.booking_date.isoformat(), "type": "machinery", "key": b.status, "text": b.equipment.name, "ref": b.code})
    for i in db.scalars(select(CropIssue).where(CropIssue.farmer_id == fid)):
        ev.append({"date": i.created_at.date().isoformat(), "type": "issue", "key": i.status, "crop_code": i.crop.code if i.crop else None, "text": i.description, "ref": i.code})
    ev.sort(key=lambda x: x["date"], reverse=True)
    return ev[:limit]
