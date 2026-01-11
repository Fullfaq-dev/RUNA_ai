"""Сервис блокировок через Redis для предотвращения флуда."""
from __future__ import annotations

import logging
from typing import Optional
import redis.asyncio as redis

from ..config.settings import settings

logger = logging.getLogger(__name__)


class RedisLockService:
    """
    Сервис для управления блокировками пользователей через Redis.
    Используется для предотвращения одновременной обработки нескольких тяжелых запросов от одного пользователя.
    """

    def __init__(self):
        self._redis: Optional[redis.Redis] = None
        self._ttl = 60  # Время жизни блокировки в секундах (защита от deadlocks)
        self._prefix = "bot:lock:user:"

    async def _get_redis(self) -> redis.Redis:
        """Ленивая инициализация подключения к Redis."""
        if self._redis is None:
            self._redis = redis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
        return self._redis

    async def acquire_lock(self, user_id: int | str) -> bool:
        """
        Пытается установить блокировку для пользователя.
        
        Args:
            user_id: ID пользователя
            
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

    async def release_lock(self, user_id: int | str) -> None:
        """
        Снимает блокировку с пользователя.
        
        Args:
            user_id: ID пользователя
        """
        try:
            r = await self._get_redis()
            key = f"{self._prefix}{user_id}"
            await r.delete(key)
            logger.debug(f"🔓 Lock released for user {user_id}")
        except Exception as e:
            logger.error(f"Error releasing lock for user {user_id}: {e}")

    async def is_locked(self, user_id: int | str) -> bool:
        """
        Проверяет, заблокирован ли пользователь.
        
        Args:
            user_id: ID пользователя
            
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