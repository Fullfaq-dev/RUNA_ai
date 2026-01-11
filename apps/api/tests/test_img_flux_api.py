import importlib

import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_flux_models_and_preferences(monkeypatch):
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")

    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", follow_redirects=True) as ac:
        m = await ac.get("/api/img/flux/models")
        assert m.status_code == 200
        models = m.json()["models"]
        assert len(models) > 0
        mid = models[0]["id"]

        ok = await ac.post("/api/img/flux/preferences", json={
            "modelId": mid, "parallel": 2, "seedRandom": True, "aspect": "1:1", "cfg": 3.5, "steps": 28, "refStrength": 50
        })
        assert ok.status_code == 200

        bad = await ac.post("/api/img/flux/preferences", json={
            "modelId": "unknown", "parallel": 1, "seedRandom": True, "aspect": "1:1", "cfg": 3.0, "steps": 10, "refStrength": 50
        })
        assert bad.status_code == 400


@pytest.mark.asyncio
async def test_flux_generate_uses_provider(monkeypatch):
	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app
	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test") as ac:
		r = await ac.post("/api/img/flux/generate", json={"prompt": "a cat", "width": 256, "height": 256})
		assert r.status_code == 200
		assert r.json()["url"].startswith("s3://")


