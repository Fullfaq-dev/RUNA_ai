from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID
import httpx
import os
import logging

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from apps.api.src.domain.models import User, Dialog
from apps.api.src.routes.security import get_current_user

logger = logging.getLogger(__name__)

# OpenRouter configuration
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


class MeIn(BaseModel):
    tg_id: int = Field(ge=1)
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    lang: Optional[str] = None
    # Personalization fields
    enable_personalization: Optional[bool] = None
    ai_memory: Optional[bool] = None
    ai_personality: Optional[str] = None
    user_nickname: Optional[str] = None
    user_profession: Optional[str] = None
    user_details: Optional[str] = None
    is_public: Optional[bool] = None


class PersonalizationUpdateIn(BaseModel):
    """Schema for updating personalization settings only"""
    enable_personalization: Optional[bool] = None
    ai_memory: Optional[bool] = None
    ai_personality: Optional[str] = None
    user_nickname: Optional[str] = None
    user_profession: Optional[str] = None
    user_details: Optional[str] = None
    is_public: Optional[bool] = None


class MeOut(BaseModel):
    id: UUID
    tg_id: int
    username: Optional[str]
    lang: str
    accepted_terms_at: Optional[datetime]
    balance_tokens: int
    active_dialog_id: Optional[UUID] = None
    # Personalization fields
    enable_personalization: bool = False
    ai_memory: bool = False
    ai_personality: str = "Дружелюбный"
    user_nickname: Optional[str] = None
    user_profession: Optional[str] = None
    user_details: Optional[str] = None
    is_public: bool = False


router = APIRouter(tags=["me"])
from uuid import UUID


class ProfileOut(BaseModel):
    id: UUID
    tg_id: int
    avatarUrl: str | None = None
    name: str | None = None
    username: str | None = None
    balance: int = 0
    activeDialogId: Optional[UUID] = None
    followersCount: int = 0
    followingCount: int = 0
    postsCount: int = 0
    preferredTextModelId: str = "openai/gpt-4o"
    freeRequestsRemaining: int = 0
    # Personalization fields (snake_case to match MeOut/frontend expectations)
    lang: str = "ru"
    enable_personalization: bool = False
    ai_memory: bool = False
    ai_personality: str = "Дружелюбный"
    user_nickname: Optional[str] = None
    user_profession: Optional[str] = None
    user_details: Optional[str] = None
    is_public: bool = False


@router.get("/api/me")
@router.get("/api/me/")
async def get_profile(current_user: User = Depends(get_current_user)) -> ProfileOut:
    """Возвращает профиль текущего пользователя (JWT)."""
    from apps.api.src.domain.models import Follow, Post, UsageLog
    
    user = current_user
    avatar = user.avatar_url or None
    full_name = " ".join([p for p in [user.first_name, user.last_name] if p]) or None
    name = full_name or user.username or None
    
    # Подсчитываем подписчиков и подписки
    followers_count = await Follow.filter(following_id=user.id).count()
    following_count = await Follow.filter(follower_id=user.id).count()
    posts_count = await Post.filter(user_id=user.id, is_public=True).count()
    
    # Подсчитываем оставшиеся бесплатные запросы
    usage_count = await UsageLog.filter(user_id=user.id, modality="text").count()
    free_requests_limit = 10
    free_requests_remaining = max(0, free_requests_limit - usage_count)
    
    # Use user's preferred model (validated by /api/models/set-model)
    preferred_model_id = user.preferred_text_model_id or "openai/gpt-4o"
    
    return ProfileOut(
        id=user.id,
        tg_id=user.tg_id,
        avatarUrl=avatar,
        name=name,
        username=user.username,
        balance=int(user.balance_tokens or 0),
        activeDialogId=user.active_dialog_id,
        followersCount=followers_count,
        followingCount=following_count,
        postsCount=posts_count,
        preferredTextModelId=preferred_model_id,
        freeRequestsRemaining=free_requests_remaining,
        # Personalization fields
        lang=user.lang or "ru",
        enable_personalization=user.enable_personalization,
        ai_memory=user.ai_memory,
        ai_personality=user.ai_personality,
        user_nickname=user.user_nickname,
        user_profession=user.user_profession,
        user_details=user.user_details,
        is_public=user.is_public,
    )


