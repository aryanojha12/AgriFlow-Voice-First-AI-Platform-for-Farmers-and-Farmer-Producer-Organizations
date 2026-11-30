"""FPO Manager App API (manager/staff roles)."""
from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import serializers as S
from ..config import today
from ..db import get_db
from ..models import (AuditLog, Buyer, BuyerOrder, Collection, Crop, DispatchProposal, Farmer, InventoryItem,
                      Notification, Payment, StockMovement, User, Vehicle)
from ..security import Actor, require_manager
from ..services import collections as col_svc
from ..services import dispatch as dsp_svc
from ..services import payments as pay_svc
from ..services.common import ServiceError, audit, next_code
from ..services.inventory import held_by_proposals
from ..services.matching import match_orders, order_remaining
from ..services.reports import daily_report

router = APIRouter(prefix="/api", tags=["fpo manager app"], dependencies=[Depends(require_manager)])


# ---------------------------------------------------------------- dashboard
@router.get("/dashboard/overview")
def overview(db: Session = Depends(get_db)):
    d = today()
    cols = list(db.scalars(select(Collection).where(Collection.collection_date >= d - timedelta(days=13))))
    today_cols = [c for c in cols if c.collection_date == d and c.status != "rejected"]
    trend = defaultdict(float)
    for c in cols:
        if c.status != "rejected":
            trend[c.collection_date] += c.declared_qty_kg
    inv = list(db.scalars(select(InventoryItem)))
    by_crop = defaultdict(lambda: {"A": 0.0, "B": 0.0, "C": 0.0})
    for i in inv:
        by_crop[i.crop.name_en][i.grade] += i.quantity_kg
    open_orders = list(db.scalars(select(BuyerOrder).where(BuyerOrder.status.in_(("pending", "partially_allocated")))))
    pend_pay = list(db.scalars(select(Payment).where(Payment.status.in_(("pending", "approved")))))
    crop_mix = defaultdict(float)
    for c in cols:
        if c.status != "rejected":
            crop_mix[c.crop.name_en] += c.declared_qty_kg
    recent = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(12))
    return {
        "date": d.isoformat(),
        "kpis": {
            "today_collections": len(today_cols),
            "today_kg": round(sum(c.declared_qty_kg for c in today_cols), 2),
            "awaiting_weighment": db.query(Collection).filter(Collection.status == "submitted").count(),
            "awaiting_acceptance": db.query(Collection).filter(Collection.status == "inspected").count(),
            "inventory_kg": round(sum(i.quantity_kg for i in inv), 2),
            "open_orders": len(open_orders),
            "open_order_kg": round(sum(order_remaining(db, o) for o in open_orders), 2),
            "dispatch_awaiting_approval": db.query(DispatchProposal).filter(DispatchProposal.status == "proposed").count(),
            "payments_pending_count": len(pend_pay),
            "payments_pending_amount": round(sum(p.amount for p in pend_pay), 2),
            "active_farmers": db.query(Farmer).filter(Farmer.active.is_(True)).count(),
            "vehicles_available": db.query(Vehicle).filter(Vehicle.status == "available").count(),
        },
        "collection_trend": [{"date": (d - timedelta(days=k)).isoformat(),
                              "kg": round(trend.get(d - timedelta(days=k), 0.0), 2)} for k in range(13, -1, -1)],
        "inventory_by_crop": [{"crop": k, **{g: round(v, 2) for g, v in grades.items()}}
                              for k, grades in sorted(by_crop.items())],
        "crop_mix_14d": [{"crop": k, "kg": round(v, 2)} for k, v in sorted(crop_mix.items(), key=lambda x: -x[1])],
        "recent_activity": [{"id": a.id, "actor": a.actor, "role": a.actor_role, "via": a.via, "action": a.action,
                             "entity": a.entity, "entity_id": a.entity_id, "details": a.details,
                             "created_at": a.created_at.isoformat()} for a in recent],
    }


@router.get("/notifications")
def staff_notifications(db: Session = Depends(get_db)):
    q = select(Notification).where(Notification.farmer_id.is_(None)).order_by(Notification.id.desc()).limit(30)
    return [S.notification(n) for n in db.scalars(q)]


