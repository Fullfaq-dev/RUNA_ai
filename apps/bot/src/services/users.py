from __future__ import annotations

import logging
from datetime import datetime, timezone

from apps.api.src.domain.models import User
from apps.bot.src.utils.tokens import generate_user_token
from apps.bot.src.services.rabbitmq import publish_task
from apps.bot.src.config.settings import settings

logger = logging.getLogger(__name__)


async def get_or_create_user(
    tg_id: int, 
    username: str | None = None, 
    first_name: str | None = None,
    last_name: str | None = None,
    lang: str | None = None
) -> User:
    user = await User.get_or_none(tg_id=tg_id)
    is_new = user is None
    
    if is_new:
        # Генерируем токен для доступа к miniapp
        token = generate_user_token()
        user = await User.create(
            tg_id=tg_id, 
            username=username,
            first_name=first_name,
            last_name=last_name,
            lang=(lang or "ru"), 
            token=token
        )
        logger.info(f"Created new user {tg_id}, avatar_url={user.avatar_url}")
        
        # Отправляем задачу на загрузку аватарки в фоне
        if user.avatar_url is None:
            logger.info(f"User {tg_id} has no avatar_url, scheduling upload task...")
            try:
                await publish_task(
                    settings.QUEUE_UPLOAD_AVATAR,
                    {"tg_id": tg_id, "user_id": str(user.id)}
                )
                logger.info(f"✅ Scheduled avatar upload for user {tg_id}")
            except Exception as e:
                # Не падаем если очередь недоступна
                logger.error(f"❌ Failed to schedule avatar upload for user {tg_id}: {e}")
        else:
            logger.info(f"User {tg_id} already has avatar_url, skipping upload")
    else:
        logger.info(f"User {tg_id} already exists, updating if needed...")
        # Обновляем данные если они изменились
        changed = False
        if user.token is None:
            user.token = generate_user_token()
            changed = True
        if username and username != user.username:
            user.username = username
            changed = True
        if first_name and first_name != user.first_name:
            user.first_name = first_name
            changed = True
        if last_name and last_name != user.last_name:
            user.last_name = last_name
            changed = True
        if changed:
            await user.save()
    return user


async def set_terms_accepted(
    tg_id: int,
    username: str | None = None,
    first_name: str | None = None,
    last_name: str | None = None
) -> User:
    user = await get_or_create_user(
        tg_id=tg_id,
        username=username,
        first_name=first_name,
        last_name=last_name
    )
    if user.accepted_terms_at is None:
        user.accepted_terms_at = datetime.now(timezone.utc)
        await user.save(update_fields=["accepted_terms_at"])
    return user


async def has_accepted_terms(tg_id: int) -> bool:
    user = await User.get_or_none(tg_id=tg_id)
    return bool(user and user.accepted_terms_at)


