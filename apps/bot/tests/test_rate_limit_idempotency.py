import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.services.rate_limit import RateLimiter  # noqa: E402
from apps.bot.src.services.idempotency import Idempotency  # noqa: E402


@pytest.mark.asyncio
async def test_rate_limiter_allows_first_two_then_denies(monkeypatch):
	client = AsyncMock()
	# imитируем счётчик: 1, 2, 3
	client.incr.side_effect = [1, 2, 3]
	client.expire.return_value = True
	rl = RateLimiter(client=client)
	assert await rl.allow(123) is True
	assert await rl.allow(123) is True
	assert await rl.allow(123) is False


@pytest.mark.asyncio
async def test_idempotency_seen(monkeypatch):
	client = AsyncMock()
	idem = Idempotency(client=client)
	# первый раз: ключ создан => ok=True
	client.set.return_value = True
	assert await idem.seen(1000, 42) is False
	# второй раз: ключ уже есть => ok=None
	client.set.return_value = None
	assert await idem.seen(1000, 42) is True
