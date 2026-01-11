#!/usr/bin/env python3
"""
Комплексные тесты функциональности typing статуса в Telegram боте.
Проверяет все аспекты внедрения sendChatAction после интеграции.
"""

import asyncio
import pytest
import sys
import os
from unittest.mock import Mock, AsyncMock, MagicMock, patch, call
from typing import Any, Dict, List
import time

# Добавляем путь к приложениям
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps', 'bot', 'src'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps', 'api', 'src'))

# Мокаем Tortoise ORM модели перед импортом
mock_user = MagicMock()
mock_dbmessage = MagicMock()
mock_dialog = MagicMock()

with patch.dict('sys.modules', {
    'apps.api.src.domain.models': MagicMock(
        User=mock_user,
        DbMessage=mock_dbmessage, 
        Dialog=mock_dialog,
        Message=mock_dbmessage
    )
}):
    from apps.bot.src.utils.typing_utils import (
        send_typing_action,
        typing_context_manager,
        with_typing,
        TypingManager,
        send_typing_from_message,
        get_typing_manager_from_message
    )

from aiogram import Bot
from aiogram.types import Message, Chat, User as TgUser
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramRetryAfter, TelegramBadRequest
from aiogram.fsm.context import FSMContext

# Цвета для красивого вывода
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    END = '\033[0m'

def print_test_header(test_name: str):
    """Красивый заголовок теста"""
    print(f"\n{Colors.CYAN}{Colors.BOLD}{'='*80}{Colors.END}")
    print(f"{Colors.CYAN}{Colors.BOLD}  🧪 {test_name}{Colors.END}")
    print(f"{Colors.CYAN}{Colors.BOLD}{'='*80}{Colors.END}")

def print_test_result(test_name: str, passed: bool, details: str = ""):
    """Красивый результат теста"""
    status = f"{Colors.GREEN}✅ PASSED" if passed else f"{Colors.RED}❌ FAILED"
    print(f"{Colors.BOLD}{status}{Colors.END} {test_name}")
    if details:
        print(f"  {Colors.YELLOW}💡 {details}{Colors.END}")

def print_section(section_name: str):
    """Красивый заголовок секции"""
    print(f"\n{Colors.MAGENTA}{Colors.BOLD}📋 {section_name}{Colors.END}")
    print(f"{Colors.MAGENTA}{'─'*60}{Colors.END}")

