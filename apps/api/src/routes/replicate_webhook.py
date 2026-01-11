"""Replicate webhook handler for FLUX predictions."""
from __future__ import annotations

import hmac
import hashlib
import logging
import os
import tempfile
import cv2
import numpy as np
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Header
from pydantic import BaseModel

from apps.api.src.config.api import get_api_settings
from apps.api.src.domain.models import FluxPrediction, User, MiniAppVideoPrediction
from apps.api.src.services.s3 import S3Client
from apps.api.src.config.s3 import ApiS3Settings
from apps.bot.src.services.puter_ai import puter_ai_service
from apps.bot.src.services.rabbitmq import publish_task
from apps.bot.src.config.settings import settings as bot_settings

import aiohttp
from uuid import uuid4
from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.types import BufferedInputFile

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/replicate", tags=["replicate_webhook"])


class ReplicateWebhookPayload(BaseModel):
    """Replicate webhook payload structure."""
    id: str
    status: str
    output: Any | None = None
    error: str | None = None


def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify Replicate webhook signature."""
    expected_signature = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(signature, expected_signature)


@router.post("/webhook/flux")
async def flux_webhook(
    request: Request,
    x_webhook_signature: str | None = Header(None, alias="X-Webhook-Signature")
) -> dict:
    """Handle Replicate FLUX webhook events."""
    settings = get_api_settings()
    
    # Read raw body for signature verification
    body = await request.body()
    
    # Verify signature if configured
    if settings.REPLICATE_SIGN_KEY and x_webhook_signature:
        if not verify_webhook_signature(body, x_webhook_signature, settings.REPLICATE_SIGN_KEY):
            logger.warning("Invalid webhook signature")
            raise HTTPException(status_code=401, detail="Invalid signature")
    
    # Parse payload
    try:
        payload = ReplicateWebhookPayload.model_validate_json(body)
    except Exception as e:
        logger.error(f"Failed to parse webhook payload: {e}")
        raise HTTPException(status_code=400, detail="Invalid payload")
    
    logger.info(
        f"Received webhook for prediction {payload.id}, status: {payload.status}, "
        f"output: {bool(payload.output)}, error: {payload.error}"
    )
    
    # Find prediction in database
    prediction = await FluxPrediction.get_or_none(prediction_id=payload.id)
    if not prediction:
        logger.warning(f"Prediction {payload.id} not found in database")
        return {"ok": True}  # Return 200 to acknowledge receipt
    
    # Update prediction status
    prediction.status = payload.status
    if payload.status in ["succeeded", "failed", "canceled"]:
        prediction.completed_at = datetime.utcnow()
    await prediction.save()
    
    # Handle success - download images and send to user
    if payload.status == "succeeded" and payload.output:
        try:
            await process_successful_prediction(prediction, payload.output)
        except Exception as e:
            logger.error(f"Error processing successful prediction {payload.id}: {e}", exc_info=True)
    
    # Handle failure - notify user
    elif payload.status == "failed":
        try:
            await notify_user_of_failure(prediction, payload.error or "Unknown error")
        except Exception as e:
            logger.error(f"Error notifying user of failure {payload.id}: {e}", exc_info=True)
    
    return {"ok": True}


@router.post("/webhook/video")
async def video_webhook(
    request: Request,
    x_webhook_signature: str | None = Header(None, alias="X-Webhook-Signature")
) -> dict:
    """Handle Replicate Video webhook events."""
    settings = get_api_settings()
    
    # Read raw body for signature verification
    body = await request.body()
    
    # Verify signature if configured
    if settings.REPLICATE_SIGN_KEY and x_webhook_signature:
        if not verify_webhook_signature(body, x_webhook_signature, settings.REPLICATE_SIGN_KEY):
            logger.warning("Invalid webhook signature")
            raise HTTPException(status_code=401, detail="Invalid signature")
    
    # Parse payload
    try:
        payload = ReplicateWebhookPayload.model_validate_json(body)
    except Exception as e:
        logger.error(f"Failed to parse webhook payload: {e}")
        raise HTTPException(status_code=400, detail="Invalid payload")
    
    logger.info(
        f"Received video webhook for prediction {payload.id}, status: {payload.status}, "
        f"output: {bool(payload.output)}, error: {payload.error}"
    )
    
    # Find prediction in database
    prediction = await MiniAppVideoPrediction.get_or_none(replicate_prediction_id=payload.id)
    if not prediction:
        logger.warning(f"Video prediction {payload.id} not found in database")
        return {"ok": True}
    
    # Handle success - publish to RabbitMQ for processing
    if payload.status == "succeeded" and payload.output:
        try:
            # Output is usually a string (URL) for video models, or list of strings
            video_url = payload.output[0] if isinstance(payload.output, list) else payload.output
            prediction.output_video_url = video_url
            
            # Update status to processing (will be updated to succeeded by worker)
            # IMPORTANT: Save BEFORE publishing to RabbitMQ to avoid race condition
            # where worker finishes and updates DB before we save "processing" here.
            prediction.status = "processing"
            await prediction.save()
            
            # Publish to RabbitMQ for background processing (download, upload to S3, extract frame)
            queue_payload = {
                "prediction_id": prediction.prediction_id,
                "video_url": video_url
            }
            await publish_task(bot_settings.QUEUE_PROCESS_VIDEO_RESULT, queue_payload)
            
            logger.info(f"Published video processing task to RabbitMQ for {prediction.prediction_id}")
            
        except Exception as e:
            logger.error(f"Error publishing video processing task {payload.id}: {e}", exc_info=True)
            prediction.status = "failed"
            prediction.error_message = f"Failed to start video processing: {str(e)}"
            prediction.completed_at = datetime.utcnow()
            await prediction.save()
    else:
        # For other statuses (processing, failed, canceled), update immediately
        
        # Prevent overwriting final states with non-final states (e.g. late processing webhook)
        if prediction.status in ["succeeded", "failed", "canceled"] and payload.status == "processing":
            logger.info(f"Ignoring webhook status {payload.status} because prediction is already {prediction.status}")
            return {"ok": True}

        # IMPORTANT: Only update status if it's actually different or if we have new info
        # This prevents race conditions where we overwrite "processing" with "starting" or "queued"
        if prediction.status != payload.status:
            prediction.status = payload.status
            if payload.status in ["failed", "canceled"]:
                prediction.completed_at = datetime.utcnow()
                
            if payload.error:
                prediction.error_message = payload.error
                
            await prediction.save()
            
    # Notify user via SSE (broadcast)
    try:
        await broadcast_video_update(prediction)
    except Exception as e:
        logger.error(f"Error broadcasting video update: {e}")

    return {"ok": True}


async def broadcast_video_update(prediction: MiniAppVideoPrediction) -> None:
    """Broadcast updates to MiniApp users via SSE."""
    try:
        settings = get_api_settings()
        # Call internal SSE broadcast endpoint
        import os
        webapp_base_url = os.getenv("WEBAPP_BASE_URL", "http://localhost:3000")
        
        sse_endpoint = f"{webapp_base_url}/api/miniapp/video/internal/broadcast"
        
        logger.info(f"📡 Broadcasting video update to SSE: prediction_id={prediction.prediction_id}, status={prediction.status}, user_id={prediction.user_id}, session_id={prediction.session_id}")
        logger.info(f"📡 SSE endpoint: {sse_endpoint}")
        
        data = {
            "prediction_id": prediction.prediction_id,
            "status": prediction.status,
            "progress": 100 if prediction.status == "succeeded" else prediction.progress,
            "output_video_url": prediction.output_video_url,
            "s3_presigned_url": None, # Frontend will generate if needed, or we can generate here
            "error_message": prediction.error_message,
        }
        
        if prediction.s3_key:
             # Generate presigned URL
             s3_settings = ApiS3Settings()
             s3 = S3Client(
                endpoint_url=s3_settings.S3_ENDPOINT_URL,
                region_name=s3_settings.get_region(),
                access_key_id=s3_settings.S3_ACCESS_KEY_ID,
                secret_access_key=s3_settings.S3_SECRET_ACCESS_KEY,
                bucket=s3_settings.get_bucket(),
                public_url=s3_settings.S3_PUBLIC_URL
             )
             data["s3_presigned_url"] = await s3.presign_get(prediction.s3_key, expires_in=3600)
             data["last_frame_url"] = await s3.presign_get(prediction.last_frame_s3_key, expires_in=3600) if prediction.last_frame_s3_key else None

        async with aiohttp.ClientSession() as client:
            response = await client.post(sse_endpoint, json={
                "user_id": str(prediction.user_id),
                "session_id": prediction.session_id,
                "data": data
            }, timeout=5.0)
            
            logger.info(f"📡 Broadcast response: status={response.status}, body={await response.text()}")
            
    except Exception as e:
        logger.error(f"Failed to broadcast SSE update: {e}", exc_info=True)


async def process_successful_prediction(prediction: FluxPrediction, output: Any) -> None:
    """Process successful prediction - download images and send to user."""
    # Output can be a single URL or list of URLs
    image_urls = output if isinstance(output, list) else [output]
    
    if not image_urls:
        logger.warning(f"No images in output for prediction {prediction.prediction_id}")
        return
    
    # Initialize services
    s3_settings = ApiS3Settings()
    s3 = S3Client(
        endpoint_url=s3_settings.S3_ENDPOINT_URL,
        region_name=s3_settings.get_region(),
        access_key_id=s3_settings.S3_ACCESS_KEY_ID,
        secret_access_key=s3_settings.S3_SECRET_ACCESS_KEY,
        bucket=s3_settings.get_bucket(),
        public_url=s3_settings.S3_PUBLIC_URL
    )
    
    # Download from Replicate and upload to S3
    s3_urls_and_bytes = []
    async with aiohttp.ClientSession() as session:
        for img_url in image_urls:
            try:
                # Download from Replicate
                async with session.get(img_url) as resp:
                    if resp.status != 200:
                        logger.warning(f"Failed to download image from {img_url}: {resp.status}")
                        continue
                    image_bytes = await resp.read()
                
                # Get user for S3 key
                user = await User.get_or_none(id=prediction.user_id)
                if not user:
                    logger.error(f"User not found for prediction {prediction.prediction_id}")
                    continue
                
                # Upload to S3
                s3_key = f"flux/{user.id}/{uuid4()}.png"
                await s3.upload_file(s3_key, image_bytes, "image/png")
                s3_url = await s3.presign_get(s3_key, expires_s=604800)  # 7 days
                s3_urls_and_bytes.append((s3_url, image_bytes))
            except Exception as e:
                logger.error(f"Error processing image {img_url}: {e}")
                continue
    
    if not s3_urls_and_bytes:
        logger.error(f"No images successfully processed for prediction {prediction.prediction_id}")
        return
    
    # Send images to user via Telegram
    from apps.api.src.config.api import get_api_settings
    api_settings = get_api_settings()
    
    bot_session = AiohttpSession()
    bot = Bot(token=api_settings.TELEGRAM_TOKEN, session=bot_session)
    
    try:
        model_display = puter_ai_service.get_flux_model_display_name(prediction.model_id)
        
        for idx, (url, img_bytes) in enumerate(s3_urls_and_bytes):
            caption = f"✨ **{model_display}**\n\n{prediction.prompt}"
            if len(s3_urls_and_bytes) > 1:
                caption += f"\n\n({idx + 1}/{len(s3_urls_and_bytes)})"
            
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
    """Notify user that generation failed."""
    from apps.api.src.config.api import get_api_settings
    api_settings = get_api_settings()
    
    bot_session = AiohttpSession()
    bot = Bot(token=api_settings.TELEGRAM_TOKEN, session=bot_session)
    
    try:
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

