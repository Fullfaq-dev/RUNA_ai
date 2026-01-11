"""Обработчики для работы с текстовыми моделями."""
from __future__ import annotations

from uuid import UUID
import asyncio
import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from .keyboards import kb_text_menu, kb_main_menu
from .states import AppStates
from ...services.mitai_api import mitai_api_service
from ...services.document_processor import document_processor
from ...services.redis_lock import redis_lock_service
from ...config.settings import settings
from ...utils.message_utils import (
    split_long_message,
    is_message_too_long,
    safe_edit_message_with_rate_limit,
    safe_send_message_with_rate_limit,
    safe_edit_or_send_message_with_rate_limit
)
from ...utils.rate_limiter import get_rate_limiter
from ...utils.typing_utils import with_typing, typing_context_manager
from apps.api.src.domain.models import User as DbUser, Dialog, Message as DbMessage

logger = logging.getLogger(__name__)

router = Router()


async def safe_edit_or_send_message(message_obj: Message, text: str, parse_mode=None):
    """
    DEPRECATED: Используйте safe_edit_or_send_message_with_rate_limit вместо этой функции.
    
    Безопасная отправка/редактирование сообщения с rate limiting и flood control.
    """
    logger.warning("Использование deprecated функции safe_edit_or_send_message. Переключение на rate-limited версию.")
    return await safe_edit_or_send_message_with_rate_limit(message_obj, text, parse_mode)


async def safe_answer_message(message_obj: Message, text: str, parse_mode=None, reply_markup=None):
    """
    DEPRECATED: Используйте safe_send_message_with_rate_limit вместо этой функции.
    
    Безопасная отправка нового сообщения с rate limiting и flood control.
    """
    logger.warning("Использование deprecated функции safe_answer_message. Переключение на rate-limited версию.")
    result = await safe_send_message_with_rate_limit(message_obj, text, parse_mode, reply_markup)
    return result


@router.message(F.media_group_id)
async def handle_media_group_universal(message: Message, state: FSMContext) -> None:
    """🚨 ПРИОРИТЕТНЫЙ УНИВЕРСАЛЬНЫЙ обработчик медиа-групп"""
    current_state = await state.get_state()
    print(f"🚨 UNIVERSAL MEDIA GROUP HANDLER TRIGGERED!")
    print(f"   📦 Media Group ID: {message.media_group_id}")
    print(f"   👤 User TG ID: {message.from_user.id if message.from_user else 'None'}")
    print(f"   🎯 Current State: {current_state}")
    
    # Если состояние не text_mode, переводим в text_mode
    if current_state != AppStates.text_mode:
        print(f"⚡ UNIVERSAL: Переводим пользователя в text_mode для медиа-группы")
        await state.set_state(AppStates.text_mode)
        # Даем время на переключение состояния
        import asyncio
        await asyncio.sleep(0.1)
    
    # Импорт для прямого вызова
    from uuid import UUID
    
    print(f"🔄 UNIVERSAL: Запускаем процесс медиа-группы...")
    
    # Получаем ID медиা-группы
    media_group_id = message.media_group_id
    
    # Сохраняем в state для группировки
    data = await state.get_data()
    media_groups = data.get("media_groups", {})
    
    if media_group_id not in media_groups:
        media_groups[media_group_id] = []
    
    media_groups[media_group_id].append(message)
    await state.update_data(media_groups=media_groups)
    
    # Для первого сообщения в группе показываем уведомление и запускаем таймер
    if len(media_groups[media_group_id]) == 1:
        print(f"🚨 UNIVERSAL: Первое сообщение в группе - запуск обработки")
        # Отправляем уведомление о сборе группы
        status_msg = await message.answer("📦 Собираю медиа-группу... Подождите 2 секунды")
        
        # Сохраняем ID статусного сообщения для удаления потом
        await state.update_data(media_status_msg_id=status_msg.message_id)
        
        # Запускаем задачу обработки с задержкой
        import asyncio
        asyncio.create_task(process_media_group_delayed(message, state, media_group_id))
    else:
        print(f"🚨 UNIVERSAL: Дополнительное сообщение #{len(media_groups[media_group_id])} в группе")


# Анимированный прогресс-индикатор с rate limiting
class ProgressAnimation:
    """Класс для анимации прогресса с вращающимися символами и rate limiting"""
    
    def __init__(self, message_obj: Message, initial_text: str):
        self.message_obj = message_obj
        self.initial_text = initial_text
        self.symbols = ['|', '/', '-', '\\']
        self.current_index = 0
        self.is_running = False
        self.task = None
        self.rate_limiter = get_rate_limiter()
        
    async def start(self):
        """Запускает анимацию"""
        if self.is_running:
            return
        self.is_running = True
        self.task = asyncio.create_task(self._animate())
        
    async def stop(self):
        """Останавливает анимацию"""
        self.is_running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
                
    async def _animate(self):
        """Внутренний метод анимации с rate limiting"""
        while self.is_running:
            try:
                # Применяем rate limiting перед редактированием
                chat_id = self.message_obj.chat.id
                await self.rate_limiter.wait_if_needed(chat_id, 'EditMessageText')
                
                symbol = self.symbols[self.current_index]
                await self.message_obj.edit_text(f"{self.initial_text} {symbol}")
                self.current_index = (self.current_index + 1) % len(self.symbols)
                
                # Увеличиваем интервал для снижения нагрузки на API
                await asyncio.sleep(1.0)  # 1000ms между обновлениями
            except Exception as e:
                # Логируем ошибки, но продолжаем анимацию
                if "retry after" in str(e).lower():
                    logger.warning(f"Rate limit в анимации прогресса: {e}")
                    # При rate limit ждем дольше
                    await asyncio.sleep(2.0)
                else:
                    # Другие ошибки - короткая пауза
                    await asyncio.sleep(0.5)


