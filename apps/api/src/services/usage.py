from __future__ import annotations

from typing import Dict, List
from uuid import UUID

from apps.api.src.domain.models import UsageLog


async def add_usage_log(user_id: UUID, modality: str, units: int, cost_cents: int) -> UsageLog:
	return await UsageLog.create(user_id=user_id, modality=modality, units=units, cost_cents=cost_cents)


async def get_usage_summary(user_id: UUID) -> Dict[str, int]:
	# Возвращает суммарные cost_cents по модальностям и общий total
	rows: List[UsageLog] = await UsageLog.filter(user_id=user_id).all()
	summary: Dict[str, int] = {}
	for r in rows:
		summary[r.modality] = summary.get(r.modality, 0) + int(r.cost_cents)
	summary["total"] = sum(v for k, v in summary.items() if k != "total")
	return summary
