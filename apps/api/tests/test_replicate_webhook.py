import pytest
import importlib
from httpx import AsyncClient, ASGITransport
from tortoise import Tortoise
from unittest.mock import MagicMock
import sys

# Ensure mocks are present
if "cv2" not in sys.modules:
    sys.modules["cv2"] = MagicMock()
if "numpy" not in sys.modules:
    sys.modules["numpy"] = MagicMock()

async def _ensure_db_inited():
    from apps.api.src.config.tortoise import get_tortoise_config
    cfg = get_tortoise_config()
    # Force in-memory sqlite for tests
    cfg["connections"]["default"] = "sqlite://:memory:"
    
    try:
        await Tortoise.close_connections()
    except Exception:
        pass
        
    await Tortoise.init(config=cfg)
    await Tortoise.generate_schemas()

@pytest.mark.asyncio
async def test_flux_webhook_success(monkeypatch):
    """Test successful FLUX generation webhook."""
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")
    monkeypatch.setenv("REPLICATE_API_KEY", "test_key")
    monkeypatch.setenv("TELEGRAM_TOKEN", "test_token")

    # Reload app to pick up env vars and mocks
    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app
    
    # Initialize DB
    await _ensure_db_inited()
    
    from apps.api.src.domain.models import FluxPrediction, User
    
    # Create test user and prediction
    user = await User.create(tg_id=12345, first_name="Test")
    prediction = await FluxPrediction.create(
        prediction_id="test-pred-123",
        user_id=user.id,
        tg_id=12345,
        chat_id=12345,
        prompt="test prompt",
        model_id="flux-schnell",
        status="starting"
    )
    
    # Webhook payload for success
    payload = {
        "id": "test-pred-123",
        "status": "succeeded",
        "output": ["https://example.com/image1.png"]
    }
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/replicate/webhook/flux",
            json=payload
        )
    
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    
    # Check prediction was updated
    updated_prediction = await FluxPrediction.get(prediction_id="test-pred-123")
    assert updated_prediction.status == "succeeded"
    assert updated_prediction.completed_at is not None
    
    await Tortoise.close_connections()

@pytest.mark.asyncio
async def test_flux_webhook_failure(monkeypatch):
    """Test failed FLUX generation webhook."""
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")
    monkeypatch.setenv("REPLICATE_API_KEY", "test_key")
    monkeypatch.setenv("TELEGRAM_TOKEN", "test_token")

    # Reload app
    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app
    
    # Initialize DB
    await _ensure_db_inited()
    
    from apps.api.src.domain.models import FluxPrediction, User
    
    # Create test user and prediction
    user = await User.create(tg_id=12345, first_name="Test")
    prediction = await FluxPrediction.create(
        prediction_id="test-pred-456",
        user_id=user.id,
        tg_id=12345,
        chat_id=12345,
        prompt="test prompt",
        model_id="flux-schnell",
        status="starting"
    )
    
    # Webhook payload for failure
    payload = {
        "id": "test-pred-456",
        "status": "failed",
        "error": "Out of memory"
    }
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/replicate/webhook/flux",
            json=payload
        )
    
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    
    # Check prediction was updated
    updated_prediction = await FluxPrediction.get(prediction_id="test-pred-456")
    assert updated_prediction.status == "failed"
    assert updated_prediction.completed_at is not None
    
    await Tortoise.close_connections()

@pytest.mark.asyncio
async def test_flux_webhook_not_found(monkeypatch):
    """Test webhook for non-existent prediction."""
    monkeypatch.setenv("TESTING", "1")
    monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")
    
    # Reload app
    app_module = importlib.import_module("apps.api.src.webhook_app")
    importlib.reload(app_module)
    app = app_module.app
    
    # Initialize DB
    await _ensure_db_inited()
    
    payload = {
        "id": "non-existent-pred",
        "status": "succeeded",
        "output": ["https://example.com/image1.png"]
    }
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/replicate/webhook/flux",
            json=payload
        )
    
    # Should still return 200 to acknowledge receipt
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    
    await Tortoise.close_connections()
