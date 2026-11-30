"""Executes a manager action AFTER explicit confirmation, through the normal service layer.

Each record is changed by the same service function the dashboard buttons use, so permissions,
stock checks, notifications and audit entries are identical. Failures are collected and reported
as failures; nothing is described as done unless the service call committed.
"""
from datetime import date

from sqlalchemy.orm import Session

from .. import serializers as S
from ..models import Collection, DispatchProposal, Harvest, Payment, PendingAction
from ..security import Actor
from ..services import collections as col_svc
from ..services import dispatch as dsp_svc
from ..services import fpo_ops
from ..services import payments as pay_svc
from ..services.common import ServiceError, audit

MANAGER_ACTIONS = {"create_collection", "payment_approve", "payment_release", "dispatch_approve", "dispatch_reject",
                   "dispatch_in_transit", "dispatch_delivered", "collection_weigh", "collection_accept",
                   "collection_reject", "input_status", "booking_status", "harvest_receive"}


def _run_item(db: Session, actor: Actor, action: str, payload: dict, item: dict, via: str) -> dict:
    """Performs one record's change and returns {ref, note, ...}. Raises ServiceError on refusal."""
    if action in ("payment_approve", "payment_release"):
        current = db.get(Payment, item["id"])
        if current and abs(current.amount - item["amount"]) > 0.01:
            raise ServiceError("The amount changed since you were asked; please request it again")
        if current and current.status != ("pending" if action == "payment_approve" else "approved"):
            raise ServiceError(f"This payment is now {current.status}; it was changed after you asked")
        fn = pay_svc.approve_payment if action == "payment_approve" else pay_svc.mark_paid
        p = fn(db, actor, item["id"])
        return {"ref": p.code, "amount": p.amount, "note": p.reference if action == "payment_release" else None, "status": p.status}
    if action == "dispatch_approve":
        p = db.get(DispatchProposal, item["id"])
        if p and abs(p.quantity_kg - item["quantity_kg"]) > 0.01:
            raise ServiceError("The proposal changed since you were asked; please request it again")
        p = dsp_svc.approve_proposal(db, actor, item["id"], item.get("vehicle_id"))
        return {"ref": p.code, "note": p.vehicle.registration, "status": p.status}
    if action == "dispatch_reject":
        p = dsp_svc.reject_proposal(db, actor, item["id"], "Rejected by voice command")
        return {"ref": p.code, "status": p.status}
    if action in ("dispatch_in_transit", "dispatch_delivered"):
        p = dsp_svc.advance_proposal(db, actor, item["id"], action.removeprefix("dispatch_"))
        return {"ref": p.code, "status": p.status}
    if action == "collection_accept":
        c = db.get(Collection, item["id"])
        if c and c.inspection and abs(c.inspection.weighed_qty_kg - item["quantity_kg"]) > 0.01:
            raise ServiceError("The weighment changed since you were asked; please request it again")
        c = col_svc.accept_collection(db, actor, item["id"])
        return {"ref": c.code, "status": c.status}
    if action == "collection_reject":
        c = col_svc.reject_collection(db, actor, item["id"], payload["reason"])
        return {"ref": c.code, "status": c.status}
    if action == "input_status":
        o = fpo_ops.set_input_order_status(db, actor, item["id"], payload["status"], "")
        return {"ref": o.code, "status": o.status}
    if action == "booking_status":
        b = fpo_ops.set_booking_status(db, actor, item["id"], payload["status"], "")
        return {"ref": b.code, "status": b.status}
    if action == "harvest_receive":
        c = fpo_ops.receive_harvest(db, actor, item["id"])
        h = db.get(Harvest, item["id"])
        return {"ref": h.code, "note": c.code, "status": h.status}
    raise ServiceError(f"Unsupported action {action}")


def execute(db: Session, actor: Actor, pending: PendingAction, via: str) -> dict:
    """Returns {"action":..., "execution": {ok, succeeded, failed}, ...}. Caller has verified ownership/status."""
    if actor.role not in ("manager", "staff"):
        raise ServiceError("Not permitted", 403)
    action, payload, action_id = pending.action_type, dict(pending.payload), pending.id
    # claim it first, so a repeated "confirm" cannot run the same change twice
    pending.status = "executing"
    db.commit()

    succeeded, failed, extra = [], [], {}

    def attempt(ref: str, fn):
        try:
            succeeded.append(fn())
            return True
        except ServiceError as e:
            db.rollback()
            failed.append({"ref": ref, "error": e.message})
        except Exception as e:  # noqa: BLE001 - report, never pretend success
            db.rollback()
            failed.append({"ref": ref, "error": f"Server error ({type(e).__name__})"})
        return False

    if action == "create_collection":
        def save():
            c = col_svc.create_collection(db, actor, payload["farmer_id"], payload["crop_id"], payload["quantity_kg"],
                                          date.fromisoformat(payload["collection_date"]), source=payload.get("source", "voice"),
                                          raw_command=payload.get("raw_command"), via=via)
            extra["collection"] = S.collection(c)
            return {"ref": c.code, "status": c.status}
        attempt(payload.get("farmer_name", "collection"), save)
    elif action == "collection_weigh":
        item = payload["items"][0]

        def weigh():
            col_svc.record_inspection(db, actor, item["id"], item["quantity_kg"], item["moisture_pct"],
                                      item["foreign_matter_pct"], None, "Recorded by voice command")
            return {"ref": item["ref"], "note": f"grade {item['grade']}", "status": "inspected"}
        if attempt(item["ref"], weigh) and payload.get("accept"):
            def accept():
                c = col_svc.accept_collection(db, actor, item["id"])
                return {"ref": c.code, "note": "accepted into stock", "status": c.status}
            attempt(f"{item['ref']} acceptance", accept)
    else:
        for item in payload["items"]:
            attempt(item["ref"], lambda item=item: _run_item(db, actor, action, payload, item, via))

    execution = {"ok": bool(succeeded) and not failed, "succeeded": succeeded, "failed": failed}
    row = db.get(PendingAction, action_id)
    row.status = "confirmed" if succeeded else "failed"
    row.result = {**extra, "execution": execution}
    audit(db, actor, "assistant.action_confirmed", "pending_action", action_id,
          {"type": action, "succeeded": [x["ref"] for x in succeeded], "failed": [x["ref"] for x in failed]}, via=via)
    db.commit()
    return {"action": S.pending_action(row), "execution": execution, **extra}
