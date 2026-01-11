"""
Комплексные тесты для typing функциональности в Telegram боте.

Тестирует все компоненты typing utilities и их интеграцию с handlers.
"""

import asyncio
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch, call
from typing import List
import sys
import os

# Добавляем путь к проекту для импортов
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps', 'bot', 'src'))

# Импорты typing utilities
from apps.bot.src.utils.typing_utils import (
    send_typing_action,
    with_typing,
    typing_context_manager,
    TypingManager,
    send_typing_from_message,
    get_typing_manager_from_message
)

# Импорты для тестирования интеграции
from aiogram import Bot
from aiogram.types import Message, Chat, User as TgUser
from aiogram.exceptions import TelegramRetryAfter, TelegramBadRequest


class TestTypingUtilities:
    """Тесты для базовых typing utilities."""
    
    @pytest_asyncio.async_
    async def test_send_typing_action_success(self):
        """Тест успешной отправки typing действия."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        chat_id = 12345
        
        # Act
        result = await send_typing_action(mock_bot, chat_id)
        
        # Assert
        assert result is True
        mock_bot.send_chat_action.assert_called_once_with(
            chat_id=chat_id,
            action="typing"
        )
    
    @pytest_asyncio.async_
    async def test_send_typing_action_retry_after(self):
        """Тест обработки TelegramRetryAfter ошибки."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_bot.send_chat_action.side_effect = TelegramRetryAfter(5, "retry after 5s")
        chat_id = 12345
        
        # Act
        result = await send_typing_action(mock_bot, chat_id)
        
        # Assert
        assert result is False
        mock_bot.send_chat_action.assert_called_once()
    
    @pytest_asyncio.async_
    async def test_send_typing_action_bad_request(self):
        """Тест обработки TelegramBadRequest ошибки."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_bot.send_chat_action.side_effect = TelegramBadRequest("Bad Request")
        chat_id = 12345
        
        # Act
        result = await send_typing_action(mock_bot, chat_id)
        
        # Assert
        assert result is False
        mock_bot.send_chat_action.assert_called_once()
    
    @pytest_asyncio.async_
    async def test_send_typing_action_generic_error(self):
        """Тест обработки общих исключений."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_bot.send_chat_action.side_effect = Exception("Network error")
        chat_id = 12345
        
        # Act
        result = await send_typing_action(mock_bot, chat_id)
        
        # Assert
        assert result is False
        mock_bot.send_chat_action.assert_called_once()


class TestTypingContextManager:
    """Тесты для typing_context_manager."""
    
    @pytest_asyncio.async_
    async def test_typing_context_manager_basic(self):
        """Тест базового функционала контекстного менеджера."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        chat_id = 12345
        
        # Act
        async with typing_context_manager(mock_bot, chat_id, interval=0.1):
            await asyncio.sleep(0.2)  # Симулируем работу
        
        # Assert
        # Проверяем, что typing отправлялся несколько раз
        assert mock_bot.send_chat_action.call_count >= 2
        
        # Все вызовы должны быть с правильными параметрами
        for call_args in mock_bot.send_chat_action.call_args_list:
            assert call_args[1]['chat_id'] == chat_id
            assert call_args[1]['action'] == "typing"
    
    @pytest_asyncio.async_
    async def test_typing_context_manager_exception_in_context(self):
        """Тест корректного завершения typing при исключении в контексте."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        chat_id = 12345
        
        # Act & Assert
        with pytest.raises(ValueError):
            async with typing_context_manager(mock_bot, chat_id, interval=0.1):
                await asyncio.sleep(0.15)
                raise ValueError("test error")
        
        # Проверяем, что typing отправлялся
        assert mock_bot.send_chat_action.call_count >= 1


