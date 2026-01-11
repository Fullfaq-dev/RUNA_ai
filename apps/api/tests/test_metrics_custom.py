import importlib
import pytest
from httpx import AsyncClient
from httpx import ASGITransport
from tortoise import Tortoise


async def _ensure_db_inited():
	from apps.api.src.config.tortoise import get_tortoise_config
	cfg = get_tortoise_config()
	await Tortoise.init(config=cfg)
	await Tortoise.generate_schemas()


@pytest.mark.asyncio
async def test_custom_metrics_present(monkeypatch):
	monkeypatch.setenv("TESTING", "1")
	monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")
	monkeypatch.setenv("ENABLE_PROMETHEUS", "1")
	monkeypatch.setenv("PROMETHEUS_METRICS_PATH", "/metrics")
	# форсируем жёсткий лимит стоимости для фоллбека
	monkeypatch.setenv("MITAI_ROUTE_MAX_COST_USD", "0.01")

	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app

	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test", follow_redirects=True) as ac:
		# init db and create user for FK
		await _ensure_db_inited()
		from apps.api.src.domain.models import User
		from uuid import uuid4
		user_id = uuid4()
		await User.create(id=user_id, tg_id=999)
		# healthz
		r = await ac.get("/healthz")
		assert r.status_code == 200
		await r.aread()
		await r.aclose()

		# routing: должен установить fell_back=true
		rt = await ac.post("/api/route/text", json={"text": "x" * 10, "estimated_cost_usd": 10.0, "timeout_ms": 1000})
		assert rt.status_code == 200
		await rt.aread()
		await rt.aclose()

		# usage log
		u = await ac.post("/api/usage/log", json={"user_id": str(user_id), "modality": "text", "units": 1, "cost_cents": 1})
		assert u.status_code == 200
		await u.aread()
		await u.aclose()

		# metrics
		m = await ac.get("/metrics")
		assert m.status_code == 200
		body = (await m.aread()).decode()
		assert "mitai_http_requests_total" in body
		assert "mitai_routing_text_decisions_total" in body and "fell_back=\"true\"" in body
		assert "mitai_usage_logs_total" in body

