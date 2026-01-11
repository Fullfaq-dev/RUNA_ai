from __future__ import annotations

from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tg_id: int = Field(ge=1)
    username: str | None = None
    lang: str = "ru"
    accepted_terms_at: datetime | None = None
    balance_tokens: int = 0


class UserCreate(BaseModel):
    tg_id: int = Field(ge=1)
    username: str | None = None
    lang: str = "ru"
