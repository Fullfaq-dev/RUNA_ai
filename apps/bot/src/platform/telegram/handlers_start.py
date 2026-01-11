from __future__ import annotations

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery

from .keyboards import kb_start_terms, kb_main_menu, kb_profile_inline, kb_img_menu, kb_vid_menu, kb_text_menu
from .states import AppStates
from ...services.users import set_terms_accepted, get_or_create_user
from apps.api.src.domain.models import User as DbUser
from aiogram_i18n import I18nContext

router = Router()


# Команда /start перенесена в handlers_navigation.py для обработки из любого состояния

@router.message(Command("profile_inline"))
async def cmd_profile_inline(message: Message) -> None:
    """Команда /profile_inline - показывает inline кнопку для открытия профиля (для тестирования initData)"""
    await message.answer(
        "📱 Откройте профиль через Inline кнопку (передает initData):",
        reply_markup=kb_profile_inline()
    )


@router.callback_query(F.data == "a=accept")
async def on_accept(cb: CallbackQuery, i18n: I18nContext) -> None:
    """Принятие оферты - переход к главному меню"""
    # Сохранить accepted_terms_at в БД и получить/создать токен
    user = None
    try:
        if cb.from_user and cb.from_user.id:
            user = await set_terms_accepted(
                tg_id=cb.from_user.id,
                username=cb.from_user.username,
                first_name=cb.from_user.first_name,
                last_name=cb.from_user.last_name
            )
    except Exception:
        # Не блокируем UX при ошибках сохранения
        pass
    
    # Удаляем Inline сообщение с офертой
    try:
        await cb.message.delete()
    except Exception:
        pass
    
    # Отправляем новое сообщение с Reply клавиатурой
    token = user.token if user else None
    await cb.message.answer(
        i18n.get("start_accept"),
        reply_markup=kb_main_menu(token)
    )
    await cb.answer()


# Кнопки главного меню перенесены в handlers_navigation.py для обработки из любого состояния


@router.callback_query(F.data.startswith("img="))
async def on_img_select(cb: CallbackQuery) -> None:
    """Обработка выбора нейросети для изображений"""
    img_type = cb.data.split("=")[1]
    if img_type == "flux":
        await cb.answer("✨ Выбран FLUX. Отправьте текстовое описание изображения.", show_alert=True)
    elif img_type == "mj":
        await cb.answer("🎨 Выбран Midjourney. Отправьте текстовое описание изображения.", show_alert=True)


@router.callback_query(F.data.startswith("vid="))
async def on_vid_select(cb: CallbackQuery) -> None:
    """Обработка выбора нейросети для видео"""
    vid_type = cb.data.split("=")[1]
    if vid_type == "veo":
        await cb.answer("🎬 Выбран Veo. Отправьте текстовое описание видео.", show_alert=True)
