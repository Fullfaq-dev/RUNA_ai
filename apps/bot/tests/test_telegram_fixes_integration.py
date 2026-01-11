"""Интеграционные тесты для комплексной проверки решений проблем Telegram бота.

Этот модуль тестирует интеграцию между:
1. Системой разбиения длинных сообщений
2. Системой контроля flood control  
3. Обработкой медиа-групп
4. Rate limiting
"""

import asyncio
import logging
import time
import pytest
from typing import List
from unittest.mock import AsyncMock, MagicMock, patch
from aiogram.types import Message, Chat, User as TelegramUser, PhotoSize, MediaGroupId
from aiogram.exceptions import TelegramRetryAfter, TelegramBadRequest

from src.utils.rate_limiter import TelegramRateLimiter, RateLimitSettings
from src.utils.message_utils import (
    split_long_message,
    safe_edit_message_with_rate_limit,
    safe_send_message_with_rate_limit,
    safe_edit_or_send_message_with_rate_limit
)
from src.services.vision import VisionBotService, VisionResponse

logger = logging.getLogger(__name__)


# Мок модели пользователя для интеграционных тестов
class MockUserIntegration:
    def __init__(self, user_id: int = 1, tg_id: int = 12345):
        self.id = user_id
        self.tg_id = tg_id
        self.preferred_text_model_id = "openai/gpt-4o"


@pytest.fixture
def fast_rate_limiter():
    """Быстрый rate limiter для интеграционных тестов."""
    settings = RateLimitSettings(
        edit_message_delay=0.01,
        send_message_delay=0.01,
        default_delay=0.01,
        max_flood_delay=5,
        backoff_multiplier=1.2,
        max_backoff_delay=1.0
    )
    return TelegramRateLimiter(settings)


@pytest.fixture
def mock_message_with_long_text():
    """Создает мок сообщения с длинным текстом."""
    message = MagicMock(spec=Message)
    message.chat = MagicMock(spec=Chat)
    message.chat.id = 12345
    message.from_user = MagicMock(spec=TelegramUser)
    message.from_user.id = 67890
    message.text = "Short test message"
    message.edit_text = AsyncMock()
    message.answer = AsyncMock()
    return message


@pytest.fixture
def mock_photo_messages():
    """Создает список мок сообщений с фото для медиа-группы."""
    messages = []
    media_group_id = "test_media_group_12345"
    
    for i in range(3):  # 3 изображения в группе
        message = MagicMock(spec=Message)
        message.chat = MagicMock(spec=Chat)
        message.chat.id = 12345
        message.from_user = MagicMock(spec=TelegramUser)
        message.from_user.id = 67890
        message.media_group_id = media_group_id
        
        # Создаем мок фото
        photo_size = MagicMock(spec=PhotoSize)
        photo_size.file_id = f"photo_{i}_file_id"
        photo_size.width = 800
        photo_size.height = 600
        message.photo = [photo_size]
        message.caption = f"Image {i+1} caption" if i == 0 else None
        
        messages.append(message)
    
    return messages


@pytest.fixture
def mock_user_integration():
    """Пользователь для интеграционных тестов."""
    return MockUserIntegration()


