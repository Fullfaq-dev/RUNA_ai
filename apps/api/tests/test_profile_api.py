import importlib
from tortoise import Tortoise
from apps.api.src.config.tortoise import get_tortoise_config  # noqa: E402

import pytest
from httpx import AsyncClient
from httpx import ASGITransport
from apps.api.src.domain.models import User
from apps.api.src.routes.security import create_jwt


@pytest.mark.asyncio
async def test_me_upsert_and_get(monkeypatch):
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")

    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", follow_redirects=True) as ac:
        # init db
        cfg = get_tortoise_config()
        await Tortoise.init(config=cfg)
        await Tortoise.generate_schemas()
        # create user and token
        user = await User.create(tg_id=1001, username="alice", lang="en")
        token = create_jwt(str(user.id))
        headers = {"Authorization": f"Bearer {token}"}

        # get profile via JWT
        g = await ac.get("/api/me/", headers=headers)
        assert g.status_code == 200
        data = g.json()
        assert data["id"] == str(user.id)
        assert data["username"] == "alice"

        # upsert me (update username) via JWT
        r = await ac.post("/api/me/", headers=headers, json={"tg_id": 1001, "username": "alice2", "lang": "en"})
        assert r.status_code == 200
        me = r.json()
        assert me["username"] == "alice2"

        # get by tg again (auth required)
        g2 = await ac.get("/api/me/1001", headers=headers)
        assert g2.status_code == 200
        data2 = g2.json()
        assert data2["username"] == "alice2"


