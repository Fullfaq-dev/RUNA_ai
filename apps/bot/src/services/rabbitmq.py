from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from typing import AsyncIterator, Callable, Awaitable, Any

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractQueue

from apps.bot.src.config.settings import settings


class RabbitMQ:
	"""Обёртка над aio-pika для подключения и объявления очередей."""

	def __init__(self, url: str | None = None) -> None:
		self._url = (url or settings.RABBITMQ_URL).strip()
		self._connection: aio_pika.RobustConnection | None = None
		self._channel: AbstractChannel | None = None

	async def connect(self) -> None:
		self._connection = await aio_pika.connect_robust(self._url)
		self._channel = await self._connection.channel()

	@property
	def channel(self) -> AbstractChannel:
		assert self._channel is not None, "Channel is not initialized. Call connect() first."
		return self._channel

	async def declare_queues(self) -> None:
		ch = self.channel
		for name in (
			settings.QUEUE_ROUTE,
			settings.QUEUE_GENERATE_IMAGE,
			settings.QUEUE_GENERATE_VIDEO,
			settings.QUEUE_CLEANUP_STORAGE,
			settings.QUEUE_UPLOAD_AVATAR,
			settings.QUEUE_GENERATE_FLUX,
			settings.QUEUE_MINIAPP_VIDEO,
		):
			await ch.declare_queue(name, durable=True)

	async def set_qos(self, prefetch_count: int = 1) -> None:
		await self.channel.set_qos(prefetch_count=prefetch_count)

	async def consume(self, queue_name: str, callback: Callable[[aio_pika.IncomingMessage], Awaitable[None]]) -> AbstractQueue:
		ch = self.channel
		queue = await ch.declare_queue(queue_name, durable=True)
		await queue.consume(callback, no_ack=False)
		return queue

	async def publish(self, queue_name: str, payload: dict[str, Any]) -> None:
		"""Publish a message to a queue."""
		ch = self.channel
		await ch.default_exchange.publish(
			aio_pika.Message(
				body=json.dumps(payload).encode(),
				delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
			),
			routing_key=queue_name,
		)

	async def close(self) -> None:
		if self._channel:
			await self._channel.close()
		if self._connection:
			await self._connection.close()

	@asynccontextmanager
	async def lifecycle(self) -> AsyncIterator["RabbitMQ"]:
		await self.connect()
		try:
			await self.declare_queues()
			yield self
		finally:
			await self.close()


async def publish_task(queue_name: str, payload: dict[str, Any]) -> None:
	"""
	Publish a task to a queue with a temporary connection.
	Useful for fire-and-forget tasks from non-worker contexts.
	"""
	rmq = RabbitMQ()
	await rmq.connect()
	try:
		await rmq.publish(queue_name, payload)
	finally:
		await rmq.close()
