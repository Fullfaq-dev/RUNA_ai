from __future__ import annotations

import logging
import json
from urllib.parse import urlparse, parse_qs
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
import secrets

from aiogram.utils.web_app import safe_parse_webapp_init_data

from apps.api.src.domain.models import User, UserAttribution
from apps.api.src.domain.schemas.utm import UTMData
from apps.api.src.routes.security import create_jwt
from apps.api.src.config.api import get_api_settings
from apps.api.src.config.s3 import ApiS3Settings
from apps.api.src.services.s3 import S3Client
from tortoise.exceptions import IntegrityError

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/api/auth", tags=["auth"])


def generate_user_token() -> str:
    """Генерирует криптографически стойкий токен для пользователя"""
    return secrets.token_urlsafe(32)


def parse_utm_from_start_param(start_param: Optional[str]) -> UTMData:
    """Парсит UTM данные из start_param Telegram"""
    utm_data = UTMData()
    
    if not start_param:
        return utm_data
    
    try:
        # start_param может содержать UTM данные в формате:
        # utm_source-source_medium-medium_campaign-campaign
        # или JSON строку в base64
        
        # Попробуем распарсить как простой формат разделенный дефисами
        if start_param.startswith('utm_'):
            parts = start_param.split('_')
            utm_params = {}
            
            i = 0
            while i < len(parts) - 1:
                if parts[i] in ['utm', 'source', 'medium', 'campaign', 'term', 'content']:
                    key = f"utm_{parts[i]}" if parts[i] != 'utm' else parts[i+1]
                    if key.startswith('utm_'):
                        utm_params[key] = parts[i + 1] if i + 1 < len(parts) else None
                i += 1
            
            utm_data.utm_source = utm_params.get('utm_source')
            utm_data.utm_medium = utm_params.get('utm_medium')
            utm_data.utm_campaign = utm_params.get('utm_campaign')
            utm_data.utm_term = utm_params.get('utm_term')
            utm_data.utm_content = utm_params.get('utm_content')
        
        # Альтернативно, попробуем как query string
        elif '=' in start_param:
            params = parse_qs(start_param)
            utm_data.utm_source = params.get('utm_source', [None])[0]
            utm_data.utm_medium = params.get('utm_medium', [None])[0]
            utm_data.utm_campaign = params.get('utm_campaign', [None])[0]
            utm_data.utm_term = params.get('utm_term', [None])[0]
            utm_data.utm_content = params.get('utm_content', [None])[0]
    
    except Exception as e:
        logger.warning(f"Failed to parse UTM from start_param: {e}")
    
    return utm_data


async def save_user_attribution(user: User, utm_data: UTMData, request: Request, session_id: Optional[str] = None) -> Optional[UserAttribution]:
    """Сохраняет данные атрибуции пользователя"""
    try:
        # Проверяем, есть ли UTM данные
        has_utm_data = any([
            utm_data.utm_source,
            utm_data.utm_medium,
            utm_data.utm_campaign,
            utm_data.utm_term,
            utm_data.utm_content
        ])
        
        if not has_utm_data:
            return None
        
        user_agent = request.headers.get("user-agent")
        
        attribution = await UserAttribution.create(
            user=user,
            utm_source=utm_data.utm_source,
            utm_medium=utm_data.utm_medium,
            utm_campaign=utm_data.utm_campaign,
            utm_term=utm_data.utm_term,
            utm_content=utm_data.utm_content,
            session_id=session_id,
            user_agent=user_agent
        )
        
        return attribution
        
    except Exception as e:
        logger.error(f"Failed to save user attribution: {e}")
        return None


class TelegramAuthIn(BaseModel):
    initDataRaw: str
    startParam: Optional[str] = None


class UserData(BaseModel):
    id: UUID | None = None
    tg_id: int
    username: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    avatar_url: str | None = None
    lang: str = "ru"


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserData


