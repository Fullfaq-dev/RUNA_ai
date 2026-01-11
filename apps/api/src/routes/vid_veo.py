from __future__ import annotations

from typing import List

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from apps.api.src.domain.models import ImgVeoPrefs, User
from apps.api.src.routes.security import get_current_user

from apps.api.src.domain.providers.router import get_provider_by_modality


router = APIRouter(prefix="/api/vid/veo", tags=["vid_veo"])


class VeoModel(BaseModel):
    id: str
    name: str
    priceTokens: int
    durations: List[str]
    aspects: List[str]


class VeoModelsOut(BaseModel):
    models: List[VeoModel]


class VeoPreferencesIn(BaseModel):
    modelId: str
    duration: str
    aspect: str


MODELS: List[VeoModel] = [
    # Only expose three models as requested
    VeoModel(id="veo2", name="Veo 2", priceTokens=300, durations=["5s", "8s"], aspects=["9:16", "16:9"]),
    VeoModel(id="veo3", name="Veo 3", priceTokens=600, durations=["8s"], aspects=["9:16", "16:9"]),
    VeoModel(id="veo3-fast", name="Veo 3 Fast", priceTokens=450, durations=["8s"], aspects=["9:16", "16:9"]),
]


@router.get("/models", response_model=VeoModelsOut)
async def get_models() -> VeoModelsOut:
    return VeoModelsOut(models=MODELS)


@router.post("/preferences")
async def save_preferences(payload: VeoPreferencesIn, current_user: User = Depends(get_current_user)) -> dict:
    model = next((m for m in MODELS if m.id == payload.modelId), None)
    if not model:
        raise HTTPException(status_code=400, detail="Unknown modelId")
    if payload.duration not in model.durations:
        raise HTTPException(status_code=400, detail="Invalid duration")
    if payload.aspect not in model.aspects:
        raise HTTPException(status_code=400, detail="Invalid aspect")
    # upsert per-user preferences
    prefs = await ImgVeoPrefs.filter(user_id=current_user.id).first()
    if prefs is None:
        await ImgVeoPrefs.create(user_id=current_user.id, model_id=payload.modelId, duration=payload.duration, aspect=payload.aspect)
    else:
        prefs.model_id = payload.modelId
        prefs.duration = payload.duration
        prefs.aspect = payload.aspect
        await prefs.save()
    return {"ok": True}


class VeoPreferencesOut(BaseModel):
    modelId: str
    duration: str
    aspect: str


@router.get("/preferences", response_model=VeoPreferencesOut)
async def get_preferences(current_user: User = Depends(get_current_user)) -> VeoPreferencesOut:
    prefs = await ImgVeoPrefs.filter(user_id=current_user.id).first()
    # defaults
    default_model = next((m for m in MODELS if m.name.lower().endswith('veo 3')), MODELS[0])
    model_id = default_model.id
    duration = '8s'
    aspect = '16:9'
    if prefs:
        model_id = prefs.model_id or model_id
        duration = prefs.duration or duration
        aspect = prefs.aspect or aspect
    return VeoPreferencesOut(modelId=model_id, duration=duration, aspect=aspect)


class VeoGenerateIn(BaseModel):
    prompt: str = Field(min_length=1)
    chat_id: int  # Telegram chat ID для отправки результата


@router.post("/generate")
async def generate_video(payload: VeoGenerateIn, current_user: User = Depends(get_current_user)) -> dict:
    """Start video generation task."""
    # Get user preferences
    prefs = await ImgVeoPrefs.filter(user_id=current_user.id).first()
    if not prefs:
        raise HTTPException(status_code=400, detail="No preferences set. Please configure model settings first.")
    
    # Publish to RabbitMQ
    from apps.bot.src.services.rabbitmq import publish_task
    from apps.bot.src.config.settings import settings as bot_settings
    
    await publish_task(
        bot_settings.QUEUE_GENERATE_VIDEO,
        {
            "tg_id": current_user.tg_id,
            "chat_id": payload.chat_id,
            "prompt": payload.prompt,
            "model_id": prefs.model_id,
            "aspect": prefs.aspect,
        }
    )
    
    return {"ok": True, "message": "Video generation started. This may take up to 6 minutes."}


