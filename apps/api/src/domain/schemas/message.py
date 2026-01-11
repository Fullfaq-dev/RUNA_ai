from __future__ import annotations

from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class MessageCreate(BaseModel):
	dialog_id: UUID
	role: str = Field(min_length=1)
	text: str = Field(min_length=1)
	tokens_in: Optional[int] = Field(default=None, ge=0)
	tokens_out: Optional[int] = Field(default=None, ge=0)


class MessageUpdate(BaseModel):
	text: Optional[str] = None
	tokens_in: Optional[int] = Field(default=None, ge=0)
	tokens_out: Optional[int] = Field(default=None, ge=0)


class MessageOut(BaseModel):
	id: int
	dialog_id: UUID
	role: str
	text: str
	tokens_in: Optional[int] = None
	tokens_out: Optional[int] = None
