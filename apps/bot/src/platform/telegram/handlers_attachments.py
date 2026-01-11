from __future__ import annotations

from datetime import datetime
from typing import Optional

import httpx
from aiogram import Router, F
from aiogram.types import Message

from ...config.settings import settings
from ...services.users import has_accepted_terms
from ...services.s3 import S3Client
from ...services.redis_lock import redis_lock_service
from aiogram_i18n import I18nContext


router = Router()


_MAX_BYTES = 20 * 1024 * 1024
_ALLOWED_MIME = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "video/mp4",
    "video/webm",
    "application/pdf",
    "text/plain",
}


def _validate(mime: Optional[str], size: int) -> Optional[str]:
    if size > _MAX_BYTES:
        return f"Слишком большой файл: {size} B > {_MAX_BYTES} B (лимит 20 МБ)"
    if mime:
        m = mime.lower()
        if m not in _ALLOWED_MIME:
            return f"Недопустимый MIME: {m}"
    return None


@router.message(F.document | F.photo | F.video)
async def handle_file_upload(message: Message, i18n: I18nContext) -> None:
    print(f"🔍 DEBUG: attachments handler triggered")
    print(f"   📁 Document: {bool(message.document)}")
    print(f"   🖼️ Photo: {bool(message.photo)}")
    print(f"   📹 Video: {bool(message.video)}")
    print(f"   📦 Media Group ID: {message.media_group_id}")
    print(f"   👤 User ID: {message.from_user.id if message.from_user else 'None'}")
    
    # ВАЖНО: Если это media group в text_mode, не обрабатываем здесь
    # Позволяем text_router обработать группу целиком
    if message.media_group_id:
        print(f"   ⏭️ SKIP: Media group detected, letting text_router handle it")
        return
    
    uid = message.from_user.id if message.from_user else 0
    
    # Проверяем блокировку пользователя
    if not await redis_lock_service.acquire_lock(uid):
        await message.answer("⏳ Я занят обработкой вашего предыдущего запроса. Пожалуйста, подождите.")
        return

    try:
        if not await has_accepted_terms(uid):
            await message.answer(i18n.get("terms_required"))
            return

        file_id: Optional[str] = None
        filename: str = "file"
        mime: Optional[str] = None
        size: int = 0

        if message.document:
            doc = message.document
            file_id = doc.file_id
            filename = doc.file_name or doc.file_unique_id or "document"
            mime = doc.mime_type or "application/octet-stream"
            size = doc.file_size or 0
        elif message.photo:
            photo = message.photo[-1]
            file_id = photo.file_id
            # Telegram photos are usually JPEG when compressed
            filename = f"{photo.file_unique_id or photo.file_id}.jpg"
            mime = "image/jpeg"
            size = photo.file_size or 0
        elif message.video:
            vid = message.video
            file_id = vid.file_id
            filename = vid.file_name or f"{vid.file_unique_id or vid.file_id}.mp4"
            mime = vid.mime_type or "video/mp4"
            size = vid.file_size or 0

        if not file_id:
            await message.answer(i18n.get("file_undetected"))
            return

        err = _validate(mime, size)
        if err:
            await message.answer(err)
            return

        # Build S3 key with daily prefix
        today = datetime.utcnow().strftime("%Y-%m-%d")
        s3_key = f"uploads/{uid}/{today}/{filename}"

        # Presign PUT URL with retention tags
        s3 = S3Client()
        retention_days = 7 if (mime or "").lower().startswith("video/") else 30
        tags = {"retention_days": str(retention_days), "user_id": str(uid), "uploaded": today}
        presigned_url = await s3.presign_put(key=s3_key, content_type=mime or "application/octet-stream", tags=tags)

        # Get Telegram download URL
        tg_file = await message.bot.get_file(file_id)
        file_path = tg_file.file_path
        tg_url = f"https://api.telegram.org/file/bot{settings.TELEGRAM_TOKEN}/{file_path}"

        headers = {"Content-Type": mime or "application/octet-stream"}

        async with httpx.AsyncClient(follow_redirects=True, timeout=httpx.Timeout(120)) as client:
            async def tg_stream():
                async with client.stream("GET", tg_url) as resp:
                    resp.raise_for_status()
                    async for chunk in resp.aiter_bytes():
                        yield chunk
            put_resp = await client.put(presigned_url, headers=headers, content=tg_stream())
            if put_resp.status_code // 100 != 2:
                await message.answer(i18n.get("upload_error_s3", code=str(put_resp.status_code)))
                return

        await message.answer(i18n.get("upload_done"))
    
    finally:
        # Снимаем блокировку
        await redis_lock_service.release_lock(uid)
