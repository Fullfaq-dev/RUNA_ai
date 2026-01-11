import importlib

import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_route_text_api(monkeypatch):
	monkeypatch.setenv("MITAI_ROUTE_TEXT_LEN_THRESHOLDS", "10,20")
	monkeypatch.setenv("MITAI_ROUTE_TIMEOUT_MS", "12345")
	monkeypatch.setenv("MITAI_ROUTE_MAX_COST_USD", "0.05")

	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app

	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test") as ac:
		# allowed cost, short text -> tier 0
		resp = await ac.post("/api/route/text", json={"text": "hello", "estimated_cost_usd": 0.01})
		assert resp.status_code == 200
		data = resp.json()
		assert data["text_tier"] == 0
		assert data["timeout_ms"] == 12345
		assert data["allowed_by_cost"] is True
		assert data.get("fell_back") is False

		# not allowed cost -> fallback to tier 0
		resp = await ac.post("/api/route/text", json={"text": "x" * 21, "estimated_cost_usd": 0.2, "timeout_ms": 5000})
		assert resp.status_code == 200
		data = resp.json()
		assert data["text_tier"] == 0
		assert data["timeout_ms"] == 5000
		assert data["allowed_by_cost"] is False
		assert data.get("fell_back") is True
