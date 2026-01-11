from __future__ import annotations

import os
import sys

from aiogram.types import WebAppInfo

# Ensure repository root is importable so that `apps` package resolves
CURRENT_DIR = os.path.dirname(__file__)
ROOT_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from apps.bot.src.platform.telegram.keyboards import kb_main_menu  # noqa: E402
from apps.bot.src.config.settings import settings  # noqa: E402


def test_kb_main_menu_webapp_button_uses_settings_url() -> None:
    """Проверяем, что кнопка Профиль в главном меню использует WebApp с правильным URL"""
    kb = kb_main_menu()
    # Кнопка профиля - первая в первой строке
    btn = kb.keyboard[0][0]
    assert isinstance(btn.web_app, WebAppInfo)
    assert btn.web_app.url == f"{settings.WEBAPP_BASE_URL}?startapp=profile"
