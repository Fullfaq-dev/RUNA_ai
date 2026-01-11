from __future__ import annotations

from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton,
    WebAppInfo,
)

from ...config.settings import settings


def get_miniapp_url(page: str, token: str | None = None) -> str:
    """Генерирует URL для miniapp с токеном
    
    Формат: ?startapp=page&token=value
    """
    base_url = f"{settings.WEBAPP_BASE_URL}?startapp={page}"
    if token:
        base_url += f"&token={token}"
    return base_url


def kb_start_terms() -> InlineKeyboardMarkup:
    """Inline клавиатура для принятия оферты на /start"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📄 Оферта", url="https://google.com")],
        [InlineKeyboardButton(text="✅ Продолжить", callback_data="a=accept")],
    ])


def kb_main_menu(token: str | None = None) -> ReplyKeyboardMarkup:
    """Главное меню (постоянная клавиатура)"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="📱 Профиль",
                    web_app=WebAppInfo(url=get_miniapp_url("profile", token))
                )
            ],
            [KeyboardButton(text="💬 Текстовые модели")],
            [KeyboardButton(text="🎨 Design с ИИ"), KeyboardButton(text="🎬 Video с ИИ")],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Выберите раздел..."
    )


def kb_img_menu() -> ReplyKeyboardMarkup:
    """Меню выбора нейросети для изображений (постоянная клавиатура)"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✨ FLUX")],
            [KeyboardButton(text="🏠 Главное меню")],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Выберите нейросеть..."
    )


def kb_vid_menu(token: str | None = None) -> ReplyKeyboardMarkup:
    """Меню выбора нейросети для видео (постоянная клавиатура)"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="🎮 Управление",
                    web_app=WebAppInfo(url=get_miniapp_url("video_models", token))
                )
            ],
            [KeyboardButton(text="🏠 Главное меню")],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Выберите действие..."
    )


def kb_profile_inline() -> InlineKeyboardMarkup:
    """Inline кнопка для открытия профиля (передает initData)"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="📱 Открыть профиль",
            web_app=WebAppInfo(url=f"{settings.WEBAPP_BASE_URL}?startapp=profile")
        )],
    ])


def kb_text_menu(token: str | None = None) -> ReplyKeyboardMarkup:
    """Меню для работы с текстовыми моделями (постоянная клавиатура)"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="🎮 Управление",
                    web_app=WebAppInfo(url=get_miniapp_url("text_models", token))
                )
            ],
            [KeyboardButton(text="🆕 Новый диалог")],
            [KeyboardButton(text="🏠 Главное меню")],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Отправьте сообщение или выберите действие..."
    )


def kb_flux_menu(token: str | None = None) -> ReplyKeyboardMarkup:
    """Меню для работы с FLUX (постоянная клавиатура)"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="⚙️ Настройки модели",
                    web_app=WebAppInfo(url=get_miniapp_url("img_flux", token))
                )
            ],
            [KeyboardButton(text="🏠 Главное меню")],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Используйте настройки модели для генерации..."
    )


def kb_veo_menu(token: str | None = None) -> ReplyKeyboardMarkup:
    """Меню для работы с Veo (постоянная клавиатура)"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="⚙️ Настройки модели",
                    web_app=WebAppInfo(url=get_miniapp_url("vid_veo", token))
                )
            ],
            [KeyboardButton(text="🏠 Главное меню")],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Отправьте описание видео или используйте настройки..."
    )
