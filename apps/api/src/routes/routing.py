from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from apps.api.src.domain.routing_service import decide_text_route, TextRouteDecision
from apps.api.src.lib.metrics import inc_routing_text_decision


class TextRouteIn(BaseModel):
	text: str = Field(min_length=0)
	estimated_cost_usd: float = Field(ge=0)
	timeout_ms: int | None = Field(default=None, ge=1)


router = APIRouter(prefix="/api/route", tags=["routing"])


@router.post("/text", response_model=TextRouteDecision)
async def route_text(payload: TextRouteIn) -> TextRouteDecision:
	decision = decide_text_route(
		text=payload.text,
		estimated_cost_usd=payload.estimated_cost_usd,
		custom_timeout_ms=payload.timeout_ms,
	)
	inc_routing_text_decision(decision.text_tier, decision.fell_back)
	return decision
