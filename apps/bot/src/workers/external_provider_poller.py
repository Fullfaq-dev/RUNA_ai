"""Worker for polling external provider video generation status."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

from apps.bot.src.config.settings import settings
from apps.bot.src.services.external_provider_video import ExternalProviderVideoService
from apps.bot.src.services.rabbitmq import publish_task
from apps.api.src.domain.models import MiniAppVideoPrediction

logger = logging.getLogger(__name__)

async def poll_external_provider_operations() -> None:
    """Poll external provider operations for status updates."""
    if not settings.LAO_API_KEY:
        logger.warning("LAO_API_KEY not configured, external provider polling disabled")
        return

    logger.info("Starting external provider polling worker")
    
    service = ExternalProviderVideoService(api_key=settings.LAO_API_KEY)
    
    while True:
        try:
            # Find active predictions using the new model ID
            # We reuse replicate_prediction_id to store the external provider task ID
            # or we can add a new field. For now, let's assume we reuse it or use a specific logic.
            # Since we haven't modified the model yet, we'll assume we store the ID in replicate_prediction_id
            # but filter by model_id="sora-2-enhanced"
            
            active_predictions = await MiniAppVideoPrediction.filter(
            	status__in=["queued", "starting", "processing"],
            	model_id__in=["sora-2-enhanced", "veo-3.1-fast-fl", "veo-3.1-fast-enhanced"]
            ).all()
            
            if not active_predictions:
                await asyncio.sleep(5)
                continue
                
            logger.debug(f"Polling {len(active_predictions)} external provider tasks")
            
            for prediction in active_predictions:
                try:
                    task_id = prediction.replicate_prediction_id
                    if not task_id:
                        # Это нормальное состояние для только что созданного prediction
                        # Worker еще не успел установить replicate_prediction_id
                        logger.debug(f"Prediction {prediction.prediction_id} has no task ID yet, skipping")
                        continue
                        
                    # Get status
                    task_status = await service.get_task_status(task_id)
                    status = task_status.get("status")
                    progress = task_status.get("progress", 0)
                    
                    # Map status
                    # submitted -> queued
                    # queued -> queued
                    # in_progress -> processing
                    # completed -> succeeded
                    # failed -> failed
                    
                    new_status = prediction.status
                    if status == "submitted":
                        new_status = "queued"
                    elif status == "queued":
                        new_status = "queued"
                    elif status == "starting":
                        new_status = "queued"
                    elif status == "in_progress":
                        new_status = "processing"
                    elif status == "completed":
                        new_status = "succeeded"
                    elif status == "failed":
                        new_status = "failed"
                    
                    # Update if changed or progress updated
                    if new_status != prediction.status or progress != prediction.progress:
                        prediction.status = new_status
                        prediction.progress = progress
                        
                        if new_status == "succeeded":
                            # Get video URL
                            # The API returns a content URL that we need to download
                            # We'll use the content endpoint with auth
                            video_url = await service.get_video_content_url(task_id)
                            
                            # We need to trigger the download/upload process
                            # We can reuse the process_video_result queue
                            # But that worker expects a public URL usually.
                            # The external provider content URL requires Auth header.
                            # So we might need to handle download here or update the process worker.
                            # Let's see handle_process_video_result in handlers.py
                            # It uses aiohttp.ClientSession().get(video_url).
                            # It doesn't add headers.
                            # So we should probably download it here or pass headers.
                            
                            # Option 1: Download here and upload to S3, then update DB.
                            # Option 2: Update handle_process_video_result to support headers (complex).
                            # Option 3: Proxy the download via a presigned URL (overkill).
                            
                            # Let's go with Option 1: Download here and upload to S3.
                            # Actually, handle_process_video_result does exactly this: download -> S3 -> extract frame.
                            # We should reuse it if possible.
                            # But we need to pass the Authorization header.
                            # The current handle_process_video_result doesn't support custom headers.
                            
                            # Let's modify handle_process_video_result to accept headers or 
                            # handle the download here. Handling here duplicates logic (S3, frame extraction).
                            # Maybe we can publish to QUEUE_PROCESS_VIDEO_RESULT with an extra field "headers"?
                            # Let's check handlers.py again.
                            
                            # It takes body["video_url"].
                            # If we can make the URL include the token? No, it's a Bearer token.
                            
                            # Let's implement the download/upload here to be safe and self-contained for this new service.
                            # Or better, let's update handle_process_video_result to support headers.
                            # But I can't easily change the message format without checking all producers.
                            # Actually, I can just add an optional field "headers" to the payload.
                            
                            # For now, let's just publish to the queue and see if we can pass the token in the URL?
                            # No.
                            
                            # Let's implement the download here. It's cleaner than modifying the shared worker for a specific case.
                            # Wait, handle_process_video_result is quite complex (S3, frame extraction, balance deduction).
                            # I should definitely reuse it.
                            
                            # I will update handle_process_video_result in handlers.py to accept optional headers.
                            # Then I can pass {"Authorization": ...}
                            
                            queue_payload = {
                                "prediction_id": prediction.prediction_id,
                                "video_url": video_url,
                                "headers": {"Authorization": f"Bearer {settings.LAO_API_KEY}"}
                            }
                            await publish_task(settings.QUEUE_PROCESS_VIDEO_RESULT, queue_payload)
                            
                            # Set status to processing until the result worker finishes
                            prediction.status = "processing" 
                            
                        elif new_status == "failed":
                            error = task_status.get("error", {})
                            error_message = error.get("message", "Unknown error")
                            
                            # Обработка распространенных ошибок с понятными сообщениями
                            error_code = error.get("code", "")
                            if error_code == "heavy_load" or "heavy load" in str(error_message).lower():
                                error_message = "Сервис перегружен. Пожалуйста, попробуйте через несколько минут."
                            elif error_code == "quota_not_enough" or "quota_not_enough" in str(error_message):
                                error_message = "Сервис временно недоступен. Пожалуйста, попробуйте позже."
                            elif "PUBLIC_ERROR_HIGH_TRAFFIC" in str(error_code) or "PUBLIC_ERROR_HIGH_TRAFFIC" in str(error_message):
                                error_message = "Сервис перегружен. Пожалуйста, попробуйте позже."
                            elif "rate limit" in str(error_message).lower():
                                error_message = "Превышен лимит запросов. Пожалуйста, попробуйте позже."
                            elif "当前不支持上传包含写实人物的图像" in str(error_message):
                                error_message = "Загрузка изображений, содержащих реалистичные фигуры, в настоящее время не поддерживается."
                            
                            prediction.error_message = error_message
                            prediction.completed_at = datetime.utcnow()
                        
                        await prediction.save()
                        logger.info(f"Updated external provider task {task_id}: {new_status} ({progress}%)")
                        
                        # Broadcast update
                        # We need to import broadcast_miniapp_update from handlers or move it to a service
                        # It's in handlers.py. We can't easily import it due to circular imports potentially.
                        # But handlers.py imports models, so importing handlers might be fine?
                        # handlers.py imports services...
                        # Let's try to import it inside the function or duplicate the simple broadcast logic.
                        
                        await broadcast_update(prediction)

                except Exception as e:
                    logger.error(f"Error polling task {prediction.prediction_id}: {e}")
            
            await asyncio.sleep(5)
            
        except Exception as e:
            logger.error(f"Error in external provider polling loop: {e}", exc_info=True)
            await asyncio.sleep(10)

async def broadcast_update(prediction: MiniAppVideoPrediction) -> None:
    """Broadcast update to MiniApp."""
    try:
        import httpx
        
        sse_endpoint = f"{settings.WEBAPP_BASE_URL}/api/miniapp/video/internal/broadcast"
        
        data = {
            "prediction_id": prediction.prediction_id,
            "status": prediction.status,
            "progress": prediction.progress,
            "message": f"Status: {prediction.status}"
        }
        
        if prediction.status == "failed":
            data["error_message"] = prediction.error_message
            
        async with httpx.AsyncClient() as client:
            await client.post(sse_endpoint, json={
                "user_id": str(prediction.user_id),
                "session_id": prediction.session_id,
                "data": data
            }, timeout=5.0)
            
    except Exception as e:
        logger.error(f"Failed to broadcast update: {e}")