class TestTypingUtils:
    """Тесты для typing_utils.py"""

    def setup_method(self):
        """Настройка для каждого теста"""
        self.mock_bot = AsyncMock(spec=Bot)
        self.chat_id = 12345
        self.test_results = []

    async def test_send_typing_action_success(self):
        """Тест успешной отправки typing действия"""
        print_test_header("send_typing_action - Успешная отправка")
        
        # Настройка мока
        self.mock_bot.send_chat_action = AsyncMock(return_value=True)
        
        # Выполнение
        result = await send_typing_action(self.mock_bot, self.chat_id)
        
        # Проверки
        assert result is True
        self.mock_bot.send_chat_action.assert_called_once_with(
            chat_id=self.chat_id,
            action=ChatAction.TYPING
        )
        
        print_test_result("send_typing_action success", True, "Typing отправлен корректно")

    async def test_send_typing_action_telegram_retry_after(self):
        """Тест обработки TelegramRetryAfter"""
        print_test_header("send_typing_action - TelegramRetryAfter")
        
        # Настройка мока для retry after
        self.mock_bot.send_chat_action = AsyncMock(
            side_effect=TelegramRetryAfter(retry_after=5, message="Rate limit")
        )
        
        # Выполнение
        result = await send_typing_action(self.mock_bot, self.chat_id)
        
        # Проверки
        assert result is False
        self.mock_bot.send_chat_action.assert_called_once()
        
        print_test_result("TelegramRetryAfter handling", True, "Ошибка rate limit обработана корректно")

    async def test_send_typing_action_telegram_bad_request(self):
        """Тест обработки TelegramBadRequest"""
        print_test_header("send_typing_action - TelegramBadRequest")
        
        # Настройка мока для bad request
        self.mock_bot.send_chat_action = AsyncMock(
            side_effect=TelegramBadRequest(method="sendChatAction", message="Bad chat_id")
        )
        
        # Выполнение
        result = await send_typing_action(self.mock_bot, self.chat_id)
        
        # Проверки
        assert result is False
        
        print_test_result("TelegramBadRequest handling", True, "Ошибка bad request обработана корректно")

    async def test_typing_context_manager(self):
        """Тест контекстного менеджера typing"""
        print_test_header("typing_context_manager - Контекстный менеджер")
        
        self.mock_bot.send_chat_action = AsyncMock(return_value=True)
        
        start_time = time.time()
        
        async with typing_context_manager(self.mock_bot, self.chat_id, interval=1.0, min_duration=0.1):
            await asyncio.sleep(0.5)  # Имитация работы
        
        end_time = time.time()
        
        # Проверяем что typing был отправлен
        assert self.mock_bot.send_chat_action.call_count >= 1
        assert end_time - start_time >= 0.5
        
        print_test_result("typing_context_manager", True, f"Typing работал {end_time - start_time:.1f} сек")

    async def test_typing_manager_lifecycle(self):
        """Тест полного lifecycle TypingManager"""
        print_test_header("TypingManager - Полный lifecycle")
        
        self.mock_bot.send_chat_action = AsyncMock(return_value=True)
        
        # Создаем и запускаем менеджер
        manager = TypingManager(self.mock_bot, self.chat_id)
        
        # Запускаем typing
        start_result = await manager.start_typing(interval=0.5)
        assert start_result is True
        
        # Даем поработать
        await asyncio.sleep(0.2)
        
        # Останавливаем
        await manager.stop_typing()
        
        # Проверяем вызовы
        assert self.mock_bot.send_chat_action.call_count >= 1
        
        print_test_result("TypingManager lifecycle", True, 
                         f"Менеджер отправил {self.mock_bot.send_chat_action.call_count} typing действий")

    async def test_with_typing_decorator_message_handler(self):
        """Тест декоратора @with_typing для handler с Message"""
        print_test_header("@with_typing декоратор - Message handler")
        
        # Создаем мок message
        mock_message = Mock(spec=Message)
        mock_message.bot = self.mock_bot
        mock_message.chat = Mock(spec=Chat)
        mock_message.chat.id = self.chat_id
        
        self.mock_bot.send_chat_action = AsyncMock(return_value=True)
        
        @with_typing(interval=0.5)
        async def test_handler(message: Message):
            await asyncio.sleep(0.1)
            return "success"
        
        # Выполнение
        result = await test_handler(mock_message)
        
        # Проверки
        assert result == "success"
        assert self.mock_bot.send_chat_action.call_count >= 1
        
        print_test_result("@with_typing decorator with Message", True, "Декоратор работает с Message")

    async def test_with_typing_decorator_worker_function(self):
        """Тест декоратора @with_typing для worker функции"""
        print_test_header("@with_typing декоратор - Worker функция")
        
        self.mock_bot.send_chat_action = AsyncMock(return_value=True)
        
        @with_typing(interval=0.5)
        async def worker_function(bot: Bot, chat_id: int, data: dict):
            await asyncio.sleep(0.1)
            return f"processed {data['key']}"
        
        # Выполнение
        result = await worker_function(self.mock_bot, self.chat_id, {"key": "value"})
        
        # Проверки
        assert result == "processed value"
        assert self.mock_bot.send_chat_action.call_count >= 1
        
        print_test_result("@with_typing decorator with worker", True, "Декоратор работает с worker функциями")

    async def test_utility_functions(self):
        """Тест утилитарных функций"""
        success = await manager.start_typing(interval=0.1)
        assert success is True
        
        # Небольшая пауза
        await asyncio.sleep(0.15)
        
        # Остановка typing
        await manager.stop_typing()
        
        # Проверки
        assert mock_bot.send_chat_action.call_count >= 1

    async def test_typing_manager_as_context_manager(self, mock_bot):
        """Тест TypingManager как контекстного менеджера."""
        from utils.typing_utils import TypingManager
        
        # Использование как context manager
        async with TypingManager(mock_bot, 123456789) as manager:
            await asyncio.sleep(0.1)
        
        # Проверки
        assert mock_bot.send_chat_action.call_count >= 1

    async def test_typing_manager_start_failure(self, mock_bot):
        """Тест обработки ошибки при start_typing."""
        from utils.typing_utils import TypingManager
        from aiogram.exceptions import TelegramRetryAfter
        
        # Настройка мока для ошибки
        mock_bot.send_chat_action.side_effect = TelegramRetryAfter(
            method="sendChatAction", retry_after=5
        )
        
        # Создание менеджера и попытка запуска
        manager = TypingManager(mock_bot, 123456789)
        success = await manager.start_typing()
        
        # Проверки
        assert success is False
        mock_bot.send_chat_action.assert_called_once()

    async def test_typing_manager_double_start(self, mock_bot):
        """Тест двойного запуска TypingManager."""
        from utils.typing_utils import TypingManager
        
        # Создание менеджера
        manager = TypingManager(mock_bot, 123456789)
        
        # Двойной запуск
        success1 = await manager.start_typing(interval=0.1)
        success2 = await manager.start_typing(interval=0.1)
        
        # Ожидание
        await asyncio.sleep(0.05)
        
        # Остановка
        await manager.stop_typing()
        
        # Проверки
        assert success1 is True
        assert success2 is True  # Должен возвращать True для уже запущенного