class TestWithTypingDecorator:
    """Тесты для декоратора @with_typing()."""
    
    @pytest_asyncio.async_
    async def test_with_typing_message_handler(self):
        """Тест декоратора с Message handler."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_chat = MagicMock(spec=Chat)
        mock_chat.id = 12345
        mock_message = MagicMock(spec=Message)
        mock_message.bot = mock_bot
        mock_message.chat = mock_chat
        
        call_log = []
        
        @with_typing(interval=0.1)
        async def test_handler(message: Message):
            call_log.append("handler_called")
            await asyncio.sleep(0.15)  # Симулируем работу
            return "success"
        
        # Act
        result = await test_handler(mock_message)
        
        # Assert
        assert result == "success"
        assert "handler_called" in call_log
        assert mock_bot.send_chat_action.call_count >= 1
    
    @pytest_asyncio.async_
    async def test_with_typing_bot_chat_id_args(self):
        """Тест декоратора с bot и chat_id в аргументах."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        chat_id = 12345
        
        call_log = []
        
        @with_typing(interval=0.1)
        async def test_worker(bot: Bot, chat_id: int, data: dict):
            call_log.append("worker_called")
            assert data["test"] == "value"
            await asyncio.sleep(0.15)
            return "worker_success"
        
        # Act
        result = await test_worker(mock_bot, chat_id, {"test": "value"})
        
        # Assert
        assert result == "worker_success"
        assert "worker_called" in call_log
        assert mock_bot.send_chat_action.call_count >= 1
    
    @pytest_asyncio.async_
    async def test_with_typing_bot_kwargs(self):
        """Тест декоратора с bot и chat_id в kwargs."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        chat_id = 12345
        
        call_log = []
        
        @with_typing(interval=0.1)
        async def test_service_method(bot=None, chat_id=None):
            call_log.append("service_called")
            await asyncio.sleep(0.1)
            return "service_success"
        
        # Act
        result = await test_service_method(bot=mock_bot, chat_id=chat_id)
        
        # Assert
        assert result == "service_success"
        assert "service_called" in call_log
        assert mock_bot.send_chat_action.call_count >= 1
    
    @pytest_asyncio.async_
    async def test_with_typing_no_bot_or_chat_id(self):
        """Тест декоратора когда не могу определить bot или chat_id."""
        # Arrange
        call_log = []
        
        @with_typing()
        async def test_function(some_arg: str):
            call_log.append("function_called")
            return f"result_{some_arg}"
        
        # Act
        result = await test_function("test")
        
        # Assert
        assert result == "result_test"
        assert "function_called" in call_log
        # Не должно быть вызовов send_chat_action


class TestTypingManager:
    """Тесты для TypingManager класса."""
    
    @pytest_asyncio.async_
    async def test_typing_manager_lifecycle(self):
        """Тест полного жизненного цикла TypingManager."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        chat_id = 12345
        manager = TypingManager(mock_bot, chat_id)
        
        # Act
        start_result = await manager.start_typing(interval=0.1)
        await asyncio.sleep(0.25)  # Даем время для нескольких вызовов
        await manager.stop_typing()
        
        # Assert
        assert start_result is True
        # Проверяем, что typing отправлялся несколько раз
        assert mock_bot.send_chat_action.call_count >= 2
    
    @pytest_asyncio.async_
    async def test_typing_manager_context_manager(self):
        """Тест TypingManager как async context manager."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        chat_id = 12345
        manager = TypingManager(mock_bot, chat_id)
        
        # Act
        async with manager:
            await asyncio.sleep(0.15)
        
        # Assert
        assert mock_bot.send_chat_action.call_count >= 1
    
    @pytest_asyncio.async_
    async def test_typing_manager_start_failure(self):
        """Тест TypingManager при ошибке первого typing."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_bot.send_chat_action.side_effect = TelegramBadRequest("Failed")
        chat_id = 12345
        manager = TypingManager(mock_bot, chat_id)
        
        # Act
        start_result = await manager.start_typing()
        
        # Assert
        assert start_result is False
        mock_bot.send_chat_action.assert_called_once()
    
    @pytest_asyncio.async_
    async def test_typing_manager_double_start(self):
        """Тест повторного запуска TypingManager."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        chat_id = 12345
        manager = TypingManager(mock_bot, chat_id)
        
        # Act
        result1 = await manager.start_typing(interval=0.1)
        await asyncio.sleep(0.1)
        result2 = await manager.start_typing(interval=0.1)  # Повторный запуск
        await manager.stop_typing()
        
        # Assert
        assert result1 is True
        assert result2 is True  # Должен вернуть True для уже запущенного


class TestUtilityFunctions:
    """Тесты для вспомогательных функций."""
    
    @pytest_asyncio.async_
    async def test_send_typing_from_message(self):
        """Тест отправки typing из Message объекта."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_chat = MagicMock(spec=Chat)
        mock_chat.id = 12345
        mock_message = MagicMock(spec=Message)
        mock_message.bot = mock_bot
        mock_message.chat = mock_chat
        
        # Act
        result = await send_typing_from_message(mock_message)
        
        # Assert
        assert result is True
        mock_bot.send_chat_action.assert_called_once_with(
            chat_id=12345,
            action="typing"
        )
    
    def test_get_typing_manager_from_message(self):
        """Тест создания TypingManager из Message объекта."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_chat = MagicMock(spec=Chat)
        mock_chat.id = 12345
        mock_message = MagicMock(spec=Message)
        mock_message.bot = mock_bot
        mock_message.chat = mock_chat
        
        # Act
        manager = get_typing_manager_from_message(mock_message)
        
        # Assert
        assert isinstance(manager, TypingManager)
        assert manager.bot == mock_bot
        assert manager.chat_id == 12345


class TestTypingIntegration:
    """Тесты интеграции typing с handlers."""
    
    @pytest_asyncio.async_
    @patch('apps.bot.src.utils.typing_utils.send_typing_action')
    async def test_handlers_use_typing_decorator(self, mock_send_typing):
        """Тест что handlers используют typing декораторы."""
        # Arrange
        mock_send_typing.return_value = True
        
        # Тестируем импорт handlers с typing декораторами
        try:
            from apps.bot.src.platform.telegram.handlers_text import handle_text_message
            from apps.bot.src.platform.telegram.handlers_flux import handle_flux_message
            from apps.bot.src.platform.telegram.handlers_video import handle_video_prompt
            
            # Проверяем, что функции имеют декораторы
            assert hasattr(handle_text_message, '__wrapped__')
            assert hasattr(handle_flux_message, '__wrapped__')
            assert hasattr(handle_video_prompt, '__wrapped__')
            
        except ImportError as e:
            pytest.fail(f"Не удалось импортировать handlers: {e}")
    
    @pytest_asyncio.async_
    async def test_vision_service_typing_integration(self):
        """Тест интеграции typing в vision сервисе."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_chat = MagicMock(spec=Chat)
        mock_chat.id = 12345
        mock_message = MagicMock(spec=Message)
        mock_message.bot = mock_bot
        mock_message.chat = mock_chat
        mock_message.photo = [MagicMock()]  # Mock photo
        
        # Имитируем user
        mock_user = MagicMock()
        mock_user.preferred_text_model_id = "openai/gpt-4o"
        
        # Тестируем что VisionBotService поддерживает bot параметр
        try:
            from apps.bot.src.services.vision import VisionBotService
            from apps.bot.src.services.mitai_api import mitai_api_service
            
            vision_service = VisionBotService(mitai_api_service)
            
            # Проверяем, что методы принимают bot параметр
            import inspect
            
            # process_single_image должен иметь bot параметр
            sig = inspect.signature(vision_service.process_single_image)
            assert 'bot' in sig.parameters
            
            # process_media_group должен иметь bot параметр
            sig = inspect.signature(vision_service.process_media_group)
            assert 'bot' in sig.parameters
            
            # process_image_document должен иметь bot параметр
            sig = inspect.signature(vision_service.process_image_document)
            assert 'bot' in sig.parameters
            
        except ImportError as e:
            pytest.fail(f"Не удалось импортировать VisionBotService: {e}")