class TestLongMessageIntegration:
    """Интеграционные тесты для обработки длинных сообщений."""

    @pytest.mark.asyncio
    async def test_long_ai_response_integration(self, mock_message_with_long_text, fast_rate_limiter):
        """Тест сценария с длинным ответом ИИ (>4096 символов) + rate limiting."""
        
        # Создаем очень длинный ответ ИИ
        long_response = (
            "Это очень длинный ответ искусственного интеллекта, который превышает "
            "лимит в 4096 символов для Telegram сообщений. " * 50
        )
        long_response += "A" * 3000  # Добавляем еще символов для гарантии превышения лимита
        
        assert len(long_response) > 4096, f"Длина ответа должна быть >4096, получено: {len(long_response)}"
        
        message = mock_message_with_long_text
        
        # Мокаем успешные вызовы edit_text и answer
        message.edit_text.return_value = asyncio.Future()
        message.edit_text.return_value.set_result(None)
        message.answer.return_value = asyncio.Future() 
        message.answer.return_value.set_result(message)
        
        # Патчим get_rate_limiter для использования нашего быстрого лимитера
        with patch('src.utils.message_utils.get_rate_limiter', return_value=fast_rate_limiter):
            start_time = time.time()
            
            # Используем функцию безопасного редактирования с rate limiting
            success = await safe_edit_message_with_rate_limit(
                message, long_response, max_retries=1
            )
            
            end_time = time.time()
        
        # Проверяем успешность операции
        assert success is True
        
        # Проверяем что сообщение было разбито на части (edit_text + answer вызовы)
        assert message.edit_text.call_count >= 1
        assert message.answer.call_count >= 1  # Дополнительные части
        
        # Проверяем что rate limiting добавил задержки
        assert end_time - start_time >= 0.01  # Минимальная задержка
        
        # Проверяем что все вызовы содержали части исходного текста
        edit_calls = message.edit_text.call_args_list
        answer_calls = message.answer.call_args_list
        
        # Получаем тексты из всех вызовов
        all_call_texts = []
        for call in edit_calls:
            all_call_texts.append(call[0][0])  # Первый аргумент
        for call in answer_calls:
            all_call_texts.append(call[0][0])
        
        # Объединяем все части и проверяем что исходный текст сохранился
        combined_text = "".join(text.split(" (")[0] for text in all_call_texts)  # Убираем индикаторы частей
        assert "Это очень длинный ответ" in combined_text
        assert len(combined_text) > 4000  # Большая часть исходного текста сохранилась

    @pytest.mark.asyncio 
    async def test_long_message_with_markdown_preservation(self, mock_message_with_long_text, fast_rate_limiter):
        """Тест сохранения markdown при разбиении длинных сообщений."""
        
        # Создаем длинный текст с markdown
        markdown_text = (
            "**Жирный текст в начале**\n\n"
            "*Курсивный текст* и `код в строке`\n\n"
            "```python\n"
            "def test_function():\n"
            "    return 'Hello World'\n"
            "```\n\n"
            "Обычный текст. " * 500  # Делаем текст длинным
        )
        
        assert len(markdown_text) > 4096
        
        message = mock_message_with_long_text
        message.edit_text.return_value = asyncio.Future()
        message.edit_text.return_value.set_result(None)
        message.answer.return_value = asyncio.Future()
        message.answer.return_value.set_result(message)
        
        with patch('src.utils.message_utils.get_rate_limiter', return_value=fast_rate_limiter):
            success = await safe_edit_message_with_rate_limit(
                message, markdown_text, max_retries=1
            )
        
        assert success is True
        
        # Проверяем что markdown элементы присутствуют в вызовах
        edit_calls = message.edit_text.call_args_list
        answer_calls = message.answer.call_args_list
        
        all_texts = []
        for call in edit_calls:
            all_texts.append(call[0][0])
        for call in answer_calls:
            all_texts.append(call[0][0])
        
        combined_text = " ".join(all_texts)
        
        # Проверяем наличие markdown элементов
        assert "**Жирный текст" in combined_text or "жирный текст" in combined_text.lower()
        assert "*Курсивный текст*" in combined_text or "курсивный текст" in combined_text.lower()
        assert "```python" in combined_text or "python" in combined_text.lower()


