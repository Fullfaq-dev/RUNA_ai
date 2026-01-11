"""High-priority navigation handlers that work from any state."""
from __future__ import annotations

from aiogram import Router, F
from aiogram.filters import Command, StateFilter
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram_i18n import I18nContext

from .keyboards import kb_main_menu, kb_img_menu, kb_vid_menu, kb_start_terms, kb_text_menu
from .states import AppStates
from ...services.users import has_accepted_terms
from apps.api.src.domain.models import User as DbUser, Dialog


# Этот router должен быть зарегистрирован ПЕРВЫМ для обработки навигации из любого состояния
router = Router(name="navigation")


# ==================== Команды навигации (работают из любого состояния) ====================

@router.message(Command("start"))
async def cmd_start(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Команда /start с поддержкой deep links для диалогов"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    user = await DbUser.get_or_none(tg_id=uid)
    if not user:
        from ...services.users import get_or_create_user
        user = await get_or_create_user(
            tg_id=uid,
            username=message.from_user.username,
            first_name=message.from_user.first_name,
            last_name=message.from_user.last_name
        )
    
    # Проверяем deep link параметры для диалога
    start_param = None
    if message.text and len(message.text.split()) > 1:
        start_param = message.text.split()[1]
    
    # Обработка deep link для диалога
    if start_param and start_param.startswith('dialog_'):
        dialog_id = start_param.replace('dialog_', '')
        try:
            from uuid import UUID
            dialog_uuid = UUID(dialog_id)
            
            # Проверяем что диалог принадлежит пользователю
            dialog = await Dialog.filter(id=dialog_uuid, user_id=user.id).first()
            if dialog:
                # Устанавливаем диалог как активный
                user.active_dialog_id = dialog_uuid
                await user.save()
                
                # Переходим в текстовый режим
                await state.set_state(AppStates.text_mode)
                await state.update_data(dialog_id=str(dialog_uuid))
                
                await message.answer(
                    f"📱 Продолжаем диалог:\n"
                    f"💬 {dialog.title}\n\n"
                    f"Диалог возобновлен! Можете продолжать общение.",
                    reply_markup=kb_text_menu(user.token)
                )
                return
            else:
                await message.answer("❌ Диалог не найден или не принадлежит вам.")
                
        except (ValueError, AttributeError):
            await message.answer("❌ Неверный формат ссылки на диалог.")
    
    # Обычный старт
    await state.set_state(AppStates.main)
    token = user.token if user else None
    await message.answer(i18n.get("main_help"), reply_markup=kb_main_menu(token))


@router.message(Command("menu"))
async def cmd_menu(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Команда /menu - всегда возвращает в главное меню"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    await state.set_state(AppStates.main)
    user = await DbUser.get_or_none(tg_id=uid)
    token = user.token if user else None
    await message.answer(i18n.get("main_help"), reply_markup=kb_main_menu(token))


@router.message(Command("gpt"))
async def cmd_gpt(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Команда /gpt - текстовые модели"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    await state.set_state(AppStates.text_menu)
    user = await DbUser.get_or_none(tg_id=uid)
    token = user.token if user else None
    await message.answer(i18n.get("txt_intro"), reply_markup=kb_text_menu(token))


@router.message(Command("design"))
async def cmd_design(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Команда /design - меню Design с ИИ"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    await message.answer(i18n.get("img_intro"), reply_markup=kb_img_menu())


@router.message(Command("video"))
async def cmd_video(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Команда /video - меню Video с ИИ"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    user = await DbUser.get_or_none(tg_id=uid)
    token = user.token if user else None
    await message.answer(i18n.get("vid_intro"), reply_markup=kb_vid_menu(token))


@router.message(Command("dialog_new"))
async def cmd_dialog_new(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Команда /dialog_new - создать новый диалог"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    user = await DbUser.get_or_none(tg_id=uid)
    if not user:
        from ...services.users import get_or_create_user
        user = await get_or_create_user(
            tg_id=uid,
            username=message.from_user.username if message.from_user else None,
            first_name=message.from_user.first_name if message.from_user else None,
            last_name=message.from_user.last_name if message.from_user else None
        )
    
    # Создаем новый диалог
    dialog = await Dialog.create(user_id=user.id, title="Новый диалог")
    
    # Обновляем active_dialog_id в БД
    user.active_dialog_id = dialog.id
    await user.save()
    
    # Устанавливаем состояние text_menu
    await state.set_state(AppStates.text_menu)
    
    await message.answer(
        "✅ Создан новый диалог\n\n"
        "Теперь вы можете отправить сообщение для начала общения.",
        reply_markup=kb_text_menu(user.token)
    )


@router.message(Command("profile"))
async def cmd_profile(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Команда /profile - показать профиль"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    user = await DbUser.get_or_none(tg_id=uid)
    if not user:
        await message.answer("❌ Пользователь не найден")
        return
    
    profile_text = f"""
👤 **Профиль**

ID: `{user.id}`
Telegram ID: `{user.tg_id}`
Username: @{user.username or 'не указан'}
Имя: {user.first_name or 'не указано'}
"""
    await message.answer(profile_text, parse_mode="Markdown")


# ==================== Кнопки главного меню (работают из любого состояния) ====================

@router.message(F.text == "🏠 Главное меню")
async def btn_main_menu(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Кнопка возврата в главное меню"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    await state.set_state(AppStates.main)
    user = await DbUser.get_or_none(tg_id=uid)
    token = user.token if user else None
    await message.answer(i18n.get("main_help"), reply_markup=kb_main_menu(token))


@router.message(F.text == "💬 Текстовые модели")
async def btn_text_models(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Кнопка текстовых моделей"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    await state.set_state(AppStates.text_menu)
    user = await DbUser.get_or_none(tg_id=uid)
    token = user.token if user else None
    await message.answer(i18n.get("txt_intro"), reply_markup=kb_text_menu(token))


@router.message(F.text == "🎨 Design с ИИ")
async def btn_design(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Кнопка Design с ИИ"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    await message.answer(i18n.get("img_intro"), reply_markup=kb_img_menu())


@router.message(F.text == "🎬 Video с ИИ")
async def btn_video(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Кнопка Video с ИИ"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    user = await DbUser.get_or_none(tg_id=uid)
    token = user.token if user else None
    await message.answer(i18n.get("vid_intro"), reply_markup=kb_vid_menu(token))


@router.message(F.text == "👤 Профиль")
async def btn_profile(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Кнопка профиля"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    user = await DbUser.get_or_none(tg_id=uid)
    if not user:
        await message.answer("❌ Пользователь не найден")
        return
    
    profile_text = f"""
👤 **Профиль**

ID: `{user.id}`
Telegram ID: `{user.tg_id}`
Username: @{user.username or 'не указан'}
Имя: {user.first_name or 'не указано'}
"""
    await message.answer(profile_text, parse_mode="Markdown")


@router.message(F.text == "🆕 Новый диалог")
async def btn_new_dialog(message: Message, i18n: I18nContext, state: FSMContext) -> None:
    """Кнопка создания нового диалога"""
    await state.clear()
    uid = message.from_user.id if message.from_user else 0
    
    if not await has_accepted_terms(uid):
        await message.answer(i18n.get("terms_required"), reply_markup=kb_start_terms())
        return
    
    user = await DbUser.get_or_none(tg_id=uid)
    if not user:
        from ...services.users import get_or_create_user
        user = await get_or_create_user(
            tg_id=uid,
            username=message.from_user.username if message.from_user else None,
            first_name=message.from_user.first_name if message.from_user else None,
            last_name=message.from_user.last_name if message.from_user else None
        )
    
    # Создаем новый диалог
    dialog = await Dialog.create(user_id=user.id, title="Новый диалог")
    
    # Обновляем active_dialog_id в БД
    user.active_dialog_id = dialog.id
    await user.save()
    
    # Устанавливаем состояние text_mode для обработки сообщений
    await state.set_state(AppStates.text_mode)
    
    # ВАЖНО: Сохраняем dialog_id в state для обработки сообщений
    await state.update_data(dialog_id=str(dialog.id))
    
    await message.answer(
        "✅ Создан новый диалог\n\n"
        "Теперь вы можете отправить сообщение для начала общения.",
        reply_markup=kb_text_menu(user.token)
    )

