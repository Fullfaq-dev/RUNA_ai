from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ApiS3Settings(BaseSettings):
	model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', case_sensitive=False, extra='ignore')
	S3_ENDPOINT_URL: str | None = Field(default=None, alias='S3_ENDPOINT_URL')
	S3_PUBLIC_URL: str | None = Field(default=None, alias='S3_PUBLIC_URL')
	S3_REGION_NAME: str | None = Field(default=None, alias='S3_REGION_NAME')
	S3_REGION: str | None = Field(default=None, alias='S3_REGION')
	S3_ACCESS_KEY_ID: str | None = Field(default=None, alias='S3_ACCESS_KEY_ID')
	S3_SECRET_ACCESS_KEY: str | None = Field(default=None, alias='S3_SECRET_ACCESS_KEY')
	S3_BUCKET: str | None = Field(default=None, alias='S3_BUCKET')
	S3_BUCKET_PRIVATE: str | None = Field(default=None, alias='S3_BUCKET_PRIVATE')

	def get_region(self) -> str | None:
		return self.S3_REGION or self.S3_REGION_NAME

	def get_bucket(self) -> str | None:
		return self.S3_BUCKET_PRIVATE or self.S3_BUCKET