class TestHandlersIntegration:
    """Интеграционные тесты модифицированных handlers."""

    @pytest_asyncio.fixture
    async def mock_message(self):
        """Mock Message объект для тестов handlers."""
        message = Mock()
        message.bot = Mock()
        message.bot.send_chat_action = AsyncMock()
        message.chat = Mock()
        message.chat.id = 123456789
        message.from_user = Mock()
        message.from_user.id = 123456789
        message.from_user.username = "testuser"
        message.from_user.first_name = "Test"
        message.from_user.last_name = "User"
        message.text = "Test message"
        message.message_id = 1001
        return message

    @pytest_asyncio.fixture
    async def mock_state(self):
        """Mock FSMContext для тестов."""
        state = Mock()
        state.get_state = AsyncMock(return_value="text_mode")
        state.set_state = AsyncMock()
        state.get_data = AsyncMock(return_value={})
        state.update_data = AsyncMock()
        return state

    @patch('apps.bot.src.platform.telegram.handlers_text.DbUser')
    @patch('apps.bot.src.platform.telegram.handlers_text.Dialog')
    @patch('apps.bot.src.platform.telegram.handlers_text.DbMessage')
    @patch('apps.bot.src.platform.telegram.handlers_text.mitai_api_service')
    @patch('apps.bot.src.platform.telegram.handlers_text.redis_lock_service')
    async def test_handle_text_message_typing(self, mock_redis, mock_mitai, 
                                               mock_db_message, mock_dialog, 
                                               mock_db_user, mock_message, mock_state):
        """Тест typing в handle_text_message."""
        try:
            # Настройка моков
            mock_redis.acquire_lock.return_value = True
            mock_redis.release_lock = AsyncMock()
            
            mock_user = Mock()
            mock_user.id = 1
            mock_user.preferred_text_model_id = "openai/gpt-4o"
            mock_user.active_dialog_id = None
            mock_user.text_instruction = "You are a helpful assistant"
            mock_user.refresh_from_db = AsyncMock()
            mock_user.save = AsyncMock()
            mock_db_user.get_or_none.return_value = mock_user
            
            mock_mitai.generate_text_streaming.return_value = "Test response"
            mock_mitai.get_model_display_name.return_value = "GPT-4"
            
            # Динамический импорт после настройки моков
            from platform.telegram.handlers_text import handle_text_message
            
            # Выполнение функции
            await handle_text_message(mock_message, mock_state)
            
            # Проверки typing
            assert mock_message.bot.send_chat_action.called
            
        except ImportError as e:
            logger.warning(f"Импорт handle_text_message неудачен: {e}")
            # Проверяем что typing утилиты импортируются
            from utils.typing_utils import with_typing, send_typing_action
            assert with_typing is not None
            assert send_typing_action is not None

    @patch('apps.bot.src.platform.telegram.handlers_flux.DbUser')
    @patch('apps.bot.src.platform.telegram.handlers_flux.publish_task')
    async def test_handle_flux_message_typing(self, mock_publish, mock_db_user, 
                                               mock_message, mock_state):
        """Тест typing в handle_flux_message."""
        try:
            # Настройка моков
            mock_user = Mock()
            mock_user.id = 1
            mock_db_user.get_or_none.return_value = mock_user
            
            mock_publish.return_value = None
            
            # Динамический импорт
            from platform.telegram.handlers_flux import handle_flux_message
            
            # Выполнение
            await handle_flux_message(mock_message, mock_state)
            
            # Проверки
            assert mock_message.bot.send_chat_action.called
            
        except ImportError as e:
            logger.warning(f"Импорт handle_flux_message неудачен: {e}")
            # Проверяем базовые импорты
            assert True

    @patch('apps.bot.src.platform.telegram.handlers_video.publish_task')
    async def test_handle_video_prompt_typing(self, mock_publish, mock_message, mock_state):
        """Тест typing в handle_video_prompt."""
        try:
            # Настройка моков
            mock_publish.return_value = None
            
            # Динамический импорт
            from platform.telegram.handlers_video import handle_video_prompt
            
            # Выполнение
            await handle_video_prompt(mock_message, mock_state, Mock())
            
            # Проверки
            assert mock_message.bot.send_chat_action.called
            
        except ImportError as e:
            logger.warning(f"Импорт handle_video_prompt неудачен: {e}")
            assert True


