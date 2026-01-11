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
async def test_usage_log_and_summary(monkeypatch):
	monkeypatch.setenv("TESTING", "1")
	monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")

	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app

	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test") as ac:
		await _ensure_db_inited()

		from apps.api.src.domain.models import User
		user_id = uuid.uuid4()
		await User.create(id=user_id, tg_id=111)

		# Логи
		for _ in range(2):
			resp = await ac.post("/api/usage/log", json={"user_id": str(user_id), "modality": "text", "units": 100, "cost_cents": 5})
			assert resp.status_code == 200
		resp = await ac.post("/api/usage/log", json={"user_id": str(user_id), "modality": "image", "units": 1, "cost_cents": 20})
		assert resp.status_code == 200

		# Сводка
		resp = await ac.get(f"/api/usage/summary/{user_id}")
		assert resp.status_code == 200
		sumdata = resp.json()
		assert sumdata["text"] == 10  # 2 * 5
		assert sumdata["image"] == 20
		assert sumdata["total"] == 30