# Обработчики кнопок перенесены в handlers_navigation.py для избежания конфликтов
# Здесь остаются только обработчики текстовых сообщений в состоянии text_mode


# @router.callback_query(F.data == "text=knowledge")
# async def on_knowledge_base(cb: CallbackQuery) -> None:
#     """База знаний"""
#     await cb.answer("📚 Функция в разработке", show_alert=True)


@router.message(AppStates.text_mode, F.text)
@with_typing()
async def handle_text_message(message: Message, state: FSMContext) -> None:
    """Обработка текстовых сообщений в режиме текстовых моделей"""
    print(f"🎯 DEBUG: Обрабатываем текст в состоянии text_mode: {message.text[:50]}")
    tg_id = message.from_user.id
    
    # Проверяем блокировку пользователя
    if not await redis_lock_service.acquire_lock(tg_id):
        await message.answer("⏳ Я занят обработкой вашего предыдущего запроса. Пожалуйста, подождите.")
        return

    try:
        # Получаем пользователя из БД (свежий запрос каждый раз!)
        user = await DbUser.get_or_none(tg_id=tg_id)
        if user is None:
            from ...services.users import get_or_create_user
            user = await get_or_create_user(
                tg_id=tg_id,
                username=message.from_user.username,
                first_name=message.from_user.first_name,
                last_name=message.from_user.last_name
            )
        
        # ВАЖНО: Перезагружаем user из БД для получения актуальных данных
        await user.refresh_from_db()
        
        # Используем модель пользователя из БД (доверяем выбору из мини-аппа)
        model = user.preferred_text_model_id or "openai/gpt-5.1"
        print(f"🔍 DEBUG: User ID: {user.id}, TG ID: {tg_id}")
        print(f" DEBUG: preferred_text_model_id из БД: {user.preferred_text_model_id}")
        print(f"✅ Используем модель: {model}")
        
        # Проверяем, есть ли dialog_id в state
        data = await state.get_data()
        dialog_id = data.get("dialog_id")
        
        # Если нет dialog_id в state - создаем новый диалог
        if dialog_id is None:
            # Создаем новый диалог с моделью в provider_hint
            dialog = await Dialog.create(
                user=user,
                title="Новый диалог",
                provider_hint=model,  # Сохраняем модель для Mini App
                instruction=user.text_instruction  # Копируем последнюю инструкцию
            )
            dialog_id = dialog.id
            
            print(f"🆕 Создан новый диалог:")
            print(f"   📂 Dialog ID: {dialog_id}")
            print(f"   🤖 Model (provider_hint): {model}")
            print(f"   📝 Title: {dialog.title}")
            
            # Обновляем active_dialog_id в БД
            user.active_dialog_id = dialog_id
            await user.save()
            
            # Сохраняем dialog_id в state
            await state.update_data(dialog_id=str(dialog_id))
            
            # Уведомляем пользователя о создании диалога
            await message.answer("✅ Создан новый диалог")
        
        # Преобразуем dialog_id в UUID
        dialog_uuid = UUID(dialog_id) if isinstance(dialog_id, str) else dialog_id
        
        # Загружаем диалог для получения его инструкции
        dialog = await Dialog.get(id=dialog_uuid)
        
        # Обновляем active_dialog_id в БД, чтобы фронтенд видел активный диалог
        if user.active_dialog_id != dialog_uuid:
            user.active_dialog_id = dialog_uuid
            await user.save()
            print(f"✅ Обновлен активный диалог в БД: {dialog_uuid}")
        
        # DEBUG: Выводим информацию о диалоге
        print(f"📂 DEBUG: Dialog ID: {dialog_uuid}")
        print(f"📝 Dialog instruction: {dialog.instruction[:100] if dialog.instruction else 'None'}...")
        
        # Загружаем историю сообщений из БД
        history_messages = await DbMessage.filter(dialog_id=dialog_uuid).order_by("created_at").all()
        system_msgs_in_history = sum(1 for msg in history_messages if msg.role == "system")
        print(f"📚 История сообщений: {len(history_messages)} шт. (из них system: {system_msgs_in_history})")
        
        # Определяем, первое ли это сообщение в диалоге (для генерации названия)
        # Проверяем что это первое сообщение пользователя (история пустая)
        is_first_message = len(history_messages) == 0
        print(f"🆕 Первое сообщение в диалоге: {is_first_message}")
        
        # Формируем список сообщений для API
        messages = []
        
        # Добавляем system instruction из диалога если есть
        if dialog.instruction:
            messages.append({"role": "system", "content": dialog.instruction})
        
        # Добавляем историю (ИСКЛЮЧАЯ system messages из БД - они устарели!)
        for msg in history_messages:
            if msg.role != "system":  # Фильтруем старые system messages
                messages.append({"role": msg.role, "content": msg.text})
        
        # Добавляем текущее сообщение пользователя
        messages.append({"role": "user", "content": message.text})
        
        # Сохраняем сообщение пользователя в БД
        await DbMessage.create(
            dialog_id=dialog_uuid,
            role="user",
            text=message.text
        )
        
        # Typing статус уже активен благодаря декоратору @with_typing()
        # Создаем заглушечное сообщение для потокового обновления
        status_msg = None
        
        # DEBUG: Выводим что отправляем в API
        print("\n" + "="*80)
        print(f"🔍 DEBUG: Отправка в MITAI API (OpenRouter)")
        print(f"📋 Модель: {model}")
        print(f"📝 Количество сообщений: {len(messages)}")
        print(f"📨 Сообщения:")
        for i, msg in enumerate(messages, 1):
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')
            content_preview = content[:100] + "..." if len(content) > 100 else content
            print(f"  {i}. [{role}] {content_preview}")
        print("="*80 + "\n")
        
        try:
            # Real-time streaming variables
            current_text = ""
            model_name = mitai_api_service.get_model_display_name(model)
            
            async def on_chunk(chunk_text: str, full_text: str):
                """Callback для обновления сообщения в реальном времени"""
                nonlocal current_text, status_msg
                current_text = full_text
                
                # Создаем сообщение при первом chunk (typing уже показывается, поэтому не показываем "Генерирую...")
                if not status_msg and current_text:
                    status_msg = await message.answer(f"🤖 {model_name}\n\n{current_text}▌", parse_mode=None)
                
                # Обновляем сообщение каждые несколько символов для плавности (интервал 100 символов)
                elif status_msg and (len(current_text) % 100 == 0 or chunk_text in [".", "!", "?", "\n"]):
                    try:
                        # Проверяем длину перед отправкой
                        preview_text = f"🤖 {model_name}\n\n{current_text}▌"
                        if not is_message_too_long(preview_text):
                            # Используем rate-limited функцию
                            await safe_edit_message_with_rate_limit(status_msg, preview_text, parse_mode=None)
                        # Если сообщение слишком длинное, пропускаем промежуточные обновления
                    except Exception as edit_error:
                        # Игнорируем ошибки редактирования (например, слишком частые или MESSAGE_TOO_LONG)
                        logger.debug(f"Промежуточное обновление пропущено: {edit_error}")
            
            # Генерируем ответ с real-time streaming
            response = await mitai_api_service.generate_text_streaming(
                messages=messages,
                user=user,
                model=model,
                on_chunk_callback=on_chunk
            )
            
            # DEBUG: Выводим ответ от API
            print(f"✅ Получен ответ от API:")
            response_preview = response[:200] + "..." if len(response) > 200 else response
            print(f"   {response_preview}")
            print("="*80 + "\n")
            
            # Сохраняем ответ в БД
            await DbMessage.create(
                dialog_id=dialog_uuid,
                role="assistant",
                text=response
            )
            
            # Генерируем умное название для нового диалога через AI API
            # Делаем это после первого ответа AI (когда уже есть контекст для анализа)
            if is_first_message:
                try:
                    print(f"\n🎯 Генерация названия диалога...")
                    print(f"   📂 Dialog ID: {dialog_uuid}")
                    print(f"   👤 User ID: {user.id}")
                    
                    # Вызываем API endpoint для генерации названия
                    title_result = await mitai_api_service.generate_dialog_title(dialog_uuid, user)
                    
                    if title_result and 'title' in title_result:
                        smart_title = title_result['title']
                        print(f"   ✅ AI название: '{smart_title}'")
                    else:
                        # Fallback: берем первые 3 слова из сообщения
                        words = message.text.split()[:3]
                        smart_title = ' '.join(words).capitalize()
                        if len(smart_title) > 30:
                            smart_title = smart_title[:30] + '...'
                        print(f"   ⚠️  Fallback название: '{smart_title}'")
                        print(f"   ❌ API result was: {title_result}")
                    
                    # Обновляем модель в provider_hint если еще не установлена
                    dialog = await Dialog.get(id=dialog_uuid)
                    current_provider = dialog.provider_hint
                    print(f"   🔍 Текущий provider_hint: {current_provider}")
                    
                    if not dialog.provider_hint:
                        dialog.provider_hint = model
                        await dialog.save()
                        print(f"   ✅ Модель установлена: {model}")
                    else:
                        print(f"   ℹ️  Модель уже установлена: {current_provider}")
                    
                except Exception as e:
                    print(f"   ❌ Ошибка генерации названия: {e}")
                    import traceback
                    traceback.print_exc()
            
            # Финальное обновление без курсора с безопасной отправкой
            final_text = f"🤖 {model_name}\n\n{response}"
            if status_msg:
                await safe_edit_or_send_message_with_rate_limit(status_msg, final_text, parse_mode=None)
            else:
                # Если не было streaming, отправляем обычное сообщение
                await message.answer(final_text, parse_mode=None)
            
        except Exception as e:
            error_text = (
                f"❌ Ошибка при генерации:\n{str(e)}\n\n"
                f"Попробуйте еще раз или выберите другую модель."
            )
            if status_msg:
                await safe_edit_message_with_rate_limit(status_msg, error_text)
            else:
                await message.answer(error_text)
    finally:
        # Снимаем блокировку
        await redis_lock_service.release_lock(tg_id)


