from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import DispatchProposal, InventoryItem, StockMovement
from ..security import Actor
from .common import ServiceError


def get_or_create_item(db: Session, crop_id: int, grade: str, warehouse: str = "Main Godown") -> InventoryItem:
    item = db.scalar(select(InventoryItem).where(
        InventoryItem.crop_id == crop_id, InventoryItem.grade == grade, InventoryItem.warehouse == warehouse))
    if not item:
        item = InventoryItem(crop_id=crop_id, grade=grade, warehouse=warehouse, quantity_kg=0)
        db.add(item)
        db.flush()
    return item


def add_stock(db: Session, item: InventoryItem, qty: float, ref_type: str, ref_id: int, actor: Actor) -> None:
    item.quantity_kg = round(item.quantity_kg + qty, 2)
    db.add(StockMovement(inventory_id=item.id, movement_type="in", quantity_kg=qty,
                         ref_type=ref_type, ref_id=ref_id, created_by=actor.name))


def remove_stock(db: Session, item: InventoryItem, qty: float, ref_type: str, ref_id: int, actor: Actor) -> None:
    if item.quantity_kg + 1e-6 < qty:
        raise ServiceError(f"Insufficient stock: {item.quantity_kg:g} kg available, {qty:g} kg requested")
    item.quantity_kg = round(item.quantity_kg - qty, 2)
    db.add(StockMovement(inventory_id=item.id, movement_type="out", quantity_kg=qty,
                         ref_type=ref_type, ref_id=ref_id, created_by=actor.name))


def held_by_proposals(db: Session) -> dict[int, float]:
    """kg earmarked by dispatch proposals awaiting approval (not yet deducted from stock)."""
    rows = db.execute(select(DispatchProposal.inventory_id, func.sum(DispatchProposal.quantity_kg))
                      .where(DispatchProposal.status == "proposed")
                      .group_by(DispatchProposal.inventory_id)).all()
    return {inv_id: float(q or 0) for inv_id, q in rows}
