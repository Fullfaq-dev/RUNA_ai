from __future__ import annotations

from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict


class MessageIn(BaseModel):
    dialog_id: UUID
    role: str = Field(min_length=1, max_length=16)
    text: str = Field(min_length=1)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dialog_id: UUID
    role: str
    text: str
    tokens_in: int | None = None
    tokens_out: int | None = None
    created_at: datetime
