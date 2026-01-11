"""
Утилиты для работы с typing статусом в Telegram боте.

Предоставляет функции для отправки typing действия и декораторы для автоматического typing.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from functools import wraps
from typing import Optional, Callable, Any, Union, AsyncGenerator
from aiogram import Bot
from aiogram.enums import ChatAction
from aiogram.types import Message
from aiogram.exceptions import TelegramRetryAfter, TelegramBadRequest

logger = logging.getLogger(__name__)


async def send_typing_action(
    bot: Bot,
    chat_id: Union[int, str],
    timeout: Optional[float] = None
) -> bool:
    """
    Отправляет одиночное typing действие в чат.
    
    Args:
        bot: Объект Bot для отправки запроса
        chat_id: ID чата
        timeout: Тайм-аут для запроса в секундах
    
    Returns:
        True если typing отправлено успешно, False в случае ошибки
    """
    try:
        logger.debug(f"Отправка typing действия в чат {chat_id}")
        await bot.send_chat_action(
            chat_id=chat_id,
            action=ChatAction.TYPING
        )
        return True
    except TelegramRetryAfter as e:
        logger.warning(f"Rate limit при отправке typing в чат {chat_id}: retry after {e.retry_after}s")
        return False
    except TelegramBadRequest as e:
        logger.warning(f"Ошибка при отправке typing в чат {chat_id}: {e}")
        return False
    except Exception as e:
        logger.error(f"Неожиданная ошибка при отправке typing в чат {chat_id}: {e}")
        return False


@asynccontextmanager
async def typing_context_manager(
    bot: Bot,
    chat_id: Union[int, str],
    interval: float = 5.0,
    min_duration: float = 0.5
) -> AsyncGenerator[None, None]:
    """
    Контекстный менеджер для автоматического typing статуса.
    
    Отправляет typing действие каждые interval секунд пока контекст активен.
    Typing действие в Telegram действует ~5 секунд, поэтому интервал 5 сек оптимален.
    
    Args:
        bot: Объект Bot для отправки запросов  
        chat_id: ID чата
        interval: Интервал между отправкой typing (секунды, по умолчанию 5.0)
        min_duration: Минимальная длительность показа typing (секунды)
    
    Example:
        async with typing_context_manager(bot, chat_id):
            # Долгая операция
            await some_long_operation()
    """
    typing_task = None
    stopped = False
    
    async def _typing_loop():
        """Цикл отправки typing действий."""
        nonlocal stopped
        first_sent = False
        
        while not stopped:
            success = await send_typing_action(bot, chat_id)
            if success:
                if not first_sent:
                    logger.debug(f"Typing статус активирован в чате {chat_id}")
                    first_sent = True
            else:
                logger.warning(f"Не удалось отправить typing в чат {chat_id}")
            
            # Ждем интервал или пока не остановят
            try:
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break
    
    try:
        # Отправляем первое typing действие
        await send_typing_action(bot, chat_id)
        
        # Запускаем задачу для периодической отправки
        typing_task = asyncio.create_task(_typing_loop())
        
        # Исходный контекст
        yield
        
    finally:
        # Останавливаем typing
        stopped = True
        if typing_task and not typing_task.done():
            typing_task.cancel()
            try:
                await typing_task
            except asyncio.CancelledError:
                pass
        
        logger.debug(f"Typing статус деактивирован в чате {chat_id}")


def with_typing(
    interval: float = 5.0,
    min_duration: float = 0.5
):
    """
    Декоратор для автоматического добавления typing статуса к handler функциям.
    
    Автоматически определяет Bot объект и chat_id из параметров функции.
    Поддерживает функции с параметрами message, bot и chat_id.
    
    Args:
        interval: Интервал между отправкой typing (секунды)
        min_duration: Минимальная длительность показа typing (секунды)
    
    Example:
        @with_typing()
        async def text_handler(message: Message, state: FSMContext):
            # typing будет показываться автоматически
            await some_long_operation()
            await message.answer("Готово!")
        
        @with_typing(interval=3.0)
        async def worker_method(bot: Bot, chat_id: int, user_data: dict):
            # typing с интервалом 3 секунды
            await process_user_data(user_data)
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            bot = None
            chat_id = None
            
            # Попытка извлечь bot и chat_id из аргументов
            # Вариант 1: message объект (стандартный handler)
            for arg in args:
                if isinstance(arg, Message):
                    bot = arg.bot
                    chat_id = arg.chat.id
                    break
            
            # Вариант 2: Bot объект напрямую (worker функции)
            if bot is None:
                for arg in args:
                    if isinstance(arg, Bot):
                        bot = arg
                        break
                
                # Ищем chat_id в именованных аргументах или args
                chat_id = kwargs.get('chat_id')
                if chat_id is None:
                    # Пытаемся найти в позиционных аргументах
                    for arg in args[1:]:  # Пропускаем первый Bot
                        if isinstance(arg, (int, str)):
                            try:
                                chat_id = int(arg) if isinstance(arg, str) else arg
                                break
                            except ValueError:
                                continue
            
            # Вариант 3: из kwargs
            if bot is None:
                bot = kwargs.get('bot')
            if chat_id is None:
                chat_id = kwargs.get('chat_id')
            
            # Если не можем определить bot или chat_id, выполняем без typing
            if bot is None or chat_id is None:
                logger.warning(
                    f"Не удалось определить bot или chat_id для функции {func.__name__}. "
                    f"Выполнение без typing статуса."
                )
                return await func(*args, **kwargs)
            
            # Выполняем функцию с typing статусом
            async with typing_context_manager(bot, chat_id, interval, min_duration):
                return await func(*args, **kwargs)
        
        return wrapper
    return decorator


