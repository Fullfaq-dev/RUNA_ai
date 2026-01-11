from __future__ import annotations

import structlog
from aiogram import BaseMiddleware
from aiogram.types import Update
from typing import Any, Awaitable, Callable, Dict


logger = structlog.get_logger("tg")


class LoggingMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Update, Dict[str, Any]], Awaitable[Any]],
        event: Update,
        data: Dict[str, Any],
    ) -> Any:
        try:
            logger.info("update_in", update_id=getattr(event, "update_id", None))
            result = await handler(event, data)
            logger.info("update_ok", update_id=getattr(event, "update_id", None))
            return result
        except Exception as exc:  # noqa: BLE001
            logger.error("update_error", error=str(exc))
            raise
