from __future__ import annotations

from typing import List
from uuid import UUID

from fastapi import APIRouter, HTTPException
from tortoise.contrib.fastapi import HTTPNotFoundError

from apps.api.src.domain.models import Dialog, Message
from apps.api.src.domain.schemas.message import MessageCreate, MessageOut

router = APIRouter(prefix="/api/messages", tags=["messages"])


@router.get("/{dialog_id}", response_model=List[MessageOut])
async def list_messages(dialog_id: UUID) -> List[MessageOut]:
	items = await Message.filter(dialog_id=dialog_id).order_by("created_at").all()
	return [
		MessageOut(
			id=m.id,
			dialog_id=m.dialog_id,
			role=m.role,
			text=m.text,
			tokens_in=m.tokens_in,
			tokens_out=m.tokens_out,
		)
		for m in items
	]


@router.post("/", response_model=MessageOut)
async def create_message(payload: MessageCreate) -> MessageOut:
	d = await Dialog.filter(id=payload.dialog_id).first()
	if not d:
		raise HTTPException(status_code=404, detail="Dialog not found")
	m = await Message.create(
		dialog_id=payload.dialog_id,
		role=payload.role,
		text=payload.text,
		tokens_in=payload.tokens_in,
		tokens_out=payload.tokens_out,
	)
	return MessageOut(
		id=m.id,
		dialog_id=m.dialog_id,
		role=m.role,
		text=m.text,
		tokens_in=m.tokens_in,
		tokens_out=m.tokens_out,
	)


@router.delete("/{message_id}", responses={404: {"model": HTTPNotFoundError}})
async def delete_message(message_id: int) -> dict:
	deleted = await Message.filter(id=message_id).delete()
	if not deleted:
		raise HTTPException(status_code=404, detail="Message not found")
	return {"ok": True}
