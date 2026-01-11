from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from apps.api.src.config.s3 import ApiS3Settings
from apps.api.src.services.s3 import S3Client
from apps.api.src.services.attachments import AttachmentMeta, validate_attachment, AttachmentValidationError
from apps.api.src.lib.metrics import inc_s3_presign


class PresignOut(BaseModel):
	url: str


router = APIRouter(prefix="/api/s3", tags=["s3"])


def _client() -> S3Client:
	s = ApiS3Settings()
	bucket = s.get_bucket()
	if not bucket:
		raise HTTPException(status_code=500, detail="S3 bucket is not configured")
	return S3Client(s.S3_ENDPOINT_URL, s.get_region(), s.S3_ACCESS_KEY_ID, s.S3_SECRET_ACCESS_KEY, bucket, s.S3_PUBLIC_URL)


@router.get("/presign-put", response_model=PresignOut)
async def presign_put(
	key: str = Query(min_length=1),
	expires_in: int = 3600,
	content_type: Optional[str] = None,
	filename: Optional[str] = None,
	mime: Optional[str] = None,
	size_bytes: int = Query(ge=0),
) -> PresignOut:
	try:
		validate_attachment(AttachmentMeta(filename=filename, mime=mime or content_type, size_bytes=size_bytes))
	except AttachmentValidationError as e:
		raise HTTPException(status_code=422, detail=str(e)) from e
	except Exception as e:  # защита от неожиданных ошибок валидации
		raise HTTPException(status_code=422, detail=str(e)) from e
	client = _client()
	url = await client.presign_put(key=key, expires_in=expires_in, content_type=content_type)
	inc_s3_presign("put")
	return PresignOut(url=url)


@router.get("/presign-get", response_model=PresignOut)
async def presign_get(key: str = Query(min_length=1), expires_in: int = 3600) -> PresignOut:
	client = _client()
	url = await client.presign_get(key=key, expires_in=expires_in)
	inc_s3_presign("get")
	return PresignOut(url=url)
