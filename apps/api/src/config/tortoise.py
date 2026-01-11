from __future__ import annotations

from typing import Any, Dict

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiDBSettings(BaseSettings):
	model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', case_sensitive=False, extra='ignore')
	DATABASE_URL: str | None = Field(default=None, alias='DATABASE_URL')
	TESTING: bool = Field(default=False, alias='TESTING')
	DATABASE_URL_TEST: str | None = Field(default=None, alias='DATABASE_URL_TEST')


def get_tortoise_config(db_url: str | None = None) -> Dict[str, Any]:
	settings = ApiDBSettings()
	if db_url:
		conn_url = db_url.strip()
	else:
		if settings.TESTING and settings.DATABASE_URL_TEST:
			conn_url = settings.DATABASE_URL_TEST.strip()
		else:
			conn_url = (settings.DATABASE_URL or '').strip()
			if not conn_url:
				raise ValueError('DATABASE_URL is required when not in TESTING mode')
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

# Aerich expects a module-level TORTOISE_ORM variable
TORTOISE_ORM = get_tortoise_config()