# Удален дублирующийся обработчик media_group_id - используется тот что на строке 568


@router.message(AppStates.text_mode, F.photo & (~F.media_group_id))
@with_typing()
async def handle_photo_message(message: Message, state: FSMContext) -> None:
    """Обработка сообщений с фото для vision AI (ТОЛЬКО одиночные, НЕ в группах)"""
    current_state = await state.get_state()
    print(f"🖼️ DEBUG: handle_photo_message triggered (SINGLE PHOTO)")
    print(f"   📦 Media Group ID: {message.media_group_id}")
    print(f"   👤 User ID: {message.from_user.id if message.from_user else 'None'}")
    print(f"   🎯 Current State: {current_state}")
    
    # Проверка на всякий случай (не должна срабатывать с новым фильтром)
    if message.media_group_id:
        print(f"   🚨 ERROR: Media group photo попал в single photo handler! Это баг!")
        return
    
    print(f"🖼️ DEBUG: Processing single photo in text_mode")
    
    tg_id = message.from_user.id
    
    # Проверяем блокировку пользователя
    if not await redis_lock_service.acquire_lock(tg_id):
        await message.answer("⏳ Я занят обработкой вашего предыдущего запроса. Пожалуйста, подождите.")
        return

    try:
        # Получаем пользователя из БД
        user = await DbUser.get_or_none(tg_id=tg_id)
        if user is None:
            from ...services.users import get_or_create_user
            user = await get_or_create_user(
                tg_id=tg_id,
                username=message.from_user.username,
                first_name=message.from_user.first_name,
                last_name=message.from_user.last_name
            )
        
        await user.refresh_from_db()
        
        # Получаем caption как запрос
        caption = message.caption or "Опиши это изображение детально"
        
        # Проверяем, есть ли dialog_id в state
        data = await state.get_data()
        dialog_id = data.get("dialog_id")
        
        # Если нет dialog_id в state - создаем новый диалог
        if dialog_id is None:
            model = user.preferred_text_model_id or "openai/gpt-5.1"
            dialog = await Dialog.create(
                user=user,
                title="Vision диалог",
                provider_hint=model,
                instruction=user.text_instruction
            )
            dialog_id = dialog.id
            
            print(f"🆕 Создан новый vision диалог:")
            print(f"   📂 Dialog ID: {dialog_id}")
            print(f"   🤖 Model: {model}")
            
            # Обновляем active_dialog_id в БД
            user.active_dialog_id = dialog_id
            await user.save()
            
            # Сохраняем dialog_id в state
            await state.update_data(dialog_id=str(dialog_id))
        
        # Преобразуем dialog_id в UUID
        dialog_uuid = UUID(dialog_id) if isinstance(dialog_id, str) else dialog_id
        
        # Загружаем диалог
        dialog = await Dialog.get(id=dialog_uuid)
        
        # Обновляем active_dialog_id в БД
        if user.active_dialog_id != dialog_uuid:
            user.active_dialog_id = dialog_uuid
            await user.save()
        
        # Сохраняем сообщение пользователя в БД (с отметкой о наличии изображения)
        await DbMessage.create(
            dialog_id=dialog_uuid,
            role="user",
            text=f"[IMAGE] {caption}"
        )
        
        # Отправляем сообщение о начале обработки с анимацией
        status_msg = await message.answer("🖼️ Анализирую изображение...")
        progress = ProgressAnimation(status_msg, "🖼️ Анализирую изображение...")
        await progress.start()
        
        try:
            # Импортируем VisionBotService
            from ...services.vision import vision_bot_service
            
            # Real-time streaming variables
            current_text = ""
            model = user.preferred_text_model_id or "openai/gpt-5.1"
            model_name = mitai_api_service.get_model_display_name(model)
            
            async def on_chunk(chunk_text: str, full_text: str):
                """Callback для обновления сообщения в реальном времени"""
                nonlocal current_text
                current_text = full_text
                
                # Останавливаем анимацию при первом chunk
                if current_text and progress.is_running:
                    await progress.stop()
                
                # Обновляем сообщение каждые несколько символов для плавности (интервал 100 символов)
                if len(current_text) % 100 == 0 or chunk_text in [".", "!", "?", "\n"]:
                    try:
                        preview_text = f"🤖 {model_name} 🖼️\n\n{current_text}▌"
                        if not is_message_too_long(preview_text):
                            await safe_edit_message_with_rate_limit(status_msg, preview_text, parse_mode=None)
                    except Exception as edit_error:
                        logger.debug(f"Промежуточное обновление vision пропущено: {edit_error}")
            
            # Обрабатываем изображение с streaming
            try:
                vision_response = await vision_bot_service.process_single_image(
                    message=message,
                    user=user,
                    caption=caption,
                    on_chunk_callback=on_chunk,
                    bot=message.bot
                )
            finally:
                # Убеждаемся, что анимация остановлена
                await progress.stop()
            
            if vision_response.processed_successfully:
                # Сохраняем ответ в БД
                await DbMessage.create(
                    dialog_id=dialog_uuid,
                    role="assistant",
                    text=vision_response.text_response
                )
                
                # Финальное обновление без курсора с безопасной отправкой
                final_text = f"🤖 {model_name} 🖼️\n\n{vision_response.text_response}"
                await safe_edit_or_send_message_with_rate_limit(status_msg, final_text, parse_mode=None)
                
                print(f"✅ Vision ответ получен: {len(vision_response.text_response)} символов")
            else:
                error_text = (
                    f"❌ Ошибка обработки изображения:\n{vision_response.error_message}\n\n"
                    f"Попробуйте еще раз или выберите другую модель."
                )
                await safe_edit_message_with_rate_limit(status_msg, error_text)
                print(f"❌ Vision ошибка: {vision_response.error_message}")
            
        except Exception as e:
            # Останавливаем анимацию при ошибке
            await progress.stop()
            error_text = (
                f"❌ Ошибка при анализе изображения:\n{str(e)}\n\n"
                f"Попробуйте еще раз или обратитесь к администратору."
            )
            await safe_edit_message_with_rate_limit(status_msg, error_text)
            print(f"❌ Исключение в photo handler: {e}")
            import traceback
            traceback.print_exc()
    finally:
        # Снимаем блокировку
        await redis_lock_service.release_lock(tg_id)