async def send_typing_for_duration(
    bot: Bot,
    chat_id: Union[int, str],
    duration: float
) -> None:
    """
    Отправляет typing статус на указанное время.
    
    Удобно для случаев когда известно время выполнения операции.
    
    Args:
        bot: Объект Bot
        chat_id: ID чата
        duration: Длительность в секундах
    """
    if duration <= 0:
        return
    
    logger.debug(f"Typing статус на {duration}s в чате {chat_id}")
    
    async with typing_context_manager(bot, chat_id):
        await asyncio.sleep(duration)


class TypingManager:
    """
    Класс для управления typing статусом в рамках одного чата.
    
    Удобен для service методов где нужно управлять typing
    в нескольких местах одной операции.
    """
    
    def __init__(self, bot: Bot, chat_id: Union[int, str]):
        self.bot = bot
        self.chat_id = chat_id
        self._typing_task: Optional[asyncio.Task] = None
        self._stopped = False
    
    async def start_typing(self, interval: float = 5.0) -> bool:
        """
        Запускает отправку typing статуса.
        
        Args:
            interval: Интервал между отправкой typing
            
        Returns:
            True если typing запушен успешно
        """
        if self._typing_task and not self._typing_task.done():
            return True
        
        # Отправляем первое typing
        success = await send_typing_action(self.bot, self.chat_id)
        if not success:
            return False
        
        self._stopped = False
        self._typing_task = asyncio.create_task(self._typing_loop(interval))
        logger.debug(f"Typing менеджер запущен для чата {self.chat_id}")
        return True
    
    async def stop_typing(self) -> None:
        """Останавливает отправку typing статуса."""
        self._stopped = True
        if self._typing_task and not self._typing_task.done():
            self._typing_task.cancel()
            try:
                await self._typing_task
            except asyncio.CancelledError:
                pass
        
        logger.debug(f"Typing менеджер остановлен для чата {self.chat_id}")
    
    async def _typing_loop(self, interval: float) -> None:
        """Внутренний цикл отправки typing."""
        while not self._stopped:
            try:
                await asyncio.sleep(interval)
                if not self._stopped:
                    await send_typing_action(self.bot, self.chat_id)
            except asyncio.CancelledError:
                break
    
    async def __aenter__(self):
        """Поддержка async context manager."""
        await self.start_typing()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Поддержка async context manager."""
        await self.stop_typing()


# Utility функции для интеграции с существующим кодом

async def send_typing_from_message(message: Message) -> bool:
    """
    Удобная функция для отправки typing из Message объекта.
    
    Args:
        message: Message объект из handler'а
        
    Returns:
        True если typing отправлено успешно
    """
    return await send_typing_action(message.bot, message.chat.id)


def get_typing_manager_from_message(message: Message) -> TypingManager:
    """
    Создает TypingManager из Message объекта.
    
    Args:
        message: Message объект из handler'а
        
    Returns:
        Настроенный TypingManager
    """
    return TypingManager(message.bot, message.chat.id)


# Примеры использования в docstring для удобства

"""
ПРИМЕРЫ ИСПОЛЬЗОВАНИЯ:

1. Декоратор для handler функций:
   
   @router.message(F.text)
   @with_typing()
   async def text_handler(message: Message, state: FSMContext):
       # typing показывается автоматически
       response = await api.generate_text(message.text)
       await message.answer(response)

2. Контекстный менеджер в handler:
   
   async def complex_handler(message: Message):
       async with typing_context_manager(message.bot, message.chat.id):
           # Долгая обработка
           result = await long_operation()
       await message.answer(result)

3. TypingManager для сервисов:
   
   class MyService:
       async def process_request(self, bot: Bot, chat_id: int, data):
           typing = TypingManager(bot, chat_id)
           await typing.start_typing()
           try:
               # Обработка
               result = await self._process(data)
           finally:
               await typing.stop_typing()
           return result

4. Worker функции с декоратором:
   
   @with_typing(interval=3.0)
   async def background_task(bot: Bot, chat_id: int, task_data):
       # typing с интервалом 3 секунды
       result = await process_task(task_data)
       return result

5. Одиночное typing:
   
   async def quick_handler(message: Message):
       await send_typing_from_message(message)
       result = await quick_operation()
       await message.answer(result)
"""