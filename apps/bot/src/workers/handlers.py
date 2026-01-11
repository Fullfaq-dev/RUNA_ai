from __future__ import annotations

import json
import logging
from uuid import uuid4

from aio_pika import IncomingMessage
from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.types import BufferedInputFile
import aiohttp

from apps.bot.src.config.settings import settings
from apps.api.src.domain.models import User
from apps.bot.src.services.avatars import download_and_upload_avatar
from apps.bot.src.services.replicate_flux import ReplicateFluxService
from apps.bot.src.services.s3 import S3Client
from apps.bot.src.services.puter_ai import puter_ai_service
from apps.bot.src.utils.message_utils import split_long_message, is_message_too_long

logger = logging.getLogger(__name__)


async def safe_send_message(bot: Bot, chat_id: int, text: str, parse_mode=None):
    """
    Безопасная отправка сообщения с автоматическим разбиением на части.
    
    Args:
        bot: Объект бота
        chat_id: ID чата
        text: Текст сообщения
        parse_mode: Режим парсинга ('Markdown', 'HTML', None)
    """
    if not is_message_too_long(text):
        return await bot.send_message(chat_id=chat_id, text=text, parse_mode=parse_mode)
    
    # Разбиваем длинное сообщение на части
    logger.info(f"Разбиение длинного сообщения для чата {chat_id}: {len(text)} символов")
    parts = split_long_message(text)
    
    first_message = None
    for i, part in enumerate(parts):
        try:
            msg = await bot.send_message(chat_id=chat_id, text=part, parse_mode=parse_mode)
            if i == 0:
                first_message = msg
        except Exception as send_error:
            logger.error(f"Ошибка отправки части {i+1}/{len(parts)} сообщения: {send_error}")
            # Пытаемся отправить без парсинга
            try:
                msg = await bot.send_message(chat_id=chat_id, text=part, parse_mode=None)
                if i == 0:
                    first_message = msg
            except Exception as fallback_error:
                logger.error(f"Критическая ошибка отправки сообщения: {fallback_error}")
    
    return first_message


async def handle_route(msg: IncomingMessage) -> None:
	async with msg.process():
		# TODO: распарсить и роутить задание
		pass


