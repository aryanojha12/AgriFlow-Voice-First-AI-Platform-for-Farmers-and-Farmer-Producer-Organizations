from datetime import date

from sqlalchemy.orm import Session

from ..config import today
from ..models import Crop, DiaryEntry
from ..security import Actor
from .common import ServiceError, audit

ACTIVITIES = {"sowing", "irrigation", "fertilizer", "spraying", "weeding", "harvest", "other"}


def create_diary_entry(db: Session, actor: Actor, activity: str, crop_id: int | None, note: str,
                       entry_date: date | None = None, source: str = "form", via: str = "ui") -> DiaryEntry:
    if activity not in ACTIVITIES:
        raise ServiceError(f"Activity must be one of: {', '.join(sorted(ACTIVITIES))}")
    if crop_id and not db.get(Crop, crop_id):
        raise ServiceError("Crop not found", 404)
    d = entry_date or today()
    if d > today():
        raise ServiceError("Diary date cannot be in the future")
    e = DiaryEntry(farmer_id=actor.farmer_id, entry_date=d, activity=activity,
                   crop_id=crop_id, note=note.strip(), source=source)
    db.add(e)
    db.flush()
    audit(db, actor, "diary.added", "diary", e.id, {"activity": activity}, via=via)
    db.commit()
    return e
