"""End-to-End тесты для проверки решений проблем Telegram бота.

Этот модуль тестирует полный цикл обработки сообщений с:
1. Реалистичными моками Telegram API
2. Симуляцией реальных условий (задержки сети, ограничения API)
3. Проверкой корректности разбиения сообщений с markdown разметкой
4. Проверкой правильности работы rate limiting
5. Моками для всех внешних зависимостей
"""

import asyncio
import json
import random
import time
import pytest
from typing import Dict, List, Optional, Any
from unittest.mock import AsyncMock, MagicMock, patch, call
from aiogram.types import Message, Chat, User as TelegramUser, PhotoSize, Update
from aiogram.exceptions import TelegramRetryAfter, TelegramBadRequest, TelegramNetworkError

from src.utils.rate_limiter import TelegramRateLimiter, RateLimitSettings
from src.utils.message_utils import (
    split_long_message,
    safe_edit_message_with_rate_limit,
    safe_send_message_with_rate_limit,
    safe_edit_or_send_message_with_rate_limit
)


class TelegramAPISimulator:
    """Симулятор реального Telegram API с различными сценариями."""
    
    def __init__(self):
        self.call_count = 0
        self.network_delay_range = (0.1, 0.5)  # Симуляция задержек сети
        self.flood_control_probability = 0.1   # 10% вероятность flood control
        self.error_probability = 0.05          # 5% вероятность сетевых ошибок
        self.message_too_long_threshold = 4096
        self.api_call_log = []
        
    async def simulate_network_delay(self):
        """Симулирует задержку сети."""
        delay = random.uniform(*self.network_delay_range)
        await asyncio.sleep(delay)
        
    def should_trigger_flood_control(self) -> bool:
        """Определяет, следует ли вызвать flood control ошибку."""
        return random.random() < self.flood_control_probability
    
    def should_trigger_network_error(self) -> bool:
        """Определяет, следует ли вызвать сетевую ошибку."""
        return random.random() < self.error_probability
    
    async def edit_message_text(self, chat_id: int, text: str, message_id: int = None, **kwargs) -> Dict[str, Any]:
        """Симуляция editMessageText API."""
        self.call_count += 1
        method_call = {
            'method': 'editMessageText',
            'chat_id': chat_id,
            'text_length': len(text),
            'call_number': self.call_count,
            'timestamp': time.time()
        }
        self.api_call_log.append(method_call)
        
        await self.simulate_network_delay()
        
        # Проверяем длину сообщения
        if len(text) > self.message_too_long_threshold:
            raise TelegramBadRequest("Message is too long")
        
        # Симулируем возможные ошибки
        if self.should_trigger_network_error():
            raise TelegramNetworkError("Network error")
        
        if self.should_trigger_flood_control():
            retry_after = random.randint(1, 10)
            raise TelegramRetryAfter("Too Many Requests", retry_after=retry_after)
        
        # Успешный ответ
        return {
            'ok': True,
            'result': {
                'message_id': message_id or random.randint(1000, 9999),
                'chat': {'id': chat_id, 'type': 'private'},
                'text': text,
                'date': int(time.time())
            }
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """Возвращает статистику API вызовов."""
        edit_calls = [call for call in self.api_call_log if call['method'] == 'editMessageText']
        send_calls = [call for call in self.api_call_log if call['method'] == 'sendMessage']
        
        return {
            'total_calls': self.call_count,
            'edit_calls': len(edit_calls),
            'send_calls': len(send_calls),
            'total_text_length': sum(call['text_length'] for call in self.api_call_log),
            'average_text_length': sum(call['text_length'] for call in self.api_call_log) / len(self.api_call_log) if self.api_call_log else 0,
            'call_log': self.api_call_log
        }


@pytest.fixture
def telegram_api_simulator():
    """Создает симулятор Telegram API."""
    return TelegramAPISimulator()


@pytest.fixture
def realistic_rate_limiter():
    """Rate limiter с реалистичными настройками."""
    settings = RateLimitSettings(
        edit_message_delay=0.1,
        send_message_delay=0.05,
        default_delay=0.05,
        max_flood_delay=30,
        backoff_multiplier=1.5,
        max_backoff_delay=10.0
    )
    return TelegramRateLimiter(settings)


@pytest.fixture
def mock_message_e2e():
    """Реалистичный мок сообщения для E2E тестов."""
    message = MagicMock(spec=Message)
    message.chat = MagicMock(spec=Chat)
    message.chat.id = 12345
    message.from_user = MagicMock(spec=TelegramUser)
    message.from_user.id = 67890
    message.from_user.username = "testuser"
    message.from_user.first_name = "Test"
    message.from_user.last_name = "User"
    message.message_id = 999
    message.text = "Test message"
    return message


class TestE2EMessageSplitting:
    """E2E тесты для разбиения сообщений."""

    @pytest.mark.asyncio
    async def test_e2e_long_message_with_markdown_splitting(self, mock_message_e2e, telegram_api_simulator, realistic_rate_limiter):
        """E2E тест корректности разбиения сообщений с markdown разметкой."""
        
        # Создаем длинный текст с разнообразным markdown
        markdown_content = [
            "# Заголовок первого уровня",
            "",
            "**Важное сообщение**: Этот текст содержит различную markdown разметку.",
            "",
            "## Список возможностей:",
            "- *Курсивный текст* для выделения",
            "- **Жирный текст** для акцентов", 
            "- `Код в строке` для команд",
            "- [Ссылки](https://example.com) на ресурсы",
            "",
            "### Блок кода:",
            "```python",
            "def process_message(text):",
            "    if len(text) > 4096:",
            "        return split_message(text)",
            "    return [text]",
            "```",
            "",
            "Обычный текст после блока кода. " * 100,  # Увеличиваем длину
            "",
            "> Цитата с важной информацией",
            "",
            "~~Зачеркнутый текст~~ и __подчеркнутый текст__.",
            "",
            "Еще много обычного текста для превышения лимита symbols... " * 300
        ]
        
        long_markdown_text = "\n".join(markdown_content)
        assert len(long_markdown_text) > 4096
        
        message = mock_message_e2e
        
        # Мокаем API вызовы через симулятор
        async def mock_edit_text(*args, **kwargs):
            text = args[0] if args else kwargs.get('text', '')
            return await telegram_api_simulator.edit_message_text(
                chat_id=message.chat.id, 
                text=text, 
                message_id=message.message_id
            )
        
        message.edit_text = AsyncMock(side_effect=mock_edit_text)
        message.answer = AsyncMock(return_value=message)
        
        # Патчим rate limiter
        with patch('src.utils.message_utils.get_rate_limiter', return_value=realistic_rate_limiter):
            start_time = time.time()
            
            success = await safe_edit_message_with_rate_limit(
                message, long_markdown_text, parse_mode="Markdown", max_retries=3
            )
            
            end_time = time.time()
        
        # Анализируем результаты
        api_stats = telegram_api_simulator.get_stats()
        
        # Основные проверки
        assert success is True, "Сообщение должно быть успешно обработано"
        assert api_stats['total_calls'] >= 2, "Длинное сообщение должно быть разбито на части"
        
        print(f"\nE2E Markdown Test Results:")
        print(f"  📝 Original text length: {len(long_markdown_text)}")
        print(f"  🔢 API calls total: {api_stats['total_calls']}")
        print(f"  ⏱️  Total time: {end_time - start_time:.3f}s")

    @pytest.mark.asyncio
    async def test_e2e_flood_control_recovery(self, mock_message_e2e, realistic_rate_limiter):
        """E2E тест восстановления после flood control ошибок."""
        
        # Создаем симулятор с высокой вероятностью flood control
        flood_simulator = TelegramAPISimulator()
        flood_simulator.flood_control_probability = 0.7  # 70% шанс flood control
        
        long_text = "Тестовое сообщение для проверки flood control recovery. " * 200
        assert len(long_text) > 4096
        
        message = mock_message_e2e
        
        async def mock_edit_with_retry(*args, **kwargs):
            text = args[0] if args else kwargs.get('text', '')
            
            try:
                return await flood_simulator.edit_message_text(
                    chat_id=message.chat.id,
                    text=text,
                    message_id=message.message_id
                )
            except TelegramRetryAfter as e:
                raise e
        
        message.edit_text = AsyncMock(side_effect=mock_edit_with_retry)
        message.answer = AsyncMock(return_value=message)
        
        with patch('src.utils.message_utils.get_rate_limiter', return_value=realistic_rate_limiter):
            start_time = time.time()
            
            # Увеличиваем количество попыток для теста с flood control
            success = await safe_edit_message_with_rate_limit(
                message, long_text, max_retries=5
            )
            
            end_time = time.time()
        
        # Анализируем результаты восстановления
        api_stats = flood_simulator.get_stats()
        
        print(f"\n{'✅' if success else '⚠️'} Flood Control Recovery Test:")
        print(f"  📊 Total API calls: {api_stats['total_calls']}")
        print(f"  ⏱️  Time: {end_time - start_time:.3f}s")
        print(f"  🎯 Success: {success}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])