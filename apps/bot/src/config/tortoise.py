from __future__ import annotations

from typing import Any, Dict

from .settings import settings


def get_tortoise_config(db_url: str | None = None) -> Dict[str, Any]:
	"""
	Возвращает конфиг Tortoise ORM на основе URL БД.
	Поддерживает SQLite (dev) и PostgreSQL (prod) через единый интерфейс.
	Модели импортируются из API для избежания дублирования.
	"""
	conn_url = (db_url or settings.DATABASE_URL).strip()
	return {
		"connections": {
			"default": conn_url,
		},
		"apps": {
			"models": {
				"models": [
					"apps.api.src.domain.models",
				],
				"default_connection": "default",
			},
		},
	}


# Глобальный объект для Aerich: apps.bot.src.config.tortoise.TORTOISE_ORM
TORTOISE_ORM: Dict[str, Any] = get_tortoise_config()
