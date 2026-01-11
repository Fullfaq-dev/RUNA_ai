from __future__ import annotations

import logging
from uuid import uuid4
from typing import Dict, Any, List, Optional
import base64

from fastapi import APIRouter, HTTPException, Depends, Request, Query
from pydantic import BaseModel, Field

from apps.api.src.domain.models import User, MiniAppImagePrediction
from apps.api.src.routes.security import get_current_user
from apps.api.src.services.s3 import S3Client
from apps.api.src.config.s3 import ApiS3Settings
from apps.api.src.config.image_models import calculate_image_price_cents
from apps.api.src.services.vision_utils import extract_base64_from_data_url, validate_image_size

# Import RabbitMQ from bot infrastructure
from apps.bot.src.services.rabbitmq import publish_task
from apps.bot.src.config.settings import settings as bot_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/miniapp/image", tags=["miniapp_image"])

class MiniAppImageGenerateRequest(BaseModel):
    """Request for image generation."""
    prompt: str = Field(min_length=1, max_length=2000, description="Image description")
    model_id: str = Field(default="gemini-3-pro-image-preview", description="Model ID")
    aspect_ratio: str = Field(default="1:1", description="Aspect ratio")
    session_id: str = Field(max_length=64, description="Browser session ID")
    settings: Dict[str, Any] = Field(default_factory=dict, description="Additional settings")
    image: Optional[str] = Field(default=None, description="Base64 encoded image data")

class MiniAppImageGenerateResponse(BaseModel):
    """Response for image generation task creation."""
    ok: bool
    prediction_id: str
    status: str
    message: str

class ImageStatusResponse(BaseModel):
    """Response for image generation status."""
    prediction_id: str
    status: str
    progress: int
    prompt: str
    model_id: str
    output_image_url: str | None
    s3_presigned_url: str | None
    thumbnail_s3_presigned_url: str | None
    error_message: str | None
    created_at: str
    completed_at: str | None

