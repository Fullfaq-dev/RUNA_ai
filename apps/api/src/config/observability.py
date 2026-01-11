from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ObservabilitySettings(BaseSettings):
	model_config = SettingsConfigDict(case_sensitive=False, extra="ignore", env_file='.env', env_file_encoding='utf-8')

	LOG_LEVEL: str = Field(default="INFO")
	ENABLE_PROMETHEUS: bool = Field(default=False)
	PROMETHEUS_METRICS_PATH: str = Field(default="/metrics")
	ENABLE_OTEL: bool = Field(default=False)
	OTEL_EXPORTER_OTLP_ENDPOINT: str | None = Field(default=None)
	OTEL_TRACE_SAMPLER_RATIO: float | None = Field(default=None)
	OTEL_SERVICE_NAME: str = Field(default="mitai-api")


def get_observability_settings() -> ObservabilitySettings:
	return ObservabilitySettings()
