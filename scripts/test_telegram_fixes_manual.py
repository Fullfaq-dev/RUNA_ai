
#!/usr/bin/env python3
"""
Скрипт для ручного тестирования исправлений проблем Telegram бота.

Этот скрипт предназначен для:
1. Интерактивного тестирования с реальным Telegram ботом
2. Возможности загрузки тестовых изображений
3. Генерации длинных сообщений для проверки
4. Логирования всех API вызовов
5. Имитации различных сценариев использования

Использование:
    python scripts/test_telegram_fixes_manual.py --help
"""

import asyncio
import argparse
import json
import logging
import os
import random
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Any

# Добавляем путь к проекту для импортов
sys.path.insert(0, str(Path(__file__).parent.parent))

from aiogram import Bot, Dispatcher, types, F
from aiogram.types import Message, FSInputFile
from aiogram.client.session.aiohttp import AiohttpSession

# Настраиваем логирование
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('telegram_manual_test.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class TelegramTestMonitor:
    """Мониторинг API вызовов для тестирования."""
    
    def __init__(self):
        self.api_calls = []
        self.start_time = time.time()
        
    def log_api_call(self, method: str, chat_id: int, data: Dict[str, Any], response: Dict[str, Any] = None, error: Exception = None):
        """Логирует API вызов."""
        call_info = {
            'timestamp': time.time() - self.start_time,
            'method': method,
            'chat_id': chat_id,
            'request_data': {
                'text_length': len(data.get('text', '')),
                'has_photo': 'photo' in data,
                'has_media_group': 'media_group' in data,
                'parse_mode': data.get('parse_mode'),
            },
            'success': error is None,
            'error': str(error) if error else None,
            'response': response
        }
        
        self.api_calls.append(call_info)
        
        # Выводим в консоль
        status = "✅" if call_info['success'] else "❌"
        self.stats = {
            'messages_sent': 0,
            'messages_edited': 0,
            'images_sent': 0,
            'api_errors': 0,
            'flood_control_errors': 0,
            'long_messages_split': 0,
            'total_test_time': 0
        }
    
    def log_api_call(self, method: str, success: bool, error: Optional[str] = None, **kwargs):
        """Логирует API вызов."""
        call_info = {
            'timestamp': datetime.now().isoformat(),
            'method': method,
            'success': success,
            'error': error,
            'chat_id': self.test_chat_id,
            **kwargs
        }
        self.api_calls_log.append(call_info)
        
        if success:
            logger.info(f"✅ {method} - успешно")
        else:
            logger.error(f"❌ {method} - ошибка: {error}")
    
    async def send_test_message(self, text: str, use_safe_send: bool = True) -> Optional[Message]:
        """Отправляет тестовое сообщение."""
        try:
            start_time = time.time()
            
            if use_safe_send:
                # Создаем временное сообщение для использования safe функций
                temp_message = type('TempMessage', (), {
                    'chat': type('Chat', (), {'id': self.test_chat_id})(),
                    'answer': self.bot.send_message
                })()
                
                result = await safe_send_message_with_rate_limit(
                    temp_message, text, max_retries=3
                )
                success = result is not None
            else:
                # Прямая отправка без rate limiting
                result = await self.bot.send_message(self.test_chat_id, text)
                success = True
            
