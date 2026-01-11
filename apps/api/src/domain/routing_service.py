from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

from apps.api.src.domain.routing import choose_text_tier, choose_timeout_ms, allow_cost


class TextRouteDecision(BaseModel):
	text_tier: int
	timeout_ms: int
	allowed_by_cost: bool
	fell_back: bool = False


def decide_text_route(text: str, estimated_cost_usd: float, custom_timeout_ms: Optional[int] = None) -> TextRouteDecision:
	tier = choose_text_tier(text)
	timeout = choose_timeout_ms(custom_timeout_ms)
	ok = allow_cost(estimated_cost_usd)
	fell_back = False
	if not ok:
		# Fallback: понижаем до базового tier=0
		tier = 0
		fell_back = True
	return TextRouteDecision(text_tier=tier, timeout_ms=timeout, allowed_by_cost=ok, fell_back=fell_back)
