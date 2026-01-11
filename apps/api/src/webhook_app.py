from __future__ import annotations

from typing import Any, Optional, Tuple

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.types import Update
from pydantic import Field, ValidationError
from aiogram.client.default import DefaultBotProperties
from contextlib import asynccontextmanager
import asyncio
from tortoise import Tortoise
import logging
from dotenv import load_dotenv
import os
from pathlib import Path
from urllib.parse import urlparse, unquote

# Setup logger
logger = logging.getLogger(__name__)

# COMMENTED OUT: DB reset functionality
# async def _drop_and_create_database(conn_url: str) -> None:
# 	"""Drop and re-create database for supported backends (Postgres, SQLite).
# 
# 	For Postgres: connects to the 'postgres' maintenance DB, terminates active
# 	connections to target DB, drops it if exists, then creates it again.
# 
# 	For SQLite: removes the DB file if it exists and ensures parent directory.
# 	"""
# 	try:
# 		parsed = urlparse(conn_url)
# 		scheme = (parsed.scheme or "").lower()
# 		# Postgres family: postgres, postgresql
# 		if scheme.startswith("postgres"):
# 			try:
# 				import asyncpg  # lazy import
# 			except Exception:
# 				logging.getLogger(__name__).warning("asyncpg is not available; skipping DB reset")
# 				return
# 
# 			dbname = unquote(parsed.path.lstrip('/'))
# 			if not dbname:
# 				logging.getLogger(__name__).warning("Cannot reset DB: database name is empty in DSN")
# 				return
# 
# 			# connect to maintenance DB 'postgres' on same host/port/user/pass
# 			admin_url = parsed._replace(path="/postgres").geturl()
# 			conn = await asyncpg.connect(admin_url)
# 			try:
# 				# terminate other connections to allow DROP DATABASE
# 				await conn.execute(
# 					"SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
# 					"WHERE datname = $1 AND pid <> pg_backend_pid()",
# 					dbname,
# 				)
# 				await conn.execute(f'DROP DATABASE IF EXISTS "{dbname}"')
# 				await conn.execute(f'CREATE DATABASE "{dbname}"')
# 			finally:
# 				await conn.close()
# 			return
# 
# 		# SQLite family: sqlite, sqlite3, file
# 		if scheme in ("sqlite", "sqlite3", "file"):
# 			# Determine filesystem path
# 			if scheme == "file":
# 				db_path = unquote(parsed.path)
# 			else:
# 				# For sqlite, url like sqlite:///absolute/path.db or sqlite://relative.db
# 				db_path = unquote(parsed.path)
# 				# If netloc present (rare), include it
# 				if parsed.netloc and not db_path.startswith('/'):
# 					db_path = f"{parsed.netloc}/{db_path}".lstrip('/')
# 
# 			if not db_path:
# 				logging.getLogger(__name__).warning("Cannot reset SQLite DB: empty path in URL")
# 				return
# 
# 			try:
# 				if os.path.exists(db_path):
# 					os.remove(db_path)
# 			except Exception as exc:
# 				logging.getLogger(__name__).warning("Failed to remove SQLite DB file %s: %s", db_path, exc)
# 			try:
# 				Path(db_path).parent.mkdir(parents=True, exist_ok=True)
# 			except Exception:
# 				pass
# 			return
# 
# 		# Unsupported backend: no-op
# 		logging.getLogger(__name__).info("DB reset skipped: unsupported scheme '%s'", scheme)
# 	except Exception as exc:
# 		logging.getLogger(__name__).warning("DB reset failed: %s", exc)

from apps.api.src.routes.dialogs import router as dialogs_router
from apps.api.src.routes.messages import router as messages_router
from apps.api.src.routes.s3 import router as s3_router
from apps.api.src.routes.routing import router as routing_router
from apps.api.src.routes.usage import router as usage_router
from apps.api.src.routes.me import router as me_router
from apps.api.src.routes.billing import router as billing_router
from apps.api.src.routes.text import router as text_router
from apps.api.src.routes.text_stream import router as text_stream_router
from apps.api.src.routes.img_mj import router as img_mj_router
from apps.api.src.routes.img_flux import router as img_flux_router
from apps.api.src.routes.vid_veo import router as vid_veo_router
from apps.api.src.routes.auth import router as auth_router
from apps.api.src.routes.replicate_webhook import router as replicate_webhook_router
from apps.api.src.routes.feed import router as feed_router
from apps.api.src.routes.models import router as models_router
from apps.api.src.routes.analytics import router as analytics_router
from apps.api.src.routes.memory import router as memory_router
from apps.api.src.routes.miniapp_video import router as miniapp_video_router
from apps.api.src.routes.miniapp_image import router as miniapp_image_router
from apps.api.src.config.tortoise import ApiDBSettings, get_tortoise_config
from apps.api.src.config.observability import get_observability_settings
from apps.api.src.middlewares.logging import JsonRequestLoggingMiddleware
from apps.api.src.lib.metrics import inc_webhook_update
from apps.api.src.config.api import get_api_settings
from apps.api.src.config.api import get_api_service_settings