async def handle_generate_image(msg: IncomingMessage) -> None:
	"""Handle image generation from MiniApp."""
	async with msg.process():
		try:
			# Parse message payload
			body = json.loads(msg.body.decode())
			prediction_id = body.get("prediction_id")
			user_id = body.get("user_id")
			prompt = body.get("prompt")
			model_id = body.get("model_id")
			aspect_ratio = body.get("aspect_ratio", "1:1")
			settings_dict = body.get("settings", {})
			image_data = body.get("image")
			
			logger.info(f"Processing image generation for prediction {prediction_id}")
			
			# Import models
			from apps.api.src.domain.models import MiniAppImagePrediction, User
			from apps.bot.src.services.external_provider_image import ExternalProviderImageService
			from datetime import datetime
			
			# Get prediction
			prediction = await MiniAppImagePrediction.get_or_none(prediction_id=prediction_id)
			if not prediction:
				logger.error(f"Image prediction {prediction_id} not found")
				return
				
			# Update status
			prediction.status = "processing"
			prediction.processing_started_at = datetime.utcnow()
			prediction.worker_id = f"worker-{uuid4().hex[:8]}"
			await prediction.save()
			
			# Initialize service
			if not settings.LAO_API_KEY:
				raise ValueError("LAO_API_KEY not configured")
				
			service = ExternalProviderImageService(api_key=settings.LAO_API_KEY)
			
			# Call API
			try:
				result = await service.create_image_task(
					prompt=prompt,
					model_id=model_id,
					aspect_ratio=aspect_ratio,
					settings=settings_dict,
					image_data=image_data
				)
				
				# Handle result
				image_url = None
				image_bytes = None
				
				if "b64_json" in result:
					import base64
					image_bytes = base64.b64decode(result["b64_json"])
				elif "data" in result and len(result["data"]) > 0:
					image_url = result["data"][0].get("url")
				elif "images" in result and len(result["images"]) > 0:
					image_url = result["images"][0].get("url")
				elif "url" in result:
					image_url = result["url"]
					
				if not image_url and not image_bytes:
					raise Exception(f"No image URL or data in response: {result}")
					
				# Download and upload to S3
				s3 = S3Client()
				
				if image_url:
					async with aiohttp.ClientSession() as session:
						async with session.get(image_url) as resp:
							if resp.status != 200:
								raise Exception(f"Failed to download image: {resp.status}")
							image_bytes = await resp.read()
						
				s3_key = f"miniapp/image/{user_id}/{uuid4()}.jpg"
				await s3.upload_file(s3_key, image_bytes, "image/jpeg")
				
				# Generate thumbnail
				thumbnail_s3_key = None
				try:
					import io
					from PIL import Image
					
					# Open image
					img = Image.open(io.BytesIO(image_bytes))
					
					# Convert to RGB if needed (e.g. for PNG with transparency)
					if img.mode in ('RGBA', 'P'):
						img = img.convert('RGB')
						
					# Resize to max 800x800
					img.thumbnail((800, 800), Image.Resampling.LANCZOS)
					
					# Save to buffer
					thumb_buffer = io.BytesIO()
					img.save(thumb_buffer, format='JPEG', quality=95)
					thumb_bytes = thumb_buffer.getvalue()
					
					# Upload thumbnail
					thumbnail_s3_key = s3_key.replace(".jpg", "_thumb.jpg")
					await s3.upload_file(thumbnail_s3_key, thumb_bytes, "image/jpeg")
					
					logger.info(f"Generated and uploaded thumbnail: {thumbnail_s3_key}")
					
				except Exception as e:
					logger.error(f"Failed to generate thumbnail: {e}")
					# Non-critical, continue
				
				# Deduct balance on success
				try:
					user = await User.get_or_none(id=prediction.user_id)
					if user and prediction.estimated_cost_cents > 0:
						# Check if already deducted (safety check)
						if not prediction.actual_cost_cents:
							user.balance_tokens -= prediction.estimated_cost_cents
							await user.save()
							
							prediction.actual_cost_cents = prediction.estimated_cost_cents
							logger.info(f"Deducted {prediction.estimated_cost_cents} cents from user {user.id}")
				except Exception as e:
					logger.error(f"Error deducting balance: {e}")

				# Update prediction
				prediction.status = "succeeded"
				prediction.output_image_url = image_url
				prediction.s3_key = s3_key
				prediction.thumbnail_s3_key = thumbnail_s3_key
				prediction.completed_at = datetime.utcnow()
				prediction.progress = 100
				
				await prediction.save()
				logger.info(f"✅ Image generation succeeded: {prediction_id}")
				
			except Exception as e:
				logger.error(f"Image generation failed: {e}", exc_info=True)
				prediction.status = "failed"
				prediction.error_message = str(e)
				prediction.completed_at = datetime.utcnow()
				await prediction.save()
				
		except Exception as e:
			logger.error(f"Error in handle_generate_image: {e}", exc_info=True)


async def handle_generate_video(msg: IncomingMessage) -> None:
	"""Handle video generation from Bot (Google Veo) and MiniApp (Replicate API)."""
	async with msg.process():
		try:
			# Parse message payload
			body = json.loads(msg.body.decode())
			source = body.get("source", "bot")  # "bot" или "miniapp"
			
			if source == "miniapp":
				await handle_miniapp_video_generation(body)
			else:
				await handle_bot_video_generation(body)
				
		except Exception as e:
			logger.error(f"Video generation error: {e}", exc_info=True)


async def handle_bot_video_generation(body: dict) -> None:
	"""Existing Bot video generation via Google Veo API."""
	try:
		tg_id = body["tg_id"]
		chat_id = body["chat_id"]
		prompt = body["prompt"]
		model_id = body.get("model_id", "veo3")
		aspect = body.get("aspect", "16:9")
		
		logger.info(f"Creating Veo operation for user {tg_id}, model {model_id}")
		
		# Get user
		user = await User.get_or_none(tg_id=tg_id)
		if not user:
			logger.error(f"User not found for tg_id {tg_id}")
			return
		
		# Import model
		from apps.api.src.domain.models import VeoPrediction
		from apps.bot.src.services.google_veo import GoogleVeoService
		
		# Initialize service
		if not settings.GOOGLE_AI_API_KEY:
			raise ValueError("GOOGLE_AI_API_KEY not configured")
		
		veo_service = GoogleVeoService(
			api_key=settings.GOOGLE_AI_API_KEY,
			proxy_url=settings.GOOGLE_AI_PROXY_URL
		)
		
		# Create operation in Google
		operation_name = veo_service.create_video_operation(
			model_id=model_id,
			prompt=prompt,
			aspect=aspect
		)
		
		# Save to database
		await VeoPrediction.create(
			operation_name=operation_name,
			user_id=user.id,
			tg_id=tg_id,
			chat_id=chat_id,
			prompt=prompt,
			model_id=model_id,
			aspect=aspect,
			status="processing"
		)
		
		logger.info(f"✅ Created Veo operation {operation_name} for user {tg_id}")
		
	except Exception as e:
		logger.error(f"Error creating Veo operation: {e}", exc_info=True)
		
		# Send error message to user via Telegram
		try:
			bot_session = AiohttpSession()
			bot = Bot(token=settings.TELEGRAM_TOKEN, session=bot_session)
			try:
				error_message = (
					"❌ **Не удалось создать задачу генерации видео**\n\n"
					f"**Ваш запрос:** {body['prompt'][:100]}{'...' if len(body['prompt']) > 100 else ''}\n\n"
					"Попробуйте повторить запрос позже или обратитесь в поддержку."
				)
				await safe_send_message(
				    bot=bot,
				    chat_id=body["chat_id"],
				    text=error_message,
				    parse_mode="Markdown"
				)
			finally:
				await bot_session.close()
		except Exception as send_error:
			logger.error(f"Failed to send error message to user: {send_error}")


