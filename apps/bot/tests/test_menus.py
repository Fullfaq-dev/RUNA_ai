from __future__ import annotations

import importlib
import os
import sys

import pytest
import pytest_asyncio
from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.types import WebAppInfo
from tortoise import Tortoise

# Ensure repository root is importable so that `apps` package resolves
CURRENT_DIR = os.path.dirname(__file__)
ROOT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from apps.bot.src.platform.telegram.handlers_navigation import (  # noqa: E402
    btn_design,
    btn_main_menu,
    btn_text_models,
    btn_video,
)
from apps.bot.src.platform.telegram.handlers_menu import (  # noqa: E402
    btn_flux,
    btn_veo,
)
from apps.bot.src.platform.telegram.keyboards import (  # noqa: E402
    kb_img_menu,
    kb_main_menu,
    kb_vid_menu,
)
from apps.bot.src.config.settings import settings  # noqa: E402


@pytest_asyncio.fixture(autouse=True)
async def tortoise_conn():
    await Tortoise.init(config={
        "connections": {"default": "sqlite://:memory:"},
        "apps": {"models": {"models": ["apps.bot.src.db.models"], "default_connection": "default"}},
    })
    await Tortoise.generate_schemas()
    yield
    await Tortoise.close_connections()


class DummyI18nContext:
    """Mock для i18n контекста"""
    def get(self, key: str) -> str:
        messages = {
            "main_help": "Здесь собраны разделы для текста, изображений и видео.",
            "txt_intro": "Текстовые модели (GPT/Claude/Gemini).",
            "img_intro": "Design с ИИ. Выберите нейросеть.",
            "vid_intro": "Video с ИИ. Выберите нейросеть.",
            "open_miniapp_prompt": "Откройте Mini App для выбора параметров",
            "terms_required": "Для доступа к меню необходимо принять оферту.",
        }
        return messages.get(key, key)


class DummyUser:
    def __init__(self, id: int = 1001):
        self.id = id


class DummyMessage:
    def __init__(self, text: str = "/start"):
        self.text = text
        self.from_user = DummyUser()
        self._answers: list[str] = []
        self.reply_markup = None

    async def answer(self, text: str, reply_markup=None):
        self._answers.append(text)
        self.reply_markup = reply_markup

    async def edit_text(self, text: str, reply_markup=None):
        self._answers.append(text)
        self.reply_markup = reply_markup


class DummyCallback:
    def __init__(self, data: str = "m=main"):
        self.data = data
        self.from_user = DummyUser()
        self.message = DummyMessage()
        self.answered = False

    async def answer(self, *args, **kwargs):
        self.answered = True


@pytest.mark.asyncio
async def test_main_menu_keyboard_is_reply_markup():
    """Главное меню должно быть ReplyKeyboardMarkup"""
    from aiogram.types import ReplyKeyboardMarkup
    kb = kb_main_menu()
    assert isinstance(kb, ReplyKeyboardMarkup)
    assert len(kb.keyboard) == 4  # 4 кнопки
    assert kb.resize_keyboard is True


@pytest.mark.asyncio
async def test_img_menu_keyboard_is_reply_markup():
    """Меню изображений должно быть ReplyKeyboardMarkup"""
    from aiogram.types import ReplyKeyboardMarkup
    kb = kb_img_menu()
    assert isinstance(kb, ReplyKeyboardMarkup)
    assert len(kb.keyboard) == 3  # FLUX, MJ, Главное меню


@pytest.mark.asyncio
async def test_vid_menu_keyboard_is_reply_markup():
    """Меню видео должно быть ReplyKeyboardMarkup"""
    from aiogram.types import ReplyKeyboardMarkup
    kb = kb_vid_menu()
    assert isinstance(kb, ReplyKeyboardMarkup)
    assert len(kb.keyboard) == 2  # Veo, Главное меню


@pytest.mark.asyncio
async def test_btn_main_menu():
    """Тест кнопки возврата в главное меню"""
    from apps.api.src.domain.models import User
    await User.create(tg_id=1001, accepted_terms_at="2024-01-01T00:00:00Z")
    
    msg = DummyMessage("🏠 Главное меню")
    i18n = DummyI18nContext()
    await btn_main_menu(msg, i18n)
    
    assert len(msg._answers) == 1
    assert msg.reply_markup is not None


