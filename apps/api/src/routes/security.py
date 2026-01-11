from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, Header, HTTPException
from pydantic import BaseModel

from apps.api.src.domain.models import User
from apps.api.src.config.api import get_api_settings


class TokenPayload(BaseModel):
    sub: str
    exp: int


def _jwt_secret() -> str:
    return (get_api_settings().JWT_SECRET or "change_me").strip()


def create_jwt(user_id: str, expires_minutes: int | None = None) -> str:
    exp_m = expires_minutes or int(get_api_settings().JWT_EXPIRE_MINUTES or 60)
    exp = datetime.now(timezone.utc) + timedelta(minutes=exp_m)
    payload = {"sub": user_id, "exp": int(exp.timestamp())}
    return jwt.encode(payload, _jwt_secret(), algorithm="HS256")


async def get_current_user(authorization: Optional[str] = Header(default=None)) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    token = authorization.split(" ", 1)[1].strip()
    try:
        decoded = jwt.decode(token, _jwt_secret(), algorithms=["HS256"])
        payload = TokenPayload(**decoded)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = await User.get_or_none(id=payload.sub)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


