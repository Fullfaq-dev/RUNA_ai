import importlib

import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_s3_presign_endpoints(monkeypatch):
	# Настройки окружения S3 и тестовой БД
	monkeypatch.setenv("TESTING", "1")
	monkeypatch.setenv("DATABASE_URL_TEST", "sqlite://:memory:")
	monkeypatch.setenv("S3_BUCKET_PRIVATE", "test-bucket")

	# Моки для aioboto3 Session.client
	import aioboto3
	class DummyClient:
		async def __aenter__(self):
			return self
		async def __aexit__(self, exc_type, exc, tb):
			return False
		async def generate_presigned_url(self, ClientMethod, Params, ExpiresIn):
			return f"https://fake/{ClientMethod}/{Params['Bucket']}/{Params['Key']}?e={ExpiresIn}"

	class DummySession:
		def client(self, *_args, **_kwargs):
			return DummyClient()

	monkeypatch.setattr(aioboto3, "Session", lambda: DummySession())

	app_module = importlib.import_module("apps.api.src.webhook_app")
	importlib.reload(app_module)
	app = app_module.app

	transport = ASGITransport(app=app)
	async with AsyncClient(transport=transport, base_url="http://test") as ac:
		# PUT ok
		r = await ac.get("/api/s3/presign-put", params={"key": "uploads/u/file.png", "expires_in": 123, "content_type": "image/png", "filename": "file.png", "mime": "image/png", "size_bytes": 100})
		assert r.status_code == 200
		data = r.json()
		assert data["url"].startswith("https://fake/put_object/test-bucket/uploads/u/file.png")

		# PUT invalid (too large)
		r = await ac.get("/api/s3/presign-put", params={"key": "uploads/u/file.png", "expires_in": 123, "content_type": "image/png", "filename": "file.png", "mime": "image/png", "size_bytes": 50_000_000})
		assert r.status_code == 422

		# GET ok
		r = await ac.get("/api/s3/presign-get", params={"key": "uploads/u/file.png", "expires_in": 456})
		assert r.status_code == 200
		data = r.json()
		assert data["url"].startswith("https://fake/get_object/test-bucket/uploads/u/file.png")
