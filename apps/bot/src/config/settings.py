from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
	model_config = SettingsConfigDict(
		env_file=".env",
		env_file_encoding="utf-8",
		case_sensitive=False,
		extra="ignore",
	)

	# Telegram
	TELEGRAM_TOKEN: str = Field("", alias="TELEGRAM_TOKEN")

	# WebApp (Mini App)
	WEBAPP_BASE_URL: str = Field(default="https://example.com", alias="WEBAPP_BASE_URL")

	# Redis
	REDIS_URL: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")
	RATE_LIMIT_RPS: int = Field(default=2, alias="RATE_LIMIT_RPS")
	RATE_LIMIT_WINDOW_SEC: int = Field(default=1, alias="RATE_LIMIT_WINDOW_SEC")
	IDEMPOTENCY_TTL_SEC: int = Field(default=60, alias="IDEMPOTENCY_TTL_SEC")
	REDIS_KEYS_PREFIX: str = Field(default="mitai", alias="REDIS_KEYS_PREFIX")

	# Database (shared across services)
	DATABASE_URL: str = Field("", alias="DATABASE_URL")
	# Dev: сбрасывать схемы при старте бота
	RESET_DB_ON_START: bool = Field(default=False, alias="RESET_DB_ON_START")

	# RabbitMQ
	RABBITMQ_URL: str = Field(default="amqp://guest:guest@localhost:5672/", alias="RABBITMQ_URL")
	QUEUE_ROUTE: str = Field(default="route", alias="QUEUE_ROUTE")
	QUEUE_GENERATE_IMAGE: str = Field(default="generate_image", alias="QUEUE_GENERATE_IMAGE")
	QUEUE_GENERATE_VIDEO: str = Field(default="generate_video", alias="QUEUE_GENERATE_VIDEO")
	QUEUE_CLEANUP_STORAGE: str = Field(default="cleanup_storage", alias="QUEUE_CLEANUP_STORAGE")
	QUEUE_UPLOAD_AVATAR: str = Field(default="upload_avatar", alias="QUEUE_UPLOAD_AVATAR")
	QUEUE_GENERATE_FLUX: str = Field(default="generate_flux", alias="QUEUE_GENERATE_FLUX")
	QUEUE_MINIAPP_VIDEO: str = Field(default="miniapp_video", alias="QUEUE_MINIAPP_VIDEO")
	QUEUE_PROCESS_VIDEO_RESULT: str = Field(default="process_video_result", alias="QUEUE_PROCESS_VIDEO_RESULT")

	# S3
	S3_ENDPOINT_URL: str | None = Field(default=None, alias="S3_ENDPOINT_URL")
	S3_PUBLIC_URL: str | None = Field(default=None, alias="S3_PUBLIC_URL")  # Public URL for presigned URLs
	S3_REGION: str | None = Field(default="us-east-1", alias="S3_REGION")
	S3_ACCESS_KEY_ID: str | None = Field(default=None, alias="S3_ACCESS_KEY_ID")
	S3_SECRET_ACCESS_KEY: str | None = Field(default=None, alias="S3_SECRET_ACCESS_KEY")
	S3_BUCKET_PRIVATE: str | None = Field(default=None, alias="S3_BUCKET_PRIVATE")

	# Replicate
	REPLICATE_API_KEY: str | None = Field(default=None, alias="REPLICATE_API_KEY")
	
	# Google AI (Veo)
	GOOGLE_AI_API_KEY: str = Field(default="", alias="GOOGLE_AI_API_KEY")
	GOOGLE_AI_PROXY_URL: str | None = Field(default=None, alias="GOOGLE_AI_PROXY_URL")  # Format: https://user:pass@host:port

	# LaoZhang AI (Sora 2 Enhanced)
	LAO_API_KEY: str | None = Field(default=None, alias="LAO_API_KEY")

	# Logging
	LOG_LEVEL: str = Field(default="INFO", alias="LOG_LEVEL")


settings = Settings()
