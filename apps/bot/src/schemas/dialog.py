from __future__ import annotations

from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class DialogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    title: str
    provider_hint: str | None = None
    created_at: datetime
    last_message_at: datetime | None = None


class DialogCreate(BaseModel):
    user_id: UUID
    title: str = Field(min_length=1)
    provider_hint: str | None = None
