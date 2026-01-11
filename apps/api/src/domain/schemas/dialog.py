from __future__ import annotations

from uuid import UUID
from pydantic import BaseModel, Field


class DialogCreate(BaseModel):
	user_id: UUID
	title: str = Field(min_length=1)
	provider_hint: str | None = None


class DialogUpdate(BaseModel):
	title: str | None = None
	provider_hint: str | None = None
	active: bool | None = None
	is_archived: bool | None = None


class DialogOut(BaseModel):
	model_config = {"protected_namespaces": ()}
	
	id: UUID
	user_id: UUID
	title: str
	provider_hint: str | None = None
	model_id: str | None = None
	is_active: bool = False
	is_archived: bool = False
	created_at: str | None = None
	last_message_at: str | None = None
	message_count: int = 0