# Mapping of Replicate models to their input image parameter name
MODEL_IMAGE_PARAM_MAP = {
	"google/veo-3.1": "image",
	"kwaivgi/kling-v2.1": "start_image",
	"openai/sora-2": "input_reference",
	"wan-video/wan-2.2-animate-replace": "image",
	"bytedance/seedance-1-pro-fast": "image",
}


async def handle_miniapp_video_generation(body: dict) -> None:
	"""Handle MiniApp video generation via Replicate API with webhooks."""
	try:
		prediction_id = body["prediction_id"]
		user_id = body["user_id"]
		session_id = body.get("session_id")
		prompt = body["prompt"]
		model_id = body.get("model_id", "veo-3")
		mode = body.get("mode", "txt2video")
		video_settings = body.get("settings", {})
		input_image_s3_key = body.get("input_image_s3_key")
		
		logger.info(f"Creating MiniApp Replicate prediction for user {user_id}, model {model_id}")
		
		# Import models
		from apps.api.src.domain.models import User, MiniAppVideoPrediction
		
		# Get user by UUID
		user = await User.get_or_none(id=user_id)
		if not user:
			logger.error(f"User {user_id} not found")
			await handle_miniapp_error(prediction_id, user_id, "User not found")
			return
		
		# Get existing prediction record
		prediction = await MiniAppVideoPrediction.get_or_none(
			prediction_id=prediction_id
		)
		if not prediction:
			logger.error(f"MiniApp prediction {prediction_id} not found in database")
			return
		
		# Update status to processing
		prediction.status = "processing"
		prediction.processing_started_at = prediction.queued_at
		prediction.worker_id = f"worker-{uuid4().hex[:8]}"
		await prediction.save()
		
		# Initialize S3 client
		s3 = S3Client()

		# Handle external provider models (sora-2-enhanced, veo-3.1-*)
		is_external_provider = model_id in ["sora-2-enhanced", "veo-3.1-fast-fl", "veo-3.1-fast-enhanced"]
		
		if is_external_provider:
			try:
				if not settings.LAO_API_KEY:
					logger.error("settings.LAO_API_KEY is missing or empty in handlers.py")

				from apps.bot.src.services.external_provider_video import ExternalProviderVideoService
				
				# Prepare image data
				input_image_data = None
				input_image_url = None
				
				if input_image_s3_key:
					# ✅ ДЛЯ SORA-2-ENHANCED: Читаем файл из S3 напрямую
					if model_id == "sora-2-enhanced":
						logger.info(f"[{model_id}] Reading input image from S3: {input_image_s3_key}")
						try:
							input_image_data = await s3.download_file(input_image_s3_key)
							logger.info(f"[{model_id}] Downloaded {len(input_image_data)} bytes from S3")
						except Exception as e:
							logger.error(f"[{model_id}] Failed to download from S3: {e}", exc_info=True)
							raise
					else:
						# Для других моделей - используем URL как раньше
						input_image_url = await s3.presign_get(input_image_s3_key, expires_s=3600)
						logger.info(f"[{model_id}] Using presigned URL for input image")
				
				# Аналогично для end_image_s3_key
				end_image_data = None
				end_image_url = None
				end_image_s3_key = video_settings.get("end_image")
				
				if end_image_s3_key:
					if model_id == "sora-2-enhanced":
						logger.info(f"[{model_id}] Reading end image from S3: {end_image_s3_key}")
						try:
							end_image_data = await s3.download_file(end_image_s3_key)
							logger.info(f"[{model_id}] Downloaded {len(end_image_data)} bytes from S3")
						except Exception as e:
							logger.error(f"[{model_id}] Failed to download end image from S3: {e}", exc_info=True)
							raise
					else:
						end_image_url = await s3.presign_get(end_image_s3_key, expires_s=3600)
						logger.info(f"[{model_id}] Using presigned URL for end image")
				
				# Initialize service
				lao_service = ExternalProviderVideoService(api_key=settings.LAO_API_KEY)
				
				# Create task with either data or URL
				task_id = await lao_service.create_video_task(
					prompt=prompt,
					settings=video_settings,
					mode=mode,
					input_image_url=input_image_url,
					input_image_data=input_image_data,
					end_image_url=end_image_url,
					end_image_data=end_image_data,
					model_id=model_id
				)
				
				# Update prediction
				# We reuse replicate_prediction_id for the external task ID
				prediction.replicate_prediction_id = task_id
				prediction.status = "queued"
				prediction.progress = 0
				await prediction.save()
				
				logger.info(f"✅ Created LaoZhang video task: {task_id} for MiniApp {prediction_id}")
				
				# Broadcast initial SSE update
				await broadcast_miniapp_update(user_id, session_id, {
					"prediction_id": prediction_id,
					"replicate_prediction_id": task_id,
					"status": "queued",
					"progress": 0,
					"message": "Генерация поставлена в очередь Sora 2 Enhanced"
				})
				return

			except Exception as e:
				logger.error(f"Error creating LaoZhang task: {e}")
				# Пробрасываем дружелюбные сообщения об ошибках как есть
				error_msg = str(e)
				friendly_messages = [
					"Сервис временно недоступен",
					"Сервис перегружен",
					"Превышен лимит",
					"попробуйте позже",
					"попробуйте через несколько минут"
				]
				if any(msg in error_msg for msg in friendly_messages):
					raise e
				raise Exception(f"Failed to create Sora 2 Enhanced task: {error_msg}")

		# Map MiniApp model to Replicate model
		replicate_model_mapping = {
			"veo-3": "google/veo-3.1",
			"openai/sora-2": "openai/sora-2",
			"kwaivgi/kling-v2.1": "kwaivgi/kling-v2.1",
			"wan-video/wan-2.2-animate-replace": "wan-video/wan-2.2-animate-replace",
			"bytedance/seedance-1-pro-fast": "bytedance/seedance-1-pro-fast",
		}
		replicate_model = replicate_model_mapping.get(model_id, "google/veo-3.1")
		
		# Check API key
		if not settings.REPLICATE_API_KEY:
			raise ValueError("REPLICATE_API_KEY not configured")
		
		# Build input parameters
		input_params = {"prompt": prompt}
		
		# Add settings
		if video_settings:
			# Common parameters
			if video_settings.get("aspectRatio"):
				input_params["aspect_ratio"] = video_settings["aspectRatio"]
			if video_settings.get("duration"):
				input_params["duration"] = video_settings["duration"]
			if video_settings.get("quality"):
				input_params["quality"] = video_settings["quality"]
			if video_settings.get("negative_prompt"):
				input_params["negative_prompt"] = video_settings["negative_prompt"]
			if video_settings.get("resolution"):
				input_params["resolution"] = video_settings["resolution"]
			
			# Model specific parameters
			if video_settings.get("mode"):
				input_params["mode"] = video_settings["mode"]

			# Process image parameters (resolve S3 keys if needed)
			image_params = ["end_image", "start_image", "image", "input_reference", "last_frame"]
			for param in image_params:
				if video_settings.get(param):
					value = video_settings[param]
					# If value looks like an S3 key (not a URL), resolve it
					if isinstance(value, str) and not value.startswith("http") and not value.startswith("data:"):
						try:
							value = await s3.presign_get(value, expires_s=3600)
							logger.info(f"Resolved S3 key for {param}: {video_settings[param]} -> {value}")
						except Exception as e:
							logger.error(f"Failed to resolve S3 key for {param} ({value}): {e}")
					
					input_params[param] = value
		
		# Add image for img2video mode (from generation page)
		if input_image_s3_key:
			mode = "img2video"
			try:
				# Generate presigned URL for the input image
				s3_presigned_url = await s3.presign_get(input_image_s3_key, expires_s=3600)
				
				# Determine the correct parameter name for the image based on the model
				image_param_name = MODEL_IMAGE_PARAM_MAP.get(replicate_model, "image")
				
				# Only set if not already set by settings
				if not input_params.get(image_param_name):
					input_params[image_param_name] = s3_presigned_url
					logger.info(f"Generated presigned URL for input image: {input_image_s3_key} -> {image_param_name}")
			except Exception as e:
				logger.error(f"Failed to generate presigned URL for input image {input_image_s3_key}: {e}")
		
		# Create webhook URL для MiniApp
		# Используем API endpoint для вебхуков, так как Replicate будет слать запросы туда
		# WEBAPP_BASE_URL обычно указывает на Next.js фронтенд, но API у нас на FastAPI
		# Если они на одном домене (через nginx), то все ок.
		# Но в docker-compose API доступен по /api/...
		# Проверим, что WEBAPP_BASE_URL указывает на публичный URL (https://mitaiapp.ru)
		
		webhook_url = f"{settings.WEBAPP_BASE_URL}/api/replicate/webhook/video"
		
		logger.info(
			f"Creating Replicate prediction:\n"
			f"  MiniApp Prediction ID: {prediction_id}\n"
			f"  User: {user_id}\n"
			f"  Model: {replicate_model}\n"
			f"  Mode: {mode}\n"
			f"  Prompt: {prompt[:100]}{'...' if len(prompt) > 100 else ''}\n"
			f"  Webhook URL: {webhook_url}"
		)
		
		# Create Replicate prediction через новый video service
		try:
			replicate_prediction_id = await create_replicate_video_prediction(
				model_id=model_id,  # Original model ID from frontend
				prompt=prompt,
				input_params=input_params,
				webhook_url=webhook_url
			)
			
			# Update prediction with Replicate ID
			prediction.replicate_prediction_id = replicate_prediction_id
			prediction.status = "starting"  # Replicate принял задачу
			prediction.progress = 5
			await prediction.save()
			
			logger.info(f"✅ Created Replicate video prediction: {replicate_prediction_id} for MiniApp {prediction_id}")
			
			# Broadcast initial SSE update to user
			await broadcast_miniapp_update(user_id, session_id, {
				"prediction_id": prediction_id,
				"replicate_prediction_id": replicate_prediction_id,
				"status": "starting",
				"progress": 5,
				"message": "Генерация запущена в Replicate"
			})
		except Exception as e:
			logger.error(f"Error creating Replicate prediction: {e}")
			error_msg = str(e)
			if "429" in error_msg or "rate limit" in error_msg.lower() or "insufficient funds" in error_msg.lower():
				error_msg = "Сервис временно недоступен. Пожалуйста, попробуйте позже."
			raise Exception(error_msg)
		
	except Exception as e:
		logger.error(f"Error creating MiniApp Replicate prediction: {e}", exc_info=True)
		logger.error(f"Replicate API Error Details: {str(e)}")
		
		error_msg = str(e)
		
		# Проверяем, не является ли это уже дружелюбным сообщением
		friendly_keywords = [
			"Сервис временно недоступен",
			"Сервис перегружен",
			"Превышен лимит",
			"попробуйте позже",
			"попробуйте через несколько минут"
		]
		
		is_friendly = any(keyword in error_msg for keyword in friendly_keywords)
		
		# Если не дружелюбное, преобразуем распространенные ошибки
		if not is_friendly:
			if "429" in error_msg or "rate limit" in error_msg.lower():
				error_msg = "Превышен лимит запросов. Пожалуйста, попробуйте позже."
			elif "insufficient funds" in error_msg.lower() or "quota_not_enough" in error_msg.lower():
				error_msg = "Сервис временно недоступен. Пожалуйста, попробуйте позже."
			elif "heavy_load" in error_msg.lower() or "heavy load" in error_msg.lower():
				error_msg = "Сервис перегружен. Пожалуйста, попробуйте через несколько минут."
			elif "PUBLIC_ERROR_HIGH_TRAFFIC" in error_msg:
				error_msg = "Сервис перегружен. Пожалуйста, попробуйте позже."
			
		await handle_miniapp_error(prediction_id, user_id, error_msg)


