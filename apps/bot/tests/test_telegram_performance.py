"""Тесты производительности для проверки решений проблем Telegram бота.

Этот модуль включает:
1. Измерение времени обработки длинных сообщений
2. Тест производительности rate limiter
3. Профилирование памяти при разбиении больших текстов
4. Benchmark тесты для различных размеров данных
5. Нагрузочные тесты для множественных пользователей
"""

import asyncio
import gc
import logging
import psutil
import time
import tracemalloc
import pytest
from typing import Dict, List, Tuple, Any
from unittest.mock import AsyncMock, MagicMock, patch
from aiogram.types import Message, Chat, User as TelegramUser
from aiogram.exceptions import TelegramRetryAfter

from src.utils.rate_limiter import TelegramRateLimiter, RateLimitSettings
from src.utils.message_utils import (
    split_long_message,
    safe_edit_message_with_rate_limit,
    safe_send_message_with_rate_limit,
    is_message_too_long,
    get_message_length_info
)

logger = logging.getLogger(__name__)


class PerformanceMonitor:
    """Мониторинг производительности для тестов."""
    
    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.memory_before = None
        self.memory_after = None
        self.process = psutil.Process()
        
    def start_monitoring(self):
        """Начинаем мониторинг."""
        gc.collect()  # Принудительная сборка мусора
        self.memory_before = self.process.memory_info().rss / 1024 / 1024  # RSS в MB
        self.start_time = time.perf_counter()
        tracemalloc.start()
        
    def stop_monitoring(self) -> Dict[str, float]:
        """Останавливаем мониторинг и возвращаем метрики."""
        self.end_time = time.perf_counter()
        
        # Получаем статистику памяти
        current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        
        self.memory_after = self.process.memory_info().rss / 1024 / 1024
        
        return {
            'execution_time': self.end_time - self.start_time,
            'memory_before_mb': self.memory_before,
            'memory_after_mb': self.memory_after,
            'memory_diff_mb': self.memory_after - self.memory_before,
            'peak_memory_mb': peak / 1024 / 1024,
            'current_memory_mb': current / 1024 / 1024
        }


@pytest.fixture
def performance_monitor():
    """Создает монитор производительности."""
    return PerformanceMonitor()


@pytest.fixture
def optimized_rate_limiter():
    """Оптимизированный rate limiter для производительности."""
    settings = RateLimitSettings(
        edit_message_delay=0.001,  # Минимальная задержка для тестов
        send_message_delay=0.001,
        default_delay=0.001,
        max_flood_delay=5,
        backoff_multiplier=1.1,
        max_backoff_delay=1.0
    )
    return TelegramRateLimiter(settings)


