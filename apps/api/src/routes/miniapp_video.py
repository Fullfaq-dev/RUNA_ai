from __future__ import annotations

import logging
import base64
import binascii
import asyncio
from uuid import UUID, uuid4
from typing import Dict, Any
import aiohttp

from fastapi import APIRouter, HTTPException, Depends, Request, Query
from pydantic import BaseModel, Field

from apps.api.src.domain.models import User, MiniAppVideoPrediction
from apps.api.src.routes.security import get_current_user
from apps.api.src.services.s3 import S3Client
from apps.api.src.config.s3 import ApiS3Settings
from apps.api.src.config.video_models import calculate_video_price_cents, resolve_veo_endpoint

# Импорт RabbitMQ из существующей bot инфраструктуры
from apps.bot.src.services.rabbitmq import publish_task
from apps.bot.src.config.settings import settings as bot_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/miniapp/video", tags=["miniapp_video"])


def extract_s3_key_from_url(url: str) -> str | None:
    """Extract S3 key from our presigned URLs - ONLY for sora-2-enhanced."""
    from urllib.parse import urlparse
    
    try:
        parsed = urlparse(url)
        path_parts = parsed.path.strip('/').split('/')
        
        # Pattern: /mitai-storage/miniapp/video/...
        if len(path_parts) > 1 and path_parts[0] == 'mitai-storage':
            s3_key = '/'.join(path_parts[1:])
            # Validate it's a miniapp video path
            if s3_key.startswith('miniapp/video/'):
                return s3_key
        
        # Pattern: /storage/BUCKET_NAME/miniapp/video/...
        # Нужно пропустить bucket name (mitai-private, mitai-storage и т.д.)
        if 'storage' in path_parts:
            storage_idx = path_parts.index('storage')
            if storage_idx < len(path_parts) - 2:  # Нужно минимум 2 элемента после storage
                # Пропускаем bucket name (storage_idx + 1) и берем следующие parts
                remaining_parts = path_parts[storage_idx + 2:]
                # Проверяем, начинается ли с miniapp/video
                if len(remaining_parts) > 0 and remaining_parts[0] == 'miniapp':
                    s3_key = '/'.join(remaining_parts)
                    if s3_key.startswith('miniapp/video/'):
                        return s3_key
    except Exception as e:
        logger.debug(f"Failed to extract S3 key from URL {url}: {e}")
        pass
    
    return None


class MiniAppVideoGenerateRequest(BaseModel):
    """Запрос генерации видео из мини-приложения."""
    prompt: str = Field(min_length=1, max_length=2000, description="Описание видео")
    model_id: str = Field(default="veo-3", description="ID модели для генерации")
    mode: str = Field(default="txt2video", pattern="^(txt2video|img2video)$")
    settings: Dict[str, Any] = Field(default_factory=dict, description="Настройки модели")
    session_id: str = Field(max_length=64, description="ID сессии браузера")
    input_image_base64: str | None = Field(default=None, description="Base64 изображение для img2video")


class MiniAppVideoGenerateResponse(BaseModel):
    """Ответ на создание задачи генерации видео."""
    ok: bool
    prediction_id: str
    status: str
    queue_position: int | None
    estimated_wait_time_seconds: int | None
    message: str


class VideoStatusResponse(BaseModel):
    """Ответ статуса генерации видео."""
    prediction_id: str
    status: str  # queued, processing, succeeded, failed, canceled
    progress: int  # 0-100
    prompt: str | None
    model_id: str | None
    output_video_url: str | None
    s3_presigned_url: str | None
    last_frame_url: str | None
    last_frame_s3_key: str | None  # S3 key for sora-2-enhanced reuse
    error_message: str | None
    created_at: str
    completed_at: str | None


