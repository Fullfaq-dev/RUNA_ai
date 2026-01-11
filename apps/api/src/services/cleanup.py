from __future__ import annotations

from datetime import datetime, timedelta, UTC
from typing import Iterable, List

from apps.api.src.config.runtime import RuntimeSettings
from apps.api.src.domain.models import Attachment
from apps.api.src.services.s3 import S3Client
from apps.api.src.config.s3 import ApiS3Settings


async def _get_s3() -> S3Client:
	s = ApiS3Settings()
	return S3Client(s.S3_ENDPOINT_URL, s.get_region(), s.S3_ACCESS_KEY_ID, s.S3_SECRET_ACCESS_KEY, s.get_bucket() or "", s.S3_PUBLIC_URL)


async def cleanup_expired_attachments(now: datetime | None = None) -> List[str]:
	"""Удаляет из S3 и БД вложения старше TTL; возвращает список удалённых ключей.
	Видео файлы используют отдельный TTL (MITAI_VIDEO_RETENTION_DAYS).
	"""
	if now is None:
		now = datetime.now(UTC)
	settings = RuntimeSettings()
	general_cutoff = now - timedelta(days=int(settings.MITAI_ATTACHMENT_RETENTION_DAYS))
	video_cutoff = now - timedelta(days=int(settings.MITAI_VIDEO_RETENTION_DAYS))
	# Выбираем старые видео и старые не‑видео отдельно
	videos: List[Attachment] = await Attachment.filter(created_at__lt=video_cutoff, mime__istartswith="video/").all()
	others: List[Attachment] = await Attachment.filter(created_at__lt=general_cutoff).exclude(mime__istartswith="video/").all()
	to_delete = videos + others
	keys: List[str] = []
	for a in to_delete:
		keys.append(a.s3_key)
		s3 = await _get_s3()
		await s3.delete_object(a.s3_key)
		await a.delete()
	return keys