class TestMessageSplittingPerformance:
    """Тесты производительности разбиения сообщений."""

    @pytest.mark.parametrize("message_size_kb", [5, 10, 50, 100, 500, 1000])
    def test_message_splitting_performance_benchmark(self, message_size_kb, performance_monitor):
        """Benchmark тест производительности разбиения сообщений различных размеров."""
        
        # Генерируем текст заданного размера
        text_per_kb = "Тестовый текст для проверки производительности. " * 20  # ~1KB
        test_text = text_per_kb * message_size_kb
        actual_size_kb = len(test_text.encode('utf-8')) / 1024
        
        assert actual_size_kb >= message_size_kb * 0.9  # Проверяем размер ±10%
        
        # Начинаем мониторинг
        performance_monitor.start_monitoring()
        
        # Выполняем разбиение
        start_time = time.perf_counter()
        result = split_long_message(test_text, max_length=4096)
        end_time = time.perf_counter()
        
        # Останавливаем мониторинг
        metrics = performance_monitor.stop_monitoring()
        
        # Анализируем результаты
        execution_time = end_time - start_time
        parts_count = len(result)
        chars_per_second = len(test_text) / execution_time if execution_time > 0 else 0
        
        # Проверяем корректность разбиения
        assert parts_count > 0
        assert all(len(part) <= 4096 for part in result)
        
        # Проверяем производительность
        max_allowed_time = message_size_kb * 0.01  # 10ms на KB
        assert execution_time < max_allowed_time, f"Слишком медленно: {execution_time:.3f}s для {message_size_kb}KB"
        
        # Проверяем использование памяти
        memory_per_kb = metrics['memory_diff_mb'] / message_size_kb if message_size_kb > 0 else 0
        max_memory_per_kb = 0.5  # Максимум 0.5MB на 1KB текста
        assert memory_per_kb < max_memory_per_kb, f"Слишком много памяти: {memory_per_kb:.3f}MB/KB"
        
        logger.info(f"Performance Benchmark {message_size_kb}KB:")
        logger.info(f"  ⏱️  Время: {execution_time:.6f}s")
        logger.info(f"  🔢 Частей: {parts_count}")
        logger.info(f"  🏃 Скорость: {chars_per_second:.0f} chars/sec")
        logger.info(f"  🧠 Память: {metrics['memory_diff_mb']:.3f}MB")
        logger.info(f"  📈 Пик памяти: {metrics['peak_memory_mb']:.3f}MB")

    @pytest.mark.parametrize("max_length", [1024, 2048, 4096, 8192])
    def test_different_max_lengths_performance(self, max_length, performance_monitor):
        """Тест производительности с разными максимальными длинами."""
        
        # Создаем текст размером 100KB
        large_text = "Большой текст для тестирования. " * 3000
        
        performance_monitor.start_monitoring()
        
        start_time = time.perf_counter()
        result = split_long_message(large_text, max_length=max_length)
        end_time = time.perf_counter()
        
        metrics = performance_monitor.stop_monitoring()
        
        execution_time = end_time - start_time
        parts_count = len(result)
        expected_parts = len(large_text) // max_length + 1
        
        # Проверки производительности
        assert execution_time < 0.5, f"Слишком медленно для max_length={max_length}"
        assert abs(parts_count - expected_parts) <= 2, "Неожиданное количество частей"
        
        logger.info(f"Max Length {max_length} Performance:")
        logger.info(f"  ⏱️  Время: {execution_time:.6f}s")
        logger.info(f"  🔢 Частей: {parts_count} (ожидалось ~{expected_parts})")
        logger.info(f"  🧠 Память: {metrics['memory_diff_mb']:.3f}MB")

    def test_memory_efficiency_large_text(self, performance_monitor):
        """Тест эффективности использования памяти для больших текстов."""
        
        # Создаем очень большой текст (5MB)
        huge_text = "Очень большой текст. " * 250000
        text_size_mb = len(huge_text.encode('utf-8')) / 1024 / 1024
        
        performance_monitor.start_monitoring()
        
        # Проверяем отсутствие memory leaks при многократном разбиении
        results = []
        for i in range(10):
            result = split_long_message(huge_text, max_length=4096)
            results.append(len(result))
            
            # Принудительная сборка мусора для проверки leaks
            if i % 3 == 0:
                gc.collect()
        
        metrics = performance_monitor.stop_monitoring()
        
        # Проверяем стабильность использования памяти
        memory_growth_mb = metrics['memory_diff_mb']
        max_allowed_growth = text_size_mb * 2  # Максимум 2x от размера текста
        
        assert memory_growth_mb < max_allowed_growth, f"Memory leak: {memory_growth_mb:.3f}MB рост"
        
        # Проверяем консистентность результатов
        assert all(count == results[0] for count in results), "Нестабильные результаты разбиения"
        
        logger.info(f"Memory Efficiency Test:")
        logger.info(f"  📄 Размер текста: {text_size_mb:.3f}MB")
        logger.info(f"  🔢 Количество разбиений: 10")
        logger.info(f"  🧠 Рост памяти: {memory_growth_mb:.3f}MB")
        logger.info(f"  📈 Пик памяти: {metrics['peak_memory_mb']:.3f}MB")
        logger.info(f"  ✅ Memory leak test: {'PASS' if memory_growth_mb < max_allowed_growth else 'FAIL'}")