@router.post("/api/me", response_model=MeOut)
@router.post("/api/me/", response_model=MeOut)
async def upsert_me(payload: MeIn, current_user: User = Depends(get_current_user)) -> MeOut:
    user = await User.get_or_none(tg_id=payload.tg_id) or current_user
    if user is None:
        user = await User.create(
            tg_id=payload.tg_id,
            username=payload.username,
            first_name=payload.first_name,
            last_name=payload.last_name,
            lang=(payload.lang or "ru"),
            enable_personalization=payload.enable_personalization or False,
            ai_memory=payload.ai_memory or False,
            ai_personality=payload.ai_personality or "Дружелюбный",
            user_nickname=payload.user_nickname,
            user_profession=payload.user_profession,
            user_details=payload.user_details,
            is_public=payload.is_public if payload.is_public is not None else False,
        )
        # Create default dialog and set active on first user creation
        d = await Dialog.create(user_id=user.id, title="Новый диалог")
        user.active_dialog_id = d.id
        await user.save()
    else:
        need_save = False
        if payload.username is not None and payload.username != user.username:
            user.username = payload.username
            need_save = True
        if payload.first_name is not None and payload.first_name != user.first_name:
            user.first_name = payload.first_name
            need_save = True
        if payload.last_name is not None and payload.last_name != user.last_name:
            user.last_name = payload.last_name
            need_save = True
        if payload.lang is not None and payload.lang != user.lang:
            user.lang = payload.lang
            need_save |= True
        # Handle personalization fields
        if payload.enable_personalization is not None and payload.enable_personalization != user.enable_personalization:
            user.enable_personalization = payload.enable_personalization
            need_save = True
        if payload.ai_memory is not None and payload.ai_memory != user.ai_memory:
            user.ai_memory = payload.ai_memory
            need_save = True
        if payload.ai_personality is not None and payload.ai_personality != user.ai_personality:
            user.ai_personality = payload.ai_personality
            need_save = True
        if payload.user_nickname is not None and payload.user_nickname != user.user_nickname:
            user.user_nickname = payload.user_nickname
            need_save = True
        if payload.user_profession is not None and payload.user_profession != user.user_profession:
            user.user_profession = payload.user_profession
            need_save = True
        if payload.user_details is not None and payload.user_details != user.user_details:
            user.user_details = payload.user_details
            need_save = True
        if payload.is_public is not None and payload.is_public != user.is_public:
            user.is_public = payload.is_public
            need_save = True
        if need_save:
            await user.save()
    return MeOut(
        id=user.id,
        tg_id=user.tg_id,
        username=user.username,
        lang=user.lang,
        accepted_terms_at=user.accepted_terms_at,
        balance_tokens=int(user.balance_tokens or 0),
        active_dialog_id=user.active_dialog_id,
        enable_personalization=user.enable_personalization,
        ai_memory=user.ai_memory,
        ai_personality=user.ai_personality,
        user_nickname=user.user_nickname,
        user_profession=user.user_profession,
        user_details=user.user_details,
        is_public=user.is_public,
    )


@router.get("/api/me/{tg_id}", response_model=MeOut)
async def get_me(tg_id: int, current_user: User = Depends(get_current_user)) -> MeOut:
    user = await User.get_or_none(tg_id=tg_id) or current_user
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return MeOut(
        id=user.id,
        tg_id=user.tg_id,
        username=user.username,
        lang=user.lang,
        accepted_terms_at=user.accepted_terms_at,
        balance_tokens=int(user.balance_tokens or 0),
        active_dialog_id=user.active_dialog_id,
        enable_personalization=user.enable_personalization,
        ai_memory=user.ai_memory,
        ai_personality=user.ai_personality,
        user_nickname=user.user_nickname,
        user_profession=user.user_profession,
        user_details=user.user_details,
        is_public=user.is_public,
    )


@router.patch("/api/me/personalization", response_model=MeOut)
async def update_personalization(
    payload: PersonalizationUpdateIn,
    current_user: User = Depends(get_current_user)
) -> MeOut:
    """Updates personalization settings for the current user"""
    logger.info(f"Personalization PATCH request: user_id={current_user.id}")
    logger.debug(f"Payload: enable_personalization={payload.enable_personalization}, ai_personality={payload.ai_personality}, user_nickname={payload.user_nickname}, user_profession={payload.user_profession}, user_details={payload.user_details}")

    user = current_user
    need_save = False

    if payload.enable_personalization is not None and payload.enable_personalization != user.enable_personalization:
        logger.info(f"Updating enable_personalization: {user.enable_personalization} -> {payload.enable_personalization}")
        user.enable_personalization = payload.enable_personalization
        need_save = True
    if payload.ai_memory is not None and payload.ai_memory != user.ai_memory:
        logger.info(f"Updating ai_memory: {user.ai_memory} -> {payload.ai_memory}")
        user.ai_memory = payload.ai_memory
        need_save = True
    if payload.ai_personality is not None and payload.ai_personality != user.ai_personality:
        logger.info(f"Updating ai_personality: {user.ai_personality} -> {payload.ai_personality}")
        user.ai_personality = payload.ai_personality
        need_save = True
    if payload.user_nickname is not None and payload.user_nickname != user.user_nickname:
        logger.info(f"Updating user_nickname: {user.user_nickname} -> {payload.user_nickname}")
        user.user_nickname = payload.user_nickname
        need_save = True
    if payload.user_profession is not None and payload.user_profession != user.user_profession:
        logger.info(f"Updating user_profession: {user.user_profession} -> {payload.user_profession}")
        user.user_profession = payload.user_profession
        need_save = True
    if payload.user_details is not None and payload.user_details != user.user_details:
        logger.info(f"Updating user_details: {user.user_details} -> {payload.user_details}")
        user.user_details = payload.user_details
        need_save = True
    if payload.is_public is not None and payload.is_public != user.is_public:
        logger.info(f"Updating is_public: {user.is_public} -> {payload.is_public}")
        user.is_public = payload.is_public
        need_save = True

    if need_save:
        logger.info(f"Saving personalization changes for user {current_user.id}")
        await user.save()
    else:
        logger.info(f"No changes needed for user {current_user.id}")

    return MeOut(
        id=user.id,
        tg_id=user.tg_id,
        username=user.username,
        lang=user.lang,
        accepted_terms_at=user.accepted_terms_at,
        balance_tokens=int(user.balance_tokens or 0),
        active_dialog_id=user.active_dialog_id,
        enable_personalization=user.enable_personalization,
        ai_memory=user.ai_memory,
        ai_personality=user.ai_personality,
        user_nickname=user.user_nickname,
        user_profession=user.user_profession,
        user_details=user.user_details,
        is_public=user.is_public,
    )

