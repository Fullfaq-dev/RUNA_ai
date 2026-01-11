"""
Примеры использования typing utilities в различных сценариях.

Этот файл содержит примеры интеграции typing статуса в существующие handlers
и новые функции. НЕ запускайте этот файл - он только для демонстрации.
"""

from aiogram import Router, F, Bot
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from apps.api.src.domain.models import User as DbUser

# Импорты typing utilities
from .typing_utils import (
    with_typing,
    typing_context_manager,
    TypingManager,
    send_typing_from_message,
    get_typing_manager_from_message
)

router = Router()


# ПРИМЕР 1: Интеграция с существующим text handler
@router.message(F.text)
@with_typing(interval=4.0)  # typing каждые 4 секунды
async def enhanced_text_handler(message: Message, state: FSMContext) -> None:
    """
    Пример модификации существующего text handler с автоматическим typing.
    
    Вместо ручной анимации прогресса теперь используется автоматический typing.
    """
    tg_id = message.from_user.id
    
    # Получаем пользователя из БД
    user = await DbUser.get_or_none(tg_id=tg_id)
    if user is None:
        await message.answer("❌ Пользователь не найден")
        return
    
    # Вместо ProgressAnimation теперь автоматический typing
    # typing будет показываться автоматически благодаря декоратору
    
    # Симуляция долгой операции
    await asyncio.sleep(2)
    response = f"Обработан текст: {message.text[:50]}..."
    
    # typing автоматически остановится при завершении функции
    await message.answer(response)


# ПРИМЕР 2: Контекстный менеджер для сложных операций
@router.message(F.photo)
async def photo_handler_with_context_manager(message: Message, state: FSMContext) -> None:
    """Пример использования контекстного менеджера для управления typing."""
    tg_id = message.from_user.id
    
    # Быстрая проверка без typing
    user = await DbUser.get_or_none(tg_id=tg_id)
    if user is None:
        await message.answer("❌ Пользователь не найден")
        return
    
    # Включаем typing только для долгой операции
    async with typing_context_manager(message.bot, message.chat.id, interval=3.5):
        # Долгая обработка изображения
        await asyncio.sleep(5)  # Симуляция vision API
        
        # В это время пользователь видит typing статус
        result = "Изображение обработано успешно"
    
    # typing автоматически остановился
    await message.answer(result)


# ПРИМЕР 3: TypingManager для сервисных методов
class EnhancedMitaiService:
    """Пример интеграции typing в существующий сервис."""
    
    async def generate_text_with_typing(
        self, 
        bot: Bot, 
        chat_id: int, 
        messages: list, 
        user: DbUser
    ) -> str:
        """
        Генерация текста с typing статусом.
        
        Заменяет существующий метод mitai_api_service.generate_text_streaming
        с автоматическим typing вместо анимации.
        """
        typing_manager = TypingManager(bot, chat_id)
        
        try:
            await typing_manager.start_typing(interval=4.0)
            
            # Симуляция API запроса
            await asyncio.sleep(3)
            response = "Сгенерированный ответ от AI"
            
            return response
        finally:
            await typing_manager.stop_typing()


# ПРИМЕР 4: Worker функция с декоратором
@with_typing(interval=6.0)  # Для долгих операций можно увеличить интервал
async def background_task_with_typing(
    bot: Bot, 
    chat_id: int, 
    task_data: dict
) -> None:
    """
    Пример worker функции с автоматическим typing.
    
    Подходит для background задач которые уведомляют пользователя.
    """
    # Долгая обработка
    await asyncio.sleep(10)
    
    # Отправляем результат
    await bot.send_message(
        chat_id=chat_id,
        text=f"Задача выполнена: {task_data.get('task_name', 'Unknown')}"
    )


# ПРИМЕР 5: Простая функция с одиночным typing
async def quick_operation_with_typing(message: Message) -> None:
    """Пример функции с коротким typing для быстрых операций."""
    
    # Отправляем одиночный typing для краткосрочного feedback
    await send_typing_from_message(message)
    
    # Быстрая операция (1-2 секунды)
    await asyncio.sleep(1.5)
    
    await message.answer("Операция завершена")


# ПРИМЕР 6: Интеграция в существующий vision handler
async def vision_handler_enhanced(message: Message, state: FSMContext) -> None:
    """
    Пример замены ProgressAnimation на typing в vision handler.
    
    Базируется на существующем handle_photo_message из handlers_text.py
    """
    tg_id = message.from_user.id
    
    user = await DbUser.get_or_none(tg_id=tg_id)
    if user is None:
        await message.answer("❌ Пользователь не найден")
        return
    
    caption = message.caption or "Опиши это изображение детально"
    
    # Вместо:
    # status_msg = await message.answer("🖼️ Анализирую изображение...")
    # progress = ProgressAnimation(status_msg, "🖼️ Анализирую изображение...")
    # await progress.start()
    
    # Используем typing manager
    typing_manager = get_typing_manager_from_message(message)
    
    try:
        await typing_manager.start_typing()
        
        # Симуляция vision processing
        response = f"Анализ изображения: {caption}"
        await asyncio.sleep(7)  # Симуляция долгой обработки
        
        # typing остановится автоматически в finally
        await message.answer(f"🤖 Vision AI\n\n{response}")
        
    finally:
        await typing_manager.stop_typing()


