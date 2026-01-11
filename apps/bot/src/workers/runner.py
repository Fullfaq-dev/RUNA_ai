from __future__ import annotations

import asyncio
import logging

from tortoise import Tortoise

from apps.bot.src.config.settings import settings
from apps.bot.src.config.tortoise import get_tortoise_config
from apps.bot.src.services.rabbitmq import RabbitMQ
from apps.bot.src.workers.handlers import (
	handle_cleanup_storage,
	handle_generate_image,
	handle_generate_video,
	handle_route,
	handle_upload_avatar,
	handle_generate_flux,
	handle_process_video_result,
)
from apps.bot.src.workers.flux_polling import run_flux_polling_worker
from apps.bot.src.workers.veo_poller import poll_veo_operations
from apps.bot.src.workers.external_provider_poller import poll_external_provider_operations

logger = logging.getLogger(__name__)


async def run_workers() -> None:
	# Initialize database
	logger.info("Initializing Tortoise ORM...")
	cfg = get_tortoise_config()
	await Tortoise.init(config=cfg)
	
	# Create schemas if they don't exist (safe=True prevents errors if tables already exist)
	# But also try to create them if bot is still initializing
	try:
		await Tortoise.generate_schemas(safe=True)
		logger.info("Tortoise ORM initialized")
	except Exception as e:
		logger.warning(f"Schema generation warning (might be OK if bot is creating them): {e}")
	
	# Initialize RabbitMQ and start workers
	rmq = RabbitMQ()
	try:
		async with rmq.lifecycle():
			await rmq.set_qos(prefetch_count=1)
			await rmq.consume(settings.QUEUE_ROUTE, handle_route)
			await rmq.consume(settings.QUEUE_GENERATE_IMAGE, handle_generate_image)
			await rmq.consume(settings.QUEUE_GENERATE_VIDEO, handle_generate_video)
			await rmq.consume(settings.QUEUE_CLEANUP_STORAGE, handle_cleanup_storage)
			await rmq.consume(settings.QUEUE_UPLOAD_AVATAR, handle_upload_avatar)
			await rmq.consume(settings.QUEUE_GENERATE_FLUX, handle_generate_flux)
			await rmq.consume(settings.QUEUE_PROCESS_VIDEO_RESULT, handle_process_video_result)
			# MiniApp video использует тот же handler но с source="miniapp"
			logger.info("RabbitMQ workers started")
			
			# Запускаем FLUX polling worker в фоне
			flux_polling_task = asyncio.create_task(run_flux_polling_worker())
			logger.info("FLUX polling worker started")
			
			# Запускаем Veo polling worker в фоне
			veo_polling_task = asyncio.create_task(poll_veo_operations())
			logger.info("Veo polling worker started")

			# Запускаем external provider polling worker в фоне
			external_provider_polling_task = asyncio.create_task(poll_external_provider_operations())
			logger.info("External provider polling worker started")
			
			logger.info("All workers running, waiting for tasks...")
			
			# Блокируемся навсегда, пока не будет отмены задачи
			await asyncio.Event().wait()
	finally:
		logger.info("Closing database connections...")
		await Tortoise.close_connections()


if __name__ == "__main__":
	logging.basicConfig(level=logging.INFO)
	asyncio.run(run_workers())
