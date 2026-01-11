import importlib

import pytest
from httpx import AsyncClient
from httpx import ASGITransport


@pytest.mark.asyncio
async def test_mj_options_and_preview(monkeypatch):
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")

    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test", follow_redirects=True) as ac:
        # options
        o = await ac.get("/api/img/mj/options")
        assert o.status_code == 200
        opts = o.json()
        assert "versions" in opts and len(opts["versions"]) > 0

        # preview ok
        p = await ac.post("/api/img/mj/prompt/preview", json={
            "prompt": "a cat",
            "version": opts["versions"][0],
            "style": opts["styles"][0],
            "quality": opts["qualities"][0],
            "ratio": opts["ratios"][0],
            "chaos": 10,
            "stylize": 200,
            "weird": 0,
            "exp": 1,
            "sref": "https://example.com/a.png",
            "sw": 100,
            "oref": "https://a.com/1.jpg, https://b.com/2.jpg",
            "ow": 200,
        })
        assert p.status_code == 200
        pr = p.json()["prompt"]
        assert "a cat" in pr and "--sref" in pr and "--oref" in pr

        # invalid oref scheme
        bad = await ac.post("/api/img/mj/prompt/preview", json={
            "prompt": "cat",
            "version": opts["versions"][0],
            "style": opts["styles"][0],
            "quality": opts["qualities"][0],
            "ratio": opts["ratios"][0],
            "oref": "ftp://bad.url"
        })
        assert bad.status_code == 422