class TestTypingWorkers:
    """Тесты typing в worker функциях."""
    
    @pytest_asyncio.async_
    @patch('apps.bot.src.utils.typing_utils.send_typing_action')
    async def test_flux_worker_typing(self, mock_send_typing):
        """Тест typing в flux polling worker."""
        mock_send_typing.return_value = True
        
        try:
            from apps.bot.src.workers.flux_polling import process_successful_prediction
            
            # Проверяем, что функция импортирует send_typing_action
            import inspect
            source = inspect.getsource(process_successful_prediction)
            assert 'send_typing_action' in source
            
        except ImportError as e:
            pytest.fail(f"Не удалось импортировать flux worker: {e}")
    
    @pytest_asyncio.async_
    @patch('apps.bot.src.utils.typing_utils.send_typing_action')
    async def test_veo_worker_typing(self, mock_send_typing):
        """Тест typing в veo polling worker."""
        mock_send_typing.return_value = True
        
        try:
            from apps.bot.src.workers.veo_poller import send_video_to_user, notify_user_of_failure
            
            # Проверяем, что функции импортируют send_typing_action
            import inspect
            
            send_video_source = inspect.getsource(send_video_to_user)
            assert 'send_typing_action' in send_video_source
            
            notify_failure_source = inspect.getsource(notify_user_of_failure)
            assert 'send_typing_action' in notify_failure_source
            
        except ImportError as e:
            pytest.fail(f"Не удалось импортировать veo worker: {e}")


