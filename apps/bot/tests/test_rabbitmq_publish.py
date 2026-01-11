import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch
import json

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
	sys.path.insert(0, str(ROOT_DIR))

from apps.bot.src.services.rabbitmq import RabbitMQ, publish_task  # noqa: E402


@pytest.mark.asyncio
async def test_rabbitmq_publish():
	"""Test publishing a message to a queue."""
	with patch("aio_pika.connect_robust", new_callable=AsyncMock) as mock_connect:
		mock_conn = AsyncMock()
		mock_channel = AsyncMock()
		mock_exchange = AsyncMock()
		
		mock_connect.return_value = mock_conn
		mock_conn.channel.return_value = mock_channel
		mock_channel.default_exchange = mock_exchange
		
		rmq = RabbitMQ()
		await rmq.connect()
		
		payload = {"tg_id": 12345, "user_id": "uuid-123"}
		await rmq.publish("test_queue", payload)
		
		# Verify publish was called
		mock_exchange.publish.assert_called_once()
		
		# Verify message body
		call_args = mock_exchange.publish.call_args
		message = call_args.args[0]
		assert json.loads(message.body.decode()) == payload
		assert call_args.kwargs["routing_key"] == "test_queue"
		
		await rmq.close()


@pytest.mark.asyncio
async def test_publish_task_helper():
	"""Test the publish_task helper function."""
	with patch("aio_pika.connect_robust", new_callable=AsyncMock) as mock_connect:
		mock_conn = AsyncMock()
		mock_channel = AsyncMock()
		mock_exchange = AsyncMock()
		
		mock_connect.return_value = mock_conn
		mock_conn.channel.return_value = mock_channel
		mock_channel.default_exchange = mock_exchange
		
		payload = {"tg_id": 99999, "user_id": "test-uuid"}
		await publish_task("upload_avatar", payload)
		
		# Verify connection was opened and closed
		mock_connect.assert_called_once()
		mock_conn.close.assert_called_once()
		
		# Verify message was published
		mock_exchange.publish.assert_called_once()
		call_args = mock_exchange.publish.call_args
		message = call_args.args[0]
		assert json.loads(message.body.decode()) == payload