class TestRateLimiterPerformance:
    """Тесты производительности rate limiter."""

    @pytest.mark.asyncio
    async def test_rate_limiter_throughput(self, optimized_rate_limiter, performance_monitor):
        """Тест пропускной способности rate limiter."""
        
        chat_id = 12345
        method = 'SendMessage'
        requests_count = 1000
        
        performance_monitor.start_monitoring()
        
        start_time = time.perf_counter()
        
        # Выполняем множество запросов
        tasks = []
        for i in range(requests_count):
            task = optimized_rate_limiter.wait_if_needed(chat_id, method)
            tasks.append(task)
        
        await asyncio.gather(*tasks)
        
        end_time = time.perf_counter()
        metrics = performance_monitor.stop_monitoring()
        
        total_time = end_time - start_time
        throughput = requests_count / total_time
        
        # Проверки производительности
        min_throughput = 100  # Минимум 100 запросов/сек
        assert throughput > min_throughput, f"Низкая пропускная способность: {throughput:.0f} req/s"
        
        # Проверяем эффективность памяти
        memory_per_request = metrics['memory_diff_mb'] / requests_count * 1024 * 1024  # bytes
        max_memory_per_request = 100  # Максимум 100 bytes на запрос
        assert memory_per_request < max_memory_per_request, f"Много памяти: {memory_per_request:.0f}B/req"
        
        logger.info(f"Rate Limiter Throughput Test:")
        logger.info(f"  🚀 Запросов: {requests_count}")
        logger.info(f"  ⏱️  Время: {total_time:.3f}s")
        logger.info(f"  📈 Пропускная способность: {throughput:.0f} req/s")
        logger.info(f"  🧠 Память на запрос: {memory_per_request:.0f} bytes")

    @pytest.mark.asyncio
    async def test_concurrent_chats_performance(self, optimized_rate_limiter, performance_monitor):
        """Тест производительности при множественных одновременных чатах."""
        
        chats_count = 50
        requests_per_chat = 20
        
        performance_monitor.start_monitoring()
        
        async def simulate_chat(chat_id: int):
            """Симулирует активность в одном чате."""
            for _ in range(requests_per_chat):
                await optimized_rate_limiter.wait_if_needed(chat_id, 'SendMessage')
                await asyncio.sleep(0.001)  # Минимальная пауза
        
        start_time = time.perf_counter()
        
        # Запускаем все чаты параллельно
        tasks = [simulate_chat(chat_id) for chat_id in range(chats_count)]
        await asyncio.gather(*tasks)
        
        end_time = time.perf_counter()
        metrics = performance_monitor.stop_monitoring()
        
        total_requests = chats_count * requests_per_chat
        total_time = end_time - start_time
        throughput = total_requests / total_time
        
        # Проверяем статистику rate limiter
        general_stats = optimized_rate_limiter.get_stats()
        
        assert general_stats['total_chats_tracked'] == chats_count
        assert throughput > 50, f"Низкая производительность: {throughput:.0f} req/s"
        
        logger.info(f"Concurrent Chats Performance:")
        logger.info(f"  💬 Чатов: {chats_count}")
        logger.info(f"  📨 Запросов всего: {total_requests}")
        logger.info(f"  ⏱️  Время: {total_time:.3f}s")
        logger.info(f"  📈 Общая пропускная способность: {throughput:.0f} req/s")
        logger.info(f"  🧠 Память: {metrics['memory_diff_mb']:.3f}MB")