# ПРИМЕР 7: Миграция существующего text handler
async def migrate_existing_handler_example():
    """
    Пример как мигрировать существующий handler с ProgressAnimation
    на новые typing utilities.
    
    ДО (из handlers_text.py):
    
    status_msg = await message.answer("🤔 Думаю...")
    progress = ProgressAnimation(status_msg, "🤔 Думаю...")
    await progress.start()
    
    try:
        # Real-time streaming с callback для промежуточных обновлений
        response = await mitai_api_service.generate_text_streaming(...)
    finally:
        await progress.stop()
    
    await safe_edit_or_send_message_with_rate_limit(status_msg, final_text)
    
    ПОСЛЕ:
    """
    
    # Вариант 1: Полная замена на typing (самый простой)
    @with_typing()
    async def simple_migrated_handler(message: Message, state: FSMContext):
        # Убираем status_msg и ProgressAnimation полностью
        response = await mitai_api_service.generate_text_streaming(...)
        await message.answer(f"🤖 GPT\n\n{response}")
    
    # Вариант 2: Гибридный подход - typing + финальное сообщение
    async def hybrid_migrated_handler(message: Message, state: FSMContext):
        async with typing_context_manager(message.bot, message.chat.id):
            response = await mitai_api_service.generate_text_streaming(...)
        
        # Отправляем итоговый результат
        await message.answer(f"🤖 GPT\n\n{response}")
    
    # Вариант 3: Typing + промежуточные обновления (если нужен real-time)
    async def realtime_migrated_handler(message: Message, state: FSMContext):
        typing_manager = get_typing_manager_from_message(message)
        status_msg = None
        
        async def on_chunk(chunk_text: str, full_text: str):
            nonlocal status_msg
            
            # При первом chunk останавливаем typing и начинаем real-time обновления
            if not status_msg:
                await typing_manager.stop_typing()
                status_msg = await message.answer("🤖 GPT\n\n...")
            
            # Обновляем сообщение с накопленным текстом
            if len(full_text) % 100 == 0:  # Каждые 100 символов
                await status_msg.edit_text(f"🤖 GPT\n\n{full_text}▌")
        
        try:
            await typing_manager.start_typing()
            response = await mitai_api_service.generate_text_streaming(
                on_chunk_callback=on_chunk
            )
            
            # Финальное обновление без курсора
            if status_msg:
                await status_msg.edit_text(f"🤖 GPT\n\n{response}")
            else:
                await message.answer(f"🤖 GPT\n\n{response}")
                
        finally:
            await typing_manager.stop_typing()


# ПРИМЕР 8: Интеграция в workers (flux_polling.py, veo_poller.py)
class EnhancedFluxWorker:
    """Пример интеграции typing в существующие worker'ы."""
    
    async def notify_user_with_typing(
        self, 
        bot: Bot, 
        chat_id: int, 
        message: str,
        delay: float = 2.0
    ):
        """
        Уведомление пользователя с typing эффектом.
        
        Полезно для worker'ов которые отправляют результаты пользователю.
        """
        # Короткий typing для создания ощущения "бот думает"
        await send_typing_action(bot, chat_id)
        await asyncio.sleep(delay)
        
        await bot.send_message(chat_id=chat_id, text=message)


# ПРИМЕР 9: Service методы с typing
class TypingEnabledService:
    """Пример сервиса с поддержкой typing."""
    
    def __init__(self):
        self.typing_managers = {}  # Кэш typing managers
    
    async def long_operation_with_typing(
        self, 
        bot: Bot, 
        chat_id: int, 
        operation_data: dict
    ) -> str:
        """Долгая операция с typing статусом."""
        
        # Создаем или получаем typing manager
        manager_key = f"{chat_id}"
        if manager_key not in self.typing_managers:
            self.typing_managers[manager_key] = TypingManager(bot, chat_id)
        
        typing_manager = self.typing_managers[manager_key]
        
        try:
            await typing_manager.start_typing()
            
            # Долгая операция
            result = await self._process_operation(operation_data)
            
            return result
        finally:
            await typing_manager.stop_typing()
    
    async def cleanup_typing_managers(self):
        """Очистка typing managers при завершении работы."""
        for manager in self.typing_managers.values():
            await manager.stop_typing()
        self.typing_managers.clear()


# ПРИМЕР 10: Условный typing для разных типов операций
async def conditional_typing_example(message: Message, operation_type: str):
    """Пример условного применения typing в зависимости от типа операции."""
    
    if operation_type in ["text_generation", "image_analysis", "document_processing"]:
        # Долгие операции - используем typing
        @with_typing()
        async def process_long_operation():
            await asyncio.sleep(5)
            return "Результат долгой операции"
        
        result = await process_long_operation()
        await message.answer(result)
        
    elif operation_type in ["quick_response", "cached_data"]:
        # Быстрые операции - одиночный typing
        await send_typing_from_message(message)
        await asyncio.sleep(0.5)
        await message.answer("Быстрый ответ")
        
    else:
        # Мгновенные операции - без typing
        await message.answer("Мгновенный ответ")


# Импорт для использования в коде
import asyncio

"""
ИНСТРУКЦИИ ПО ИНТЕГРАЦИИ:

1. Для новых handlers - используйте @with_typing() декоратор
2. Для существующих handlers с ProgressAnimation:
   - Простая замена: декоратор @with_typing()  
   - Гибридный подход: typing_context_manager()
   - Контролируемый: TypingManager класс

3. Для service методов - используйте TypingManager
4. Для worker функций - декоратор @with_typing()
5. Для быстрых операций - send_typing_action()

РЕКОМЕНДАЦИИ:
- typing интервал 4-5 секунд оптимален для большинства случаев
- Для очень долгих операций (>30 сек) можно увеличить до 6-7 сек
- Всегда обрабатывайте исключения в finally блоках
- Используйте логирование для отладки typing статуса
"""