async def create_replicate_video_prediction(model_id: str, prompt: str, input_params: dict, webhook_url: str) -> str:
	"""Creates a video prediction via Replicate API using our video service."""
	from apps.bot.src.services.replicate_video import ReplicateVideoService
	
	# Initialize video service
	video_service = ReplicateVideoService(api_key=settings.REPLICATE_API_KEY)
	
	# Extract settings from input_params
	video_settings = {
		"aspectRatio": input_params.get("aspect_ratio"),
		"duration": input_params.get("duration"),
		"quality": input_params.get("quality"),
		"negative_prompt": input_params.get("negative_prompt"),
		"mode": input_params.get("mode"),
		"start_image": input_params.get("start_image"),
		"end_image": input_params.get("end_image"),
		"last_frame": input_params.get("last_frame"),
		"resolution": input_params.get("resolution"),
		"image": input_params.get("image"),
		"input_reference": input_params.get("input_reference"),
	}
	
	# Determine mode based on input_params
	# Check for any image input parameter
	has_image = (
		input_params.get("image") or
		input_params.get("start_image") or
		input_params.get("input_reference")
	)
	mode = "img2video" if has_image else "txt2video"
	
	# Get the primary input image URL regardless of parameter name
	input_image_url = (
		input_params.get("image") or
		input_params.get("start_image") or
		input_params.get("input_reference")
	)
	
	# Create prediction using our service
	prediction_id = video_service.create_video_prediction(
		model_id=model_id,
		prompt=prompt,
		settings=video_settings,
		mode=mode,
		input_image_url=input_image_url,
		webhook_url=webhook_url,
		webhook_events=["start", "output", "logs", "completed"]
	)
	
	return prediction_id


