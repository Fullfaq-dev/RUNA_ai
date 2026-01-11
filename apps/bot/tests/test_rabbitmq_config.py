import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.services.rabbitmq import RabbitMQ  # noqa: E402
from apps.bot.src.config.settings import settings  # noqa: E402


@pytest.mark.asyncio
async def test_rabbitmq_declare_queues_calls_declare_queue_for_all():
	with patch("aio_pika.connect_robust", new_callable=AsyncMock) as m_connect:
		fake_conn = AsyncMock()
		fake_channel = AsyncMock()
		m_connect.return_value = fake_conn
		fake_conn.channel.return_value = fake_channel

		rmq = RabbitMQ(url="amqp://guest:guest@localhost:5672/")
		async with rmq.lifecycle():
			pass

		# Проверяем, что каждую очередь объявили хотя бы по одному разу
		_called = {kwargs.get("queue_name") or args[0] for args, kwargs in fake_channel.declare_queue.call_args_list}
		assert settings.QUEUE_ROUTE in _called
		assert settings.QUEUE_GENERATE_IMAGE in _called
		assert settings.QUEUE_GENERATE_VIDEO in _called
		assert settings.QUEUE_CLEANUP_STORAGE in _called
		assert settings.QUEUE_UPLOAD_AVATAR in _called
