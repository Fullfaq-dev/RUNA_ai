"""Тесты для системы flood control."""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from aiogram.types import Message, Chat, User as TelegramUser, PhotoSize
from aiogram.exceptions import TelegramRetryAfter

from src.utils.rate_limiter import TelegramRateLimiter, RateLimitSettings
from src.utils.message_utils import (
    safe_edit_message_with_rate_limit,
    safe_send_message_with_rate_limit,
    safe_edit_or_send_message_with_rate_limit
)
from src.services.vision import VisionBotService, VisionResponse

# Мокаем модель User для тестов
class MockUser:
    def __init__(self):
        self.id = 1
        self.tg_id = 67890
        self.preferred_text_model_id = "openai/gpt-4o"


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
    return message


@pytest.fixture
def mock_user():
    """Создает мок объект пользователя."""
    user = MockUser()
    return user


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
        mock_message.edit_text.side_effect = TelegramRetryAfter("retry_after", retry_after=2)
        
        result = await safe_edit_message_with_rate_limit(
            mock_message, text, max_retries=1
        )
        
        assert result is False
        assert mock_message.edit_text.call_count == 2  # Первоначальная попытка + 1 retry
    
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
    async def test_safe_edit_or_send_fallback(self, mock_message):
        """Тест fallback с отправки на редактирование."""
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


class TestVisionServiceFloodControl:
    """Тесты для flood control в VisionService."""
    
    @pytest.fixture
    def vision_service(self):
        """Создает мок vision service."""
        mitai_api = MagicMock()
        vision_service = VisionBotService(mitai_api)
        vision_service.vision_service = MagicMock()
        return vision_service
    
    @pytest.mark.asyncio
    async def test_process_single_image_flood_control(self, vision_service, mock_message, mock_user):
        """Тест обработки flood control в process_single_image."""
        # Мокаем фото
        photo_size = MagicMock(spec=PhotoSize)
        photo_size.file_id = "test_file_id"
        mock_message.photo = [photo_size]
        
        # Мокаем методы vision service
        vision_service.download_telegram_photo = AsyncMock(return_value=b"image_data")
        vision_service.process_telegram_images = AsyncMock(return_value=["data:image/jpeg;base64,test"])
        
        # Мокаем flood control ошибку в API
        vision_service.mitai_api.generate_text_streaming.side_effect = TelegramRetryAfter(
            "retry_after", retry_after=5
        )
        
        result = await vision_service.process_single_image(mock_message, mock_user, "Test caption")
        
        assert isinstance(result, VisionResponse)
        assert result.is_flood_control_error is True
        assert result.retry_after == 5
        assert "Ограничение скорости API" in result.text_response
    
    @pytest.mark.asyncio 
    async def test_safe_api_call_with_retries(self, vision_service):
        """Тест безопасного вызова API с retry логикой."""
        chat_id = 12345
        
        # Мокаем API функцию, которая сначала падает, потом работает
        api_func = AsyncMock()
        api_func.side_effect = [
            TelegramRetryAfter("retry_after", retry_after=1),
            "Success response"
        ]
        
        result = await vision_service._safe_api_call_with_flood_control(
            api_func, chat_id, test_param="test_value", max_retries=2, base_delay=0.1
        )
        
        assert result == "Success response"
        assert api_func.call_count == 2
    
    def test_create_flood_control_response(self, vision_service):
        """Тест создания ответа для flood control ошибки."""
        retry_after = 30
        images_count = 3
        
        response = vision_service._create_flood_control_response(retry_after, images_count)
        
        assert isinstance(response, VisionResponse)
        assert response.is_flood_control_error is True
        assert response.retry_after == retry_after
        assert response.images_count == images_count
        assert response.processed_successfully is False
        assert str(retry_after) in response.text_response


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


if __name__ == "__main__":
    pytest.main([__file__, "-v"])