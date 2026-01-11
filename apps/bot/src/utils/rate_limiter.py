"""Система rate limiting для предотвращения Telegram flood control."""

import asyncio
import logging
import time
import os
from typing import Dict, DefaultDict, Optional
from collections import defaultdict
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class RateLimitSettings:
    """Настройки rate limiting."""
    
    # Базовые задержки между вызовами API методов (в секундах)
    # Оптимизированы для плавной работы при разбиении длинных сообщений
    edit_message_delay: float = 0.2  # Снижено с 1.0 до 0.2
    send_message_delay: float = 0.3   # Снижено с 0.5 до 0.3
    default_delay: float = 0.2        # Снижено с 0.5 до 0.2
    
    # Максимальное время ожидания при flood control (в секундах)
    max_flood_delay: int = 300  # 5 минут
    
    # Экспоненциальный backoff - более мягкое увеличение
    backoff_multiplier: float = 1.5   # Снижено с 2.0 до 1.5
    max_backoff_delay: float = 30.0   # Снижено с 60.0 до 30.0


class TelegramRateLimiter:
    """
    Класс для контроля rate limiting в Telegram API.
    
    Отслеживает время последних вызовов для каждого чата и метода,
    автоматически добавляет задержки для предотвращения flood control.
    """
    
    def __init__(self, settings: Optional[RateLimitSettings] = None):
        """
        Инициализация rate limiter.
        
        Args:
            settings: Настройки rate limiting. Если None, используются настройки по умолчанию.
        """
        self.settings = settings or self._load_settings_from_env()
        
        # Словарь для хранения времени последних вызовов
        # Структура: {chat_id: {method_name: last_call_timestamp}}
        self._last_calls: DefaultDict[int, Dict[str, float]] = defaultdict(dict)
        
        # Счетчики ошибок flood control для экспоненциального backoff
        self._flood_errors: DefaultDict[int, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
        
        logger.info(f"TelegramRateLimiter инициализирован с настройками: {self.settings}")
    
    def _load_settings_from_env(self) -> RateLimitSettings:
        """Загружает настройки из переменных окружения."""
        return RateLimitSettings(
            edit_message_delay=float(os.getenv('TELEGRAM_EDIT_MESSAGE_DELAY', '0.2')),
            send_message_delay=float(os.getenv('TELEGRAM_SEND_MESSAGE_DELAY', '0.3')),
            default_delay=float(os.getenv('TELEGRAM_DEFAULT_DELAY', '0.2')),
            max_flood_delay=int(os.getenv('TELEGRAM_MAX_FLOOD_DELAY', '300')),
            backoff_multiplier=float(os.getenv('TELEGRAM_BACKOFF_MULTIPLIER', '1.5')),
            max_backoff_delay=float(os.getenv('TELEGRAM_MAX_BACKOFF_DELAY', '30.0'))
        )
    
    def _get_method_delay(self, method_name: str) -> float:
        """
        Возвращает базовую задержку для указанного метода API.
        
        Args:
            method_name: Название метода Telegram API
            
        Returns:
            Задержка в секундах
        """
        method_delays = {
            'EditMessageText': self.settings.edit_message_delay,
            'editMessageText': self.settings.edit_message_delay,
            'edit_text': self.settings.edit_message_delay,
            'SendMessage': self.settings.send_message_delay,
            'sendMessage': self.settings.send_message_delay,
            'answer': self.settings.send_message_delay,
        }
        
        return method_delays.get(method_name, self.settings.default_delay)
    
    def _calculate_backoff_delay(self, chat_id: int, method_name: str) -> float:
        """
        Вычисляет задержку с учетом экспоненциального backoff.
        
        Args:
            chat_id: ID чата
            method_name: Название метода
            
        Returns:
            Увеличенная задержка в секундах
        """
        error_count = self._flood_errors[chat_id][method_name]
        if error_count == 0:
            return self._get_method_delay(method_name)
        
        base_delay = self._get_method_delay(method_name)
        backoff_delay = base_delay * (self.settings.backoff_multiplier ** error_count)
        
        return min(backoff_delay, self.settings.max_backoff_delay)
    
    async def wait_if_needed(self, chat_id: int, method_name: str) -> None:
        """
        Ожидает необходимое время перед выполнением API вызова.
        
        Args:
            chat_id: ID чата Telegram
            method_name: Название метода API (например, 'EditMessageText', 'SendMessage')
        """
        current_time = time.time()
        last_call_time = self._last_calls[chat_id].get(method_name, 0)
        
        # Вычисляем требуемую задержку
        required_delay = self._calculate_backoff_delay(chat_id, method_name)
        time_since_last_call = current_time - last_call_time
        
        if time_since_last_call < required_delay:
            wait_time = required_delay - time_since_last_call
            
            logger.info(
                f"Rate limiting: ожидание {wait_time:.2f}s для {method_name} в чате {chat_id} "
                f"(последний вызов {time_since_last_call:.2f}s назад)"
            )
            
            await asyncio.sleep(wait_time)
        
        # Обновляем время последнего вызова
        self._last_calls[chat_id][method_name] = time.time()
    
    def mark_flood_error(self, chat_id: int, method_name: str, retry_after: Optional[int] = None) -> None:
        """
        Отмечает возникновение flood control ошибки для увеличения задержек.
        
        Args:
            chat_id: ID чата
            method_name: Название метода API
            retry_after: Время ожидания из ответа Telegram (в секундах)
        """
        self._flood_errors[chat_id][method_name] += 1
        error_count = self._flood_errors[chat_id][method_name]
        
        logger.warning(
            f"Flood control ошибка #{error_count} для {method_name} в чате {chat_id}. "
            f"Retry after: {retry_after}s"
        )
        
        # Если Telegram указал время ожидания, обновляем время последнего вызова
        if retry_after:
            future_time = time.time() + retry_after
            self._last_calls[chat_id][method_name] = future_time - self._get_method_delay(method_name)
    
    def reset_flood_errors(self, chat_id: int, method_name: Optional[str] = None) -> None:
        """
        Сбрасывает счетчик flood control ошибок после успешного вызова.
        
        Args:
            chat_id: ID чата
            method_name: Название метода (если None, сбрасывает все методы для чата)
        """
        if method_name:
            if self._flood_errors[chat_id][method_name] > 0:
                logger.info(f"Сброс flood errors для {method_name} в чате {chat_id}")
                self._flood_errors[chat_id][method_name] = 0
        else:
            if any(count > 0 for count in self._flood_errors[chat_id].values()):
                logger.info(f"Сброс всех flood errors для чата {chat_id}")
                self._flood_errors[chat_id].clear()
    
    def get_stats(self, chat_id: Optional[int] = None) -> Dict:
        """
        Возвращает статистику rate limiting.
        
        Args:
            chat_id: ID чата (если None, возвращает общую статистику)
            
        Returns:
            Словарь со статистикой
        """
        if chat_id:
            return {
                'chat_id': chat_id,
                'last_calls': dict(self._last_calls[chat_id]),
                'flood_errors': dict(self._flood_errors[chat_id]),
                'total_errors': sum(self._flood_errors[chat_id].values())
            }
        else:
            total_chats = len(self._last_calls)
            total_errors = sum(
                sum(errors.values()) 
                for errors in self._flood_errors.values()
            )
            
            return {
                'total_chats_tracked': total_chats,
                'total_flood_errors': total_errors,
                'settings': self.settings
            }


# Глобальный экземпляр rate limiter'а
_global_rate_limiter: Optional[TelegramRateLimiter] = None


def get_rate_limiter() -> TelegramRateLimiter:
    """
    Возвращает глобальный экземпляр rate limiter'а.
    
    Returns:
        Экземпляр TelegramRateLimiter
    """
    global _global_rate_limiter
    if _global_rate_limiter is None:
        _global_rate_limiter = TelegramRateLimiter()
    return _global_rate_limiter


def reset_rate_limiter() -> None:
    """Сбрасывает глобальный rate limiter (для тестирования)."""
    global _global_rate_limiter
    _global_rate_limiter = None