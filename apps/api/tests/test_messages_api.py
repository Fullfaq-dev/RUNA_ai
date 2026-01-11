import importlib
import uuid

import pytest
from httpx import AsyncClient, ASGITransport
from tortoise import Tortoise


async def _ensure_db_inited():
	from apps.api.src.config.tortoise import get_tortoise_config
	cfg = get_tortoise_config()
	await Tortoise.init(config=cfg)
	await Tortoise.generate_schemas()


@pytest.mark.asyncio
async def test_messages_crud_flow(monkeypatch):
	monkeypatch.setenv("TESTING", "1")
	monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")

	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app

	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test") as ac:
		await _ensure_db_inited()

		from apps.api.src.domain.models import User, Dialog

		user_id = uuid.uuid4()
		dialog_id = uuid.uuid4()
		await User.create(id=user_id, tg_id=123456789)
		await Dialog.create(id=dialog_id, user_id=user_id, title="D1")

		# Список пуст
		resp = await ac.get(f"/api/messages/{dialog_id}")
		assert resp.status_code == 200
		assert resp.json() == []

		# Создание
		payload = {"dialog_id": str(dialog_id), "role": "user", "text": "hello"}
		resp = await ac.post("/api/messages/", json=payload)
		assert resp.status_code == 200
		m = resp.json()
		assert m["dialog_id"] == str(dialog_id)
		assert m["role"] == "user"
		assert m["text"] == "hello"
		mid = m["id"]

		# Список с одним элементом
		resp = await ac.get(f"/api/messages/{dialog_id}")
		assert resp.status_code == 200
		items = resp.json()
		assert isinstance(items, list) and len(items) == 1

		# Удаление
		resp = await ac.delete(f"/api/messages/{mid}")
		assert resp.status_code == 200
		assert resp.json() == {"ok": True}

		# Список снова пуст
		resp = await ac.get(f"/api/messages/{dialog_id}")
		assert resp.status_code == 200
		assert resp.json() == []
