"""Простые тесты для системы flood control без внешних зависимостей."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock
from aiogram.types import Message, Chat, User as TelegramUser
from aiogram.exceptions import TelegramRetryAfter, TelegramBadRequest

from src.utils.rate_limiter import TelegramRateLimiter, RateLimitSettings
from src.utils.message_utils import (
    safe_edit_message_with_rate_limit,
    safe_send_message_with_rate_limit,
    safe_edit_or_send_message_with_rate_limit
)


@pytest.fixture
def rate_limiter():
    """Создает тестовый rate limiter с короткими задержками."""
    settings = RateLimitSettings(
        edit_message_delay=0.1,
        send_message_delay=0.1,
        default_delay=0.1,
        max_flood_delay=10,
        backoff_multiplier=1.5,
        max_backoff_delay=2.0
    )
    return TelegramRateLimiter(settings)


@pytest.fixture
def mock_message():
    """Создает мок объект сообщения."""
    message = MagicMock(spec=Message)
    message.chat = MagicMock(spec=Chat)
    message.chat.id = 12345
    message.from_user = MagicMock(spec=TelegramUser)
    message.from_user.id = 67890
    message.edit_text = AsyncMock()
    message.answer = AsyncMock()
    message.bot = MagicMock()
    message.bot.delete_message = AsyncMock()
    return message


class TestTelegramRateLimiter:
    """Тесты для TelegramRateLimiter."""
    
    @pytest.mark.asyncio
    async def test_basic_rate_limiting(self, rate_limiter):
        """Тест базового rate limiting."""
        chat_id = 12345
        method = "EditMessageText"
        
        # Первый вызов должен пройти без задержки
        start_time = asyncio.get_event_loop().time()
        await rate_limiter.wait_if_needed(chat_id, method)
        first_call_time = asyncio.get_event_loop().time() - start_time
        assert first_call_time < 0.05  # Должно быть почти мгновенно
        
        # Второй вызов должен иметь задержку
        start_time = asyncio.get_event_loop().time()
        await rate_limiter.wait_if_needed(chat_id, method)
        second_call_time = asyncio.get_event_loop().time() - start_time
        assert second_call_time >= 0.09  # Должно быть примерно 0.1 секунды
    
    @pytest.mark.asyncio
    async def test_different_chats_independent(self, rate_limiter):
        """Тест независимости rate limiting для разных чатов."""
        chat1 = 12345
        chat2 = 54321
        method = "EditMessageText"
        
        # Первый чат делает вызов
        await rate_limiter.wait_if_needed(chat1, method)
        
        # Второй чат не должен ждать
        start_time = asyncio.get_event_loop().time()
        await rate_limiter.wait_if_needed(chat2, method)
        call_time = asyncio.get_event_loop().time() - start_time
        assert call_time < 0.05  # Должно быть почти мгновенно
    
    @pytest.mark.asyncio
    async def test_different_methods_independent(self, rate_limiter):
        """Тест независимости rate limiting для разных методов."""
        chat_id = 12345
        edit_method = "EditMessageText"
        send_method = "SendMessage"
        
        # Первый метод делает вызов
        await rate_limiter.wait_if_needed(chat_id, edit_method)
        
        # Второй метод не должен ждать
        start_time = asyncio.get_event_loop().time()
        await rate_limiter.wait_if_needed(chat_id, send_method)
        call_time = asyncio.get_event_loop().time() - start_time
        assert call_time < 0.05  # Должно быть почти мгновенно
    
    @pytest.mark.asyncio
    async def test_flood_error_handling(self, rate_limiter):
        """Тест обработки flood control ошибок."""
        chat_id = 12345
        method = "EditMessageText"
        
        # Отмечаем flood control ошибку
        rate_limiter.mark_flood_error(chat_id, method, 5)
        
        # Проверяем, что увеличился счетчик ошибок
        stats = rate_limiter.get_stats(chat_id)
        assert stats['flood_errors'][method] == 1
        
        # Сбрасываем ошибки
        rate_limiter.reset_flood_errors(chat_id, method)
        stats = rate_limiter.get_stats(chat_id)
        assert stats['flood_errors'][method] == 0
    
    def test_get_stats(self, rate_limiter):
        """Тест получения статистики."""
        chat_id = 12345
        
        # Получаем общую статистику
        general_stats = rate_limiter.get_stats()
        assert 'total_chats_tracked' in general_stats
        assert 'total_flood_errors' in general_stats
        assert 'settings' in general_stats
        
        # Получаем статистику для конкретного чата
        chat_stats = rate_limiter.get_stats(chat_id)
        assert 'chat_id' in chat_stats
        assert 'last_calls' in chat_stats
        assert 'flood_errors' in chat_stats


class TestSafeMessageFunctions:
    """Тесты для функций безопасного редактирования сообщений."""
    
    @pytest.mark.asyncio
    async def test_safe_edit_message_success(self, mock_message):
        """Тест успешного редактирования сообщения."""
        text = "Тестовое сообщение"
        
        result = await safe_edit_message_with_rate_limit(
            mock_message, text, max_retries=1
        )
        
        assert result is True
        mock_message.edit_text.assert_called_once_with(text, parse_mode=None, reply_markup=None)
    
    @pytest.mark.asyncio
    async def test_safe_edit_message_flood_control(self, mock_message):
        """Тест редактирования сообщения с flood control ошибкой."""
        text = "Тестовое сообщение"
        
        # Мокаем flood control ошибку
        flood_error = TelegramRetryAfter(method="EditMessageText", message="Too many requests", retry_after=1)
        mock_message.edit_text.side_effect = flood_error
        
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            result = await safe_edit_message_with_rate_limit(
                mock_message, text, max_retries=1
            )
            
            assert result is False
            assert mock_message.edit_text.call_count == 2  # Первоначальная попытка + 1 retry
            mock_sleep.assert_called()  # Проверяем, что была задержка
    
    @pytest.mark.asyncio
    async def test_safe_edit_message_bad_request_fallback(self, mock_message):
        """Тест fallback на отправку при TelegramBadRequest."""
        text = "Тестовое сообщение"
        
        # Мокаем неудачное редактирование (например, старое сообщение)
        bad_request_error = TelegramBadRequest(method="EditMessageText", message="Message can't be edited")
        mock_message.edit_text.side_effect = bad_request_error
        mock_message.answer.return_value = mock_message
        
        result = await safe_edit_message_with_rate_limit(
            mock_message, text, max_retries=1
        )
        
        assert result is True
        mock_message.edit_text.assert_called()
        mock_message.answer.assert_called()
    
    @pytest.mark.asyncio
    async def test_safe_send_message_success(self, mock_message):
        """Тест успешной отправки сообщения."""
        text = "Тестовое сообщение"
        mock_message.answer.return_value = mock_message
        
        result = await safe_send_message_with_rate_limit(
            mock_message, text, max_retries=1
        )
        
        assert result is mock_message
        mock_message.answer.assert_called_once_with(text, parse_mode=None, reply_markup=None)
    
    @pytest.mark.asyncio
    async def test_safe_send_message_flood_control(self, mock_message):
        """Тест отправки сообщения с flood control ошибкой."""
        text = "Тестовое сообщение"
        
        # Мокаем flood control ошибку
        flood_error = TelegramRetryAfter(method="SendMessage", message="Too many requests", retry_after=1)
        mock_message.answer.side_effect = flood_error
        
        with patch('asyncio.sleep', new_callable=AsyncMock) as mock_sleep:
            result = await safe_send_message_with_rate_limit(
                mock_message, text, max_retries=1
            )
            
            assert result is None
            assert mock_message.answer.call_count == 2  # Первоначальная попытка + 1 retry
            mock_sleep.assert_called()  # Проверяем, что была задержка
    
    @pytest.mark.asyncio
    async def test_safe_edit_or_send_fallback(self, mock_message):
        """Тест fallback с редактирования на отправку."""
        text = "Тестовое сообщение"
        
        # Мокаем неудачное редактирование
        mock_message.edit_text.side_effect = Exception("Edit failed")
        mock_message.answer.return_value = mock_message
        
        result = await safe_edit_or_send_message_with_rate_limit(
            mock_message, text, max_retries=1
        )
        
        assert result is True
        mock_message.edit_text.assert_called()
        mock_message.answer.assert_called()


class TestMediaGroupFloodControl:
    """Тесты для обработки медиа-групп с flood control."""
    
    @pytest.mark.asyncio
    async def test_media_group_processing_with_delays(self, rate_limiter):
        """Тест обработки медиа-группы с задержками между сообщениями."""
        chat_id = 12345
        
        # Симулируем обработку группы из 5 изображений
        total_time = 0
        for i in range(5):
            start_time = asyncio.get_event_loop().time()
            await rate_limiter.wait_if_needed(chat_id, "EditMessageText")
            call_time = asyncio.get_event_loop().time() - start_time
            total_time += call_time
            print(f"Изображение {i+1}: задержка {call_time:.3f}s")
        
        print(f"Общее время обработки группы: {total_time:.3f}s")
        
        # Группа из 5 изображений должна обрабатываться с контролируемыми задержками
        assert total_time >= 0.4  # Минимум 4 * 0.1s задержки между вызовами
        assert total_time < 2.0   # Но не слишком много
    
    @pytest.mark.asyncio
    async def test_exponential_backoff(self, rate_limiter):
        """Тест экспоненциального backoff при повторных ошибках."""
        chat_id = 12345
        method = "EditMessageText"
        
        # Симулируем несколько flood control ошибок подряд
        rate_limiter.mark_flood_error(chat_id, method, 2)
        rate_limiter.mark_flood_error(chat_id, method, 4)
        rate_limiter.mark_flood_error(chat_id, method, 8)
        
        stats = rate_limiter.get_stats(chat_id)
        assert stats['flood_errors'][method] == 3
        
        # После успешного вызова ошибки должны сброситься
        rate_limiter.reset_flood_errors(chat_id, method)
        stats = rate_limiter.get_stats(chat_id)
        assert stats['flood_errors'][method] == 0
    
    def test_rate_limiter_settings_from_env(self):
        """Тест загрузки настроек из переменных окружения."""
        import os
        
        # Устанавливаем переменные окружения
        old_values = {}
        test_env = {
            'TELEGRAM_EDIT_MESSAGE_DELAY': '2.0',
            'TELEGRAM_SEND_MESSAGE_DELAY': '1.5',
            'TELEGRAM_DEFAULT_DELAY': '1.0',
            'TELEGRAM_MAX_FLOOD_DELAY': '600',
            'TELEGRAM_BACKOFF_MULTIPLIER': '3.0',
            'TELEGRAM_MAX_BACKOFF_DELAY': '120.0'
        }
        
        for key, value in test_env.items():
            old_values[key] = os.environ.get(key)
            os.environ[key] = value
        
        try:
            rate_limiter = TelegramRateLimiter()
            settings = rate_limiter.settings
            
            assert settings.edit_message_delay == 2.0
            assert settings.send_message_delay == 1.5
            assert settings.default_delay == 1.0
            assert settings.max_flood_delay == 600
            assert settings.backoff_multiplier == 3.0
            assert settings.max_backoff_delay == 120.0
            
        finally:
            # Восстанавливаем старые значения
            for key, value in old_values.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


# Добавляем patch импорт для тестов с mock
from unittest.mock import patch


if __name__ == "__main__":
    pytest.main([__file__, "-v"])