async def handle_miniapp_error(prediction_id: str, user_id: str, error_message: str) -> None:
	"""Handle errors in MiniApp video generation."""
	try:
		# Update prediction status in database
		from apps.api.src.domain.models import MiniAppVideoPrediction
		
		prediction = await MiniAppVideoPrediction.get_or_none(prediction_id=prediction_id)
		if prediction:
			prediction.status = "failed"
			prediction.error_message = error_message
			prediction.completed_at = prediction.queued_at
			await prediction.save()
		
		# Broadcast error via SSE
		session_id = prediction.session_id if prediction else None
		await broadcast_miniapp_update(user_id, session_id, {
			"prediction_id": prediction_id,
			"status": "failed",
			"error_message": error_message,
			"progress": 0
		})
		
		logger.error(f"MiniApp video generation failed: {prediction_id} -> {error_message}")
		
	except Exception as e:
		logger.error(f"Error handling MiniApp error: {e}", exc_info=True)


async def broadcast_miniapp_update(user_id: str, session_id: str | None, data: dict) -> None:
	"""Broadcast updates to MiniApp users via SSE."""
	try:
		import httpx
		
		# Call internal SSE broadcast endpoint
		sse_endpoint = f"{settings.WEBAPP_BASE_URL}/api/miniapp/video/internal/broadcast"
		
		async with httpx.AsyncClient() as client:
			await client.post(sse_endpoint, json={
				"user_id": user_id,
				"session_id": session_id,
				"data": data
			}, timeout=5.0)
		
		logger.info(f"Broadcasted SSE update to user {user_id}: {data.get('status')} - Data: {data}")
		
	except Exception as e:
		# SSE broadcast failures shouldn't fail the whole job
		logger.error(f"Failed to broadcast SSE update to {sse_endpoint}: {e}")


