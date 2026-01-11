import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch
from contextlib import asynccontextmanager

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.workers.runner import run_workers  # noqa: E402
from apps.bot.src.config.settings import settings  # noqa: E402


@pytest.mark.asyncio
async def test_run_workers_subscribes_all_queues(monkeypatch):
	fake_rmq = AsyncMock()

	@asynccontextmanager
	async def fake_lifecycle():
		yield fake_rmq

	fake_rmq.lifecycle = fake_lifecycle

	with patch("apps.bot.src.workers.runner.RabbitMQ", return_value=fake_rmq), \
	     patch("apps.bot.src.workers.runner.Tortoise"):
		# Запустим run_workers, но отменим ожидание сразу
		async def fast_event_wait(self=None):
			return None
		from apps.bot.src.workers import runner as runner_mod
		runner_mod.asyncio.Event = lambda: type("E", (), {"wait": fast_event_wait})()  # type: ignore

		await run_workers()

	assert fake_rmq.set_qos.await_count >= 1
	called_queues = [args[0][0] for args in fake_rmq.consume.call_args_list]
	assert settings.QUEUE_ROUTE in called_queues
	assert settings.QUEUE_GENERATE_IMAGE in called_queues
	assert settings.QUEUE_GENERATE_VIDEO in called_queues
	assert settings.QUEUE_CLEANUP_STORAGE in called_queues
	assert settings.QUEUE_UPLOAD_AVATAR in called_queues
