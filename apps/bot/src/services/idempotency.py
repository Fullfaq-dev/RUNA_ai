from __future__ import annotations

import redis.asyncio as redis

from apps.bot.src.config.settings import settings


class Idempotency:
	def __init__(self, client: redis.Redis | None = None) -> None:
		self.client = client or redis.from_url(settings.REDIS_URL, decode_responses=True)
		self.prefix = settings.REDIS_KEYS_PREFIX
		self.ttl = settings.IDEMPOTENCY_TTL_SEC

	def _key(self, chat_id: int, update_id: int) -> str:
		return f"{self.prefix}:idem:{chat_id}:{update_id}"

	async def seen(self, chat_id: int, update_id: int) -> bool:
		key = self._key(chat_id, update_id)
		# setnx эквивалент в redis-py async: set(name, value, ex, nx=True)
		ok = await self.client.set(key, "1", ex=self.ttl, nx=True)
		return ok is None  # если ключ уже был, set вернёт None