@pytest.mark.asyncio
async def test_btn_text_models():
    """Тест кнопки текстовых моделей"""
    from apps.api.src.domain.models import User
    await User.create(tg_id=1001, accepted_terms_at="2024-01-01T00:00:00Z")
    
    msg = DummyMessage("💬 Текстовые модели")
    i18n = DummyI18nContext()
    await btn_text_models(msg, i18n)
    
    assert len(msg._answers) == 1
    assert "модели" in msg._answers[0].lower()


@pytest.mark.asyncio
async def test_btn_design():
    """Тест кнопки Design с ИИ"""
    from apps.api.src.domain.models import User
    await User.create(tg_id=1001, accepted_terms_at="2024-01-01T00:00:00Z")
    
    msg = DummyMessage("🎨 Design с ИИ")
    i18n = DummyI18nContext()
    await btn_design(msg, i18n)
    
    assert len(msg._answers) == 1
    assert msg.reply_markup is not None


@pytest.mark.asyncio
async def test_btn_video():
    """Тест кнопки Video с ИИ"""
    from apps.api.src.domain.models import User
    await User.create(tg_id=1001, accepted_terms_at="2024-01-01T00:00:00Z")
    
    msg = DummyMessage("🎬 Video с ИИ")
    i18n = DummyI18nContext()
    await btn_video(msg, i18n)
    
    assert len(msg._answers) == 1
    assert msg.reply_markup is not None


@pytest.mark.asyncio
async def test_btn_flux():
    """Тест кнопки FLUX - должна открывать Mini App"""
    from apps.api.src.domain.models import User
    await User.create(tg_id=1001, accepted_terms_at="2024-01-01T00:00:00Z")
    
    msg = DummyMessage("✨ FLUX (Replicate)")
    i18n = DummyI18nContext()
    await btn_flux(msg, i18n)
    
    assert len(msg._answers) == 1
    assert msg.reply_markup is not None
    # Проверяем, что это Inline клавиатура для Mini App
    btn = msg.reply_markup.inline_keyboard[0][0]
    assert isinstance(btn.web_app, WebAppInfo)
    assert "img_flux" in btn.web_app.url


@pytest.mark.asyncio
async def test_btn_midjourney():
    """Тест кнопки Midjourney - должна открывать Mini App"""
    from apps.api.src.domain.models import User
    await User.create(tg_id=1001, accepted_terms_at="2024-01-01T00:00:00Z")
    
    msg = DummyMessage("🎨 Midjourney (ImagineAPI)")
    i18n = DummyI18nContext()
    await btn_midjourney(msg, i18n)
    
    assert len(msg._answers) == 1
    assert msg.reply_markup is not None
    btn = msg.reply_markup.inline_keyboard[0][0]
    assert isinstance(btn.web_app, WebAppInfo)
    assert "img_mj_prompt" in btn.web_app.url


@pytest.mark.asyncio
async def test_btn_veo():
    """Тест кнопки Veo - должна открывать Mini App"""
    from apps.api.src.domain.models import User
    await User.create(tg_id=1001, accepted_terms_at="2024-01-01T00:00:00Z")
    
    msg = DummyMessage("🎬 Veo")
    i18n = DummyI18nContext()
    await btn_veo(msg, i18n)
    
    assert len(msg._answers) == 1
    assert msg.reply_markup is not None
    btn = msg.reply_markup.inline_keyboard[0][0]
    assert isinstance(btn.web_app, WebAppInfo)
    assert "vid_veo" in btn.web_app.url


@pytest.mark.asyncio
async def test_without_accepted_terms():
    """Тест доступа без принятия оферты - должен требовать принятия"""
    msg = DummyMessage("💬 Текстовые модели")
    i18n = DummyI18nContext()
    await btn_text_models(msg, i18n)
    
    assert len(msg._answers) == 1
    assert "оферту" in msg._answers[0].lower()