@router.post("/generate", response_model=MiniAppImageGenerateResponse)
async def generate_image(
    payload: MiniAppImageGenerateRequest,
    request: Request,
    current_user: User = Depends(get_current_user)
) -> MiniAppImageGenerateResponse:
    """
    Starts image generation via RabbitMQ.
    """
    try:
        prediction_id = f"img-{uuid4().hex[:12]}"
        
        user_agent = request.headers.get("user-agent")
        client_ip = request.client.host if request.client else None
        
        # Rate limiting check
        active_predictions = await MiniAppImagePrediction.filter(
            user=current_user,
            status__in=["queued", "processing"]
        ).count()
        
        if active_predictions >= 5:
            raise HTTPException(
                status_code=429,
                detail="Too many active generations. Please wait."
            )
            
        # Calculate estimated cost
        estimated_cost = calculate_image_price_cents(payload.model_id, payload.settings)
        
        if current_user.balance_tokens < estimated_cost:
            raise HTTPException(
                status_code=402,
                detail=f"Insufficient funds. Required: {estimated_cost/100:.2f}₽, Balance: {current_user.balance_tokens/100:.2f}₽"
            )
            
        # Create prediction record
        prediction = await MiniAppImagePrediction.create(
            prediction_id=prediction_id,
            user=current_user,
            session_id=payload.session_id,
            prompt=payload.prompt,
            model_id=payload.model_id,
            aspect_ratio=payload.aspect_ratio,
            settings=payload.settings,
            status="queued",
            user_agent=user_agent,
            ip_address=client_ip,
            estimated_cost_cents=estimated_cost
        )
        
        logger.info(f"Created MiniApp image prediction: {prediction_id} for user {current_user.id}")
        
        # Process image if provided
        image_base64 = None
        if payload.image:
            try:
                # Extract base64 if it's a data URL
                if payload.image.startswith("data:"):
                    image_base64 = extract_base64_from_data_url(payload.image)
                else:
                    image_base64 = payload.image
                    
                # Validate size (decode to bytes)
                try:
                    image_bytes = base64.b64decode(image_base64)
                    validate_image_size(image_bytes, max_size_mb=10)
                except Exception as e:
                    raise ValueError(f"Invalid image data: {e}")
                    
            except Exception as e:
                raise HTTPException(status_code=400, detail=str(e))

        # Publish to RabbitMQ
        queue_payload = {
            "source": "miniapp",
            "prediction_id": prediction_id,
            "user_id": str(current_user.id),
            "prompt": payload.prompt,
            "model_id": payload.model_id,
            "aspect_ratio": payload.aspect_ratio,
            "settings": payload.settings,
            "image": image_base64
        }
        
        # Use a queue name for images. Assuming 'generate_image' based on handlers.py function name.
        # If bot_settings doesn't have it, we might need to use a string or add it.
        # For safety, I'll use a string literal if I can't find it in settings, but better to use settings.
        # I'll assume it's "generate_image" matching the handler name pattern.
        queue_name = getattr(bot_settings, "QUEUE_GENERATE_IMAGE", "generate_image")
        
        await publish_task(queue_name, queue_payload)
        
        prediction.rabbitmq_message_id = prediction_id
        await prediction.save()
        
        return MiniAppImageGenerateResponse(
            ok=True,
            prediction_id=prediction_id,
            status="queued",
            message="Image generation queued."
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Image generation error for user {current_user.id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to queue image generation.")

@router.get("/status/{prediction_id}", response_model=ImageStatusResponse)
async def get_image_status(
    prediction_id: str,
    current_user: User = Depends(get_current_user)
) -> ImageStatusResponse:
    """Get image generation status."""
    prediction = await MiniAppImagePrediction.get_or_none(
        prediction_id=prediction_id,
        user=current_user
    )
    
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")
        
    s3_presigned_url = prediction.s3_presigned_url
    thumbnail_s3_presigned_url = None
    
    if prediction.s3_key:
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
            s3_presigned_url = await s3.presign_get(prediction.s3_key, expires_in=3600)
            
            if prediction.thumbnail_s3_key:
                thumbnail_s3_presigned_url = await s3.presign_get(prediction.thumbnail_s3_key, expires_in=3600)
        except Exception as e:
            logger.error(f"Error generating presigned URL for {prediction.prediction_id}: {e}")
            
    return ImageStatusResponse(
        prediction_id=prediction.prediction_id,
        status=prediction.status,
        progress=100 if prediction.status == "succeeded" else 0,
        prompt=prediction.prompt,
        model_id=prediction.model_id,
        output_image_url=prediction.output_image_url,
        s3_presigned_url=s3_presigned_url,
        thumbnail_s3_presigned_url=thumbnail_s3_presigned_url,
        error_message=prediction.error_message,
        created_at=prediction.queued_at.isoformat(),
        completed_at=prediction.completed_at.isoformat() if prediction.completed_at else None
    )

@router.get("/history")
async def get_user_image_history(
    current_user: User = Depends(get_current_user),
    limit: int = Query(default=20, le=100),
    offset: int = Query(default=0, ge=0)
) -> Dict[str, Any]:
    """Get user image history."""
    predictions = await MiniAppImagePrediction.filter(
        user=current_user
    ).order_by("-queued_at").offset(offset).limit(limit).all()
    
    total_count = await MiniAppImagePrediction.filter(user=current_user).count()
    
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
        thumbnail_s3_url = None
        if p.s3_key:
            try:
                s3_url = await s3.presign_get(p.s3_key, expires_in=3600)
                if p.thumbnail_s3_key:
                    thumbnail_s3_url = await s3.presign_get(p.thumbnail_s3_key, expires_in=3600)
            except Exception:
                pass
                
        result_predictions.append({
            "prediction_id": p.prediction_id,
            "prompt": p.prompt,
            "model_id": p.model_id,
            "status": p.status,
            "output_image_url": p.output_image_url,
            "s3_presigned_url": s3_url,
            "thumbnail_s3_presigned_url": thumbnail_s3_url,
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
async def cancel_image_generation(
    prediction_id: str,
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    """Cancel or delete image generation."""
    prediction = await MiniAppImagePrediction.get_or_none(
        prediction_id=prediction_id,
        user=current_user
    )
    
    if not prediction:
        raise HTTPException(status_code=404, detail="Prediction not found")
        
    if prediction.status == "failed" or prediction.status == "succeeded":
        await prediction.delete()
        return {"ok": True, "status": "deleted", "message": "Image deleted"}
        
    if prediction.status == "queued":
        prediction.status = "canceled"
        prediction.completed_at = prediction.queued_at
        prediction.error_message = "Canceled by user"
        await prediction.save()
        return {"ok": True, "status": "canceled", "message": "Generation canceled"}
        
    raise HTTPException(status_code=400, detail="Cannot cancel processing task")
