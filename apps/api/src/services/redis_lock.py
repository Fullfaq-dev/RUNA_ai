"""Сервис блокировок через Redis для предотвращения флуда в API."""
from __future__ import annotations

import logging
from typing import Optional
import redis.asyncio as redis

from ..config.runtime import runtime_settings as settings

logger = logging.getLogger(__name__)


class RedisLockService:
    """
    Сервис для управления блокировками пользователей через Redis.
    Используется для предотвращения одновременной обработки нескольких тяжелых запросов от одного пользователя.
    """

    def __init__(self):
        self._redis: Optional[redis.Redis] = None
        self._ttl = 60  # Время жизни блокировки в секундах (защита от deadlocks)
        self._prefix = "api:lock:user:"

    async def _get_redis(self) -> redis.Redis:
        """Ленивая инициализация подключения к Redis."""
        if self._redis is None:
            self._redis = redis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
        return self._redis

    async def acquire_lock(self, user_id: str) -> bool:
        """
        Пытается установить блокировку для пользователя.
        
        Args:
            user_id: ID пользователя (UUID string)
            
        Returns:
            True если блокировка успешно установлена, False если пользователь уже заблокирован
        """
        try:
            r = await self._get_redis()
            key = f"{self._prefix}{user_id}"
            
            # setnx (SET if Not eXists) с TTL
            # Возвращает True если ключ был установлен, False если уже существовал
            is_set = await r.set(key, "locked", ex=self._ttl, nx=True)
            
            if is_set:
                logger.debug(f"🔒 Lock acquired for user {user_id}")
                return True
            else:
                logger.debug(f"🔒 Lock failed for user {user_id} (already locked)")
                return False
                
        except Exception as e:
            logger.error(f"Error acquiring lock for user {user_id}: {e}")
            # В случае ошибки Redis лучше разрешить действие, чем блокировать навсегда
            return True

    async def release_lock(self, user_id: str) -> None:
        """
        Снимает блокировку с пользователя.
        
        Args:
            user_id: ID пользователя (UUID string)
        """
        try:
            r = await self._get_redis()
            key = f"{self._prefix}{user_id}"
            await r.delete(key)
            logger.debug(f"🔓 Lock released for user {user_id}")
        except Exception as e:
            logger.error(f"Error releasing lock for user {user_id}: {e}")

    async def is_locked(self, user_id: str) -> bool:
        """
        Проверяет, заблокирован ли пользователь.
        
        Args:
            user_id: ID пользователя (UUID string)
            
        Returns:
            True если заблокирован, False если нет
        """
        try:
            r = await self._get_redis()
            key = f"{self._prefix}{user_id}"
            return bool(await r.exists(key))
        except Exception as e:
            logger.error(f"Error checking lock for user {user_id}: {e}")
            return False


# Глобальный экземпляр сервиса
redis_lock_service = RedisLockService()


from fastapi import HTTPException, Depends
from apps.api.src.domain.models import User
from apps.api.src.routes.security import get_current_user

async def check_user_lock(current_user: User = Depends(get_current_user)):
    """
    Dependency для проверки блокировки пользователя.
    Если пользователь заблокирован, выбрасывает HTTPException 429.
    """
    user_id = str(current_user.id)
    
    # Пытаемся установить блокировку
    # Если не удалось (вернул False) - значит пользователь уже заблокирован
    if not await redis_lock_service.acquire_lock(user_id):
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait for your previous request to complete."
        )
    
    # Если блокировка установлена успешно, мы должны её снять после выполнения запроса.
    # В FastAPI dependency нет простого способа сделать "finally" после выполнения route handler,
    # если dependency используется как Depends().
    # Поэтому мы просто проверяем блокировку здесь, а снимать её будем в route handler'е.
    # НО: acquire_lock уже установил блокировку!
    # Чтобы избежать ручного снятия в каждом handler'е, можно использовать context manager в route,
    # или просто снимать блокировку в route.
    
    # Для простоты использования в routes, мы вернем redis_lock_service,
    # чтобы route мог вызвать release_lock.
    return redis_lock_service