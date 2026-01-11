from __future__ import annotations

from typing import Dict
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from apps.api.src.services.usage import add_usage_log, get_usage_summary
from apps.api.src.lib.metrics import inc_usage_logged


class UsageIn(BaseModel):
	user_id: UUID
	modality: str = Field(min_length=1)
	units: int = Field(ge=0)
	cost_cents: int = Field(ge=0)


router = APIRouter(prefix="/api/usage", tags=["usage"])


@router.post("/log")
async def log_usage(payload: UsageIn) -> Dict[str, str]:
	await add_usage_log(payload.user_id, payload.modality, payload.units, payload.cost_cents)
	inc_usage_logged()
	return {"ok": "true"}


@router.get("/summary/{user_id}")
async def usage_summary(user_id: UUID) -> Dict[str, int]:
	return await get_usage_summary(user_id)

# ---- Added by spec: history and topup ----
from typing import List, Optional  # noqa: E402
from apps.api.src.domain.models import UsageLog  # noqa: E402


@router.get("/history/{user_id}")
async def usage_history(user_id: UUID, type: Optional[str] = None) -> List[Dict[str, int | str]]:
	rows: List[UsageLog] = await UsageLog.filter(user_id=user_id).order_by("-created_at").all()
	result: List[Dict[str, int | str]] = []
	for r in rows:
		sign = "debit" if (r.cost_cents or 0) > 0 else "credit"
		if type and type != sign:
			continue
		result.append({
			"modality": r.modality,
			"cost_cents": int(r.cost_cents or 0),
			"created_at": r.created_at.isoformat() if r.created_at else "",
		})
	return result


class TopupIn(BaseModel):
	amount: int = Field(ge=1)


@router.post("/topup/{user_id}")
async def billing_topup(user_id: UUID, payload: TopupIn) -> Dict[str, str]:
	await add_usage_log(user_id, modality="credit", units=payload.amount, cost_cents=-payload.amount)
	return {"ok": "true"}
