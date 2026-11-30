from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import serializers as S
from ..config import get_settings, today
from ..db import get_db
from ..models import Crop, Farmer, User
from ..services import farmer_ops
from ..security import Actor, current_actor, issue_token

router = APIRouter(prefix="/api", tags=["auth & meta"])


@router.get("/health")
def health():
    s = get_settings()
    return {"status": "ok", "demo_mode": s.demo_mode, "demo_login": s.allow_demo_login,
            "database": "sqlite-demo" if s.demo_mode else "postgres", "today": today().isoformat(),
            "ai_provider": "claude" if s.anthropic_api_key else "mock-rules",
            "supabase_auth": bool(s.supabase_jwt_secret)}


@router.get("/crops")
def crops(db: Session = Depends(get_db)):
    return [S.crop(c) for c in db.scalars(select(Crop).order_by(Crop.name_en))]


@router.get("/auth/demo-users")
def demo_users(role: str | None = None, db: Session = Depends(get_db)):
    """Lists seeded demo accounts for the login picker. Disabled when ALLOW_DEMO_LOGIN=false."""
    if not get_settings().allow_demo_login:
        raise HTTPException(404, "Demo login is disabled")
    q = select(User).order_by(User.id)
    if role:
        q = q.where(User.role == role)
    return [{"id": u.id, "name": u.name, "role": u.role, "phone": u.phone,
             "village": u.farmer.village if u.farmer else None,
             "name_hi": u.farmer.name_hi if u.farmer else None} for u in db.scalars(q)]


class DemoLogin(BaseModel):
    user_id: int


@router.post("/auth/demo-login")
def demo_login(body: DemoLogin, db: Session = Depends(get_db)):
    if not get_settings().allow_demo_login:
        raise HTTPException(404, "Demo login is disabled")
    user = db.get(User, body.user_id)
    if not user:
        raise HTTPException(404, "User not found")
    return {"token": issue_token(user), "user": _me(user)}


DEMO_OTP = "123456"


class OtpRequest(BaseModel):
    phone: str = Field(pattern=r"^[6-9]\d{9}$")


@router.post("/auth/otp/request")
def otp_request(body: OtpRequest, db: Session = Depends(get_db)):
    """Demo OTP: no SMS is sent. With Supabase Auth, the app calls supabase.auth.signInWithOtp instead."""
    if not get_settings().allow_demo_login:
        raise HTTPException(404, "Demo OTP is disabled; use Supabase phone login")
    user = db.scalar(select(User).where(User.phone == body.phone))
    return {"registered": bool(user and user.role == "farmer"), "demo_otp": DEMO_OTP,
            "note": "Demo mode: no SMS sent. Use the code shown."}


class OtpVerify(BaseModel):
    phone: str = Field(pattern=r"^[6-9]\d{9}$")
    otp: str


@router.post("/auth/otp/verify")
def otp_verify(body: OtpVerify, db: Session = Depends(get_db)):
    if not get_settings().allow_demo_login:
        raise HTTPException(404, "Demo OTP is disabled")
    if body.otp != DEMO_OTP:
        raise HTTPException(400, "Wrong OTP")
    user = db.scalar(select(User).where(User.phone == body.phone, User.role == "farmer"))
    if not user:
        raise HTTPException(404, "This number is not registered yet")
    return {"token": issue_token(user), "user": _me(user)}


class RegisterIn(BaseModel):
    phone: str = Field(pattern=r"^[6-9]\d{9}$")
    otp: str
    name: str = Field(min_length=2, max_length=120)
    name_hi: str = ""
    village: str = Field(min_length=2, max_length=100)
    land_acres: float = Field(ge=0, le=500)
    primary_crops: list[str] = []
    language: str = Field("hinglish", pattern="^(en|hi|hinglish)$")


@router.post("/auth/register-farmer", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if not get_settings().allow_demo_login:
        raise HTTPException(404, "Demo registration is disabled")
    if body.otp != DEMO_OTP:
        raise HTTPException(400, "Wrong OTP")
    user = farmer_ops.register_farmer(db, body.name, body.phone, body.village, body.land_acres,
                                      body.primary_crops, body.language, body.name_hi)
    return {"token": issue_token(user), "user": _me(user)}


@router.get("/villages")
def villages(db: Session = Depends(get_db)):
    return sorted({v for v in db.scalars(select(Farmer.village))})


@router.get("/auth/me")
def me(actor: Actor = Depends(current_actor)):
    return _me(actor.user)


def _me(u: User) -> dict:
    return {"id": u.id, "name": u.name, "role": u.role, "phone": u.phone, "farmer_id": u.farmer_id,
            "farmer": S.farmer(u.farmer) if u.farmer else None}