@router.post("/notifications/read-all")
def staff_read_all(db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.farmer_id.is_(None), Notification.read.is_(False))):
        n.read = True
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- farmers
@router.get("/farmers")
def list_farmers(q: str = "", village: str = "", db: Session = Depends(get_db)):
    stmt = select(Farmer).order_by(Farmer.code)
    if q:
        stmt = stmt.where(or_(Farmer.name.ilike(f"%{q}%"), Farmer.code.ilike(f"%{q}%"), Farmer.phone.ilike(f"%{q}%")))
    if village:
        stmt = stmt.where(Farmer.village == village)
    out = []
    for f in db.scalars(stmt):
        cols = list(db.scalars(select(Collection).where(Collection.farmer_id == f.id)))
        pays = list(db.scalars(select(Payment).where(Payment.farmer_id == f.id)))
        out.append({**S.farmer(f),
                    "total_collections": len(cols),
                    "accepted_kg": round(sum(c.inspection.weighed_qty_kg for c in cols
                                             if c.status == "accepted" and c.inspection), 2),
                    "last_collection": max((c.collection_date for c in cols), default=None),
                    "pending_amount": round(sum(p.amount for p in pays if p.status != "paid"), 2)})
    return out


class FarmerIn(BaseModel):
    name: str = Field(min_length=2)
    name_hi: str = ""
    phone: str = Field(pattern=r"^[6-9]\d{9}$")
    village: str
    land_acres: float = Field(ge=0, le=500)
    primary_crops: list[str] = []
    language: str = "hi"


