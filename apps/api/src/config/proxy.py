from __future__ import annotations

from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiProxySettings(BaseSettings):
	model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', case_sensitive=False, extra='ignore')

	PROXY_DEFAULT: Optional[str] = Field(default=None)
	PROXY_OPENAI: Optional[str] = Field(default=None)
	PROXY_ANTHROPIC: Optional[str] = Field(default=None)
	PROXY_GEMINI: Optional[str] = Field(default=None)
	PROXY_OPENROUTER: Optional[str] = Field(default=None)
	PROXY_FLUX: Optional[str] = Field(default=None)
	PROXY_MIDJOURNEY: Optional[str] = Field(default=None)
	PROXY_VEO: Optional[str] = Field(default=None)


def get_proxy_settings() -> ApiProxySettings:
	return ApiProxySettings()

# Оставляем singleton для обратной совместимости, но новые вызовы читают через get_proxy_settings
proxy_settings = get_proxy_settings()
