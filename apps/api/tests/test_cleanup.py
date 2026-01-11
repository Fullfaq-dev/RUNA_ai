import importlib
from datetime import datetime, timedelta, UTC
import uuid

import pytest
from tortoise import Tortoise


@pytest.mark.asyncio
async def test_cleanup_expired_attachments(monkeypatch):
	monkeypatch.setenv("TESTING", "1")
	monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")
	monkeypatch.setenv("S3_BUCKET", "test-bucket")

	# Мок S3 delete
	import apps.api.src.services.s3 as s3mod
	class DummyS3:
		async def delete_object(self, key: str) -> None:
			return None
	monkeypatch.setattr(s3mod, "S3Client", lambda *a, **k: DummyS3())

	# Инициализация БД и моделей
	from apps.api.src.config.tortoise import get_tortoise_config
	cfg = get_tortoise_config()
	await Tortoise.init(config=cfg)
	await Tortoise.generate_schemas()

	from apps.api.src.domain.models import User, Attachment, Message, Dialog
	user_id = uuid.uuid4()
	await User.create(id=user_id, tg_id=1)
	dialog_id = uuid.uuid4()
	await Dialog.create(id=dialog_id, user_id=user_id, title="d1")
	msg = await Message.create(dialog_id=dialog_id, role="user", text="hi")

	# старое фото > 30д, новое фото 20д
	old_time = datetime.now(UTC) - timedelta(days=40)
	mid_time = datetime.now(UTC) - timedelta(days=20)
	old_att = await Attachment.create(message_id=msg.id, s3_key="old/key", mime="image/png", size=10, created_at=old_time)
	mid_att = await Attachment.create(message_id=msg.id, s3_key="mid/key", mime="image/png", size=10, created_at=mid_time)
	# видео старше 8д (TTL 7)
	old_video_time = datetime.now(UTC) - timedelta(days=8)
	old_vid = await Attachment.create(message_id=msg.id, s3_key="old/video", mime="video/mp4", size=10, created_at=old_video_time)

	cleanup = importlib.import_module("apps.api.src.services.cleanup")
	deleted = await cleanup.cleanup_expired_attachments(now=datetime.now(UTC))
	assert "old/key" in deleted
	assert "old/video" in deleted
	# старые удалены
	assert await Attachment.filter(s3_key="old/key").count() == 0
	assert await Attachment.filter(s3_key="old/video").count() == 0
	# 20‑дневное фото не удалено
	assert await Attachment.filter(s3_key="mid/key").count() == 1