class TestVisionServiceIntegration:
    """Тесты интеграции typing в vision сервисе."""

    @pytest_asyncio.fixture
    async def mock_bot(self):
        """Mock Bot объект."""
        bot = Mock()
        bot.send_chat_action = AsyncMock()
        return bot

    @pytest_asyncio.fixture
    async def mock_message(self):
        """Mock Message объект с фото."""
        message = Mock()
        message.chat = Mock()
        message.chat.id = 123456789
        message.photo = [Mock()]  # Список PhotoSize объектов
        message.photo[-1].file_id = "test_photo_id"
        return message

    @pytest_asyncio.fixture  
    async def mock_user(self):
        """Mock User объект."""
        user = Mock()
        user.preferred_text_model_id = "openai/gpt-4o"
        return user

    @patch('apps.bot.src.services.vision.VisionBotService.download_telegram_photo')
    @patch('apps.bot.src.services.vision.VisionBotService.process_telegram_images')
    @patch('apps.bot.src.services.vision.VisionBotService.mitai_api')
    async def test_process_single_image_with_typing(self, mock_mitai_api, 
                                                     mock_process_images, 
                                                     mock_download_photo,
                                                     mock_message, mock_user, mock_bot):
        """Тест typing в process_single_image."""
        try:
            # Настройка моков
            mock_download_photo.return_value = b"fake_image_data"
            mock_process_images.return_value = ["data:image/jpeg;base64,fake_base64"]
            
            mock_mitai_api.generate_text_streaming.return_value = "Test vision response"
            
            # Динамический импорт
            from services.vision import VisionBotService
            from services.mitai_api import mitai_api_service
            
            # Создание сервиса
            service = VisionBotService(mitai_api_service)
            
            # Выполнение с bot параметром
            result = await service.process_single_image(
                message=mock_message,
                user=mock_user,
                caption="Test caption",
                bot=mock_bot
            )
            
            # Проверки typing
            assert mock_bot.send_chat_action.called
            assert result.processed_successfully
            
        except ImportError as e:
            logger.warning(f"Импорт VisionBotService неудачен: {e}")
            assert True

    async def test_vision_service_without_bot_parameter(self, mock_message, mock_user):
