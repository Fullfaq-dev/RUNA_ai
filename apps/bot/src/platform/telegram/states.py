from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class AppStates(StatesGroup):
    start = State()
    main = State()
    text_menu = State()
    text_mode = State()  # Активный режим работы с текстовыми моделями
    image_menu = State()
    image_net = State()
    flux_menu = State()  # Меню FLUX
    video_menu = State()
    video_net = State()
    veo_menu = State()  # Меню Veo
