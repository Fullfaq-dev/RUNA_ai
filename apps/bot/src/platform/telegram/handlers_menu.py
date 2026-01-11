from __future__ import annotations

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.fsm.context import FSMContext

from .keyboards import kb_main_menu, kb_img_menu, kb_vid_menu, kb_start_terms, kb_flux_menu, kb_veo_menu
from .states import AppStates
from ...services.users import has_accepted_terms
from apps.api.src.domain.models import User as DbUser, Dialog
from ...config.settings import settings
from aiogram_i18n import I18nContext


router = Router()


# ==================== ReplyMarkup обработчики ====================
# Кнопки главного меню перенесены в handlers_navigation.py для обработки из любого состояния


@router.message(F.text == "✨ FLUX")
async def btn_flux(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Выбор FLUX для генерации изображений"""
    uid = message.from_user.id if message.from_user else 0
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    # Получаем пользователя для токена
    user = await DbUser.get_or_none(tg_id=uid)
    if user is None:
        from ...services.users import get_or_create_user
        user = await get_or_create_user(
            tg_id=uid,
            username=message.from_user.username if message.from_user else None,
            first_name=message.from_user.first_name if message.from_user else None,
            last_name=message.from_user.last_name if message.from_user else None
        )
    
    # Устанавливаем состояние FLUX menu
    await state.set_state(AppStates.flux_menu)
    
    await message.answer(
        "✨ **FLUX**\n\n"
        "Отправьте текстовое описание изображения, и я сгенерирую его для вас!\n\n"
        "📝 Или используйте *⚙️ Настройки модели* для:\n"
        "• Выбора модели FLUX\n"
        "• Настройки параметров генерации\n"
        "• Генерации через веб-интерфейс\n\n"
        "Для возврата в главное меню нажмите 🏠 *Главное меню*",
        reply_markup=kb_flux_menu(user.token),
        parse_mode="Markdown"
    )


@router.message(F.text == "🎬 Veo")
async def btn_veo(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Выбор Veo для генерации видео"""
    uid = message.from_user.id if message.from_user else 0
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    # Получаем пользователя для токена
    user = await DbUser.get_or_none(tg_id=uid)
    if user is None:
        from ...services.users import get_or_create_user
        user = await get_or_create_user(
            tg_id=uid,
            username=message.from_user.username if message.from_user else None,
            first_name=message.from_user.first_name if message.from_user else None,
            last_name=message.from_user.last_name if message.from_user else None
        )
    
    # Устанавливаем состояние Veo menu
    await state.set_state(AppStates.veo_menu)
    
    await message.answer(
        "🎬 **Veo (Google AI)**\n\n"
        "Отправьте текстовое описание видео, и я сгенерирую его для вас!\n\n"
        "📝 Или используйте *⚙️ Настройки модели* для:\n"
        "• Выбора модели Veo (Veo 2, Veo 3, Veo 3 Fast)\n"
        "• Настройки соотношения сторон\n"
        "• Просмотра параметров генерации\n\n"
        "⏱️ Генерация видео занимает 1-6 минут.\n\n"
        "Для возврата в главное меню нажмите 🏠 *Главное меню*",
        reply_markup=kb_veo_menu(user.token),
        parse_mode="Markdown"
    )


# ==================== Команды ====================
# Команды навигации перенесены в handlers_navigation.py для обработки из любого состояния
