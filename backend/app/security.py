"""Authentication.

Demo mode: POST /api/auth/demo-login issues an HS256 token signed with APP_SECRET.
Supabase mode (prepared): if SUPABASE_JWT_SECRET is set, Supabase access tokens are also
accepted; their `sub` is mapped to users.supabase_user_id.
Authorisation is always enforced here on the server, never trusted from the frontend.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import User

bearer = HTTPBearer(auto_error=False)


@dataclass
class Actor:
    user: User

    @property
    def role(self) -> str:
        return self.user.role

    @property
    def name(self) -> str:
        return self.user.name

    @property
    def farmer_id(self) -> int | None:
        return self.user.farmer_id


def issue_token(user: User) -> str:
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "iss": "agriflow-demo",
        "exp": datetime.now(timezone.utc) + timedelta(hours=12),
    }
    return jwt.encode(payload, get_settings().app_secret, algorithm="HS256")


def _resolve_user(token: str, db: Session) -> User | None:
    s = get_settings()
    try:
        claims = jwt.decode(token, s.app_secret, algorithms=["HS256"], options={"require": ["exp", "sub"]})
        if claims.get("iss") == "agriflow-demo":
            return db.get(User, int(claims["sub"]))
    except jwt.PyJWTError:
        pass
    if s.supabase_jwt_secret:
        try:
            claims = jwt.decode(token, s.supabase_jwt_secret, algorithms=["HS256"], audience="authenticated")
            return db.scalar(select(User).where(User.supabase_user_id == claims["sub"]))
        except jwt.PyJWTError:
            pass
    return None


def current_actor(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> Actor:
    if not creds:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    user = _resolve_user(creds.credentials, db)
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired session")
    return Actor(user)


def require_farmer(actor: Actor = Depends(current_actor)) -> Actor:
    if actor.role != "farmer" or not actor.farmer_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Farmer access only")
    return actor


def require_manager(actor: Actor = Depends(current_actor)) -> Actor:
    if actor.role not in ("manager", "staff"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "FPO staff access only")
    return actor
