"""Farmer App API. Every query is scoped to the logged-in farmer on the server."""
from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import serializers as S
from ..db import get_db
from ..models import Collection, DiaryEntry, Notification, Payment
from ..security import Actor, require_farmer
from ..services import collections as col_svc
from ..services import diary as diary_svc

router = APIRouter(prefix="/api/farmer", tags=["farmer app"])


@router.get("/me")
def me(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    fid = actor.farmer_id
    cols = list(db.scalars(select(Collection).where(Collection.farmer_id == fid)))
    pays = list(db.scalars(select(Payment).where(Payment.farmer_id == fid)))
    unread = len(list(db.scalars(select(Notification.id).where(
        Notification.farmer_id == fid, Notification.read.is_(False)))))
    return {
        "farmer": S.farmer(actor.user.farmer),
        "stats": {
            "collections": len(cols),
            "season_kg": round(sum((c.inspection.weighed_qty_kg if c.status == "accepted" and c.inspection
                                    else 0) for c in cols), 2),
            "awaiting_weighment": sum(1 for c in cols if c.status == "submitted"),
            "paid_amount": round(sum(p.amount for p in pays if p.status == "paid"), 2),
            "pending_amount": round(sum(p.amount for p in pays if p.status in ("pending", "approved")), 2),
            "unread_notifications": unread,
        },
    }


@router.get("/collections")
def my_collections(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    q = (select(Collection).where(Collection.farmer_id == actor.farmer_id)
         .order_by(Collection.collection_date.desc(), Collection.id.desc()))
    return [S.collection(c) for c in db.scalars(q)]


class CollectionIn(BaseModel):
    crop_id: int
    quantity_kg: float = Field(gt=0)
    collection_date: date | None = None
    notes: str = ""


@router.post("/collections", status_code=201)
def submit_collection(body: CollectionIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    c = col_svc.create_collection(db, actor, actor.farmer_id, body.crop_id, body.quantity_kg,
                                  body.collection_date, source="form", notes=body.notes)
    return S.collection(c)


@router.get("/payments")
def my_payments(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    q = select(Payment).where(Payment.farmer_id == actor.farmer_id).order_by(Payment.id.desc())
    return [S.payment(p) for p in db.scalars(q)]


@router.get("/diary")
def my_diary(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    q = (select(DiaryEntry).where(DiaryEntry.farmer_id == actor.farmer_id)
         .order_by(DiaryEntry.entry_date.desc(), DiaryEntry.id.desc()))
    return [S.diary(e) for e in db.scalars(q)]


class DiaryIn(BaseModel):
    activity: str
    crop_id: int | None = None
    note: str = ""
    entry_date: date | None = None


@router.post("/diary", status_code=201)
def add_diary(body: DiaryIn, actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    return S.diary(diary_svc.create_diary_entry(db, actor, body.activity, body.crop_id, body.note,
                                                body.entry_date))


@router.get("/notifications")
def my_notifications(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    q = (select(Notification).where(Notification.farmer_id == actor.farmer_id)
         .order_by(Notification.id.desc()).limit(50))
    return [S.notification(n) for n in db.scalars(q)]


@router.post("/notifications/read-all")
def read_all(actor: Actor = Depends(require_farmer), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.farmer_id == actor.farmer_id,
                                                   Notification.read.is_(False))):
        n.read = True
    db.commit()
    return {"ok": True}
