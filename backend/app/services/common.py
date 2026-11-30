from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import AuditLog, Notification
from ..security import Actor

GRADE_RANK = {"A": 3, "B": 2, "C": 1}
GRADE_RATE_FACTOR = {"A": 1.0, "B": 0.92, "C": 0.80}


class ServiceError(Exception):
    """Business-rule violation; returned to the client as HTTP 400 with this message."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def next_code(db: Session, model, prefix: str, width: int = 4) -> str:
    n = (db.scalar(select(func.max(model.id))) or 0) + 1
    return f"{prefix}-{n:0{width}d}"


def audit(db: Session, actor: Actor | None, action: str, entity: str, entity_id: int | None,
          details: dict | None = None, via: str = "ui") -> None:
    db.add(AuditLog(
        actor=actor.name if actor else "system",
        actor_role=actor.role if actor else "system",
        via=via, action=action, entity=entity, entity_id=entity_id, details=details or {},
    ))


def notify(db: Session, farmer_id: int | None, kind: str, title: str, title_hi: str,
           body: str = "", body_hi: str = "") -> None:
    db.add(Notification(farmer_id=farmer_id, kind=kind, title=title, title_hi=title_hi,
                        body=body, body_hi=body_hi))


def suggest_grade(moisture_pct: float, foreign_matter_pct: float) -> str:
    if moisture_pct <= 10 and foreign_matter_pct <= 1:
        return "A"
    if moisture_pct <= 12 and foreign_matter_pct <= 2:
        return "B"
    return "C"


def grade_satisfies(lot_grade: str, min_grade: str) -> bool:
    return GRADE_RANK[lot_grade] >= GRADE_RANK[min_grade]
