from __future__ import annotations

from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class RuntimeSettings(BaseSettings):
	model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', case_sensitive=False, extra='ignore')

	MITAI_ROUTE_TEXT_LEN_THRESHOLDS: str = Field(default='2000,8000')
	MITAI_ROUTE_MAX_COST_USD: float = Field(default=0.05)
	MITAI_ROUTE_TIMEOUT_MS: int = Field(default=25000)

	MITAI_ATTACHMENT_MAX_MB: int = Field(default=20)
	MITAI_ATTACHMENT_RETENTION_DAYS: int = Field(default=30)
	MITAI_VIDEO_RETENTION_DAYS: int = Field(default=7)
	MITAI_USAGE_RETENTION_DAYS: int = Field(default=90)
	MITAI_ATTACHMENT_ALLOWED_MIME: str = Field(default='image/png,image/jpeg,image/webp,video/mp4,video/webm,application/pdf,text/plain')
	MITAI_ATTACHMENT_ALLOWED_EXT: str = Field(default='png,jpg,jpeg,webp,mp4,webm,pdf,txt')
	
	REDIS_URL: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")

	@field_validator('MITAI_ROUTE_TEXT_LEN_THRESHOLDS', 'MITAI_ATTACHMENT_ALLOWED_MIME', 'MITAI_ATTACHMENT_ALLOWED_EXT')
	@classmethod
	def _normalize_comma_lists(cls, v: str) -> str:
		return ','.join(part.strip() for part in v.split(',') if part.strip())

	def thresholds_list(self) -> List[int]:
		return [int(x) for x in self.MITAI_ROUTE_TEXT_LEN_THRESHOLDS.split(',') if x]

	def allowed_mime_list(self) -> List[str]:
		return [x.lower() for x in self.MITAI_ATTACHMENT_ALLOWED_MIME.split(',') if x]

	def allowed_ext_list(self) -> List[str]:
		return [x.lower() for x in self.MITAI_ATTACHMENT_ALLOWED_EXT.split(',') if x]


runtime_settings = RuntimeSettings()
