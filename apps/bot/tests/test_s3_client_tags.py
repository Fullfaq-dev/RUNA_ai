import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.services.s3 import S3Client  # noqa: E402


@pytest.mark.asyncio
async def test_presign_put_with_tags_passes_tagging_param():
	fake_client_cm = AsyncMock()
	fake_client = AsyncMock()
	fake_client_cm.__aenter__.return_value = fake_client
	fake_client.generate_presigned_url.return_value = "https://example.com/put"
	tags = {"retention_days": "30", "user_id": "123"}

	with patch("aioboto3.Session.client", return_value=fake_client_cm):
		s3c = S3Client()
		url = await s3c.presign_put("uploads/u1/file.txt", "text/plain", 600, tags=tags)

	assert url == "https://example.com/put"
	fake_client.generate_presigned_url.assert_called_once()
	args, kwargs = fake_client.generate_presigned_url.call_args
	params = kwargs["Params"]
	assert params["Key"] == "uploads/u1/file.txt"
	assert params["ContentType"] == "text/plain"
	assert "Tagging" in params
	# order may vary, check that both k=v pairs present
	qs = params["Tagging"]
	assert "retention_days=30" in qs
	assert "user_id=123" in qs
