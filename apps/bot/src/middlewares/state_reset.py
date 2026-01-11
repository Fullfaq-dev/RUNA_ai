"""Middleware для сброса состояния при навигации по главному меню."""
from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message
from aiogram.fsm.context import FSMContext


# Кнопки главного меню, которые должны сбрасывать состояние
MAIN_MENU_BUTTONS = {
    "🏠 Главное меню",
    "💬 Текстовые модели",
    "🎨 Design с ИИ",
    "🎬 Video с ИИ",
    "👤 Профиль",
    "🆕 Новый диалог",
}

# Команды, которые должны сбрасывать состояние
RESET_COMMANDS = {
    "/start",
    "/menu",
    "/gpt",
    "/design",
    "/video",
    "/profile",
    "/dialog_new",
}


class StateResetMiddleware(BaseMiddleware):
    """Middleware для автоматического сброса состояния при навигации."""
    
    async def __call__(
        self,
        handler: Callable[[Message, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        """
        Сбрасывает состояние если:
        - Пользователь нажал кнопку главного меню
        - Пользователь отправил команду навигации
        """
        state: FSMContext = data.get("state")
        
        if state and event.text:
            # Проверяем команды
            if event.text in RESET_COMMANDS:
                await state.clear()
            # Проверяем кнопки главного меню
            elif event.text in MAIN_MENU_BUTTONS:
                await state.clear()
        
        return await handler(event, data)