class ApiSettings:  # shim for backwards compatible typing
    TELEGRAM_WEBHOOK_SECRET: str
    TELEGRAM_TOKEN: str
    JWT_SECRET: str
    JWT_EXPIRE_MINUTES: int


def _get_secret() -> str:
	return (get_api_settings().TELEGRAM_WEBHOOK_SECRET or "").strip()


_app_dp_bot: Optional[Tuple[Dispatcher, Bot]] = None


def get_dp_bot() -> Optional[Tuple[Dispatcher, Bot]]:
	global _app_dp_bot
	if _app_dp_bot is not None:
		return _app_dp_bot
	token = (get_api_settings().TELEGRAM_TOKEN or "").strip()
	if not token:
		return None
	dp = Dispatcher()
	# Подключаем роутеры телеграм-бота, чтобы обрабатывать апдейты webhook'ом
	try:
		from apps.bot.src.platform.telegram.router import build_router  # noqa: WPS433
		dp.include_router(build_router())
	except Exception:
		# Если код бота недоступен в окружении API — продолжаем без включения
		pass
	bot = Bot(token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
	_app_dp_bot = (dp, bot)
	return _app_dp_bot


@asynccontextmanager

async def lifespan(app: FastAPI):
	# Локальная загрузка переменных окружения
	try:
		if not ApiDBSettings().TESTING:
			load_dotenv(override=False)
	except Exception:
		pass
	# Настройка логов
	obs = get_observability_settings()
	logging.getLogger().setLevel(obs.LOG_LEVEL)

	# OpenTelemetry: настройка провайдера и ASGI middleware (если включено)
	try:
		if obs.ENABLE_OTEL and obs.OTEL_EXPORTER_OTLP_ENDPOINT:
			from opentelemetry.sdk.resources import SERVICE_NAME, Resource
			from opentelemetry.sdk.trace import TracerProvider
			from opentelemetry.sdk.trace.export import BatchSpanProcessor
			from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
			from opentelemetry import trace
			# ресурс и провайдер
			resource = Resource.create({SERVICE_NAME: getattr(obs, "OTEL_SERVICE_NAME", "mitai-api")})
			provider = TracerProvider(resource=resource)
			exporter = OTLPSpanExporter(endpoint=obs.OTEL_EXPORTER_OTLP_ENDPOINT)
			processor = BatchSpanProcessor(exporter)
			provider.add_span_processor(processor)
			trace.set_tracer_provider(provider)
	except Exception:
		pass

	# Инициализируем ORM по конфигу, если указан DATABASE_URL (с ретраями ожидания БД)
	max_attempts = 15
	for attempt in range(1, max_attempts + 1):
		try:
			cfg = get_tortoise_config()
			# # Сначала проверим, нужно ли полностью пересоздать БД
			# try:
			# 	svc = get_api_service_settings()
			# 	if getattr(svc, 'RESET_DB_ON_START', False):
			# 		conn_url = cfg.get("connections", {}).get("default")
			# 		if isinstance(conn_url, str) and conn_url:
			# 			await _drop_and_create_database(conn_url)
			# 		# После полного ресета — инициализируем ORM и создаём схемы с safe=False
			# 		await Tortoise.init(config=cfg)
			# 		await Tortoise.generate_schemas(safe=False)
			# 	else:
			# 		# Обычный путь: инициализация ORM и создание схем с safe=True
			# 		await Tortoise.init(config=cfg)
			# 		await Tortoise.generate_schemas(safe=True)
			# except Exception:
			# 	# На любой ошибке при ресете/инициализации пробуем мягкий сценарий
			# 	try:
			# 		await Tortoise.init(config=cfg)
			# 		await Tortoise.generate_schemas(safe=True)
			# 	except Exception:
			# 		pass
			
			# Всегда используем безопасную инициализацию БД
			try:
				await Tortoise.init(config=cfg)
				logger.info("Tortoise ORM initialized, checking schema cache...")
				# Проверяем, есть ли кэшированная схема
				from tortoise import connections
				conn = connections.get("default")
				if hasattr(conn, '_schema_cache') and conn._schema_cache:
					logger.warning("Schema cache detected! This might cause issues with manual migrations.")
					logger.info(f"Schema cache keys: {list(conn._schema_cache.keys()) if conn._schema_cache else 'None'}")
				else:
					logger.info("No schema cache detected.")
				await Tortoise.generate_schemas(safe=True)
				logger.info("Database schemas verified/created")
			except Exception as e:
				logger.error(f"Database initialization error: {e}")
				# На любой ошибке при инициализации пробуем еще раз
				try:
					await Tortoise.init(config=cfg)
					await Tortoise.generate_schemas(safe=True)
				except Exception as e2:
					logger.error(f"Retry database initialization failed: {e2}")
					pass
			break
		except ValidationError:
			# DATABASE_URL не задан — пропускаем регистрацию ORM
			break
		except Exception:
			# БД может быть ещё не готова — подождём и повторим
			if attempt < max_attempts:
				await asyncio.sleep(2)
				continue
			else:
				# Дальше продолжаем без падения, чтобы сервис поднялся
				break

	# Инициализируем MemoryService
	try:
		from apps.api.src.services.memory import init_memory_service
		from apps.api.src.config.models import Mem0Config
		config = Mem0Config()
		init_memory_service(config)
		logger.info("Memory service initialized successfully")
	except Exception as e:
		logger.warning(f"Memory service initialization failed: {e}")
		logger.info("Application will continue without memory service")

	# Инициализируем Prometheus эндпоинт после загрузки .env
	try:
		obs2 = get_observability_settings()
		if obs2.ENABLE_PROMETHEUS:
			from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

			@app.get(obs2.PROMETHEUS_METRICS_PATH)
			async def metrics() -> Response:
				data = generate_latest()
				return Response(content=data, media_type=CONTENT_TYPE_LATEST)
	except Exception:
		pass
	yield
	try:
		await Tortoise.close_connections()
	except Exception:
		pass


app = FastAPI(title="MITAI API", version="0.1.0", lifespan=lifespan, redirect_slashes=False)

# CORS
_api_settings = get_api_settings()
_allowed = [o.strip() for o in (_api_settings.ALLOWED_ORIGINS or "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Логирование запросов
app.add_middleware(JsonRequestLoggingMiddleware)

# OTel ASGI middleware
try:
	_obs_settings_for_mw = get_observability_settings()
	if _obs_settings_for_mw.ENABLE_OTEL:
		from opentelemetry.instrumentation.asgi import OpenTelemetryMiddleware
		app.add_middleware(OpenTelemetryMiddleware)
except Exception:
	pass

# Подключаем доменные роуты
app.include_router(dialogs_router)
app.include_router(messages_router)
app.include_router(s3_router)
app.include_router(routing_router)
app.include_router(usage_router)
app.include_router(me_router)
app.include_router(billing_router)
app.include_router(text_router)
app.include_router(text_stream_router)
app.include_router(img_mj_router)
app.include_router(img_flux_router)
app.include_router(vid_veo_router)
app.include_router(auth_router)
app.include_router(replicate_webhook_router)
app.include_router(feed_router)
app.include_router(models_router)
app.include_router(analytics_router)
app.include_router(memory_router)
app.include_router(miniapp_video_router)
app.include_router(miniapp_image_router)

# Prometheus: явный маршрут на этапе импорта (env уже доступен через BaseSettings/env_file)
obs_settings = get_observability_settings()
if obs_settings.ENABLE_PROMETHEUS:
	from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

	@app.get(obs_settings.PROMETHEUS_METRICS_PATH)
	async def metrics() -> Response:
		data = generate_latest()  # bytes
		return Response(content=data, media_type=CONTENT_TYPE_LATEST)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
	return {"status": "ok"}


@app.post("/api/telegram/webhook")
async def telegram_webhook(
	payload: dict[str, Any],
	x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> JSONResponse:
	secret = _get_secret()
	if secret:
		if not x_telegram_bot_api_secret_token or x_telegram_bot_api_secret_token != secret:
			raise HTTPException(status_code=403, detail="Forbidden: invalid webhook secret")

	try:
		update = Update.model_validate(payload)
	except Exception as exc:  # noqa: BLE001
		raise HTTPException(status_code=422, detail=f"Invalid Update payload: {exc}") from exc

	pair = get_dp_bot()
	if pair is not None:
		dp, bot = pair
		await dp.feed_update(bot, update)

	inc_webhook_update(True)
	return JSONResponse(status_code=200, content={"ok": True})
