from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', case_sensitive=False, extra='ignore')
    RESET_DB_ON_START: bool = Field(default=False, alias='RESET_DB_ON_START')


def get_api_service_settings() -> ApiServiceSettings:
    return ApiServiceSettings()


class ApiSettings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=False, extra="ignore")

    TELEGRAM_WEBHOOK_SECRET: str = Field(default="")
    TELEGRAM_TOKEN: str = Field(default="")
    JWT_SECRET: str = Field(default="change_me")
    JWT_EXPIRE_MINUTES: int = Field(default=60)
    # Comma-separated list of allowed CORS origins. Example:
    # "http://localhost:3000,http://localhost:3100,https://mitaiapp.ru"
    ALLOWED_ORIGINS: str = Field(default="")
    # Replicate API
    REPLICATE_API_KEY: str | None = Field(default=None, alias="REPLICATE_API_KEY")
    REPLICATE_SIGN_KEY: str | None = Field(default=None, alias="REPLICATE_SIGN_KEY")
    # Google AI (Veo)
    GOOGLE_AI_API_KEY: str = Field(default="", alias="GOOGLE_AI_API_KEY")
    # OpenRouter API
    OPENROUTER_API_KEY: str = Field(default="", alias="OPENROUTER_API_KEY")
    # LaoZhang AI (Sora 2 Enhanced)
    LAO_API_KEY: str | None = Field(default=None, alias="LAO_API_KEY")


def get_api_settings() -> ApiSettings:
    return ApiSettings()


