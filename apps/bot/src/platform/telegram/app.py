from __future__ import annotations

import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.types import BotCommand
from aiogram_i18n import I18nMiddleware
from aiogram_i18n.cores.fluent_runtime_core import FluentRuntimeCore
from tortoise import Tortoise

from ...config.settings import settings
from ...config.logging import configure_logging
from ...middlewares.logging import LoggingMiddleware
from ...middlewares.state_reset import StateResetMiddleware
from ...config.tortoise import get_tortoise_config
from .router import build_router


async def set_bot_commands(bot: Bot) -> None:
    """Устанавливает список команд бота в меню Telegram."""
    commands = [
        BotCommand(command="start", description="🏠 Начать работу с ботом"),
        BotCommand(command="menu", description="📋 Главное меню"),
        BotCommand(command="profile", description="👤 Мой профиль"),
        BotCommand(command="gpt", description="💬 Текстовые модели"),
        BotCommand(command="dialog_new", description="🆕 Новый диалог"),
        BotCommand(command="design", description="🎨 Design с ИИ"),
        BotCommand(command="video", description="🎬 Video с ИИ"),
    ]
    await bot.set_my_commands(commands)


async def create_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    # State reset middleware - должен быть первым для обработки навигации
    dp.message.middleware(StateResetMiddleware())
    dp.message.middleware(LoggingMiddleware())
    dp.callback_query.middleware(LoggingMiddleware())
    # i18n middleware (RU default)
    i18n_mw = I18nMiddleware(
        core=FluentRuntimeCore(path="apps/bot/locales/{locale}/LC_MESSAGES"),
        default_locale="ru",
    )
    i18n_mw.setup(dispatcher=dp)
    # Fallback: если у пользователя язык 'en', а локали нет — маппим на 'ru'
    try:
        locales = getattr(i18n_mw.core, "locales", None)
        if isinstance(locales, dict) and "ru" in locales and "en" not in locales:
            locales["en"] = locales["ru"]
    except Exception:
        pass
    dp.include_router(build_router())
    return dp


async def run_polling() -> None:
    # нет токена — тихо выходим (dev-окружение без настроек)
    if not settings.TELEGRAM_TOKEN:
        return
    configure_logging()
    
    import logging
    logger = logging.getLogger(__name__)
    
    session = AiohttpSession()
    bot = Bot(
        token=settings.TELEGRAM_TOKEN,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    
    # Init DB (Tortoise)
    try:
        cfg = get_tortoise_config()
        logger.info(f"Initializing Tortoise ORM with config: {cfg}")
        await Tortoise.init(config=cfg)
        logger.info("Tortoise ORM initialized successfully")
        
        # # Для dev/prod: опционально дропаем только таблицы и создаём заново
        # if settings.RESET_DB_ON_START:
        #     logger.warning("RESET_DB_ON_START is enabled - dropping all tables and recreating schemas")
        #     try:
        #         # Получаем подключение к БД
        #         conn = Tortoise.get_connection("default")
        #         # Дропаем все таблицы (не саму БД!)
        #         logger.info("Dropping all tables...")
        #         await conn.execute_script("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        #         logger.info("All tables dropped successfully")
        #     except Exception as e:
        #         logger.warning(f"Error dropping tables: {e}")
        #     # Создаём схемы заново
        #     await Tortoise.generate_schemas(safe=False)
        #     logger.info("Database schemas recreated from scratch")
        # else:
        #     # Безопасное создание схем (не падаем если таблицы уже существуют)
        #     await Tortoise.generate_schemas(safe=True)
        #     logger.info("Database schemas verified/created")
        
        # Всегда используем безопасное создание схем
        await Tortoise.generate_schemas(safe=True)
        logger.info("Database schemas verified/created")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}", exc_info=True)
        raise RuntimeError(f"Cannot start bot without database connection: {e}") from e

    dp = await create_dispatcher()
    
    # Устанавливаем команды бота
    await set_bot_commands(bot)
    
    try:
        await dp.start_polling(bot)  # noqa: S113
    finally:
        await Tortoise.close_connections()


if __name__ == "__main__":
    asyncio.run(run_polling())
