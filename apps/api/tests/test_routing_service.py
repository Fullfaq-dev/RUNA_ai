import importlib

import pytest


@pytest.mark.asyncio
async def test_decide_text_route(monkeypatch):
	monkeypatch.setenv("MITAI_ROUTE_TEXT_LEN_THRESHOLDS", "100,200")
	monkeypatch.setenv("MITAI_ROUTE_TIMEOUT_MS", "30000")
	monkeypatch.setenv("MITAI_ROUTE_MAX_COST_USD", "0.1")

	runtime_module = importlib.import_module("apps.api.src.config.runtime")
	importlib.reload(runtime_module)

	routing_module = importlib.import_module("apps.api.src.domain.routing")
	importlib.reload(routing_module)

	service = importlib.import_module("apps.api.src.domain.routing_service")
	importlib.reload(service)

	dec = service.decide_text_route("x" * 50, estimated_cost_usd=0.05)
	assert dec.text_tier == 0
	assert dec.timeout_ms == 30000
	assert dec.allowed_by_cost is True
	assert dec.fell_back is False

	dec2 = service.decide_text_route("x" * 201, estimated_cost_usd=0.2, custom_timeout_ms=5000)
	# Превышение стоимости приводит к fallback на tier=0
	assert dec2.text_tier == 0
	assert dec2.timeout_ms == 5000
	assert dec2.allowed_by_cost is False
	assert dec2.fell_back is True
