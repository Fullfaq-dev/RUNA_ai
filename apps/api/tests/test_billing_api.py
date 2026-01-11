import importlib
from tortoise import Tortoise
from apps.api.src.config.tortoise import get_tortoise_config  # noqa: E402

import pytest
from httpx import AsyncClient
from httpx import ASGITransport


@pytest.mark.asyncio
async def test_billing_summary(monkeypatch):
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")
    # route fallback thresholds
    monkeypatch.setenv("MITAI_ROUTE_MAX_COST_USD", "0.01")

    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", follow_redirects=True) as ac:
        cfg = get_tortoise_config()
        await Tortoise.init(config=cfg)
        await Tortoise.generate_schemas()
        # create user + token
        from apps.api.src.domain.models import User
        from apps.api.src.routes.security import create_jwt
        u = await User.create(tg_id=2002)
        token = create_jwt(str(u.id))
        headers = {"Authorization": f"Bearer {token}"}
        user_id = str(u.id)

        # add usage via existing API
        u1 = await ac.post("/api/usage/log", headers=headers, json={"user_id": user_id, "modality": "text", "units": 1, "cost_cents": 5})
        assert u1.status_code == 200
        u2 = await ac.post("/api/usage/log", headers=headers, json={"user_id": user_id, "modality": "img", "units": 1, "cost_cents": 15})
        assert u2.status_code == 200

        # billing summary
        s = await ac.get(f"/api/billing/summary/{user_id}", headers=headers)
        assert s.status_code == 200
        body = s.json()
        assert body["text"] == 5
        assert body["img"] == 15
        assert body["total"] == 20