class TestTypingErrorHandling:
    """Тесты обработки ошибок в typing utilities."""
    
    @pytest_asyncio.async_
    async def test_typing_manager_with_flood_control(self):
        """Тест TypingManager с flood control ошибками."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        # Первый вызов успешен, второй - RetryAfter
        mock_bot.send_chat_action.side_effect = [
            None,  # Успешный первый вызов
            TelegramRetryAfter(5, "retry after 5s"),  # Flood control
            None,  # Успешный после ожидания
        ]
        chat_id = 12345
        manager = TypingManager(mock_bot, chat_id)
        
        # Act
        start_result = await manager.start_typing(interval=0.1)
        await asyncio.sleep(0.2)  # Даем время для вызова с ошибкой
        await manager.stop_typing()
        
        # Assert
        assert start_result is True
        assert mock_bot.send_chat_action.call_count >= 2
    
    @pytest_asyncio.async_
    async def test_typing_context_manager_with_bad_request(self):
        """Тест context manager с TelegramBadRequest."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_bot.send_chat_action.side_effect = TelegramBadRequest("Bad Request")
        chat_id = 12345
        
        # Act
        async with typing_context_manager(mock_bot, chat_id, interval=0.1):
            await asyncio.sleep(0.15)
        
        # Assert
        # Должен пытаться отправлять typing несмотря на ошибки
        assert mock_bot.send_chat_action.call_count >= 1