class TestMediaGroupIntegration:
    """Интеграционные тесты для обработки множественных изображений."""

    @pytest.mark.asyncio
    async def test_multiple_images_flood_control(self, mock_photo_messages, mock_user_integration, fast_rate_limiter):
        """Тест множественной загрузки изображений (2-5 изображений) с flood control."""
        
        messages = mock_photo_messages[:5]  # Берем 5 изображений
        user = mock_user_integration
        
        # Мокаем VisionBotService
        vision_service = MagicMock(spec=VisionBotService)
        vision_service.process_media_group = AsyncMock()
        
        # Создаем успешный ответ
        vision_response = VisionResponse(
            text_response="Анализ группы изображений завершен",
            processed_successfully=True,
            images_count=len(messages),
            processing_time=2.5,
            is_flood_control_error=False
        )
        vision_service.process_media_group.return_value = vision_response
        
        # Симулируем обработку с rate limiting
        total_processing_time = 0
        for i, message in enumerate(messages):
            start_time = time.time()
            
            # Применяем rate limiting между обработкой изображений
            await fast_rate_limiter.wait_if_needed(message.chat.id, 'SendMessage')
            
            processing_time = time.time() - start_time
            total_processing_time += processing_time
            
            logger.info(f"Изображение {i+1}/{len(messages)}: обработано за {processing_time:.3f}s")
        
        # Вызываем обработку медиа-группы
        start_time = time.time()
        result = await vision_service.process_media_group(
            messages=messages,
            user=user,
            caption="Проанализируй эти изображения",
            on_chunk_callback=None
        )
        group_processing_time = time.time() - start_time
        
        # Проверки
        assert result.processed_successfully is True
        assert result.images_count == 5
        assert "Анализ группы изображений" in result.text_response
        
        # Проверяем что rate limiting работает (добавляет задержки)
        assert total_processing_time >= 0.04  # 5 изображений * 0.01s задержка минимум
        
        # Проверяем что обработка не заняла слишком много времени
        assert total_processing_time < 1.0
        assert group_processing_time < 0.5
        
        # Проверяем что метод был вызван с правильными параметрами
        vision_service.process_media_group.assert_called_once_with(
            messages=messages,
            user=user,
            caption="Проанализируй эти изображения",
            on_chunk_callback=None
        )

    @pytest.mark.asyncio
    async def test_media_group_with_flood_control_error(self, mock_photo_messages, mock_user_integration, fast_rate_limiter):
        """Тест обработки flood control ошибок при загрузке медиа-группы."""
        
        messages = mock_photo_messages[:3]
        user = mock_user_integration
        
        # Мокаем VisionBotService с flood control ошибкой
        vision_service = MagicMock(spec=VisionBotService)
        vision_service.process_media_group = AsyncMock()
        
        # Первый вызов - flood control ошибка
        # Второй вызов - успех
        flood_error_response = VisionResponse(
            text_response="Ограничение скорости API. Повторите попытку через 5 секунд.",
            processed_successfully=False,
            images_count=3,
            processing_time=0.1,
            is_flood_control_error=True,
            retry_after=5,
            error_message="TelegramRetryAfter: retry_after=5"
        )
        
        success_response = VisionResponse(
            text_response="Успешный анализ после повтора",
            processed_successfully=True,
            images_count=3,
            processing_time=1.2,
            is_flood_control_error=False
        )
        
        vision_service.process_media_group.side_effect = [flood_error_response, success_response]
        
        # Симулируем повторные попытки с обработкой flood control
        retry_count = 0
        max_retries = 2
        
        while retry_count < max_retries:
            try:
                # Применяем rate limiting
                await fast_rate_limiter.wait_if_needed(messages[0].chat.id, 'SendMessage')
                
                start_time = time.time()
                result = await vision_service.process_media_group(
                    messages=messages,
                    user=user,
                    caption="Тест с flood control",
                    on_chunk_callback=None
                )
                processing_time = time.time() - start_time
                
                if result.is_flood_control_error:
                    # Отмечаем flood error в rate limiter
                    fast_rate_limiter.mark_flood_error(
                        messages[0].chat.id, 'SendMessage', result.retry_after
                    )
                    
                    logger.warning(f"Flood control error, попытка {retry_count + 1}")
                    retry_count += 1
                    
                    # Ждем перед повтором (сокращенное время для теста)
                    await asyncio.sleep(0.1)  # Вместо 5 секунд для ускорения теста
                    continue
                else:
                    # Успешная обработка
                    fast_rate_limiter.reset_flood_errors(messages[0].chat.id, 'SendMessage')
                    break
                    
            except Exception as e:
                retry_count += 1
                if retry_count >= max_retries:
                    raise e
                await asyncio.sleep(0.1)
        
        # Проверки
        assert result.processed_successfully is True
        assert result.text_response == "Успешный анализ после повтора"
        assert vision_service.process_media_group.call_count == 2
        
        # Проверяем что статистика rate limiter обновилась
        stats = fast_rate_limiter.get_stats(messages[0].chat.id)
        assert stats['flood_errors']['SendMessage'] == 0  # Должно быть сброшено после успеха


