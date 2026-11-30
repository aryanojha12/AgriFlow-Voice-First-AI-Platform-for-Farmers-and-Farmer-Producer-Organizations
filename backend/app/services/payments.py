import secrets

from sqlalchemy.orm import Session

from ..models import Payment, utcnow
from ..security import Actor
from .common import ServiceError, audit, notify


def approve_payment(db: Session, actor: Actor, payment_id: int) -> Payment:
    if actor.role != "manager":
        raise ServiceError("Only an FPO manager can approve payments", 403)
    p = db.get(Payment, payment_id)
    if not p:
        raise ServiceError("Payment not found", 404)
    if p.status != "pending":
        raise ServiceError(f"Payment is already {p.status}")
    p.status = "approved"
    p.approved_by = actor.name
    p.approved_at = utcnow()
    audit(db, actor, "payment.approved", "payment", p.id, {"amount": p.amount})
    notify(db, p.farmer_id, "payment", f"Payment {p.code} of Rs {p.amount:,.0f} approved",
           f"भुगतान {p.code} ₹{p.amount:,.0f} मंज़ूर हुआ")
    db.commit()
    return p


def mark_paid(db: Session, actor: Actor, payment_id: int) -> Payment:
    """Simulated bank transfer. No real money moves in this prototype."""
    if actor.role != "manager":
        raise ServiceError("Only an FPO manager can release payments", 403)
    p = db.get(Payment, payment_id)
    if not p:
        raise ServiceError("Payment not found", 404)
    if p.status != "approved":
        raise ServiceError("Payment must be approved before it is marked paid")
    p.status = "paid"
    p.paid_at = utcnow()
    p.reference = "DEMO-UTR-" + secrets.token_hex(4).upper()
    audit(db, actor, "payment.paid", "payment", p.id, {"amount": p.amount, "reference": p.reference})
    notify(db, p.farmer_id, "payment", f"Rs {p.amount:,.0f} sent to your bank account (ref {p.reference})",
           f"₹{p.amount:,.0f} आपके बैंक खाते में भेजा गया (रेफ़ {p.reference})")
    db.commit()
    return p
