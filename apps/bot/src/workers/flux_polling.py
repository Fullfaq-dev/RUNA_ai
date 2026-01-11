"""Polling worker для проверки статуса FLUX predictions."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

import replicate
from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.types import BufferedInputFile

from apps.bot.src.config.settings import settings
from apps.api.src.domain.models import FluxPrediction, User
from apps.bot.src.services.s3 import S3Client
from apps.bot.src.services.puter_ai import puter_ai_service
from apps.bot.src.utils.typing_utils import send_typing_action
import aiohttp
from uuid import uuid4

logger = logging.getLogger(__name__)


async def poll_pending_predictions() -> None:
    """Проверяет статус pending predictions и обрабатывает результаты."""
    
    if not settings.REPLICATE_API_KEY:
        logger.warning("REPLICATE_API_KEY not configured, skipping polling")
        return
    
    # Создаем Replicate клиент
    client = replicate.Client(api_token=settings.REPLICATE_API_KEY)
    
    # Получаем predictions в статусе starting или processing, созданные не более 1 часа назад
    cutoff_time = datetime.utcnow() - timedelta(hours=1)
    predictions = await FluxPrediction.filter(
        status__in=["starting", "processing"],
        created_at__gte=cutoff_time
    ).all()
    
    if not predictions:
        logger.debug("No pending predictions to check")
        return
    
    logger.info(f"Checking status for {len(predictions)} pending predictions")
    
    for prediction in predictions:
        try:
            # Получаем статус от Replicate
            replicate_prediction = client.predictions.get(prediction.prediction_id)
            
            logger.info(
                f"Prediction {prediction.prediction_id}: "
                f"status={replicate_prediction.status}, "
                f"previous={prediction.status}"
            )
            
            # Обновляем статус в БД
            old_status = prediction.status
            prediction.status = replicate_prediction.status
            
            # Если статус финальный - обрабатываем
            if replicate_prediction.status == "succeeded":
                prediction.completed_at = datetime.utcnow()
                await prediction.save()
                
                if replicate_prediction.output:
                    logger.info(f"Processing successful prediction {prediction.prediction_id}")
                    await process_successful_prediction(prediction, replicate_prediction.output)
                else:
                    logger.warning(f"No output for succeeded prediction {prediction.prediction_id}")
            
            elif replicate_prediction.status == "failed":
                prediction.completed_at = datetime.utcnow()
                await prediction.save()
                
                error_msg = getattr(replicate_prediction, 'error', 'Unknown error')
                logger.error(f"Prediction {prediction.prediction_id} failed: {error_msg}")
                await notify_user_of_failure(prediction, error_msg)
            
            elif replicate_prediction.status == "canceled":
                prediction.completed_at = datetime.utcnow()
                await prediction.save()
                logger.info(f"Prediction {prediction.prediction_id} was canceled")
            
            elif replicate_prediction.status in ["starting", "processing"]:
                # Обновляем статус если изменился
                if old_status != replicate_prediction.status:
                    await prediction.save()
                    logger.info(f"Prediction {prediction.prediction_id} status updated to {replicate_prediction.status}")
            
            else:
                await prediction.save()
                logger.warning(f"Unknown status for prediction {prediction.prediction_id}: {replicate_prediction.status}")
        
        except Exception as e:
            logger.error(f"Error checking prediction {prediction.prediction_id}: {e}", exc_info=True)
            continue


async def process_successful_prediction(prediction: FluxPrediction, output: any) -> None:
    """Обработка успешной генерации - скачивание и отправка пользователю."""
    # Output может быть одним URL или списком
    image_urls = output if isinstance(output, list) else [output]
    
    if not image_urls:
        logger.warning(f"No images in output for prediction {prediction.prediction_id}")
        return
    
    # Инициализируем сервисы
    s3 = S3Client()
    
    # Скачиваем с Replicate и загружаем в S3
    s3_urls_and_bytes = []
    async with aiohttp.ClientSession() as session:
        for img_url in image_urls:
            try:
                # Скачиваем изображение
                async with session.get(img_url) as resp:
                    if resp.status != 200:
                        logger.warning(f"Failed to download image from {img_url}: {resp.status}")
                        continue
                    image_bytes = await resp.read()
                
                # Получаем пользователя для S3 key
                user = await User.get_or_none(id=prediction.user_id)
                if not user:
                    logger.error(f"User not found for prediction {prediction.prediction_id}")
                    continue
                
                # Загружаем в S3
                s3_key = f"flux/{user.id}/{uuid4()}.png"
                await s3.upload_file(s3_key, image_bytes, "image/png")
                s3_url = await s3.presign_get(s3_key, expires_s=604800)  # 7 дней
                s3_urls_and_bytes.append((s3_url, image_bytes))
            except Exception as e:
                logger.error(f"Error processing image {img_url}: {e}")
                continue
    
    if not s3_urls_and_bytes:
        logger.error(f"No images successfully processed for prediction {prediction.prediction_id}")
        return
    
    # Отправляем изображения пользователю через Telegram
    bot_session = AiohttpSession()
    bot = Bot(token=settings.TELEGRAM_TOKEN, session=bot_session)
    
    try:
        # Отправляем typing статус перед отправкой результата
        await send_typing_action(bot, prediction.chat_id)
        
        model_display = puter_ai_service.get_flux_model_display_name(prediction.model_id)
        
        for idx, (url, img_bytes) in enumerate(s3_urls_and_bytes):
            caption = f"✨ **{model_display}**\n\n{prediction.prompt}"
            if len(s3_urls_and_bytes) > 1:
                caption += f"\n\n({idx + 1}/{len(s3_urls_and_bytes)})"
            
            # Добавляем typing перед каждым изображением (если их несколько)
            if idx > 0:
                await send_typing_action(bot, prediction.chat_id)
            
            await bot.send_photo(
                chat_id=prediction.chat_id,
                photo=BufferedInputFile(img_bytes, filename="flux.png"),
                caption=caption,
                parse_mode="Markdown"
            )
        
        logger.info(f"Successfully sent {len(s3_urls_and_bytes)} images for prediction {prediction.prediction_id}")
    finally:
        await bot_session.close()


async def notify_user_of_failure(prediction: FluxPrediction, error: str) -> None:
    """Уведомление пользователя об ошибке генерации."""
    bot_session = AiohttpSession()
    bot = Bot(token=settings.TELEGRAM_TOKEN, session=bot_session)
    
    try:
        # Отправляем typing статус перед уведомлением об ошибке
        await send_typing_action(bot, prediction.chat_id)
        
        # Формируем понятное сообщение об ошибке
        model_display = puter_ai_service.get_flux_model_display_name(prediction.model_id)
        error_message = (
            f"❌ **Не удалось сгенерировать изображение**\n\n"
            f"**Модель:** {model_display}\n"
            f"**Ваш запрос:** {prediction.prompt[:100]}{'...' if len(prediction.prompt) > 100 else ''}\n\n"
        )
        
        # Добавляем техническую информацию об ошибке
        if error and error.lower() != "unknown error":
            error_message += f"**Причина:** {error}\n\n"
        
        error_message += "Попробуйте изменить запрос или выбрать другую модель."
        
        await bot.send_message(
            chat_id=prediction.chat_id,
            text=error_message,
            parse_mode="Markdown"
        )
        logger.info(f"Notified user of failure for prediction {prediction.prediction_id}")
    finally:
        await bot_session.close()


async def run_flux_polling_worker() -> None:
    """Запускает worker для периодической проверки статуса predictions."""
    logger.info("Starting FLUX polling worker...")
    
    # Интервал проверки в секундах
    poll_interval = 5
    
    while True:
        try:
            await poll_pending_predictions()
        except Exception as e:
            logger.error(f"Error in polling worker: {e}", exc_info=True)
        
        # Ждем перед следующей проверкой
        await asyncio.sleep(poll_interval)