class TestTypingPerformance:
    """Тесты производительности typing utilities."""
    
    @pytest_asyncio.async_
    async def test_typing_manager_performance(self):
        """Тест производительности TypingManager."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        chat_id = 12345
        manager = TypingManager(mock_bot, chat_id)
        
        # Act & Measure
        import time
        start_time = time.time()
        
        await manager.start_typing(interval=0.1)
        await asyncio.sleep(0.5)  # 5 интервалов
        await manager.stop_typing()
        
        end_time = time.time()
        duration = end_time - start_time
        
        # Assert
        assert duration < 1.0  # Должен завершиться быстро
        # За 0.5s с интервалом 0.1s должно быть ~5 вызовов
        expected_calls = int(0.5 / 0.1) + 1  # +1 за первоначальный
        assert mock_bot.send_chat_action.call_count >= expected_calls - 1


class TestTypingCompatibility:
    """Тесты обратной совместимости."""
    
    def test_imports_available(self):
        """Тест что все typing utilities доступны для импорта."""
        try:
            from apps.bot.src.utils.typing_utils import (
                send_typing_action,
                with_typing,
                typing_context_manager,
                TypingManager,
                send_typing_from_message,
                get_typing_manager_from_message
            )
            
            # Проверяем типы
            assert callable(send_typing_action)
            assert callable(with_typing)
            assert callable(typing_context_manager)
            assert callable(send_typing_from_message)
            assert callable(get_typing_manager_from_message)
            assert TypingManager is not None
            
        except ImportError as e:
            pytest.fail(f"Ошибка импорта typing utilities: {e}")
    
    def test_handlers_import_typing_utils(self):
        """Тест что handlers импортируют typing utilities."""
        try:
            # Проверяем импорты в handlers_text.py
            with open('apps/bot/src/platform/telegram/handlers_text.py', 'r') as f:
                content = f.read()
                assert 'from ...utils.typing_utils import with_typing' in content
                assert '@with_typing()' in content
            
            # Проверяем импорты в handlers_flux.py
            with open('apps/bot/src/platform/telegram/handlers_flux.py', 'r') as f:
                content = f.read()
                assert 'from ...utils.typing_utils import with_typing' in content
                assert '@with_typing()' in content
            
            # Проверяем импорты в handlers_video.py
            with open('apps/bot/src/platform/telegram/handlers_video.py', 'r') as f:
                content = f.read()
                assert 'from apps.bot.src.utils.typing_utils import with_typing' in content
                assert '@with_typing()' in content
                
        except FileNotFoundError as e:
            pytest.fail(f"Файл не найден: {e}")
        except Exception as e:
            pytest.fail(f"Ошибка проверки импортов: {e}")


class TestMockTelegramAPI:
    """Mock tests для Telegram API взаимодействия."""
    
    @pytest_asyncio.async_
    async def test_mock_send_chat_action_success(self):
        """Mock тест успешного sendChatAction."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        expected_calls = []
        
        async def track_send_chat_action(**kwargs):
            expected_calls.append(kwargs)
            return True
        
        mock_bot.send_chat_action = track_send_chat_action
        
        # Act
        result = await send_typing_action(mock_bot, 12345)
        
        # Assert
        assert result is True
        assert len(expected_calls) == 1
        assert expected_calls[0]['chat_id'] == 12345
        assert expected_calls[0]['action'] == "typing"
    
    @pytest_asyncio.async_
    async def test_mock_telegram_retry_after(self):
        """Mock тест для обработки TelegramRetryAfter."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        
        async def mock_send_chat_action_retry(**kwargs):
            raise TelegramRetryAfter(30, "retry after 30s")
        
        mock_bot.send_chat_action = mock_send_chat_action_retry
        
        # Act
        result = await send_typing_action(mock_bot, 12345)
        
        # Assert
        assert result is False
    
    @pytest_asyncio.async_
    async def test_mock_telegram_api_graceful_degradation(self):
        """Тест graceful degradation при недоступности Telegram API."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_bot.send_chat_action.side_effect = Exception("Network timeout")
        
        # Act
        async with typing_context_manager(mock_bot, 12345, interval=0.1):
            await asyncio.sleep(0.15)
        
        # Assert - не должно падать с исключением
        # typing_context_manager должен gracefully handle ошибки
        pass


