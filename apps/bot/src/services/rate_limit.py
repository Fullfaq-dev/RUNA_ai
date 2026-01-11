from __future__ import annotations

import time
from typing import Protocol

import redis.asyncio as redis

from apps.bot.src.config.settings import settings


class SupportsRedis(Protocol):
	async def incr(self, name: str) -> int: ...
	async def expire(self, name: str, time: int) -> bool: ...


class RateLimiter:
	def __init__(self, client: redis.Redis | None = None) -> None:
		self.client = client or redis.from_url(settings.REDIS_URL, decode_responses=True)
		self.prefix = settings.REDIS_KEYS_PREFIX
		self.rps = settings.RATE_LIMIT_RPS
		self.window = settings.RATE_LIMIT_WINDOW_SEC

	def _key(self, user_id: int) -> str:
		return f"{self.prefix}:rl:{user_id}:{int(time.time() // self.window)}"

	async def allow(self, user_id: int) -> bool:
		key = self._key(user_id)
		cnt = await self.client.incr(key)
		if cnt == 1:
			await self.client.expire(key, self.window)
		return cnt <= self.rps
