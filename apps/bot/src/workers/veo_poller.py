"""Polling worker для проверки статуса Veo операций."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from uuid import uuid4

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.types import BufferedInputFile

from apps.api.src.domain.models import VeoPrediction
from apps.bot.src.services.google_veo import GoogleVeoService
from apps.bot.src.services.s3 import S3Client
from apps.bot.src.config.settings import settings
from apps.bot.src.utils.typing_utils import send_typing_action

logger = logging.getLogger(__name__)


async def poll_veo_operations():
	"""Периодически проверяет статус незавершенных операций."""
	logger.info("Starting Veo polling worker...")
	
	veo_service = GoogleVeoService(
		api_key=settings.GOOGLE_AI_API_KEY,
		proxy_url=settings.GOOGLE_AI_PROXY_URL
	)
	s3 = S3Client()
	
	# Wait for DB initialization (especially when RESET_DB_ON_START=True)
	await asyncio.sleep(5)
	logger.info("Starting Veo polling loop...")
	
	while True:
		try:
			# Найти операции для проверки (processing, не проверялись 10+ секунд)
			cutoff_time = datetime.utcnow() - timedelta(seconds=10)
			
			# Query predictions that need polling
			predictions = await VeoPrediction.filter(
				status="processing"
			).all()
			
			# Filter those that haven't been polled recently
			to_poll = [
				p for p in predictions
				if p.last_poll_at is None or p.last_poll_at < cutoff_time
			]
			
			if to_poll:
				logger.info(f"📊 Found {len(to_poll)} Veo operations to poll")
			
			for pred in to_poll[:10]:  # Process max 10 at a time
				try:
					logger.info(f"🔍 Polling operation {pred.operation_name} (user {pred.tg_id}, model {pred.model_id})")
					
					# Update last poll time
					pred.last_poll_at = datetime.utcnow()
					await pred.save()
					
					# Check status
					result = veo_service.check_operation_status(pred.operation_name)
					
					logger.info(
						f"📝 Operation {pred.operation_name} status: "
						f"done={result['done']}, status={result['status']}"
					)
					
					if not result["done"]:
						logger.info(f"⏳ Operation {pred.operation_name} still processing...")
						continue
					
					# Operation completed
					if result["status"] == "succeeded":
						logger.info(f"✅ Operation {pred.operation_name} succeeded! Video URI: {result.get('video_uri', 'N/A')}")
						await handle_success(pred, result["video_uri"], veo_service, s3)
					else:
						logger.error(f"❌ Operation {pred.operation_name} failed: {result.get('error', 'Unknown error')}")
						await handle_failure(pred, result.get("error", "Unknown error"))
						
				except Exception as e:
					logger.error(f"Error polling operation {pred.operation_name}: {e}", exc_info=True)
			
			# Pause between iterations
			await asyncio.sleep(5)
			
		except Exception as e:
			error_msg = str(e)
			if "does not exist" in error_msg or "relation" in error_msg:
				logger.warning(f"Database not ready yet (table might be creating): {error_msg}")
				await asyncio.sleep(10)
			else:
				logger.error(f"Error in polling loop: {e}", exc_info=True)
				await asyncio.sleep(10)


async def handle_success(
	pred: VeoPrediction,
	video_uri: str,
	veo_service: GoogleVeoService,
	s3: S3Client
):
	"""Обработка успешной генерации."""
	try:
		logger.info(f"Processing successful operation {pred.operation_name}")
		
		# Download video
		video_bytes = veo_service.download_video(video_uri)
		
		# Upload to S3
		s3_key = f"veo/{pred.user_id}/{uuid4()}.mp4"
		await s3.upload_file(s3_key, video_bytes, "video/mp4")
		
		# Update record
		pred.status = "succeeded"
		pred.video_uri = video_uri
		pred.s3_key = s3_key
		pred.completed_at = datetime.utcnow()
		await pred.save()
		
		# Send to user
		await send_video_to_user(pred, video_bytes)
		
		logger.info(f"✅ Successfully processed Veo operation {pred.operation_name}")
		
	except Exception as e:
		logger.error(f"Error handling success for {pred.operation_name}: {e}", exc_info=True)
		await handle_failure(pred, f"Download/upload error: {str(e)}")


async def handle_failure(pred: VeoPrediction, error: str):
	"""Обработка ошибки генерации."""
	try:
		logger.warning(f"Operation {pred.operation_name} failed: {error}")
		
		pred.status = "failed"
		pred.error_message = error
		pred.completed_at = datetime.utcnow()
		await pred.save()
		
		# Notify user
		await notify_user_of_failure(pred, error)
		
	except Exception as e:
		logger.error(f"Error handling failure for {pred.operation_name}: {e}", exc_info=True)


async def send_video_to_user(pred: VeoPrediction, video_bytes: bytes):
	"""Отправить видео пользователю через Telegram."""
	bot_session = AiohttpSession()
	bot = Bot(token=settings.TELEGRAM_TOKEN, session=bot_session)
	
	try:
		# Отправляем typing статус перед отправкой видео
		await send_typing_action(bot, pred.chat_id)
		
		# Determine model display name
		model_display = {
			"veo2": "Veo 2",
			"veo3": "Veo 3",
			"veo3-fast": "Veo 3 Fast"
		}.get(pred.model_id, "Veo")
		
		caption = f"🎬 **{model_display}**\n\n{pred.prompt}"
		
		await bot.send_video(
			chat_id=pred.chat_id,
			video=BufferedInputFile(video_bytes, filename="veo.mp4"),
			caption=caption,
			parse_mode="Markdown"
		)
		
		logger.info(f"Sent video to user {pred.tg_id}")
		
	except Exception as e:
		logger.error(f"Error sending video to user {pred.tg_id}: {e}", exc_info=True)
	finally:
		await bot_session.close()


async def notify_user_of_failure(pred: VeoPrediction, error: str):
	"""Уведомить пользователя об ошибке."""
	bot_session = AiohttpSession()
	bot = Bot(token=settings.TELEGRAM_TOKEN, session=bot_session)
	
	try:
		# Отправляем typing статус перед уведомлением об ошибке
		await send_typing_action(bot, pred.chat_id)
		
		model_display = {
			"veo2": "Veo 2",
			"veo3": "Veo 3",
			"veo3-fast": "Veo 3 Fast"
		}.get(pred.model_id, "Veo")
		
		error_message = (
			f"❌ **Не удалось сгенерировать видео**\n\n"
			f"**Модель:** {model_display}\n"
			f"**Ваш запрос:** {pred.prompt[:100]}{'...' if len(pred.prompt) > 100 else ''}\n\n"
		)
		
		# Add technical error info if available
		if error and error.lower() not in ["unknown error", "none"]:
			error_message += f"**Причина:** {error}\n\n"
		
		error_message += "Попробуйте изменить запрос или повторить позже."
		
		await bot.send_message(
			chat_id=pred.chat_id,
			text=error_message,
			parse_mode="Markdown"
		)
		
		logger.info(f"Notified user {pred.tg_id} of failure")
		
	except Exception as e:
		logger.error(f"Error notifying user {pred.tg_id}: {e}", exc_info=True)
	finally:
		await bot_session.close()

