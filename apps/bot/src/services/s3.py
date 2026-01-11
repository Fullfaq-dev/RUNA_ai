from __future__ import annotations

from typing import Optional
import logging

import aioboto3
import urllib.parse as _urlparse

from apps.bot.src.config.settings import settings

logger = logging.getLogger(__name__)


class S3Client:
	def __init__(self) -> None:
		self._session = aioboto3.Session()

	async def _client(self):
		from botocore.config import Config
		return self._session.client(
			"s3",
			region_name=settings.S3_REGION,
			endpoint_url=settings.S3_ENDPOINT_URL,
			aws_access_key_id=settings.S3_ACCESS_KEY_ID,
			aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY,
			config=Config(signature_version='s3v4', s3={'addressing_style': 'path'}),
		)

	async def presign_put(self, key: str, content_type: str, expires_s: int = 900, tags: Optional[dict[str, str]] = None) -> str:
		client_cm = await self._client()
		async with client_cm as s3:
			params = {
				"Bucket": settings.S3_BUCKET_PRIVATE,
				"Key": key,
				"ContentType": content_type,
			}
			if tags:
				# Tagging must be URL-encoded key=value pairs joined by '&'
				tag_qs = "&".join(f"{_urlparse.quote_plus(k)}={_urlparse.quote_plus(v)}" for k, v in tags.items())
				params["Tagging"] = tag_qs
			url = await s3.generate_presigned_url(
				ClientMethod="put_object",
				Params=params,
				ExpiresIn=expires_s,
			)
			return url

	async def presign_get(self, key: str, expires_s: int = 900, response_content_type: Optional[str] = None) -> str:
		"""
		Generate public URL for object (bucket is public, no signature needed).
		"""
		# Use public URL if configured
		base_url = settings.S3_PUBLIC_URL or settings.S3_ENDPOINT_URL
		bucket = settings.S3_BUCKET_PRIVATE
		
		# Simple public URL: https://mitaiapp.ru/storage/mitai-private/avatars/xxx/profile.jpg
		return f"{base_url}/{bucket}/{key}"

	async def download_file(self, key: str) -> bytes:
		"""Download file from S3 and return as bytes."""
		client_cm = await self._client()
		async with client_cm as s3:
			try:
				response = await s3.get_object(
					Bucket=settings.S3_BUCKET_PRIVATE,
					Key=key
				)
				async with response['Body'] as stream:
					return await stream.read()
			except Exception as e:
				logger.error(f"Failed to download file from S3: {key}, error: {e}")
				raise

	async def health_check(self) -> bool:
		"""Check if S3/MinIO is accessible."""
		try:
			client_cm = await self._client()
			async with client_cm as s3:
				await s3.list_buckets()
				return True
		except Exception:
			return False

	async def upload_file(self, key: str, file_data: bytes, content_type: str) -> None:
		"""Upload file data to S3."""
		client_cm = await self._client()
		async with client_cm as s3:
			await s3.put_object(
				Bucket=settings.S3_BUCKET_PRIVATE,
				Key=key,
				Body=file_data,
				ContentType=content_type,
			)

	async def delete_object(self, key: str) -> None:
		"""Delete an object from S3."""
		client_cm = await self._client()
		async with client_cm as s3:
			await s3.delete_object(
				Bucket=settings.S3_BUCKET_PRIVATE,
				Key=key,
			)