async def handle_cleanup_storage(msg: IncomingMessage) -> None:
	async with msg.process():
		# TODO: очистка стораджа
		pass


async def handle_upload_avatar(msg: IncomingMessage) -> None:
	"""Handle avatar upload task from queue."""
	async with msg.process():
		try:
			# Parse message payload
			payload = json.loads(msg.body.decode())
			tg_id = payload.get("tg_id")
			user_id = payload.get("user_id")
			
			if not tg_id or not user_id:
				logger.error(f"Invalid payload for upload_avatar: {payload}")
				return
			
			# Initialize bot with session
			session = AiohttpSession()
			bot = Bot(token=settings.TELEGRAM_TOKEN, session=session)
			
			try:
				# Download and upload avatar
				avatar_url = await download_and_upload_avatar(bot, tg_id, user_id)
				
				# Update user in database if successful
				if avatar_url:
					user = await User.get_or_none(id=user_id)
					if user and not user.avatar_url:
						user.avatar_url = avatar_url
						await user.save(update_fields=["avatar_url"])
						logger.info(f"Updated avatar_url for user {user_id}")
				
			finally:
				await session.close()
				
		except Exception as e:
			logger.error(f"Error processing upload_avatar task: {e}", exc_info=True)


async def handle_generate_flux(msg: IncomingMessage) -> None:
	"""Handle FLUX image generation via Replicate webhook."""
	async with msg.process():
		try:
			# Parse message payload
			body = json.loads(msg.body.decode())
			tg_id = body["tg_id"]
			chat_id = body["chat_id"]
			prompt = body["prompt"]
			reference_image_url = body.get("reference_image_url")
			model_id = body["model_id"]
			aspect = body["aspect"]
			prefs = body["prefs"]
			
			logger.info(f"Creating FLUX prediction for user {tg_id}, model {model_id}")
			
			# Get user
			user = await User.get_or_none(tg_id=tg_id)
			if not user:
				logger.error(f"User not found for tg_id {tg_id}")
				return
			
			# Import here to avoid circular dependency
			from apps.api.src.domain.models import FluxPrediction
			
			# Initialize Replicate service
			if not settings.REPLICATE_API_KEY:
				raise ValueError("REPLICATE_API_KEY not configured")
			replicate_service = ReplicateFluxService(api_key=settings.REPLICATE_API_KEY)
			
			# Webhook URL - наш API endpoint
			webhook_url = f"{settings.WEBAPP_BASE_URL}/api/replicate/webhook/flux"
			
			# Логируем все детали создания prediction
			logger.info(
				f"Creating FLUX prediction:\n"
				f"  User: {tg_id}\n"
				f"  Model: {model_id}\n"
				f"  Prompt: {prompt[:100]}{'...' if len(prompt) > 100 else ''}\n"
				f"  Webhook URL: {webhook_url}\n"
				f"  Webhook events: ['start', 'output', 'logs', 'completed']"
			)
			
			# Create async prediction with webhook
			prediction_id = replicate_service.create_prediction(
				model_id=model_id,
				prompt=prompt,
				aspect=aspect,
				prefs=prefs,
				reference_image_url=reference_image_url,
				webhook_url=webhook_url,
				webhook_events=["completed"]
			)
			
			# Save prediction to database
			await FluxPrediction.create(
				prediction_id=prediction_id,
				user_id=user.id,
				tg_id=tg_id,
				chat_id=chat_id,
				prompt=prompt,
				model_id=model_id,
				status="starting"
			)
			
			logger.info(
				f"✅ Created FLUX prediction:\n"
				f"  Prediction ID: {prediction_id}\n"
				f"  User: {tg_id}\n"
				f"  Webhook: {webhook_url}"
			)
			
		except Exception as e:
			logger.error(f"Error creating FLUX prediction for user {tg_id}: {e}", exc_info=True)
			
			# Send error message to user
			try:
				bot_session = AiohttpSession()
				bot = Bot(token=settings.TELEGRAM_TOKEN, session=bot_session)
				try:
					error_message = (
						"❌ **Не удалось создать задачу генерации изображения**\n\n"
						f"**Ваш запрос:** {prompt[:100]}{'...' if len(prompt) > 100 else ''}\n\n"
						"Попробуйте повторить запрос позже или обратитесь в поддержку."
					)
					await safe_send_message(
					    bot=bot,
					    chat_id=chat_id,
					    text=error_message,
					    parse_mode="Markdown"
					)
				finally:
					await bot_session.close()
			except Exception as send_error:
				logger.error(f"Failed to send error message to user: {send_error}")


