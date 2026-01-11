import importlib

import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_veo_models_and_preferences(monkeypatch):
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")

    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", follow_redirects=True) as ac:
        m = await ac.get("/api/vid/veo/models")
        assert m.status_code == 200
        models = m.json()["models"]
        assert len(models) > 0
        mid = models[0]["id"]
        dur = models[0]["durations"][0]
        asp = models[0]["aspects"][0]

        ok = await ac.post("/api/vid/veo/preferences", json={
            "modelId": mid, "duration": dur, "aspect": asp
        })
        assert ok.status_code == 200

        bad = await ac.post("/api/vid/veo/preferences", json={
            "modelId": mid, "duration": "999s", "aspect": asp
        })
        assert bad.status_code == 400


@pytest.mark.asyncio
async def test_veo_generate_uses_provider(monkeypatch):
	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app
	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test") as ac:
		r = await ac.post("/api/vid/veo/generate", json={"prompt": "a dog", "durationSeconds": 3})
		assert r.status_code == 200
		assert r.json()["key"].startswith("s3://")


