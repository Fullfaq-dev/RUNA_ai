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
async def test_dialogs_crud_flow(monkeypatch):
	# Тестовая БД и флаг тестов
	monkeypatch.setenv("TESTING", "1")
	monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")

	# Импорт/перезагрузка приложения для применения env
	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app

	# Клиент с корректным ASGI транспортом (без устаревшего параметра app=...)
	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test") as ac:
		# Явно инициализируем ORM в тесте (lifespan ASGITransport может не запуститься)
		await _ensure_db_inited()

		from apps.api.src.domain.models import User

		user_id = uuid.uuid4()
		# Создаём пользователя для связки диалога
		await User.create(id=user_id, tg_id=123456789)

		# Список пуст
		resp = await ac.get(f"/api/dialogs/{user_id}")
		assert resp.status_code == 200
		assert resp.json() == []

		# Создание
		payload = {"user_id": str(user_id), "title": "First dialog", "provider_hint": None}
		resp = await ac.post("/api/dialogs/", json=payload)
		assert resp.status_code == 200
		data = resp.json()
		assert data["title"] == "First dialog"
		assert data["user_id"] == str(user_id)
		dialog_id = data["id"]

		# Список с одним элементом
		resp = await ac.get(f"/api/dialogs/{user_id}")
		assert resp.status_code == 200
		items = resp.json()
		assert isinstance(items, list) and len(items) == 1

		# Обновление
		resp = await ac.patch(f"/api/dialogs/{dialog_id}", json={"title": "Updated", "provider_hint": "fake"})
		assert resp.status_code == 200
		upd = resp.json()
		assert upd["title"] == "Updated"
		assert upd["provider_hint"] == "fake"

		# Удаление
		resp = await ac.delete(f"/api/dialogs/{dialog_id}")
		assert resp.status_code == 200
		assert resp.json() == {"ok": True}

		# Список снова пуст
		resp = await ac.get(f"/api/dialogs/{user_id}")
		assert resp.status_code == 200
		assert resp.json() == []
