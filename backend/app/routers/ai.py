from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..ai import actions, manager_replies, service
from ..ai.mock_provider import PROVIDER, confirmation_reply, t
from ..db import get_db
from ..security import Actor, current_actor

router = APIRouter(prefix="/api/ai", tags=["ai assistant"])


@router.get("/status")
def status(actor: Actor = Depends(current_actor)):
    return service.provider_status()


class CommandIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    language: str | None = None  # user's app language preference: en | hi | hinglish
    source: str = Field("text", pattern="^(voice|text)$")
    context: dict | None = None  # returned by a previous response when info was missing
    alternatives: list[str] | None = Field(None, max_length=5)  # other speech recognition guesses


@router.post("/command")
def command(body: CommandIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    return service.process(db, actor, body.text.strip(), body.language, body.context, body.source, body.alternatives)


class DecisionIn(BaseModel):
    language: str | None = None


@router.post("/actions/{action_id}/confirm")
def confirm(action_id: int, body: DecisionIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    out = actions.confirm(db, actor, action_id, via=PROVIDER["id"].replace("-", "_"))
    lang = body.language if body.language in manager_replies.LANGS else "hinglish"
    if "execution" in out:  # manager action: report exactly what succeeded and what failed
        a = out["action"]
        out["reply"] = manager_replies.execution_reply(a["action_type"], a["payload"], out["execution"], lang)
        out["speak"] = manager_replies.speakable(out["reply"], lang)
    else:
        out["reply"] = out["speak"] = confirmation_reply(out, lang)
    return out


@router.post("/actions/{action_id}/cancel")
def cancel(action_id: int, body: DecisionIn, actor: Actor = Depends(current_actor), db: Session = Depends(get_db)):
    out = actions.cancel(db, actor, action_id)
    lang = body.language if body.language in manager_replies.LANGS else "hinglish"
    out["reply"] = out["speak"] = t("cancelled", lang)
    return out