class TestTypingRealWorldScenarios:
    """Тесты реальных сценариев использования."""
    
    @pytest_asyncio.async_
    async def test_text_generation_scenario(self):
        """Симуляция реального сценария генерации текста."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        mock_chat = MagicMock()
        mock_chat.id = 12345
        mock_message = MagicMock()
        mock_message.bot = mock_bot
        mock_message.chat = mock_chat
        
        typing_calls = []
        
        async def track_typing(**kwargs):
            typing_calls.append(kwargs)
        
        mock_bot.send_chat_action = track_typing
        
        @with_typing(interval=0.1)
        async def simulate_text_generation(message):
            # Симулируем долгую генерацию
            await asyncio.sleep(0.3)
            return "Generated text response"
        
        # Act
        result = await simulate_text_generation(mock_message)
        
        # Assert
        assert result == "Generated text response"
        # Должно быть несколько typing вызовов
        assert len(typing_calls) >= 3
        # Все вызовы должны быть для правильного чата
        for call in typing_calls:
            assert call['chat_id'] == 12345
            assert call['action'] == "typing"
    
    @pytest_asyncio.async_
    async def test_vision_processing_scenario(self):
        """Симуляция обработки изображений с typing."""
        # Arrange
        mock_bot = AsyncMock(spec=Bot)
        chat_id = 12345
        
        typing_calls = []
        
        async def track_typing(**kwargs):
            typing_calls.append(kwargs)
        
        mock_bot.send_chat_action = track_typing
        
        # Act
        manager = TypingManager(mock_bot, chat_id)
        async with manager:
            # Симулируем обработку изображения
            await asyncio.sleep(0.25)
        
        # Assert
        assert len(typing_calls) >= 2
        for call in typing_calls:
            assert call['chat_id'] == chat_id
            assert call['action'] == "typing"


if __name__ == "__main__":
    """Запуск тестов напрямую."""
    
    async def run_tests():
        """Простой runner для тестов."""
        
        print("🧪 Запуск typing utilities тестов...")
        
        # Класс для тестирования
        test_classes = [
            TestTypingUtilities(),
            TestTypingContextManager(),
            TestWithTypingDecorator(),
            TestTypingManager(),
            TestUtilityFunctions(),
            TestTypingIntegration(),
            TestTypingWorkers(),
            TestTypingErrorHandling(),
            TestTypingPerformance(),
            TestTypingCompatibility(),
            TestMockTelegramAPI(),
            TestTypingRealWorldScenarios(),
        ]
        
        total_tests = 0
        passed_tests = 0
        failed_tests = []
        
        for test_class in test_classes:
            class_name = test_class.__class__.__name__
            print(f"\n📝 Тестирую {class_name}...")
            
            # Получаем все методы тестов
            test_methods = [method for method in dir(test_class) if method.startswith('test_')]
            
            for method_name in test_methods:
                total_tests += 1
                test_method = getattr(test_class, method_name)
                
                try:
                    if asyncio.iscoroutinefunction(test_method):
                        await test_method()
                    else:
                        test_method()
                    
                    print(f"  ✅ {method_name}")
                    passed_tests += 1
                
                except Exception as e:
                    print(f"  ❌ {method_name}: {e}")
                    failed_tests.append(f"{class_name}.{method_name}: {e}")
        
        print(f"\n📊 РЕЗУЛЬТАТЫ ТЕСТИРОВАНИЯ:")
        print(f"   Всего тестов: {total_tests}")
        print(f"   ✅ Успешно: {passed_tests}")
        print(f"   ❌ Неуспешно: {len(failed_tests)}")
        
        if failed_tests:
            print(f"\n❌ ПРОВАЛЕННЫЕ ТЕСТЫ:")
            for failure in failed_tests:
                print(f"   • {failure}")
        
        return len(failed_tests) == 0
    
    # Запуск тестов
    try:
        success = asyncio.run(run_tests())
        if success:
            print(f"\n🎉 Все тесты прошли успешно!")
        else:
            print(f"\n💥 Есть проваленные тесты!")
    except Exception as e:
        print(f"\n🚨 Критическая ошибка выполнения тестов: {e}")