@router.post("/telegram", response_model=TokenOut)
async def auth_telegram(payload: TelegramAuthIn, request: Request) -> TokenOut:
    token = (get_api_settings().TELEGRAM_TOKEN or "").strip()
    if not token:
        raise HTTPException(status_code=500, detail="Telegram token is not configured")
    try:
        parsed = safe_parse_webapp_init_data(token=token, init_data=payload.initDataRaw)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid init data")

    tg_user = parsed.user
    if tg_user is None:
        raise HTTPException(status_code=401, detail="No user in init data")

    # Парсим UTM данные из start_param
    utm_data = parse_utm_from_start_param(payload.startParam)

    # upsert user с защитой от гонки
    tg_id = int(tg_user.id)
    user = await User.get_or_none(tg_id=tg_id)
    is_new_user = user is None
    
    if user is None:
        try:
            # Генерируем токен для нового пользователя
            user_token = generate_user_token()
            user = await User.create(
                tg_id=tg_id,
                username=tg_user.username,
                avatar_url=getattr(tg_user, "photo_url", None),
                lang=(tg_user.language_code or "ru"),
                token=user_token,
                # Сохраняем первичные UTM данные
                utm_source=utm_data.utm_source,
                utm_medium=utm_data.utm_medium,
                utm_campaign=utm_data.utm_campaign,
                utm_term=utm_data.utm_term,
                utm_content=utm_data.utm_content,
                utm_timestamp=datetime.utcnow() if any([utm_data.utm_source, utm_data.utm_medium, utm_data.utm_campaign]) else None,
                referrer_url=request.headers.get("referer")
            )
        except IntegrityError:
            # параллельный запрос создал пользователя — перечитаем
            user = await User.get(tg_id=tg_id)
            is_new_user = False
    else:
        changed = False
        if tg_user.username and tg_user.username != user.username:
            user.username = tg_user.username
            changed = True
        photo_url = getattr(tg_user, "photo_url", None)
        if photo_url and photo_url != getattr(user, "avatar_url", None):
            # If we're switching from S3 URL to Telegram CDN URL, delete the old S3 file
            old_avatar = user.avatar_url
            if old_avatar and old_avatar.startswith("http"):
                try:
                    # Parse S3 key from public URL
                    # Format: https://mitaiapp.ru/storage/mitai-private/avatars/xxx/profile.jpg?X-Amz-...
                    parsed_url = urlparse(old_avatar)
                    
                    # Check if this is our storage URL
                    if "/storage/" in parsed_url.path:
                        # Extract path after /storage/
                        # Example: /storage/mitai-private/avatars/xxx/profile.jpg
                        storage_path = parsed_url.path.split("/storage/", 1)[1]
                        
                        # Remove bucket name to get the key
                        # Example: mitai-private/avatars/xxx/profile.jpg -> avatars/xxx/profile.jpg
                        parts = storage_path.split("/", 1)
                        if len(parts) == 2:
                            s3_key = parts[1]
                        else:
                            s3_key = storage_path
                        
                        # Only delete if it looks like an avatar key
                        if s3_key and s3_key.startswith("avatars/"):
                            s3_settings = ApiS3Settings()
                            s3 = S3Client(
                                s3_settings.S3_ENDPOINT_URL,
                                s3_settings.get_region(),
                                s3_settings.S3_ACCESS_KEY_ID,
                                s3_settings.S3_SECRET_ACCESS_KEY,
                                s3_settings.get_bucket() or "",
                                s3_settings.S3_PUBLIC_URL
                            )
                            await s3.delete_object(s3_key)
                            logger.info(f"Deleted S3 avatar {s3_key} for user {user.tg_id}")
                except Exception as e:
                    # Don't fail if S3 deletion fails
                    logger.warning(f"Failed to delete old S3 avatar for user {user.tg_id}: {e}")
            
            user.avatar_url = photo_url
            changed = True
        if tg_user.language_code and tg_user.language_code != user.lang:
            user.lang = tg_user.language_code
            changed = True
        # Генерируем токен если его нет
        if user.token is None:
            user.token = generate_user_token()
            changed = True
        if changed:
            await user.save()

    # Создаем запись атрибуции независимо от того, новый пользователь или существующий
    session_id = request.headers.get("x-session-id") or secrets.token_hex(16)
    await save_user_attribution(user, utm_data, request, session_id)


    jwt_token = create_jwt(str(user.id))
    user_data = UserData(
        id=user.id,
        tg_id=user.tg_id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        avatar_url=user.avatar_url,
        lang=user.lang
    )
    return TokenOut(access_token=jwt_token, user=user_data)


class UserTokenAuthIn(BaseModel):
    token: str


@router.post("/token", response_model=TokenOut)
async def auth_by_user_token(payload: UserTokenAuthIn) -> TokenOut:
    """
    Авторизация по токену пользователя.
    Используется когда miniapp открывается из бота с токеном в URL.
    """
    if not payload.token:
        raise HTTPException(status_code=401, detail="Token is required")
    
    # Ищем пользователя по токену
    user = await User.get_or_none(token=payload.token)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    # Генерируем JWT для работы с API
    jwt_token = create_jwt(str(user.id))
    user_data = UserData(
        id=user.id,
        tg_id=user.tg_id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        avatar_url=user.avatar_url,
        lang=user.lang
    )
    return TokenOut(access_token=jwt_token, user=user_data)


