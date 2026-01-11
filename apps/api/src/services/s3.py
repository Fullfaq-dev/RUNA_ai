from __future__ import annotations

from typing import Optional

import aioboto3
from botocore.config import Config


class S3Client:
	def __init__(self, endpoint_url: Optional[str], region_name: Optional[str], access_key_id: Optional[str], secret_access_key: Optional[str], bucket: str, public_url: Optional[str] = None):
		self._endpoint_url = endpoint_url
		self._region_name = region_name
		self._access_key_id = access_key_id
		self._secret_access_key = secret_access_key
		self._bucket = bucket
		self._public_url = public_url
		self._session = aioboto3.Session()

	def _get_client_context(self):
		"""Create S3 client context manager with proper MinIO configuration."""
		return self._session.client(
			"s3",
			endpoint_url=self._endpoint_url,
			region_name=self._region_name,
			aws_access_key_id=self._access_key_id,
			aws_secret_access_key=self._secret_access_key,
			config=Config(signature_version='s3v4', s3={'addressing_style': 'path'}),
		)

	async def presign_put(self, key: str, expires_in: int = 3600, content_type: Optional[str] = None) -> str:
		async with self._get_client_context() as s3:
			params = {"Bucket": self._bucket, "Key": key}
			if content_type:
				params["ContentType"] = content_type
			return await s3.generate_presigned_url(
				ClientMethod="put_object",
				Params=params,
				ExpiresIn=expires_in,
			)

	async def presign_get(self, key: str, expires_in: int = 3600) -> str:
		async with self._get_client_context() as s3:
			url = await s3.generate_presigned_url(
				ClientMethod="get_object",
				Params={"Bucket": self._bucket, "Key": key},
				ExpiresIn=expires_in,
			)
			if self._public_url and self._endpoint_url:
				return url.replace(self._endpoint_url, self._public_url)
			return url

	async def delete_object(self, key: str) -> None:
		async with self._get_client_context() as s3:
			await s3.delete_object(Bucket=self._bucket, Key=key)

	async def upload_file(self, key: str, file_data: bytes, content_type: str) -> None:
		"""Upload file data to S3."""
		async with self._get_client_context() as s3:
			await s3.put_object(
				Bucket=self._bucket,
				Key=key,
				Body=file_data,
				ContentType=content_type,
			)