class TestComplexScenarioPerformance:
    """Тесты производительности комплексных сценариев."""

    @pytest.mark.asyncio
    async def test_full_pipeline_performance(self, optimized_rate_limiter, performance_monitor):
        """Тест производительности полного пайплайна: длинное сообщение + rate limiting."""
        
        # Создаем сообщения разных размеров
        test_cases = [
            {'size_kb': 10, 'count': 10},
            {'size_kb': 50, 'count': 5}, 
            {'size_kb': 100, 'count': 3},
            {'size_kb': 500, 'count': 1}
        ]
        
        performance_monitor.start_monitoring()
        
        total_processed = 0
        total_api_calls = 0
        
        # Мокаем сообщения и API
        for test_case in test_cases:
            size_kb = test_case['size_kb']
            count = test_case['count']
            
            # Генерируем текст
            text_pattern = "Тестовый текст для полного пайплайна. " * 20  # ~1KB
            long_text = text_pattern * size_kb
            
            for i in range(count):
                # Создаем мок сообщения
                message = MagicMock(spec=Message)
                message.chat = MagicMock(spec=Chat)
                message.chat.id = 12345 + i  # Разные chat_id
                message.edit_text = AsyncMock()
                message.answer = AsyncMock()
                
                # Мокаем успешные API вызовы
                message.edit_text.return_value = asyncio.Future()
                message.edit_text.return_value.set_result(None)
                message.answer.return_value = asyncio.Future()
                message.answer.return_value.set_result(message)
                
                # Выполняем полный пайплайн
                with patch('src.utils.message_utils.get_rate_limiter', return_value=optimized_rate_limiter):
                    success = await safe_edit_message_with_rate_limit(
                        message, long_text, max_retries=1
                    )
                
                if success:
                    total_processed += 1
                    # Считаем API вызовы
                    total_api_calls += message.edit_text.call_count + message.answer.call_count
        
        metrics = performance_monitor.stop_monitoring()
        
        # Анализируем производительность
        processing_rate = total_processed / metrics['execution_time']
        api_calls_rate = total_api_calls / metrics['execution_time']
        
        logger.info(f"Full Pipeline Performance:")
        logger.info(f"  📝 Обработано сообщений: {total_processed}")
        logger.info(f"  📞 API вызовов: {total_api_calls}")
        logger.info(f"  ⏱️  Время: {metrics['execution_time']:.3f}s")
        logger.info(f"  📈 Скорость обработки: {processing_rate:.1f} msg/s")
        logger.info(f"  🔄 Скорость API: {api_calls_rate:.1f} calls/s")
        logger.info(f"  🧠 Память: {metrics['memory_diff_mb']:.3f}MB")
        
        # Проверяем производительность
        assert total_processed > 0, "Не обработано ни одного сообщения"
        assert processing_rate > 1, f"Слишком медленная обработка: {processing_rate:.1f} msg/s"
        assert metrics['memory_diff_mb'] < 50, f"Слишком много памяти: {metrics['memory_diff_mb']:.1f}MB"

    @pytest.mark.asyncio
    async def test_stress_test_flood_control(self, performance_monitor):
        """Стресс-тест системы под нагрузкой с flood control ошибками."""
        
        # Создаем rate limiter со стресс-настройками
        stress_settings = RateLimitSettings(
            edit_message_delay=0.01,
            send_message_delay=0.01,
            default_delay=0.01,
            max_flood_delay=2,
            backoff_multiplier=1.2,
            max_backoff_delay=0.5
        )
        stress_rate_limiter = TelegramRateLimiter(stress_settings)
        
        performance_monitor.start_monitoring()
        
        # Симулируем высокую нагрузку с периодическими flood control ошибками
        concurrent_users = 20
        messages_per_user = 10
        flood_error_probability = 0.3
        
        successful_operations = 0
        flood_errors_handled = 0
        
        async def stress_user(user_id: int):
            """Симулирует стрессовую нагрузку от одного пользователя."""
            nonlocal successful_operations, flood_errors_handled
            
            chat_id = 10000 + user_id
            
            for msg_num in range(messages_per_user):
                try:
                    # Применяем rate limiting
                    await stress_rate_limiter.wait_if_needed(chat_id, 'SendMessage')
                    
                    # Симулируем flood control ошибку
                    if msg_num > 2 and (msg_num * user_id) % 3 == 0:  # Периодические ошибки
                        retry_after = 0.1
                        stress_rate_limiter.mark_flood_error(chat_id, 'SendMessage', retry_after)
                        flood_errors_handled += 1
                        await asyncio.sleep(retry_after)
                    
                    successful_operations += 1
                    
                except Exception as e:
                    logger.warning(f"Стресс-ошибка пользователя {user_id}: {e}")
                
                # Короткая пауза для реализма
                await asyncio.sleep(0.001)
        
        start_time = time.perf_counter()
        
        # Запускаем всех пользователей параллельно
        tasks = [stress_user(i) for i in range(concurrent_users)]
        await asyncio.gather(*tasks, return_exceptions=True)
        
        end_time = time.perf_counter()
        metrics = performance_monitor.stop_monitoring()
        
        total_expected = concurrent_users * messages_per_user
        success_rate = successful_operations / total_expected * 100
        stress_time = end_time - start_time
        
        # Получаем статистику rate limiter
        stress_stats = stress_rate_limiter.get_stats()
        
        logger.info(f"Stress Test Results:")
        logger.info(f"  👥 Пользователей: {concurrent_users}")
        logger.info(f"  💬 Сообщений на пользователя: {messages_per_user}")
        logger.info(f"  ✅ Успешных операций: {successful_operations}/{total_expected}")
        logger.info(f"  📈 Процент успеха: {success_rate:.1f}%")
        logger.info(f"  🚫 Flood errors: {flood_errors_handled}")
        logger.info(f"  ⏱️  Время: {stress_time:.3f}s")
        logger.info(f"  📊 Чатов отслеживается: {stress_stats['total_chats_tracked']}")
        logger.info(f"  🧠 Память: {metrics['memory_diff_mb']:.3f}MB")
        
        # Проверяем устойчивость системы
        assert success_rate > 80, f"Низкий процент успеха под нагрузкой: {success_rate:.1f}%"
        assert stress_stats['total_chats_tracked'] == concurrent_users
        assert metrics['memory_diff_mb'] < 100, f"Слишком много памяти под нагрузкой: {metrics['memory_diff_mb']:.1f}MB"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])