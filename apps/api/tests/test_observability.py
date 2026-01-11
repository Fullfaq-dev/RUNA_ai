import importlib
import logging
import io
import asyncio

import pytest
from httpx import AsyncClient
from httpx import ASGITransport


@pytest.mark.asyncio
async def test_json_logging_and_metrics(monkeypatch):
	monkeypatch.setenv("TESTING", "1")
	monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")
	# включаем прометеус
	monkeypatch.setenv("ENABLE_PROMETHEUS", "1")
	monkeypatch.setenv("PROMETHEUS_METRICS_PATH", "/metrics")

	# перезагружаем приложение
	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app

	# Подготовка логгера для захвата
	log_stream = io.StringIO()
	h = logging.StreamHandler(log_stream)
	logger = logging.getLogger("mitai.api")
	logger.handlers = []
	logger.addHandler(h)
	logger.setLevel("INFO")

	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test", follow_redirects=True) as ac:
		# healthz должен вернуть 200 и сгенерировать лог
		r = await ac.get("/healthz")
		assert r.status_code == 200
		await r.aread()
		await r.aclose()
		# metrics
		metrics_path = "/metrics"
		async with ac.stream("GET", metrics_path) as rm:
			assert rm.status_code == 200
			body = await rm.aread()
		# стандартные метрики клиента Python присутствуют
		assert "python_info" in body.decode()

	# лог должен содержать JSON-строку со статусом 200
	logged = log_stream.getvalue()
	assert "\"status\": 200" in logged

	# закрываем транспорт ASGI после использования
	await transport.aclose()