class TestCombinedScenarios:
    """Тесты комбинированных сценариев."""

    @pytest.mark.asyncio
    async def test_media_group_with_long_response(self, mock_photo_messages, mock_user_integration, fast_rate_limiter):
        """Комбинированный тест: загрузка изображений + длинный ответ."""
        
        messages = mock_photo_messages[:4]  # 4 изображения
        user = mock_user_integration
        
        # Создаем очень длинный ответ от vision AI
        long_vision_response = (
            "Детальный анализ изображений:\n\n"
            "На первом изображении я вижу... " * 200 +
            "На втором изображении представлено... " * 200 +
            "Третье изображение показывает... " * 200 +
            "Четвертое изображение демонстрирует... " * 200
        )
        
        assert len(long_vision_response) > 4096
        
        # Мокаем VisionBotService
        vision_service = MagicMock(spec=VisionBotService)
        vision_service.process_media_group = AsyncMock()
        
        vision_response = VisionResponse(
            text_response=long_vision_response,
            processed_successfully=True,
            images_count=4,
            processing_time=3.0,
            is_flood_control_error=False
        )
        vision_service.process_media_group.return_value = vision_response
        
        # Мокаем сообщение для отправки результата
        status_message = MagicMock(spec=Message)
        status_message.chat = messages[0].chat
        status_message.edit_text = AsyncMock()
        status_message.answer = AsyncMock()
        status_message.edit_text.return_value = asyncio.Future()
        status_message.edit_text.return_value.set_result(None)
        status_message.answer.return_value = asyncio.Future()
        status_message.answer.return_value.set_result(status_message)
        
        with patch('src.utils.message_utils.get_rate_limiter', return_value=fast_rate_limiter):
            # 1. Обрабатываем медиа-группу
            start_time = time.time()
            
            vision_result = await vision_service.process_media_group(
                messages=messages,
                user=user,
                caption="Детально проанализируй каждое изображение",
                on_chunk_callback=None
            )
            
            # 2. Отправляем длинный результат с автоматическим разбиением
            send_success = await safe_edit_or_send_message_with_rate_limit(
                status_message, 
                f"🤖 Vision AI (4 изображения)\n\n{vision_result.text_response}",
                max_retries=1
            )
            
            total_time = time.time() - start_time
        
        # Проверки обработки медиа-группы
        assert vision_result.processed_successfully is True
        assert vision_result.images_count == 4
        assert len(vision_result.text_response) > 4096
        
        # Проверки отправки длинного сообщения
        assert send_success is True
        
        # Проверяем что сообщение было разбито на части
        total_api_calls = status_message.edit_text.call_count + status_message.answer.call_count
        assert total_api_calls >= 2  # Минимум 2 части для длинного сообщения
        
        # Проверяем что весь процесс занял разумное время (с учетом rate limiting)
        expected_min_time = 0.02  # Минимальные задержки от rate limiting
        assert total_time >= expected_min_time
        assert total_time < 5.0  # Не должно быть слишком долго
        
        logger.info(f"Комбинированный тест завершен за {total_time:.3f}s, API вызовов: {total_api_calls}")

    @pytest.mark.asyncio
    async def test_concurrent_users_load_test(self, fast_rate_limiter):
        """Тест нагрузки: множественные пользователи одновременно."""
        
        # Создаем 5 виртуальных пользователей
        users_count = 5
        messages_per_user = 3
        
        async def simulate_user_activity(user_id: int, chat_id: int):
            """Симулирует активность одного пользователя."""
            user_messages = []
            user_start_time = time.time()
            
            for msg_num in range(messages_per_user):
                # Создаем мок сообщения
                message = MagicMock(spec=Message)
                message.chat = MagicMock(spec=Chat)
                message.chat.id = chat_id
                message.from_user = MagicMock(spec=TelegramUser)
                message.from_user.id = user_id
                message.edit_text = AsyncMock()
                message.answer = AsyncMock()
                
                # Мокаем успешные ответы
                message.edit_text.return_value = asyncio.Future()
                message.edit_text.return_value.set_result(None)
                message.answer.return_value = asyncio.Future()
                message.answer.return_value.set_result(message)
                
                # Отправляем сообщение через rate limiter
                await fast_rate_limiter.wait_if_needed(chat_id, 'SendMessage')
                
                # Симулируем отправку длинного сообщения
                long_text = f"Пользователь {user_id}, сообщение {msg_num}: " + "тест " * 1000
                
                success = await safe_send_message_with_rate_limit(
                    message, long_text, max_retries=1
                )
                
                user_messages.append({
                    'message_id': f"{user_id}_{msg_num}",
                    'success': success,
                    'length': len(long_text)
                })
                
                # Небольшая пауза между сообщениями от одного пользователя
                await asyncio.sleep(0.05)
            
            user_time = time.time() - user_start_time
            
            return {
                'user_id': user_id,
                'chat_id': chat_id,
                'messages': user_messages,
                'total_time': user_time,
                'messages_count': len(user_messages)
            }
        
        # Патчим get_rate_limiter
        with patch('src.utils.message_utils.get_rate_limiter', return_value=fast_rate_limiter):
            # Запускаем всех пользователей параллельно
            start_time = time.time()
            
            tasks = [
                simulate_user_activity(user_id=i+1, chat_id=1000+i) 
                for i in range(users_count)
            ]
            
            results = await asyncio.gather(*tasks)
            
            total_time = time.time() - start_time
        
        # Анализируем результаты
        total_messages = sum(result['messages_count'] for result in results)
        successful_messages = sum(
            sum(1 for msg in result['messages'] if msg['success']) 
            for result in results
        )
        
        # Проверки
        assert total_messages == users_count * messages_per_user
        assert successful_messages == total_messages  # Все сообщения успешно отправлены
        
        # Проверяем что rate limiting работает корректно под нагрузкой
        expected_min_time = users_count * messages_per_user * 0.01 * 0.5  # Примерное минимальное время
        assert total_time >= expected_min_time
        assert total_time < 10.0  # Не должно занимать слишком долго
        
        # Проверяем статистику rate limiter
        general_stats = fast_rate_limiter.get_stats()
        assert general_stats['total_chats_tracked'] == users_count
        assert general_stats['total_flood_errors'] == 0  # Не должно быть ошибок в тесте
        
        # Логируем результаты
        logger.info(f"Нагрузочный тест завершен:")
        logger.info(f"  👥 Пользователей: {users_count}")
        logger.info(f"  💬 Сообщений всего: {total_messages}")
        logger.info(f"  ✅ Успешных: {successful_messages}")
        logger.info(f"  ⏱️  Время: {total_time:.3f}s")
        logger.info(f"  📊 Чатов отслеживается: {general_stats['total_chats_tracked']}")
        logger.info(f"  🚫 Flood ошибок: {general_stats['total_flood_errors']}")
        
        # Проверяем индивидуальные результаты пользователей
        for result in results:
            user_id = result['user_id']
            user_stats = fast_rate_limiter.get_stats(result['chat_id'])
            
            assert user_stats['total_errors'] == 0
            assert 'SendMessage' in user_stats['last_calls']
            
            logger.info(f"  👤 User {user_id}: {result['messages_count']} сообщений за {result['total_time']:.3f}s")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])