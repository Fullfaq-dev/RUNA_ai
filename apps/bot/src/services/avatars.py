from __future__ import annotations

import logging
from typing import Optional
from io import BytesIO
import re

from aiogram import Bot

from apps.bot.src.services.s3 import S3Client
from apps.bot.src.config.settings import settings

logger = logging.getLogger(__name__)


def convert_minio_url_to_public(presigned_url: str) -> str:
	"""
	Convert internal MinIO URL to public domain URL.
	
	This is a simple replacement since we configure S3 client to generate
	presigned URLs with the public endpoint directly.
	
	Example:
		Input:  https://mitaiapp.ru/storage/mitai-private/avatars/xxx/profile.jpg?X-Amz-...
		Output: https://mitaiapp.ru/storage/mitai-private/avatars/xxx/profile.jpg?X-Amz-...
	"""
	# If S3_PUBLIC_URL is configured correctly, the URL is already public
	# This function is kept for backward compatibility
	return presigned_url


async def download_and_upload_avatar(bot: Bot, tg_id: int, user_id: str) -> Optional[str]:
	"""
	Download user's profile photo from Telegram and upload to S3.
	
	Args:
		bot: Aiogram Bot instance
		tg_id: Telegram user ID
		user_id: Internal user UUID (as string)
	
	Returns:
		Presigned URL to the uploaded avatar, or None if no avatar exists or upload failed
	"""
	import asyncio
	
	try:
		# Get user's profile photos
		photos = await bot.get_user_profile_photos(user_id=tg_id, limit=1)
		
		if not photos.photos or len(photos.photos) == 0:
			logger.info(f"User {tg_id} has no profile photos")
			return None
		
		# Get the largest photo (last in the sizes list)
		photo = photos.photos[0][-1]
		
		# Download the photo
		file = await bot.get_file(photo.file_id)
		file_bytes = BytesIO()
		await bot.download_file(file.file_path, file_bytes)
		
		# Upload to S3 with retry logic
		s3_key = f"avatars/{user_id}/profile.jpg"
		s3 = S3Client()
		
		# Wait for MinIO to be ready with more aggressive retry
		max_health_retries = 10
		for health_attempt in range(max_health_retries):
			if await s3.health_check():
				logger.info(f"MinIO is ready for avatar upload (attempt {health_attempt + 1})")
				break
			else:
				if health_attempt < max_health_retries - 1:
					wait_time = min(2 ** health_attempt, 30)  # Max 30 seconds
					logger.warning(f"MinIO not ready yet, waiting {wait_time}s... (attempt {health_attempt + 1}/{max_health_retries})")
					await asyncio.sleep(wait_time)
				else:
					logger.error(f"MinIO did not become ready after {max_health_retries} attempts")
					return None
		
		# Retry logic for S3 upload
		max_retries = 5
		for attempt in range(max_retries):
			try:
				await s3.upload_file(
					key=s3_key,
					file_data=file_bytes.getvalue(),
					content_type="image/jpeg"
				)
				logger.info(f"Successfully uploaded avatar on attempt {attempt + 1}")
				break  # Success, exit retry loop
			except Exception as upload_error:
				if attempt < max_retries - 1:
					wait_time = min(2 ** (attempt + 1), 16)  # 2, 4, 8, 16 seconds
					logger.warning(f"S3 upload attempt {attempt + 1}/{max_retries} failed for user {tg_id}: {upload_error}. Retrying in {wait_time}s...")
					await asyncio.sleep(wait_time)
				else:
					logger.error(f"All {max_retries} upload attempts failed for user {tg_id}")
					raise  # Last attempt failed, propagate error
		
		# Generate presigned URL (7 days)
		internal_url = await s3.presign_get(key=s3_key, expires_s=604800)
		
		# Convert to public URL
		avatar_url = convert_minio_url_to_public(internal_url)
		
		logger.info(f"Successfully uploaded avatar for user {tg_id} to {s3_key}")
		logger.info(f"Public avatar URL: {avatar_url}")
		return avatar_url
		
	except Exception as e:
		logger.error(f"Failed to download/upload avatar for user {tg_id}: {e}", exc_info=True)
		return None