@router.post("/generate", response_model=MiniAppVideoGenerateResponse)
async def generate_video(
    payload: MiniAppVideoGenerateRequest, 
    request: Request,
    current_user: User = Depends(get_current_user)
) -> MiniAppVideoGenerateResponse:
    """
    Запускает генерацию видео через существующую RabbitMQ инфраструктуру.
    
    Задача сохраняется в БД и обрабатывается в фоне даже если пользователь закроет приложение.
    """
    try:
        # Generate prediction ID
        prediction_id = f"miniapp-{uuid4().hex[:12]}"
        
        # Extract client metadata
        user_agent = request.headers.get("user-agent")
        client_ip = request.client.host if request.client else None
        
        # Sanitize settings (ensure duration is integer)
        if "duration" in payload.settings:
            duration_val = payload.settings["duration"]
            if isinstance(duration_val, str):
                # Handle "5s", "10s" etc.
                clean_val = duration_val.lower().replace("s", "").strip()
                try:
                    payload.settings["duration"] = int(clean_val)
                except ValueError:
                    # If conversion fails, keep original (might be intended string)
                    pass

        # Rate limiting check (simple implementation)
        # Проверяем количество активных генераций пользователя
        active_predictions = await MiniAppVideoPrediction.filter(
            user=current_user,
            status__in=["queued", "processing"]
        ).count()
        
        if active_predictions >= 3:  # Лимит 3 одновременных генерации
            raise HTTPException(
                status_code=429,
                detail="Превышен лимит одновременных генераций. Дождитесь завершения текущих задач."
            )
        
        # Handle image upload for img2video mode
        input_image_s3_key = None
        if payload.mode == "img2video" and payload.input_image_base64:
            try:
                image_data = payload.input_image_base64
                image_bytes = None

                # Check if it's a URL
                if image_data.startswith("http://") or image_data.startswith("https://"):
                    # SORA-2-ENHANCED ONLY: Try to extract S3 key from our URLs
                    if payload.model_id == "sora-2-enhanced":
                        s3_key = extract_s3_key_from_url(image_data)
                        
                        if s3_key:
                            logger.info(f"[sora-2-enhanced] Extracted S3 key from URL: {s3_key}")
                            input_image_s3_key = s3_key
                            # Skip downloading - reuse existing S3 object
                        else:
                            # External URL or extraction failed - download
                            logger.info(f"[sora-2-enhanced] Downloading image from URL: {image_data}")
                            # Download logic for sora-2-enhanced
                            max_retries = 3
                            retry_delay = 1
                            
                            for attempt in range(max_retries):
                                try:
                                    async with aiohttp.ClientSession() as session:
                                        async with session.get(image_data, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                                            if resp.status != 200:
                                                logger.warning(
                                                    f"[sora-2-enhanced] ⚠️ Download attempt {attempt + 1}/{max_retries} failed with status {resp.status}"
                                                )
                                                if attempt < max_retries - 1:
                                                    await asyncio.sleep(retry_delay * (attempt + 1))
                                                    continue
                                                else:
                                                    raise ValueError(f"Failed to download image from URL after {max_retries} attempts: {resp.status}")
                                            
                                            image_bytes = await resp.read()
                                            logger.info(f"[sora-2-enhanced] ✅ Successfully downloaded {len(image_bytes)} bytes on attempt {attempt + 1}")
                                            break
                                            
                                except asyncio.TimeoutError:
                                    logger.warning(f"[sora-2-enhanced] ⚠️ Download attempt {attempt + 1}/{max_retries} timed out")
                                    if attempt < max_retries - 1:
                                        await asyncio.sleep(retry_delay * (attempt + 1))
                                        continue
                                    else:
                                        raise ValueError(f"Failed to download image from URL after {max_retries} attempts: timeout")
                                except aiohttp.ClientError as e:
                                    logger.warning(f"[sora-2-enhanced] ⚠️ Download attempt {attempt + 1}/{max_retries} failed: {e}")
                                    if attempt < max_retries - 1:
                                        await asyncio.sleep(retry_delay * (attempt + 1))
                                        continue
                                    else:
                                        raise ValueError(f"Failed to download image from URL after {max_retries} attempts: {e}")
                    else:
                        # Other models - use existing download logic
                        logger.info(f"Downloading input image from URL: {image_data}")
                        
                        max_retries = 3
                        retry_delay = 1
                        
                        for attempt in range(max_retries):
                            try:
                                async with aiohttp.ClientSession() as session:
                                    async with session.get(image_data, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                                        if resp.status != 200:
                                            logger.warning(
                                                f"⚠️ Download attempt {attempt + 1}/{max_retries} failed with status {resp.status}"
                                            )
                                            if attempt < max_retries - 1:
                                                await asyncio.sleep(retry_delay * (attempt + 1))
                                                continue
                                            else:
                                                raise ValueError(f"Failed to download image from URL after {max_retries} attempts: {resp.status}")
                                        
                                        image_bytes = await resp.read()
                                        logger.info(f"✅ Successfully downloaded {len(image_bytes)} bytes on attempt {attempt + 1}")
                                        break
                                        
                            except asyncio.TimeoutError:
                                logger.warning(f"⚠️ Download attempt {attempt + 1}/{max_retries} timed out")
                                if attempt < max_retries - 1:
                                    await asyncio.sleep(retry_delay * (attempt + 1))
                                    continue
                                else:
                                    raise ValueError(f"Failed to download image from URL after {max_retries} attempts: timeout")
                            except aiohttp.ClientError as e:
                                logger.warning(f"⚠️ Download attempt {attempt + 1}/{max_retries} failed: {e}")
                                if attempt < max_retries - 1:
                                    await asyncio.sleep(retry_delay * (attempt + 1))
                                    continue
                                else:
                                    raise ValueError(f"Failed to download image from URL after {max_retries} attempts: {e}")
                # Check if it's already an S3 key (SORA-2-ENHANCED ONLY)
                elif payload.model_id == "sora-2-enhanced" and (
                    image_data.startswith("miniapp/video/") or
                    image_data.startswith("video/")
                ):
                    # Direct S3 key passed - use it
                    input_image_s3_key = image_data
                    logger.info(f"[sora-2-enhanced] Using existing S3 key: {input_image_s3_key}")
                else:
                    # Base64 encoded image - decode and upload
                    if "base64," in image_data:
                        image_data = image_data.split("base64,")[1]
                    
                    image_bytes = base64.b64decode(image_data)
                
                # Upload to S3 only if we have image_bytes (not reusing S3 key)
                if image_bytes is not None:
                    # Generate S3 key
                    input_image_s3_key = f"miniapp/video/input/{current_user.id}/{uuid4()}.jpg"
                    
                    # Initialize S3 client
                    s3_settings = ApiS3Settings()
                    s3 = S3Client(
                        endpoint_url=s3_settings.S3_ENDPOINT_URL,
                        region_name=s3_settings.get_region(),
                        access_key_id=s3_settings.S3_ACCESS_KEY_ID,
                        secret_access_key=s3_settings.S3_SECRET_ACCESS_KEY,
                        bucket=s3_settings.get_bucket(),
                        public_url=s3_settings.S3_PUBLIC_URL
                    )
                    
                    # Upload to S3
                    await s3.upload_file(input_image_s3_key, image_bytes, "image/jpeg")
                    logger.info(f"Uploaded input image to S3: {input_image_s3_key}")
                
            except (binascii.Error, ValueError) as e:
                logger.error(f"Invalid image data: {e}")
                raise HTTPException(status_code=400, detail="Invalid image data")
            except Exception as e:
                logger.error(f"Failed to upload input image to S3: {e}")
                raise HTTPException(status_code=500, detail="Failed to process input image")

        # Handle end_image upload for Veo 3.1 Fast FL (or others)
        if "end_image" in payload.settings and payload.settings["end_image"]:
            end_image_data = payload.settings["end_image"]
            # Only process if it's a base64 string (starts with data: or is raw base64)
            # If it's already a URL (e.g. from history), leave it as is
            if isinstance(end_image_data, str) and (end_image_data.startswith("data:") or len(end_image_data) > 1000):
                try:
                    image_bytes = None
                    if "base64," in end_image_data:
                        end_image_data = end_image_data.split("base64,")[1]
                    
                    image_bytes = base64.b64decode(end_image_data)
                    
                    # Generate S3 key
                    end_image_s3_key = f"miniapp/video/input/{current_user.id}/{uuid4()}_end.jpg"
                    
                    # Initialize S3 client if not already
                    if 's3' not in locals():
                        s3_settings = ApiS3Settings()
                        s3 = S3Client(
                            endpoint_url=s3_settings.S3_ENDPOINT_URL,
                            region_name=s3_settings.get_region(),
                            access_key_id=s3_settings.S3_ACCESS_KEY_ID,
                            secret_access_key=s3_settings.S3_SECRET_ACCESS_KEY,
                            bucket=s3_settings.get_bucket(),
                            public_url=s3_settings.S3_PUBLIC_URL
                        )
                    
                    # Upload to S3
                    await s3.upload_file(end_image_s3_key, image_bytes, "image/jpeg")
                    logger.info(f"Uploaded end_image to S3: {end_image_s3_key}")
                    
                    # Replace base64 with S3 key in settings
                    payload.settings["end_image"] = end_image_s3_key
                    
                except Exception as e:
                    logger.error(f"Failed to upload end_image to S3: {e}")
                    # Don't fail the whole request, maybe the model can handle base64 or it's not critical?
                    # But for Veo it is critical. Let's log and proceed, maybe it works or fails later.

        # Handle last_frame upload
        if "last_frame" in payload.settings and payload.settings["last_frame"]:
            last_frame_data = payload.settings["last_frame"]
            # Only process if it's a base64 string (starts with data: or is raw base64)
            # If it's already a URL (e.g. from history), leave it as is
            if isinstance(last_frame_data, str) and (last_frame_data.startswith("data:") or len(last_frame_data) > 1000):
                try:
                    image_bytes = None
                    if "base64," in last_frame_data:
                        last_frame_data = last_frame_data.split("base64,")[1]
                    
                    image_bytes = base64.b64decode(last_frame_data)
                    
                    # Generate S3 key
                    last_frame_s3_key = f"miniapp/video/input/{current_user.id}/{uuid4()}_last.jpg"
                    
                    # Initialize S3 client if not already
                    if 's3' not in locals():
                        s3_settings = ApiS3Settings()
                        s3 = S3Client(
                            endpoint_url=s3_settings.S3_ENDPOINT_URL,
                            region_name=s3_settings.get_region(),
                            access_key_id=s3_settings.S3_ACCESS_KEY_ID,
                            secret_access_key=s3_settings.S3_SECRET_ACCESS_KEY,
                            bucket=s3_settings.get_bucket(),
                            public_url=s3_settings.S3_PUBLIC_URL
                        )
                    
                    # Upload to S3
                    await s3.upload_file(last_frame_s3_key, image_bytes, "image/jpeg")
                    logger.info(f"Uploaded last_frame to S3: {last_frame_s3_key}")
                    
                    # Replace base64 with S3 key in settings
                    payload.settings["last_frame"] = last_frame_s3_key
                    
                except Exception as e:
                    logger.error(f"Failed to upload last_frame to S3: {e}")
        
        # Calculate estimated cost
        estimated_cost = calculate_video_price_cents(payload.model_id, payload.settings)

        # Resolve endpoint для Veo 3.1 Fast Enhanced
        if payload.model_id == 'veo-3.1-fast-enhanced':
            orientation = payload.settings.get('orientation', 'portrait')
            
            # Auto-set size based on orientation
            if 'size' not in payload.settings or not payload.settings['size']:
                size_map = {'portrait': '704x1280', 'landscape': '1280x704'}
                payload.settings['size'] = size_map.get(orientation, '704x1280')
            
            # Resolve endpoint
            try:
                resolved_endpoint = resolve_veo_endpoint(
                    payload.model_id,
                    payload.mode,
                    payload.settings
                )
                payload.settings['_resolved_endpoint'] = resolved_endpoint
                logger.info(
                    f"Resolved Veo endpoint: mode={payload.mode}, "
                    f"orientation={orientation} -> {resolved_endpoint}"
                )
            except Exception as e:
                logger.error(f"Error resolving Veo endpoint: {e}")
                # Fallback к базовому endpoint
                payload.settings['_resolved_endpoint'] = 'veo-3.1-fast'

        # Check user balance
        if current_user.balance_tokens < estimated_cost:
            raise HTTPException(
                status_code=402,
                detail=f"Недостаточно средств. Требуется {estimated_cost/100:.2f}₽, у вас {current_user.balance_tokens/100:.2f}₽"
            )

        # Create prediction record in database
        prediction = await MiniAppVideoPrediction.create(
            prediction_id=prediction_id,
            user=current_user,
            session_id=payload.session_id,
            prompt=payload.prompt,
            model_id=payload.model_id,
            mode=payload.mode,
            settings=payload.settings,
            input_image_s3_key=input_image_s3_key,
            status="queued",
            progress=0,
            user_agent=user_agent,
            ip_address=client_ip,
            estimated_cost_cents=estimated_cost
        )
        
        logger.info(
            f"Created MiniApp video prediction: {prediction_id} for user {current_user.id} (tg_id: {current_user.tg_id})"
        )
        
        # Publish to existing RabbitMQ queue
        queue_payload = {
            "source": "miniapp",                    # Отличаем от bot запросов 
            "prediction_id": prediction_id,         # Наш внутренний ID
            "user_id": str(current_user.id),        # UUID as string
            "session_id": payload.session_id,
            "prompt": payload.prompt,
            "model_id": payload.model_id,
            "mode": payload.mode,
            "settings": payload.settings,
            "input_image_s3_key": input_image_s3_key,
        }
        
        # Используем существующую очередь generate_video
        await publish_task(bot_settings.QUEUE_GENERATE_VIDEO, queue_payload)
        
        logger.info(
            f"Published video generation task to RabbitMQ: {prediction_id} -> {bot_settings.QUEUE_GENERATE_VIDEO}"
        )
        
        # Update prediction with RabbitMQ message info
        prediction.rabbitmq_message_id = prediction_id  # Track for debugging
        await prediction.save()
        
        # Get queue position estimate
        queue_position = await estimate_queue_position(current_user)
        estimated_wait = calculate_estimated_wait_time(queue_position, payload.model_id)
        
        return MiniAppVideoGenerateResponse(
            ok=True,
            prediction_id=prediction_id,
            status="queued",
            queue_position=queue_position,
            estimated_wait_time_seconds=estimated_wait,
            message="Видео генерация поставлена в очередь и будет обработана в фоне."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Video generation error for user {current_user.id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Не удалось поставить задачу в очередь. Попробуйте позже."
        )


@router.get("/status/{prediction_id}", response_model=VideoStatusResponse)
async def get_video_status(
    prediction_id: str,
    current_user: User = Depends(get_current_user)
) -> VideoStatusResponse:
    """
    Получает статус генерации видео по prediction_id.
    
    Используется для fallback polling если SSE недоступно.
    """
    prediction = await MiniAppVideoPrediction.get_or_none(
        prediction_id=prediction_id,
        user=current_user
    )
    
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")
    
    # Generate fresh presigned URL if S3 key exists
    s3_presigned_url = prediction.s3_presigned_url
    last_frame_url = None
    
    if prediction.s3_key or prediction.last_frame_s3_key:
        try:
            s3_settings = ApiS3Settings()
            s3 = S3Client(
                endpoint_url=s3_settings.S3_ENDPOINT_URL,
                region_name=s3_settings.get_region(),
                access_key_id=s3_settings.S3_ACCESS_KEY_ID,
                secret_access_key=s3_settings.S3_SECRET_ACCESS_KEY,
                bucket=s3_settings.get_bucket(),
                public_url=s3_settings.S3_PUBLIC_URL
            )
            
            if prediction.s3_key:
                s3_presigned_url = await s3.presign_get(prediction.s3_key, expires_in=3600)
                
            if prediction.last_frame_s3_key:
                last_frame_url = await s3.presign_get(prediction.last_frame_s3_key, expires_in=3600)
                
        except Exception as e:
            logger.error(f"Error generating presigned URL for {prediction.prediction_id}: {e}")

    return VideoStatusResponse(
        prediction_id=prediction.prediction_id,
        status=prediction.status,
        progress=prediction.progress,
        prompt=prediction.prompt,
        model_id=prediction.model_id,
        output_video_url=prediction.output_video_url,
        s3_presigned_url=s3_presigned_url,
        last_frame_url=last_frame_url,
        last_frame_s3_key=prediction.last_frame_s3_key if prediction.model_id == "sora-2-enhanced" else None,
        error_message=prediction.error_message,
        created_at=prediction.queued_at.isoformat(),
        completed_at=prediction.completed_at.isoformat() if prediction.completed_at else None
    )


@router.get("/history")
async def get_user_video_history(
    current_user: User = Depends(get_current_user),
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0, ge=0)
) -> Dict[str, Any]:
    """Получает историю генераций видео пользователя."""
    
    predictions = await MiniAppVideoPrediction.filter(
        user=current_user
    ).order_by("-queued_at").offset(offset).limit(limit).all()
    
    total_count = await MiniAppVideoPrediction.filter(user=current_user).count()
    
    # Generate presigned URLs for all predictions with S3 keys
    s3_settings = ApiS3Settings()
    s3 = S3Client(
        endpoint_url=s3_settings.S3_ENDPOINT_URL,
        region_name=s3_settings.get_region(),
        access_key_id=s3_settings.S3_ACCESS_KEY_ID,
        secret_access_key=s3_settings.S3_SECRET_ACCESS_KEY,
        bucket=s3_settings.get_bucket(),
        public_url=s3_settings.S3_PUBLIC_URL
    )
    result_predictions = []
    
    for p in predictions:
        s3_url = p.s3_presigned_url
        last_frame_url = None
        
        if p.s3_key or p.last_frame_s3_key:
            try:
                if p.s3_key:
                    s3_url = await s3.presign_get(p.s3_key, expires_in=3600)
                if p.last_frame_s3_key:
                    last_frame_url = await s3.presign_get(p.last_frame_s3_key, expires_in=3600)
            except Exception:
                pass
                
        result_predictions.append({
            "prediction_id": p.prediction_id,
            "prompt": p.prompt,
            "model_id": p.model_id,
            "status": p.status,
            "progress": p.progress,
            "output_video_url": p.output_video_url,
            "s3_presigned_url": s3_url,
            "last_frame_url": last_frame_url,
            "last_frame_s3_key": p.last_frame_s3_key if p.model_id == "sora-2-enhanced" else None,
            "error_message": p.error_message,
            "created_at": p.queued_at.isoformat(),
            "completed_at": p.completed_at.isoformat() if p.completed_at else None,
            "estimated_cost_cents": p.estimated_cost_cents,
            "actual_cost_cents": p.actual_cost_cents,
        })

    return {
        "predictions": result_predictions,
        "total_count": total_count,
        "limit": limit,
        "offset": offset
    }


@router.delete("/prediction/{prediction_id}")
async def cancel_video_generation(
    prediction_id: str,
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    """Отменяет генерацию видео если она ещё в очереди."""
    
    prediction = await MiniAppVideoPrediction.get_or_none(
        prediction_id=prediction_id,
        user=current_user
    )
    
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")
    
    # Если статус failed - удаляем запись
    if prediction.status == "failed":
        await prediction.delete()
        logger.info(f"User {current_user.id} deleted failed prediction {prediction_id}")
        return {
            "ok": True,
            "prediction_id": prediction_id,
            "status": "deleted",
            "message": "Видео удалено"
        }

    # Можно отменить только если статус queued
    if prediction.status not in ["queued"]:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel prediction with status: {prediction.status}"
        )
    
    # Update status to canceled
    prediction.status = "canceled"
    prediction.completed_at = prediction.queued_at
    prediction.error_message = "Canceled by user"
    await prediction.save()
    
    logger.info(f"User {current_user.id} canceled prediction {prediction_id}")
    
    return {
        "ok": True,
        "prediction_id": prediction_id,
        "status": "canceled",
        "message": "Генерация видео отменена"
    }


# Helper functions

async def estimate_queue_position(user: User) -> int | None:
    """Приблизительная оценка позиции в очереди."""
    try:
        # Подсчитываем задачи в очереди, созданные раньше
        queued_before = await MiniAppVideoPrediction.filter(
            status="queued",
            queued_at__lt=user.created_at  # Примерная оценка
        ).count()
        
        # Добавляем обрабатываемые задачи
        processing_count = await MiniAppVideoPrediction.filter(
            status="processing"
        ).count()
        
        return queued_before + processing_count
    except Exception as e:
        logger.error(f"Error estimating queue position: {e}")
        return None


def calculate_estimated_wait_time(queue_position: int | None, model_id: str) -> int | None:
    """Приблизительное время ожидания в секундах."""
    if queue_position is None:
        return None
    
    # Средние времена генерации по моделям
    avg_processing_times = {
        "veo-3": 150,      # 2.5 минуты
        "openai/sora-2": 180,  # 3 минуты
        "sora-2-enhanced": 180, # 3 минуты
        "default": 120     # 2 минуты по умолчанию
    }
    
    avg_time = avg_processing_times.get(model_id, avg_processing_times["default"])
    
    # Учитываем очередь (предполагаем 3 параллельных worker'а)
    estimated_seconds = (queue_position * avg_time) // 3
    
    return max(estimated_seconds, 30)  # Минимум 30 секунд


# Internal endpoint для обновления status из webhook'ов
# Этот endpoint будет вызываться из webhook handler'ов

class UpdatePredictionRequest(BaseModel):
    """Внутренний запрос обновления статуса от webhook."""
    prediction_id: str
    status: str
    progress: int | None = None
    output_video_url: str | None = None
    error_message: str | None = None
    replicate_prediction_id: str | None = None
    generation_metadata: Dict[str, Any] | None = None


@router.patch("/internal/update-status")
async def update_prediction_status(payload: UpdatePredictionRequest) -> Dict[str, Any]:
    """
    Внутренний endpoint для обновления статуса prediction из webhook'ов.
    
    Этот endpoint вызывается из webhook handler'ов когда приходят уведомления от Replicate.
    """
    prediction = await MiniAppVideoPrediction.get_or_none(
        prediction_id=payload.prediction_id
    )
    
    if not prediction:
        logger.warning(f"Prediction {payload.prediction_id} not found for status update")
        return {"ok": False, "error": "Prediction not found"}
    
    # Update fields
    old_status = prediction.status
    prediction.status = payload.status
    
    if payload.progress is not None:
        prediction.progress = max(0, min(100, payload.progress))
    
    if payload.output_video_url:
        prediction.output_video_url = payload.output_video_url
        
        # If succeeded, queue for processing (download, upload to S3, extract frame)
        if payload.status == "succeeded":
            try:
                # Set status to processing temporarily until worker finishes
                # This prevents frontend from showing "succeeded" without thumbnail
                prediction.status = "processing"
                
                # Publish to RabbitMQ for background processing
                queue_payload = {
                    "prediction_id": prediction.prediction_id,
                    "video_url": payload.output_video_url
                }
                await publish_task(bot_settings.QUEUE_PROCESS_VIDEO_RESULT, queue_payload)
                
                logger.info(f"Published video processing task to RabbitMQ for {prediction.prediction_id}")
                
            except Exception as e:
                logger.error(f"Error publishing video processing task: {e}")
                # Fallback: keep as succeeded but without S3/thumbnail (better than stuck in processing)
                prediction.status = "succeeded"
    
    if payload.error_message:
        prediction.error_message = payload.error_message
    
    if payload.replicate_prediction_id:
        prediction.replicate_prediction_id = payload.replicate_prediction_id
    
    if payload.generation_metadata:
        prediction.generation_metadata = payload.generation_metadata
    
    # Update timestamps
    if payload.status == "processing" and old_status == "queued":
        prediction.processing_started_at = prediction.queued_at
    elif payload.status in ["succeeded", "failed", "canceled"]:
        prediction.completed_at = prediction.queued_at
    
    # Increment webhook counter
    prediction.webhook_attempts += 1
    prediction.webhook_received_at = prediction.queued_at
    
    await prediction.save()
    
    logger.info(
        f"Updated prediction {payload.prediction_id}: {old_status} -> {payload.status}"
    )
    
    return {
        "ok": True,
        "prediction_id": payload.prediction_id,
        "old_status": old_status,
        "new_status": payload.status
    }


@router.get("/find-by-replicate-id/{replicate_prediction_id}")
async def find_by_replicate_id(replicate_prediction_id: str) -> Dict[str, Any]:
    """
    Находит MiniApp prediction по Replicate prediction ID.
    
    Используется webhook handler'ами для связывания Replicate callbacks с нашими records.
    """
    prediction = await MiniAppVideoPrediction.get_or_none(
        replicate_prediction_id=replicate_prediction_id
    ).prefetch_related("user")
    
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")
    
    return {
        "prediction_id": prediction.prediction_id,
        "user_id": str(prediction.user_id),
        "tg_id": str(prediction.user.tg_id),
        "session_id": prediction.session_id,
        "status": prediction.status
    }


@router.get("/queue/stats")
async def get_queue_stats(current_user: User = Depends(get_current_user)) -> Dict[str, Any]:
    """Получает статистику очереди для пользователя и общую."""
    
    # User-specific stats
    user_queued = await MiniAppVideoPrediction.filter(
        user=current_user,
        status="queued"
    ).count()
    
    user_processing = await MiniAppVideoPrediction.filter(
        user=current_user,
        status="processing"
    ).count()
    
    user_completed_today = await MiniAppVideoPrediction.filter(
        user=current_user,
        status__in=["succeeded", "failed"],
        completed_at__gte=lambda: prediction.queued_at.replace(hour=0, minute=0, second=0)
    ).count()
    
    # Global stats
    global_queued = await MiniAppVideoPrediction.filter(status="queued").count()
    global_processing = await MiniAppVideoPrediction.filter(status="processing").count()
    
    return {
        "user_stats": {
            "queued": user_queued,
            "processing": user_processing,
            "completed_today": user_completed_today,
            "daily_limit_remaining": max(0, 10 - user_completed_today)  # Лимит 10/день
        },
        "queue_stats": {
            "total_queued": global_queued,
            "total_processing": global_processing,
            "estimated_wait_minutes": max(1, global_queued * 2 // 3)  # 3 workers assumption
        },
        "limits": {
            "max_concurrent": 3,
            "daily_limit": 10
        }
    }


@router.post("/internal/queue/publish")
async def internal_queue_publish(payload: Dict[str, Any]) -> Dict[str, bool]:
    """
    Внутренний endpoint для публикации в RabbitMQ из MiniApp Next.js API.
    
    Используется Next.js API routes для доступа к Python RabbitMQ инфраструктуре.
    """
    try:
        queue_name = payload["queue"]
        task_payload = payload["payload"]
        
        # Validate queue name
        allowed_queues = [
            bot_settings.QUEUE_GENERATE_VIDEO,
            bot_settings.QUEUE_GENERATE_FLUX,
            bot_settings.QUEUE_CLEANUP_STORAGE,
        ]
        
        if queue_name not in allowed_queues:
            raise HTTPException(status_code=400, detail=f"Queue {queue_name} not allowed")
        
        # Publish using existing RabbitMQ infrastructure
        await publish_task(queue_name, task_payload)
        
        logger.info(f"Published task to {queue_name} from internal API")
        
        return {"success": True, "queue": queue_name}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Internal queue publish error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to publish to queue")


@router.get("/recovery/{session_id}")
async def get_session_recovery_data(
    session_id: str,
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Получает данные для recovery сессии при возврате пользователя в приложение.
    
    Возвращает активные и недавно завершенные генерации для session recovery dialog.
    """
    # Get active predictions for session
    active_predictions = await MiniAppVideoPrediction.filter(
        user=current_user,
        session_id=session_id,
        status__in=["queued", "processing"]
    ).order_by("-queued_at").all()
    
    # Get recently completed predictions (last 30 minutes)
    from datetime import datetime, timedelta
    recent_cutoff = datetime.utcnow() - timedelta(minutes=30)
    
    recent_completed = await MiniAppVideoPrediction.filter(
        user=current_user,
        session_id=session_id,
        status__in=["succeeded", "failed"],
        completed_at__gte=recent_cutoff
    ).order_by("-completed_at").limit(3).all()
    
    def prediction_to_dict(p: MiniAppVideoPrediction) -> Dict[str, Any]:
        return {
            "prediction_id": p.prediction_id,
            "prompt": p.prompt,
            "model_id": p.model_id,
            "status": p.status,
            "progress": p.progress,
            "output_video_url": p.output_video_url,
            "s3_presigned_url": p.s3_presigned_url,
            "error_message": p.error_message,
            "created_at": p.queued_at.isoformat(),
            "completed_at": p.completed_at.isoformat() if p.completed_at else None,
        }
    
    return {
        "session_id": session_id,
        "active_predictions": [prediction_to_dict(p) for p in active_predictions],
        "recent_completed": [prediction_to_dict(p) for p in recent_completed],
        "has_recoverable_sessions": len(active_predictions) > 0 or len(recent_completed) > 0,
        "recovery_message": f"Найдено {len(active_predictions)} активных и {len(recent_completed)} недавних генераций" if active_predictions or recent_completed else None
    }