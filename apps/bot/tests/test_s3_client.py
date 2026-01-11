import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.services.s3 import S3Client  # noqa: E402


@pytest.mark.asyncio
async def test_presign_put_calls_generate_presigned_url_with_params():
	fake_client_cm = AsyncMock()
	fake_client = AsyncMock()
	fake_client_cm.__aenter__.return_value = fake_client
	fake_client.generate_presigned_url.return_value = "https://example.com/put"

	with patch("aioboto3.Session.client", return_value=fake_client_cm):
		s3c = S3Client()
		url = await s3c.presign_put("uploads/u1/file.txt", "text/plain", 600)

	assert url == "https://example.com/put"
	fake_client.generate_presigned_url.assert_called_once()
	args, kwargs = fake_client.generate_presigned_url.call_args
	assert kwargs["ClientMethod"] == "put_object"
	assert kwargs["Params"]["Key"] == "uploads/u1/file.txt"
	assert kwargs["Params"]["ContentType"] == "text/plain"
	assert kwargs["ExpiresIn"] == 600


@pytest.mark.asyncio
async def test_presign_get_calls_generate_presigned_url_with_params():
	fake_client_cm = AsyncMock()
	fake_client = AsyncMock()
	fake_client_cm.__aenter__.return_value = fake_client
	fake_client.generate_presigned_url.return_value = "https://example.com/get"

	with patch("aioboto3.Session.client", return_value=fake_client_cm):
		s3c = S3Client()
		url = await s3c.presign_get("uploads/u1/file.txt", 300, response_content_type="text/plain")

	assert url == "https://example.com/get"
	fake_client.generate_presigned_url.assert_called_once()
	args, kwargs = fake_client.generate_presigned_url.call_args
	assert kwargs["ClientMethod"] == "get_object"
	assert kwargs["Params"]["Key"] == "uploads/u1/file.txt"
	assert kwargs["Params"]["ResponseContentType"] == "text/plain"
	assert kwargs["ExpiresIn"] == 300
