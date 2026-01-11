import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))


@pytest.mark.asyncio
async def test_s3_avatar_deleted_on_webapp_photo_url(monkeypatch):
	"""Test that S3 avatar is deleted when WebApp provides photo_url."""
	from apps.api.src.routes.auth import router, generate_user_token  # noqa: E402
	from apps.api.src.domain.models import User  # noqa: E402
	from apps.api.src.config.api import get_api_settings  # noqa: E402
	from tortoise import Tortoise  # noqa: E402
	from fastapi.testclient import TestClient  # noqa: E402
	from fastapi import FastAPI  # noqa: E402
	
	# Setup test DB
	await Tortoise.init(
		db_url="sqlite://:memory:",
		modules={"models": ["apps.api.src.domain.models"]},
	)
	await Tortoise.generate_schemas()
	
	# Mock settings
	monkeypatch.setenv("TELEGRAM_TOKEN", "123:ABC")
	monkeypatch.setenv("JWT_SECRET", "test_secret")
	
	# Create test user with S3 avatar URL
	token = generate_user_token()
	user = await User.create(
		tg_id=12345,
		username="testuser",
		avatar_url="https://s3.example.com/mitai-private/avatars/user-123/profile.jpg?signature=old",
		lang="ru",
		token=token,
	)
	
	# Mock initData validation
	mock_tg_user = MagicMock()
	mock_tg_user.id = 12345
	mock_tg_user.username = "testuser"
	mock_tg_user.photo_url = "https://t.me/i/userpic/320/abc123.jpg"
	mock_tg_user.language_code = "ru"
	
	mock_parsed = MagicMock()
	mock_parsed.user = mock_tg_user
	
	# Mock S3 delete
	mock_s3_delete = AsyncMock()
	
	with patch("apps.api.src.routes.auth.safe_parse_webapp_init_data", return_value=mock_parsed):
		with patch("apps.api.src.routes.auth.S3Client") as mock_s3_class:
			mock_s3 = AsyncMock()
			mock_s3_class.return_value = mock_s3
			mock_s3.delete_object = mock_s3_delete
			
			# Create FastAPI app
			app = FastAPI()
			app.include_router(router)
			
			# Make request
			from fastapi.testclient import TestClient
			client = TestClient(app)
			
			response = client.post(
				"/api/auth/telegram",
				json={"initDataRaw": "fake_init_data"}
			)
			
			# Verify response
			assert response.status_code == 200
			data = response.json()
			assert data["user"]["avatar_url"] == "https://t.me/i/userpic/320/abc123.jpg"
			
			# Verify S3 delete was called
			mock_s3_delete.assert_called_once()
			call_args = mock_s3_delete.call_args
			assert "avatars/user-123/profile.jpg" in call_args.args[0]
	
	await Tortoise.close_connections()


@pytest.mark.asyncio
async def test_no_s3_delete_for_non_s3_avatar():
	"""Test that S3 delete is not called for non-S3 avatar URLs."""
	from apps.api.src.routes.auth import router, generate_user_token  # noqa: E402
	from apps.api.src.domain.models import User  # noqa: E402
	from tortoise import Tortoise  # noqa: E402
	from fastapi import FastAPI  # noqa: E402
	from fastapi.testclient import TestClient  # noqa: E402
	
	# Setup test DB
	await Tortoise.init(
		db_url="sqlite://:memory:",
		modules={"models": ["apps.api.src.domain.models"]},
	)
	await Tortoise.generate_schemas()
	
	# Create test user with Telegram CDN avatar (no S3)
	token = generate_user_token()
	user = await User.create(
		tg_id=12345,
		username="testuser",
		avatar_url="https://t.me/i/userpic/320/xyz789.jpg",
		lang="ru",
		token=token,
	)
	
	# Mock initData validation
	mock_tg_user = MagicMock()
	mock_tg_user.id = 12345
	mock_tg_user.username = "testuser"
	mock_tg_user.photo_url = "https://t.me/i/userpic/320/abc123.jpg"  # Different URL
	mock_tg_user.language_code = "ru"
	
	mock_parsed = MagicMock()
	mock_parsed.user = mock_tg_user
	
	# Mock S3 delete
	mock_s3_delete = AsyncMock()
	
	with patch("apps.api.src.routes.auth.safe_parse_webapp_init_data", return_value=mock_parsed):
		with patch("apps.api.src.routes.auth.S3Client") as mock_s3_class:
			mock_s3 = AsyncMock()
			mock_s3_class.return_value = mock_s3
			mock_s3.delete_object = mock_s3_delete
			
			# Create FastAPI app
			app = FastAPI()
			app.include_router(router)
			
			# Make request
			client = TestClient(app)
			response = client.post(
				"/api/auth/telegram",
				json={"initDataRaw": "fake_init_data"}
			)
			
			# Verify response
			assert response.status_code == 200
			
			# S3 delete should NOT be called (URL doesn't start with avatars/)
			mock_s3_delete.assert_not_called()
	
	await Tortoise.close_connections()

