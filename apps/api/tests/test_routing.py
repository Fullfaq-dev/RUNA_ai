import importlib

import pytest


def test_choose_text_tier_defaults(monkeypatch):
	monkeypatch.setenv("MITAI_ROUTE_TEXT_LEN_THRESHOLDS", "2000,8000")
	runtime_module = importlib.import_module("apps.api.src.config.runtime")
	importlib.reload(runtime_module)

	routing = importlib.import_module("apps.api.src.domain.routing")
	importlib.reload(routing)

	assert routing.choose_text_tier("") == 0
	assert routing.choose_text_tier("x" * 2000) == 0
	assert routing.choose_text_tier("x" * 2001) == 1
	assert routing.choose_text_tier("x" * 8000) == 1
	assert routing.choose_text_tier("x" * 8001) == 2


def test_choose_timeout_and_cost(monkeypatch):
	monkeypatch.setenv("MITAI_ROUTE_TIMEOUT_MS", "25000")
	monkeypatch.setenv("MITAI_ROUTE_MAX_COST_USD", "0.05")
	runtime_module = importlib.import_module("apps.api.src.config.runtime")
	importlib.reload(runtime_module)
	routing = importlib.import_module("apps.api.src.domain.routing")
	importlib.reload(routing)

	assert routing.choose_timeout_ms() == 25000
	assert routing.choose_timeout_ms(1234) == 1234
	assert routing.allow_cost(0.01) is True
	assert routing.allow_cost(0.05) is True
	assert routing.allow_cost(0.06) is False