async def handle_process_video_result(msg: IncomingMessage) -> None:
	"""
	Обрабатывает результат генерации видео (скачивание, загрузка в S3, извлечение кадра).
	Вызывается из вебхука Replicate.
	"""
	async with msg.process():
		try:
			import cv2
			import numpy as np
			import tempfile
			import os
			from datetime import datetime
			
			# Parse message payload
			body = json.loads(msg.body.decode())
			prediction_id = body["prediction_id"]
			video_url = body["video_url"]
			headers = body.get("headers", {})
			
			logger.info(f"Processing video result for prediction {prediction_id}")
			
			# Import models
			from apps.api.src.domain.models import MiniAppVideoPrediction
			
			# Get prediction
			prediction = await MiniAppVideoPrediction.get_or_none(prediction_id=prediction_id)
			if not prediction:
				logger.error(f"Prediction {prediction_id} not found")
				return
			
			logger.info(f"Found prediction {prediction_id}, downloading video from {video_url}")
				
			# Initialize S3
			s3 = S3Client()
			
			# Download video
			async with aiohttp.ClientSession() as session:
				async with session.get(video_url, headers=headers) as resp:
					if resp.status != 200:
						raise Exception(f"Failed to download video from {video_url}: {resp.status}")
					video_bytes = await resp.read()
			
			logger.info(f"Downloaded video ({len(video_bytes)} bytes), uploading to S3")

			# Upload video to S3
			s3_key = f"miniapp/video/{prediction.user_id}/{uuid4()}.mp4"
			await s3.upload_file(s3_key, video_bytes, "video/mp4")
			
			logger.info(f"Uploaded video to S3: {s3_key}")

			prediction.s3_key = s3_key
			prediction.output_video_url = video_url # Keep original URL too
			
			# Extract and upload last frame
			try:
				logger.info("Extracting last frame...")
				# Create temp file for video
				with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as temp_video:
					temp_video.write(video_bytes)
					temp_video_path = temp_video.name
				
				logger.info(f"Saved temp video to {temp_video_path}, size: {len(video_bytes)} bytes")

				# Open video with OpenCV
				cap = cv2.VideoCapture(temp_video_path)
				if cap.isOpened():
					# Get total frame count
					frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
					logger.info(f"Video frame count: {frame_count}")
					
					if frame_count > 0:
						# Set position to last frame
						cap.set(cv2.CAP_PROP_POS_FRAMES, frame_count - 1)
						
						# Read frame
						ret, frame = cap.read()
						if ret:
							# Get original dimensions
							original_height, original_width = frame.shape[:2]
							logger.info(f"Original frame size: {original_width}x{original_height}")
							
							# Always resize to 1280x720 for universal compatibility
							# All models can use this size, especially sora-2-enhanced (strict requirement)
							# target_width, target_height = 1280, 720
							
							# Force resize to exact 1280x720 (slight stretching acceptable for compatibility)
							# LaoZhang API rejects images with black padding, so we stretch instead
							# resized_frame = cv2.resize(frame, (target_width, target_height), interpolation=cv2.INTER_LANCZOS4)
							# logger.info(f"Resized frame to: {target_width}x{target_height} (force resize for universal compatibility)")
							
							# Encode frame to JPEG with high quality (95) to match user-uploaded images
							# Lower quality may cause LaoZhang API to reject silently
							encode_params = [cv2.IMWRITE_JPEG_QUALITY, 95]
							success, buffer = cv2.imencode(".jpg", frame, encode_params)
							if success:
								image_bytes = buffer.tobytes()
								logger.info(f"Encoded last frame: {len(image_bytes)} bytes (JPEG quality=95)")
								
								# Additional validation logging
								try:
									import io
									from PIL import Image
									test_img = Image.open(io.BytesIO(image_bytes))
									logger.info(f"Last frame validation: size={test_img.size}, mode={test_img.mode}, format={test_img.format}")
									test_img.close()
								except Exception as e:
									logger.warning(f"Could not validate encoded frame: {e}")
								
								# Upload to S3
								last_frame_key = f"miniapp/video/{prediction.user_id}/{uuid4()}_last_frame.jpg"
								await s3.upload_file(last_frame_key, image_bytes, "image/jpeg")
								
								prediction.last_frame_s3_key = last_frame_key
								logger.info(f"Uploaded last frame to S3: {last_frame_key}")
							else:
								logger.error("Failed to encode frame to JPEG")
						else:
							logger.error("Failed to read last frame from video")
					else:
						logger.error("Video has 0 frames")
				else:
					logger.error("Failed to open video with OpenCV")
				
				# Cleanup
				if 'cap' in locals() and cap.isOpened():
					cap.release()
				if os.path.exists(temp_video_path):
					os.unlink(temp_video_path)
					
			except Exception as e:
				logger.error(f"Error extracting last frame: {e}", exc_info=True)
				# Non-critical error, continue
			
			
			# Generate presigned URL for last frame
			last_frame_url = None
			if prediction.last_frame_s3_key:
				try:
					last_frame_url = await s3.presign_get(prediction.last_frame_s3_key, expires_s=3600)
				except Exception as e:
					logger.error(f"Error generating presigned URL for last frame: {e}")

			# Deduct balance on success
			try:
				user = await User.get_or_none(id=prediction.user_id)
				if user and prediction.estimated_cost_cents > 0:
					# Check if already deducted (to be safe against retries)
					if not prediction.actual_cost_cents:
						user.balance_tokens -= prediction.estimated_cost_cents
						await user.save()
						
						prediction.actual_cost_cents = prediction.estimated_cost_cents
						logger.info(f"Deducted {prediction.estimated_cost_cents} cents from user {user.id}")
			except Exception as e:
				logger.error(f"Error deducting balance: {e}")

			# Update status to succeeded
			prediction.status = "succeeded"
			prediction.progress = 100
			prediction.completed_at = datetime.utcnow()
			await prediction.save(update_fields=["status", "progress", "completed_at", "s3_key", "last_frame_s3_key", "output_video_url", "actual_cost_cents"])
			
			logger.info(f"✅ Successfully processed video result for {prediction_id}")

			# Broadcast update via SSE
			await broadcast_miniapp_update(str(prediction.user_id), prediction.session_id, {
				"prediction_id": prediction.prediction_id,
				"status": "succeeded",
				"progress": 100,
				"output_video_url": video_url,
				"s3_key": s3_key,
				"last_frame_url": last_frame_url
			})
			
		except Exception as e:
			logger.error(f"Error processing video result: {e}", exc_info=True)
			
			# Update status to failed if possible
			if 'prediction' in locals() and prediction:
				prediction.status = "failed"
				prediction.error_message = f"Failed to process video: {str(e)}"
				prediction.completed_at = datetime.utcnow()
				await prediction.save()
				
				# Broadcast error
				await broadcast_miniapp_update(str(prediction.user_id), prediction.session_id, {
					"prediction_id": prediction.prediction_id,
					"status": "failed",
					"error_message": str(e)
				})

