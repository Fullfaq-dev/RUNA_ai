import importlib

import pytest
from httpx import AsyncClient
from httpx import ASGITransport
from tortoise import Tortoise


@pytest.mark.asyncio
async def test_text_models_endpoint(monkeypatch):
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")

    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.get("/api/text/models")
        assert r.status_code == 200
        j = r.json()
        assert isinstance(j.get("models"), list)
        # Проверяем, что список содержит хотя бы первую ожидаемую модель
        ids = [m.get("id") for m in j["models"]]
        assert "gpt-5" in ids

@pytest.mark.asyncio
async def test_text_start_validation_and_create(monkeypatch):
	monkeypatch.setenv("TESTING", "1")
	monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")

	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app

	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test", follow_redirects=True) as ac:
		from apps.api.src.config.tortoise import get_tortoise_config
		cfg = get_tortoise_config()
		await Tortoise.init(config=cfg)
		await Tortoise.generate_schemas()

		# create user + token
		from apps.api.src.domain.models import User
		from apps.api.src.routes.security import create_jwt
		u = await User.create(tg_id=3003)
		token = create_jwt(str(u.id))
		headers = {"Authorization": f"Bearer {token}"}
		user_id = str(u.id)

		# too long instruction -> 422
		too_long = "x" * 3001
		bad = await ac.post("/api/text/start", headers=headers, json={"user_id": user_id, "instruction": too_long})
		assert bad.status_code == 422

		# ok
		ok = await ac.post("/api/text/start", headers=headers, json={"user_id": user_id, "instruction": "hello"})
		assert ok.status_code == 200
		j = ok.json()
		assert "dialog_id" in j


@pytest.mark.asyncio
async def test_text_generate_and_stream(monkeypatch):
	monkeypatch.setenv("TESTING", "1")
	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app
	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test") as ac:
		# non-stream generate
		r = await ac.post("/api/text/generate", json={"prompt": "Hi"})
		assert r.status_code == 200
		assert r.json()["text"].startswith("FAKE_TEXT:")
		# stream generate
		r2 = await ac.post("/api/text/generate-stream", json={"prompt": "Hi"})
		assert r2.status_code == 200
		assert r2.headers["content-type"].startswith("text/event-stream")
		# read small chunk
		body = r2.text
		assert "data: " in body


