import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from io import BytesIO

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.services.avatars import download_and_upload_avatar  # noqa: E402


@pytest.mark.asyncio
async def test_download_and_upload_avatar_success():
	"""Test successful avatar download and upload."""
	# Mock bot
	bot = AsyncMock()
	
	# Mock profile photos response
	mock_photos = MagicMock()
	mock_photos.photos = [[MagicMock(file_id="file123")]]
	bot.get_user_profile_photos.return_value = mock_photos
	
	# Mock file download
	mock_file = MagicMock(file_path="photos/file123.jpg")
	bot.get_file.return_value = mock_file
	
	async def mock_download(file_path, dest):
		dest.write(b"fake_image_data")
	
	bot.download_file = mock_download
	
	# Mock S3
	with patch("apps.bot.src.services.avatars.S3Client") as mock_s3_class:
		mock_s3 = AsyncMock()
		mock_s3_class.return_value = mock_s3
		mock_s3.presign_get.return_value = "https://s3.example.com/avatars/user123/profile.jpg?signature=abc"
		
		# Test
		result = await download_and_upload_avatar(bot, 12345, "user-uuid-123")
		
		# Assertions
		assert result == "https://s3.example.com/avatars/user123/profile.jpg?signature=abc"
		bot.get_user_profile_photos.assert_called_once_with(user_id=12345, limit=1)
		mock_s3.upload_file.assert_called_once()
		call_args = mock_s3.upload_file.call_args
		assert call_args.kwargs["key"] == "avatars/user-uuid-123/profile.jpg"
		assert call_args.kwargs["content_type"] == "image/jpeg"
		assert call_args.kwargs["file_data"] == b"fake_image_data"


@pytest.mark.asyncio
async def test_download_and_upload_avatar_no_photos():
	"""Test when user has no profile photos."""
	bot = AsyncMock()
	
	# Mock empty photos response
	mock_photos = MagicMock()
	mock_photos.photos = []
	bot.get_user_profile_photos.return_value = mock_photos
	
	result = await download_and_upload_avatar(bot, 12345, "user-uuid-123")
	
	assert result is None
	bot.get_user_profile_photos.assert_called_once_with(user_id=12345, limit=1)


@pytest.mark.asyncio
async def test_download_and_upload_avatar_s3_error():
	"""Test handling of S3 upload errors."""
	bot = AsyncMock()
	
	# Mock profile photos
	mock_photos = MagicMock()
	mock_photos.photos = [[MagicMock(file_id="file123")]]
	bot.get_user_profile_photos.return_value = mock_photos
	
	mock_file = MagicMock(file_path="photos/file123.jpg")
	bot.get_file.return_value = mock_file
	
	async def mock_download(file_path, dest):
		dest.write(b"fake_image_data")
	
	bot.download_file = mock_download
	
	# Mock S3 to raise an error
	with patch("apps.bot.src.services.avatars.S3Client") as mock_s3_class:
		mock_s3 = AsyncMock()
		mock_s3_class.return_value = mock_s3
		mock_s3.upload_file.side_effect = Exception("S3 error")
		
		result = await download_and_upload_avatar(bot, 12345, "user-uuid-123")
		
		# Should return None on error
		assert result is None