@router.post("/farmers", status_code=201)
def create_farmer(body: FarmerIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    if db.scalar(select(Farmer).where(Farmer.phone == body.phone)):
        raise ServiceError("A farmer with this phone number already exists")
    f = Farmer(code=next_code(db, Farmer, "F", 3), fpo_id=actor.user.fpo_id, name=body.name, name_hi=body.name_hi,
               phone=body.phone, village=body.village, land_acres=body.land_acres,
               primary_crops=body.primary_crops, language=body.language, joined_on=today(), is_demo=False,
               bank_account_masked="")
    db.add(f)
    db.flush()
    db.add(User(role="farmer", name=f.name, phone=f.phone, farmer_id=f.id, fpo_id=f.fpo_id))
    audit(db, actor, "farmer.created", "farmer", f.id, {"code": f.code})
    db.commit()
    return S.farmer(f)


@router.get("/farmers/{farmer_id}")
def farmer_detail(farmer_id: int, db: Session = Depends(get_db)):
    f = db.get(Farmer, farmer_id)
    if not f:
        raise ServiceError("Farmer not found", 404)
    cols = db.scalars(select(Collection).where(Collection.farmer_id == f.id).order_by(Collection.id.desc()))
    pays = db.scalars(select(Payment).where(Payment.farmer_id == f.id).order_by(Payment.id.desc()))
    return {"farmer": S.farmer(f), "collections": [S.collection(c) for c in cols],
            "payments": [S.payment(p) for p in pays]}


# ---------------------------------------------------------------- collections & quality
@router.get("/collections")
def list_collections(status: str = "", crop_id: int | None = None, q: str = "",
                     date_from: date | None = None, date_to: date | None = None, db: Session = Depends(get_db)):
    stmt = select(Collection).join(Farmer).order_by(Collection.id.desc())
    if status:
        stmt = stmt.where(Collection.status.in_(status.split(",")))
    if crop_id:
        stmt = stmt.where(Collection.crop_id == crop_id)
    if q:
        stmt = stmt.where(or_(Farmer.name.ilike(f"%{q}%"), Collection.code.ilike(f"%{q}%"), Farmer.village.ilike(f"%{q}%")))
    if date_from:
        stmt = stmt.where(Collection.collection_date >= date_from)
    if date_to:
        stmt = stmt.where(Collection.collection_date <= date_to)
    return [S.collection(c) for c in db.scalars(stmt)]


class ManagerCollectionIn(BaseModel):
    farmer_id: int
    crop_id: int
    quantity_kg: float = Field(gt=0)
    collection_date: date | None = None
    notes: str = ""


@router.post("/collections", status_code=201)
def manager_collection(body: ManagerCollectionIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    c = col_svc.create_collection(db, actor, body.farmer_id, body.crop_id, body.quantity_kg,
                                  body.collection_date, source="manager", notes=body.notes)
    return S.collection(c)


class InspectionIn(BaseModel):
    weighed_qty_kg: float = Field(gt=0)
    moisture_pct: float = Field(ge=0, le=40)
    foreign_matter_pct: float = Field(ge=0, le=30)
    grade: str | None = None
    remarks: str = ""
    accept: bool = False  # true = also accept into inventory in the same step


@router.post("/collections/{collection_id}/inspection")
def inspect(collection_id: int, body: InspectionIn, actor: Actor = Depends(require_manager),
            db: Session = Depends(get_db)):
    col_svc.record_inspection(db, actor, collection_id, body.weighed_qty_kg, body.moisture_pct,
                              body.foreign_matter_pct, body.grade, body.remarks)
    if body.accept:
        col_svc.accept_collection(db, actor, collection_id)
    return S.collection(db.get(Collection, collection_id))


@router.post("/collections/{collection_id}/accept")
def accept(collection_id: int, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    return S.collection(col_svc.accept_collection(db, actor, collection_id))


class RejectIn(BaseModel):
    reason: str


@router.post("/collections/{collection_id}/reject")
def reject(collection_id: int, body: RejectIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    return S.collection(col_svc.reject_collection(db, actor, collection_id, body.reason))


@router.get("/quality-inspections")
def list_inspections(db: Session = Depends(get_db)):
    stmt = select(Collection).where(Collection.status.in_(("inspected", "accepted"))).order_by(Collection.id.desc())
    return [S.collection(c) for c in db.scalars(stmt)]


# ---------------------------------------------------------------- inventory
@router.get("/inventory")
def inventory(db: Session = Depends(get_db)):
    held = held_by_proposals(db)
    items = db.scalars(select(InventoryItem).join(Crop).order_by(Crop.name_en, InventoryItem.grade))
    return [S.inventory_item(i, held.get(i.id, 0.0)) for i in items]


@router.get("/inventory/movements")
def movements(limit: int = Query(50, le=500), db: Session = Depends(get_db)):
    rows = db.scalars(select(StockMovement).order_by(StockMovement.id.desc()).limit(limit))
    out = []
    for m in rows:
        it = db.get(InventoryItem, m.inventory_id)
        out.append({"id": m.id, "crop": it.crop.name_en, "grade": it.grade, "type": m.movement_type,
                    "quantity_kg": m.quantity_kg, "ref_type": m.ref_type, "ref_id": m.ref_id,
                    "created_by": m.created_by, "created_at": m.created_at.isoformat()})
    return out


# ---------------------------------------------------------------- buyers & orders
@router.get("/buyers")
def buyers(db: Session = Depends(get_db)):
    out = []
    for b in db.scalars(select(Buyer).order_by(Buyer.name)):
        orders = list(db.scalars(select(BuyerOrder).where(BuyerOrder.buyer_id == b.id)))
        out.append({**S.buyer(b), "orders": len(orders),
                    "open_orders": sum(1 for o in orders if o.status in ("pending", "partially_allocated")),
                    "total_value": round(sum(o.quantity_kg * o.price_per_kg for o in orders), 2)})
    return out


class BuyerIn(BaseModel):
    name: str = Field(min_length=2)
    buyer_type: str
    location: str
    contact_person: str
    phone: str = Field(pattern=r"^[6-9]\d{9}$")


@router.post("/buyers", status_code=201)
def create_buyer(body: BuyerIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    b = Buyer(**body.model_dump(), is_demo=False)
    db.add(b)
    db.flush()
    audit(db, actor, "buyer.created", "buyer", b.id, {"name": b.name})
    db.commit()
    return S.buyer(b)


@router.get("/orders")
def orders(status: str = "", db: Session = Depends(get_db)):
    stmt = select(BuyerOrder).order_by(BuyerOrder.required_by)
    if status:
        stmt = stmt.where(BuyerOrder.status.in_(status.split(",")))
    return [S.order(o, order_remaining(db, o)) for o in db.scalars(stmt)]


class OrderIn(BaseModel):
    buyer_id: int
    crop_id: int
    min_grade: str = Field(pattern="^[ABC]$")
    quantity_kg: float = Field(gt=0)
    price_per_kg: float = Field(gt=0)
    required_by: date
    delivery_location: str


@router.post("/orders", status_code=201)
def create_order(body: OrderIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    if not db.get(Buyer, body.buyer_id) or not db.get(Crop, body.crop_id):
        raise ServiceError("Buyer or crop not found", 404)
    if body.required_by < today():
        raise ServiceError("Required-by date cannot be in the past")
    o = BuyerOrder(code=next_code(db, BuyerOrder, "ORD"), **body.model_dump())
    db.add(o)
    db.flush()
    audit(db, actor, "order.created", "order", o.id, {"code": o.code})
    db.commit()
    return S.order(o, order_remaining(db, o))


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: int, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    o = db.get(BuyerOrder, order_id)
    if not o:
        raise ServiceError("Order not found", 404)
    if o.allocated_kg > 0:
        raise ServiceError("Order already has approved dispatches and cannot be cancelled")
    for p in db.scalars(select(DispatchProposal).where(DispatchProposal.order_id == o.id,
                                                      DispatchProposal.status == "proposed")):
        p.status = "rejected"
    o.status = "cancelled"
    audit(db, actor, "order.cancelled", "order", o.id, {})
    db.commit()
    return S.order(o, 0)


# ---------------------------------------------------------------- matching & dispatch
@router.get("/matching")
def matching(crop_id: int | None = None, db: Session = Depends(get_db)):
    return match_orders(db, crop_id)


@router.get("/dispatches")
def dispatches(status: str = "", db: Session = Depends(get_db)):
    stmt = select(DispatchProposal).order_by(DispatchProposal.id.desc())
    if status:
        stmt = stmt.where(DispatchProposal.status.in_(status.split(",")))
    return [S.dispatch(p) for p in db.scalars(stmt)]


class ProposalIn(BaseModel):
    order_id: int
    inventory_id: int
    quantity_kg: float = Field(gt=0)
    vehicle_id: int | None = None
    planned_date: date | None = None


@router.post("/dispatches", status_code=201)
def create_dispatch(body: ProposalIn, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    return S.dispatch(dsp_svc.create_proposal(db, actor, body.order_id, body.inventory_id, body.quantity_kg,
                                              body.vehicle_id, body.planned_date))


class ProposeFromMatchesIn(BaseModel):
    crop_id: int | None = None


@router.post("/dispatches/propose-from-matches", status_code=201)
def propose_from_matches(body: ProposeFromMatchesIn, actor: Actor = Depends(require_manager),
                         db: Session = Depends(get_db)):
    return [S.dispatch(p) for p in dsp_svc.propose_from_matches(db, actor, body.crop_id)]


class ApproveIn(BaseModel):
    vehicle_id: int | None = None


@router.post("/dispatches/{proposal_id}/approve")
def approve_dispatch(proposal_id: int, body: ApproveIn, actor: Actor = Depends(require_manager),
                     db: Session = Depends(get_db)):
    return S.dispatch(dsp_svc.approve_proposal(db, actor, proposal_id, body.vehicle_id))


class ReasonIn(BaseModel):
    reason: str = ""


@router.post("/dispatches/{proposal_id}/reject")
def reject_dispatch(proposal_id: int, body: ReasonIn, actor: Actor = Depends(require_manager),
                    db: Session = Depends(get_db)):
    return S.dispatch(dsp_svc.reject_proposal(db, actor, proposal_id, body.reason))


class StatusIn(BaseModel):
    status: str


@router.post("/dispatches/{proposal_id}/status")
def dispatch_status(proposal_id: int, body: StatusIn, actor: Actor = Depends(require_manager),
                    db: Session = Depends(get_db)):
    return S.dispatch(dsp_svc.advance_proposal(db, actor, proposal_id, body.status))


@router.get("/vehicles")
def vehicles(db: Session = Depends(get_db)):
    return [S.vehicle(v) for v in db.scalars(select(Vehicle).order_by(Vehicle.capacity_kg))]


class VehicleStatusIn(BaseModel):
    status: str = Field(pattern="^(available|maintenance)$")


@router.post("/vehicles/{vehicle_id}/status")
def vehicle_status(vehicle_id: int, body: VehicleStatusIn, actor: Actor = Depends(require_manager),
                   db: Session = Depends(get_db)):
    v = db.get(Vehicle, vehicle_id)
    if not v:
        raise ServiceError("Vehicle not found", 404)
    if v.status in ("assigned", "on_trip"):
        raise ServiceError("Vehicle is on an active dispatch; complete the dispatch first")
    v.status = body.status
    audit(db, actor, "vehicle.status", "vehicle", v.id, {"status": body.status})
    db.commit()
    return S.vehicle(v)


# ---------------------------------------------------------------- payments & reports
@router.get("/payments")
def payments(status: str = "", db: Session = Depends(get_db)):
    stmt = select(Payment).order_by(Payment.id.desc())
    if status:
        stmt = stmt.where(Payment.status.in_(status.split(",")))
    return [S.payment(p) for p in db.scalars(stmt)]


@router.post("/payments/{payment_id}/approve")
def approve_payment(payment_id: int, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    return S.payment(pay_svc.approve_payment(db, actor, payment_id))


@router.post("/payments/{payment_id}/pay")
def pay(payment_id: int, actor: Actor = Depends(require_manager), db: Session = Depends(get_db)):
    return S.payment(pay_svc.mark_paid(db, actor, payment_id))


@router.get("/reports/daily")
def report(day: date | None = None, db: Session = Depends(get_db)):
    return daily_report(db, day)


@router.get("/audit")
def audit_log(limit: int = Query(100, le=500), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit))
    return [{"id": a.id, "actor": a.actor, "role": a.actor_role, "via": a.via, "action": a.action,
             "entity": a.entity, "entity_id": a.entity_id, "details": a.details,
             "created_at": a.created_at.isoformat()} for a in rows]


@router.get("/staff")
def staff(db: Session = Depends(get_db)):
    return [{"id": u.id, "name": u.name, "role": u.role} for u in
            db.scalars(select(User).where(User.role.in_(("manager", "staff"))))]