@router.message(AppStates.text_mode, F.document)
@with_typing()
async def handle_document_message(message: Message, state: FSMContext) -> None:
    """Обработка сообщений с документами (включая изображения)"""
    print(f"📄 DEBUG: Обрабатываем документ в состоянии text_mode")
    
    tg_id = message.from_user.id
    
    # Проверяем блокировку пользователя
    if not await redis_lock_service.acquire_lock(tg_id):
        await message.answer("⏳ Я занят обработкой вашего предыдущего запроса. Пожалуйста, подождите.")
        return

    try:
        # Получаем пользователя из БД
        user = await DbUser.get_or_none(tg_id=tg_id)
        if user is None:
            from ...services.users import get_or_create_user
            user = await get_or_create_user(
                tg_id=tg_id,
                username=message.from_user.username,
                first_name=message.from_user.first_name,
                last_name=message.from_user.last_name
            )
        
        await user.refresh_from_db()
        
        # Импортируем VisionBotService для проверки типа документа
        from ...services.vision import vision_bot_service
        
        # Проверяем, является ли документ изображением
        is_image = await vision_bot_service.validate_image_document(message)
        
        if not is_image:
            # Обработка PDF и TXT документов
            doc = message.document
            doc_name = doc.file_name or "документ"
            mime_type = (doc.mime_type or "").lower()
            
            # Проверяем, поддерживается ли тип документа
            if not document_processor.validate_document_type(mime_type, doc_name):
                await message.answer(
                    f"📄 Получен документ: {doc_name}\n"
                    f"📋 Тип: {doc.mime_type or 'неизвестен'}\n\n"
                    f"⚠️ Пока поддерживаются только PDF и TXT файлы.\n"
                    f"Для анализа изображений отправьте их как фото.",
                    reply_markup=kb_text_menu()
                )
                return
            
            # Обрабатываем поддерживаемый документ
            status_msg = await message.answer(f"📄 Обрабатываю документ {doc_name}...")
            progress = ProgressAnimation(status_msg, f"📄 Извлекаю текст из {doc_name}...")
            await progress.start()
            
            try:
                # Скачиваем файл через Telegram API
                tg_file = await message.bot.get_file(doc.file_id)
                file_path = tg_file.file_path
                tg_url = f"https://api.telegram.org/file/bot{settings.TELEGRAM_TOKEN}/{file_path}"
                
                import httpx
                async with httpx.AsyncClient(timeout=httpx.Timeout(120)) as client:
                    response = await client.get(tg_url)
                    response.raise_for_status()
                    file_data = response.content
                
                logger.info(f"Скачан документ {doc_name}, размер: {len(file_data)} байт")
                
                # Извлекаем текст из документа
                extracted_text = await document_processor.process_document(file_data, mime_type, doc_name)
                
                if not extracted_text:
                    await progress.stop()
                    await safe_edit_message_with_rate_limit(
                        status_msg,
                        f"❌ Не удалось извлечь текст из документа {doc_name}\n\n"
                        f"Возможные причины:\n"
                        f"• Документ содержит только изображения\n"
                        f"• Файл поврежден\n"
                        f"• Неподдерживаемая кодировка (для TXT)"
                    )
                    return
                
                # Проверяем размер извлеченного текста
                if len(extracted_text) > 15000:  # Ограничиваем размер для лучшей обработки
                    extracted_text = extracted_text[:15000] + "\n\n...(текст обрезан)"
                    logger.info(f"Текст обрезан до 15000 символов для оптимальной обработки")
                
                logger.info(f"Извлечено {len(extracted_text)} символов из {doc_name}")
                
                # Создаем диалог если нужно (копируем логику из vision)
                data = await state.get_data()
                dialog_id = data.get("dialog_id")
                
                if dialog_id is None:
                    model = user.preferred_text_model_id or "openai/gpt-5.1"
                    dialog = await Dialog.create(
                        user=user,
                        title="Анализ документа",
                        provider_hint=model,
                        instruction=user.text_instruction
                    )
                    dialog_id = dialog.id
                    user.active_dialog_id = dialog_id
                    await user.save()
                    await state.update_data(dialog_id=str(dialog_id))
                    
                    print(f"🆕 Создан новый диалог для документа:")
                    print(f"   📂 Dialog ID: {dialog_id}")
                    print(f"   📄 Document: {doc_name}")
                
                dialog_uuid = UUID(dialog_id) if isinstance(dialog_id, str) else dialog_id
                dialog = await Dialog.get(id=dialog_uuid)
                
                # Обновляем active_dialog_id в БД
                if user.active_dialog_id != dialog_uuid:
                    user.active_dialog_id = dialog_uuid
                    await user.save()
                
                # Формируем запрос для LLM
                caption = message.caption or f"Проанализируй содержимое документа {doc_name}"
                prompt_text = f"{caption}\n\n--- Содержимое документа {doc_name} ---\n{extracted_text}"
                
                # Сохраняем сообщение пользователя в БД
                await DbMessage.create(
                    dialog_id=dialog_uuid,
                    role="user",
                    text=f"[DOCUMENT: {doc_name}] {prompt_text[:500]}..." if len(prompt_text) > 500 else f"[DOCUMENT: {doc_name}] {prompt_text}"
                )
                
                # Real-time streaming variables
                current_text = ""
                model = user.preferred_text_model_id or "openai/gpt-5.1"
                model_name = mitai_api_service.get_model_display_name(model)
                
                async def on_chunk(chunk_text: str, full_text: str):
                    """Callback для обновления сообщения в реальном времени"""
                    nonlocal current_text
                    current_text = full_text
                    
                    # Останавливаем анимацию при первом chunk
                    if current_text and progress.is_running:
                        await progress.stop()
                    
                    # Обновляем сообщение каждые несколько символов для плавности (интервал 100 символов)
                    if len(current_text) % 100 == 0 or chunk_text in [".", "!", "?", "\n"]:
                        try:
                            preview_text = f"🤖 {model_name} 📄\n\n{current_text}▌"
                            if not is_message_too_long(preview_text):
                                await safe_edit_message_with_rate_limit(status_msg, preview_text)
                        except Exception as edit_error:
                            logger.debug(f"Промежуточное обновление документа пропущено: {edit_error}")
                
                # Формируем сообщения для API
                messages = [{"role": "user", "content": prompt_text}]
                if dialog.instruction:
                    messages.insert(0, {"role": "system", "content": dialog.instruction})
                
                # Генерируем ответ с streaming
                try:
                    response = await mitai_api_service.generate_text_streaming(
                        messages=messages,
                        user=user,
                        model=model,
                        on_chunk_callback=on_chunk
                    )
                finally:
                    await progress.stop()
                
                # Сохраняем ответ в БД
                await DbMessage.create(
                    dialog_id=dialog_uuid,
                    role="assistant",
                    text=response
                )
                
                # Финальное обновление без курсора
                final_text = f"🤖 {model_name} 📄\n\n{response}"
                await safe_edit_or_send_message_with_rate_limit(status_msg, final_text)
                
                print(f"✅ Документ {doc_name} обработан: {len(response)} символов ответа")
                
            except Exception as e:
                # Останавливаем анимацию при ошибке
                await progress.stop()
                error_text = (
                    f"❌ Ошибка обработки документа {doc_name}:\n{str(e)}\n\n"
                    f"Попробуйте еще раз или обратитесь к администратору."
                )
                await safe_edit_message_with_rate_limit(status_msg, error_text)
                print(f"❌ Исключение в document handler: {e}")
                import traceback
                traceback.print_exc()
            
            return
        
        # Это изображение-документ, обрабатываем через vision
        doc_name = message.document.file_name or "изображение"
        caption = message.caption or f"Анализ изображения из файла {doc_name}"
        
        # Проверяем, есть ли dialog_id в state
        data = await state.get_data()
        dialog_id = data.get("dialog_id")
        
        # Если нет dialog_id в state - создаем новый диалог
        if dialog_id is None:
            model = user.preferred_text_model_id or "openai/gpt-5.1"
            dialog = await Dialog.create(
                user=user,
                title="Vision диалог",
                provider_hint=model,
                instruction=user.text_instruction
            )
            dialog_id = dialog.id
            
            print(f"🆕 Создан новый vision диалог для документа:")
            print(f"   📂 Dialog ID: {dialog_id}")
            print(f"   📄 Document: {doc_name}")
            
            # Обновляем active_dialog_id в БД
            user.active_dialog_id = dialog_id
            await user.save()
            
            # Сохраняем dialog_id в state
            await state.update_data(dialog_id=str(dialog_id))
        
        # Преобразуем dialog_id в UUID
        dialog_uuid = UUID(dialog_id) if isinstance(dialog_id, str) else dialog_id
        
        # Загружаем диалог
        dialog = await Dialog.get(id=dialog_uuid)
        
        # Обновляем active_dialog_id в БД
        if user.active_dialog_id != dialog_uuid:
            user.active_dialog_id = dialog_uuid
            await user.save()
        
        # Сохраняем сообщение пользователя в БД
        await DbMessage.create(
            dialog_id=dialog_uuid,
            role="user",
            text=f"[IMAGE DOCUMENT: {doc_name}] {caption}"
        )
        
        # Отправляем сообщение о начале обработки с анимацией
        status_msg = await message.answer(f"🖼️📄 Анализирую изображение из документа {doc_name}...")
        progress = ProgressAnimation(status_msg, f"🖼️📄 Анализирую изображение из документа {doc_name}...")
        await progress.start()
        
        try:
            # Real-time streaming variables
            current_text = ""
            model = user.preferred_text_model_id or "openai/gpt-5.1"
            model_name = mitai_api_service.get_model_display_name(model)
            
            async def on_chunk(chunk_text: str, full_text: str):
                """Callback для обновления сообщения в реальном времени"""
                nonlocal current_text
                current_text = full_text
                
                # Останавливаем анимацию при первом chunk
                if current_text and progress.is_running:
                    await progress.stop()
                
                # Обновляем сообщение каждые несколько символов для плавности (интервал 100 символов)
                if len(current_text) % 100 == 0 or chunk_text in [".", "!", "?", "\n"]:
                    try:
                        preview_text = f"🤖 {model_name} 📄🖼️\n\n{current_text}▌"
                        if not is_message_too_long(preview_text):
                            await safe_edit_message_with_rate_limit(status_msg, preview_text, parse_mode=None)
                    except Exception as edit_error:
                        logger.debug(f"Промежуточное обновление документа пропущено: {edit_error}")
            
            # Обрабатываем документ-изображение с streaming
            try:
                vision_response = await vision_bot_service.process_image_document(
                    message=message,
                    user=user,
                    caption=caption,
                    on_chunk_callback=on_chunk,
                    bot=message.bot
                )
            finally:
                await progress.stop()
            
            if vision_response.processed_successfully:
                # Сохраняем ответ в БД
                await DbMessage.create(
                    dialog_id=dialog_uuid,
                    role="assistant",
                    text=vision_response.text_response
                )
                
                # Финальное обновление без курсора с безопасной отправкой
                final_text = f"🤖 {model_name} 📄🖼️\n\n{vision_response.text_response}"
                await safe_edit_or_send_message_with_rate_limit(status_msg, final_text, parse_mode=None)
                
                print(f"✅ Vision документ обработан: {len(vision_response.text_response)} символов")
            else:
                error_text = (
                    f"❌ Ошибка обработки документа:\n{vision_response.error_message}\n\n"
                    f"Попробуйте отправить изображение как фото или выберите другую модель."
                )
                await safe_edit_message_with_rate_limit(status_msg, error_text)
                print(f"❌ Vision документ ошибка: {vision_response.error_message}")
            
        except Exception as e:
            # Останавливаем анимацию при ошибке
            await progress.stop()
            error_text = (
                f"❌ Ошибка при анализе документа:\n{str(e)}\n\n"
                f"Попробуйте еще раз или обратитесь к администратору."
            )
            await safe_edit_message_with_rate_limit(status_msg, error_text)
            print(f"❌ Исключение в document handler: {e}")
            import traceback
            traceback.print_exc()
            
    except Exception as e:
        # Останавливаем анимацию при ошибке
        if 'progress' in locals() and progress:
            await progress.stop()
        error_text = (
            f"❌ Ошибка при обработке документа:\n{str(e)}\n\n"
            f"Попробуйте еще раз или обратитесь к администратору."
        )
        if 'status_msg' in locals() and status_msg:
            await safe_edit_message_with_rate_limit(status_msg, error_text)
        else:
            await message.answer(error_text)
        print(f"❌ Исключение в document handler (outer): {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Снимаем блокировку
        await redis_lock_service.release_lock(tg_id)


@router.message(AppStates.text_mode, F.media_group_id)
async def handle_media_group(message: Message, state: FSMContext) -> None:
    """Обработка медиа-группы (множественные изображения)"""
    print(f"🚨 MEDIA GROUP HANDLER TRIGGERED! This should work now!")
    print(f" DEBUG: handle_media_group triggered")
    print(f"   📦 Media Group ID: {message.media_group_id}")
    print(f"   🖼️ Has Photo: {bool(message.photo)}")
    print(f"   📁 Has Document: {bool(message.document)}")
    print(f"   👤 User ID: {message.from_user.id if message.from_user else 'None'}")
    print(f"📦 DEBUG: Processing media group {message.media_group_id}")
    
    # Получаем ID медиа-группы
    media_group_id = message.media_group_id
    
    # Сохраняем в state для группировки
    data = await state.get_data()
    media_groups = data.get("media_groups", {})
    
    if media_group_id not in media_groups:
        media_groups[media_group_id] = []
    
    media_groups[media_group_id].append(message)
    await state.update_data(media_groups=media_groups)
    
    # Для первого сообщения в группе показываем уведомление и запускаем таймер
    if len(media_groups[media_group_id]) == 1:
        # Отправляем уведомление о сборе группы
        status_msg = await message.answer("📦 Собираю медиа-группу... Подождите 2 секунды")
        
        # Сохраняем ID статусного сообщения для удаления потом
        await state.update_data(media_status_msg_id=status_msg.message_id)
        
        # Запускаем задачу обработки с задержкой
        import asyncio
        asyncio.create_task(process_media_group_delayed(message, state, media_group_id))


async def process_media_group_delayed(message: Message, state: FSMContext, media_group_id: str):
    """Обработка медиа-группы с задержкой для сбора всех сообщений"""
    print(f"📦 DEBUG: Started delayed processing for media group {media_group_id}")
    
    # Ждем 2 секунды для сбора всех сообщений группы
    import asyncio
    await asyncio.sleep(2)
    
    print(f"📦 DEBUG: After 2s delay, processing media group {media_group_id}")
    
    tg_id = message.from_user.id
    
    # Проверяем блокировку пользователя
    if not await redis_lock_service.acquire_lock(tg_id):
        await message.answer("⏳ Я занят обработкой вашего предыдущего запроса. Пожалуйста, подождите.")
        return

    try:
        # Получаем пользователя из БД
        user = await DbUser.get_or_none(tg_id=tg_id)
        if user is None:
            from ...services.users import get_or_create_user
            user = await get_or_create_user(
                tg_id=tg_id,
                username=message.from_user.username,
                first_name=message.from_user.first_name,
                last_name=message.from_user.last_name
            )
        
        await user.refresh_from_db()
        
        # Получаем собранную группу из state
        data = await state.get_data()
        media_groups = data.get("media_groups", {})
        media_messages = media_groups.get(media_group_id, [])
        
        if not media_messages:
            await message.answer("❌ Не удалось собрать медиа-группу")
            return
        
        print(f"📦 Собрано {len(media_messages)} сообщений в группе")
        
        # Получаем caption из первого сообщения с caption или используем по умолчанию
        caption = None
        for msg in media_messages:
            if msg.caption:
                caption = msg.caption
                break
        caption = caption or f"Опиши эти {len(media_messages)} изображений. Проанализируй связи между ними."
        
        # Проверяем, есть ли dialog_id в state
        dialog_id = data.get("dialog_id")
        
        # Если нет dialog_id в state - создаем новый диалог
        if dialog_id is None:
            model = user.preferred_text_model_id or "openai/gpt-5.1"
            dialog = await Dialog.create(
                user=user,
                title="Vision группа",
                provider_hint=model,
                instruction=user.text_instruction
            )
            dialog_id = dialog.id
            
            print(f"🆕 Создан новый vision диалог для группы:")
            print(f"   📂 Dialog ID: {dialog_id}")
            print(f"   📦 Images count: {len(media_messages)}")
            
            # Обновляем active_dialog_id в БД
            user.active_dialog_id = dialog_id
            await user.save()
            
            # Сохраняем dialog_id в state
            await state.update_data(dialog_id=str(dialog_id))
        
        # Преобразуем dialog_id в UUID
        dialog_uuid = UUID(dialog_id) if isinstance(dialog_id, str) else dialog_id
        
        # Загружаем диалог
        dialog = await Dialog.get(id=dialog_uuid)
        
        # Обновляем active_dialog_id в БД
        if user.active_dialog_id != dialog_uuid:
            user.active_dialog_id = dialog_uuid
            await user.save()
        
        # Сохраняем сообщение пользователя в БД
        await DbMessage.create(
            dialog_id=dialog_uuid,
            role="user",
            text=f"[MEDIA GROUP: {len(media_messages)} images] {caption}"
        )
        
        # Удаляем старое статусное сообщение если есть
        status_msg_id = data.get("media_status_msg_id")
        if status_msg_id:
            try:
                await message.bot.delete_message(chat_id=message.chat.id, message_id=status_msg_id)
            except Exception:
                pass
        
        # Отправляем новое сообщение о начале обработки с анимацией
        status_msg = await message.answer(f"🖼️📦 Анализирую группу из {len(media_messages)} изображений...")
        progress = ProgressAnimation(status_msg, f"🖼️📦 Анализирую группу из {len(media_messages)} изображений...")
        await progress.start()
        
        # Используем typing context manager для длительной операции
        async with typing_context_manager(message.bot, message.chat.id):
            try:
                # Импортируем VisionBotService
                from ...services.vision import vision_bot_service
                
                # Real-time streaming variables
                current_text = ""
                model = user.preferred_text_model_id or "openai/gpt-5.1"
                model_name = mitai_api_service.get_model_display_name(model)
                
                async def on_chunk(chunk_text: str, full_text: str):
                    """Callback для обновления сообщения в реальном времени"""
                    nonlocal current_text
                    current_text = full_text
                    
                    # Останавливаем анимацию при первом chunk
                    if current_text and progress.is_running:
                        await progress.stop()
                    
                    # Обновляем сообщение каждые несколько символов для плавности (интервал 100 символов)
                    if len(current_text) % 100 == 0 or chunk_text in [".", "!", "?", "\n"]:
                        try:
                            preview_text = f"🤖 {model_name} 📦🖼️\n\n{current_text}▌"
                            if not is_message_too_long(preview_text):
                                await safe_edit_message_with_rate_limit(status_msg, preview_text, parse_mode=None)
                        except Exception as edit_error:
                            logger.debug(f"Промежуточное обновление медиа-группы пропущено: {edit_error}")
                
                # Обрабатываем медиа-группу с streaming
                try:
                    vision_response = await vision_bot_service.process_media_group(
                        messages=media_messages,
                        user=user,
                        caption=caption,
                        on_chunk_callback=on_chunk,
                        bot=message.bot
                    )
                finally:
                    # Убеждаемся, что анимация остановлена
                    await progress.stop()
                
                if vision_response.processed_successfully:
                    # Сохраняем ответ в БД
                    await DbMessage.create(
                        dialog_id=dialog_uuid,
                        role="assistant",
                        text=vision_response.text_response
                    )
                    
                    # Финальное обновление без курсора с безопасной отправкой
                    final_text = f"🤖 {model_name} 📦🖼️\n\n{vision_response.text_response}"
                    await safe_edit_or_send_message_with_rate_limit(status_msg, final_text, parse_mode=None)
                    
                    print(f"✅ Vision группа обработана: {vision_response.images_count} изображений, {len(vision_response.text_response)} символов")
                else:
                    error_text = (
                        f"❌ Ошибка обработки медиа-группы:\n{vision_response.error_message}\n\n"
                        f"Попробуйте отправить изображения по одному или выберите другую модель."
                    )
                    await safe_edit_message_with_rate_limit(status_msg, error_text)
                    print(f"❌ Vision группа ошибка: {vision_response.error_message}")
                
            except Exception as e:
                # Останавливаем анимацию при ошибке
                await progress.stop()
                error_text = (
                    f"❌ Ошибка при анализе группы изображений:\n{str(e)}\n\n"
                    f"Попробуйте отправить изображения по одному."
                )
                await safe_edit_message_with_rate_limit(status_msg, error_text)
                print(f"❌ Исключение в media group handler: {e}")
                import traceback
                traceback.print_exc()
        
        # Очищаем обработанную группу из state
        if media_group_id in media_groups:
            del media_groups[media_group_id]
            await state.update_data(media_groups=media_groups)
        
        # Очищаем ID статусного сообщения
        await state.update_data(media_status_msg_id=None)
            
    finally:
        # Снимаем блокировку
        await redis_lock_service.release_lock(tg_id)


# Удален дублированный обработчик медиа-групп


@router.message(F.text)
async def handle_text_fallback(message: Message, state: FSMContext) -> None:
    """Fallback обработчик для текста - переводит в режим text_mode если не установлен"""
    current_state = await state.get_state()
    print(f"🔍 DEBUG: Получен текст без состояния text_mode. Текущее состояние: {current_state}")
    print(f"📝 DEBUG: Текст сообщения: {message.text}")
    
    # Если состояние не text_mode, переводим в text_mode и обрабатываем
    if current_state != AppStates.text_mode:
        print(f"⚡ DEBUG: Переводим в text_mode и обрабатываем сообщение заново")
        await state.set_state(AppStates.text_mode)
        
        # Вызываем основной обработчик
        await handle_text_message(message, state)
    else:
        print(f"❌ DEBUG: Состояние text_mode, но сообщение не обработано основным handler'ом")
