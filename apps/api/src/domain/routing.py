from __future__ import annotations

from typing import List, Optional

from apps.api.src.config.runtime import RuntimeSettings


def get_text_thresholds() -> List[int]:
	"""Вернуть список порогов длины текста из настроек, по возрастанию."""
	settings = RuntimeSettings()
	return sorted(settings.thresholds_list())


def choose_text_tier(text: Optional[str]) -> int:
	"""Определить tier по длине текста: 0 для первого порога и т.д., последний tier — сверх максимума.
	Напр.: thresholds=[2000,8000] -> <=2000 => 0; <=8000 => 1; >8000 => 2.
	"""
	length = len(text or "")
	thresholds = get_text_thresholds()
	for idx, bound in enumerate(thresholds):
		if length <= bound:
			return idx
	return len(thresholds)


def choose_timeout_ms(custom_timeout_ms: Optional[int] = None) -> int:
	"""Вернуть таймаут маршрутизации: кастомный или значение по умолчанию из настроек."""
	if custom_timeout_ms and custom_timeout_ms > 0:
		return custom_timeout_ms
	settings = RuntimeSettings()
	return int(settings.MITAI_ROUTE_TIMEOUT_MS)


def allow_cost(estimated_cost_usd: float) -> bool:
	"""Проверить, укладывается ли оценочная стоимость в лимит."""
	settings = RuntimeSettings()
	return float(estimated_cost_usd) <= float(settings.MITAI_ROUTE_MAX_COST_USD)
