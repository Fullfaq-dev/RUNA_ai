from __future__ import annotations

from aiogram import Router, F
from aiogram.types import Message, PhotoSize
from aiogram.fsm.context import FSMContext
from io import BytesIO
from uuid import uuid4

from .states import AppStates
from apps.api.src.domain.models import User as DbUser, ImgFluxPrefs
from ...services.puter_ai import puter_ai_service
from ...services.s3 import S3Client
from ...services.rabbitmq import publish_task
from ...config.settings import settings
from ...utils.typing_utils import with_typing


router = Router()


@router.message(AppStates.flux_menu, F.text | F.photo)
@with_typing()
async def handle_flux_message(message: Message, state: FSMContext) -> None:
    """Handle FLUX generation requests with optional reference image."""
    tg_id = message.from_user.id if message.from_user else 0
    
    # Get user from database
    user = await DbUser.get_or_none(tg_id=tg_id)
    if user is None:
        from ...services.users import get_or_create_user
        user = await get_or_create_user(
            tg_id=tg_id,
            username=message.from_user.username if message.from_user else None,
            first_name=message.from_user.first_name if message.from_user else None,
            last_name=message.from_user.last_name if message.from_user else None
        )
    
    # Extract prompt and reference image
    prompt = None
    reference_image_url = None
    
    # Case 1: Photo with caption (правильно)
    if message.photo and message.caption:
        prompt = message.caption
        # Get largest photo
        photo: PhotoSize = message.photo[-1]
        # Download and upload to S3
        file = await message.bot.get_file(photo.file_id)
        file_bytes = BytesIO()
        await message.bot.download_file(file.file_path, file_bytes)
        
        # Upload to S3
        s3_key = f"flux/references/{user.id}/{uuid4()}.jpg"
        s3 = S3Client()
        await s3.upload_file(s3_key, file_bytes.getvalue(), "image/jpeg")
        reference_image_url = await s3.presign_get(s3_key, expires_s=3600)
    
    # Case 2: Photo without caption (ошибка)
    elif message.photo and not message.caption:
        await message.answer(
            "⚠️ **Референс изображение принимается только 'как фото'**\n\n"
            "Пожалуйста, не грузите изображение 'как файл', а так же указывайте "
            "свой запрос вместе с загружаемой картинкой в одном сообщении.\n\n"
            "**Правильно:** Отправьте фото с подписью (caption)",
            parse_mode="Markdown"
        )
        return
    
    # Case 3: Just text
    elif message.text:
        prompt = message.text
    
    if not prompt:
        await message.answer("❌ Пожалуйста, укажите текстовый запрос")
        return
    
    # Get preferences
    prefs = await ImgFluxPrefs.filter(user_id=user.id).first()
    
    # Prepare task data
    task_data = {
        "tg_id": tg_id,
        "chat_id": message.chat.id,
        "message_id": message.message_id,
        "prompt": prompt,
        "reference_image_url": reference_image_url,
        "model_id": prefs.model_id if prefs else "flux-schnell",
        "aspect": prefs.aspect if prefs else "1:1",
        "prefs": {
            "parallel": prefs.parallel if prefs else 1,
            "seed_random": prefs.seed_random if prefs else True,
            "seed": prefs.seed if prefs else None,
            "cfg": prefs.cfg if prefs else 3.5,
            "steps": prefs.steps if prefs else 28,
            "ref_strength": prefs.ref_strength if prefs else 50,
            "raw_mode": prefs.raw_mode if prefs else False,
        }
    }
    
    # Publish to RabbitMQ
    await publish_task(settings.QUEUE_GENERATE_FLUX, task_data)
    
    # Send acknowledgment
    model_display = puter_ai_service.get_flux_model_display_name(task_data["model_id"])
    await message.answer(f"🎨 Генерирую изображение ({model_display})...\n\nЭто может занять до минуты.")

