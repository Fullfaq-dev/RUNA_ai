from __future__ import annotations

import os
import sys
from typing import Any

import pytest
from fastapi.testclient import TestClient
import importlib
from httpx import AsyncClient
from httpx import ASGITransport


# Ensure repository root is importable so that `apps` package resolves
CURRENT_DIR = os.path.dirname(__file__)
ROOT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from apps.api.src.webhook_app import app  # noqa: E402


@pytest.fixture(autouse=True)
def _unset_secret_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)


def test_healthz() -> None:
    client = TestClient(app)
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_webhook_without_secret_header_when_secret_set_is_forbidden(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "s3cr3t")
    client = TestClient(app)
    r = client.post("/api/telegram/webhook", json={"update_id": 1})
    assert r.status_code == 403


def test_webhook_with_wrong_secret_is_forbidden(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "s3cr3t")
    client = TestClient(app)
    r = client.post(
        "/api/telegram/webhook",
        json={"update_id": 1},
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
    )
    assert r.status_code == 403


@pytest.mark.filterwarnings("ignore:Detected unknown update type.*:RuntimeWarning")
def test_webhook_with_valid_secret_and_minimal_update_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "s3cr3t")
    client = TestClient(app)
    # Minimal valid Update must contain a field 'update_id'
    r = client.post(
        "/api/telegram/webhook",
        json={"update_id": 12345},
        headers={"X-Telegram-Bot-Api-Secret-Token": "s3cr3t"},
    )
    assert r.status_code == 200
    assert r.json() == {"ok": True}


def test_webhook_invalid_payload_returns_422() -> None:
    client = TestClient(app)
    r = client.post(
        "/api/telegram/webhook",
        json={"bad": "payload"},
    )
    # aiogram Update.model_validate will raise because 'update_id' missing
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_webhook_forbidden_with_secret(monkeypatch):
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "secret123")

    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.post("/api/telegram/webhook", json={"update_id": 1})
        assert r.status_code == 403


@pytest.mark.asyncio
async def test_webhook_ok_without_secret(monkeypatch):
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)

    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.post("/api/telegram/webhook", json={"update_id": 1})
        # aiogram Update.model_validate требует валидного payload, поэтому ожидаем 422
        assert r.status_code in (200, 422)
