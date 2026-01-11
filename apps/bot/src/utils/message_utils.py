"""Утилиты для работы с сообщениями Telegram."""

import re
import logging
import asyncio
from typing import List, Optional, Union, Any
from aiogram.types import Message
from aiogram.exceptions import TelegramRetryAfter, TelegramBadRequest

logger = logging.getLogger(__name__)


def split_long_message(text: str, max_length: int = 4096) -> List[str]:
    """
    Разбивает длинное сообщение на части для избежания ошибки MESSAGE_TOO_LONG.
    
    Args:
        text: Исходный текст для разбиения
        max_length: Максимальная длина одной части (по умолчанию 4096 для Telegram)
    
    Returns:
        Список частей сообщения
    """
    if len(text) <= max_length:
        return [text]
    
    logger.info(f"Разбиение длинного сообщения: {len(text)} символов на части по {max_length}")
    
    parts = []
    current_pos = 0
    
    while current_pos < len(text):
        # Определяем максимальную длину для текущей части
        # Оставляем место для индикатора части (например, " (1/10)")
        part_indicator_length = 15  # Увеличим для безопасности
        available_length = max_length - part_indicator_length
        
        if current_pos + available_length >= len(text):
            # Это последняя часть
            part_text = text[current_pos:]
        else:
            # Ищем подходящее место для разбиения
            end_pos = current_pos + available_length
            part_text = _find_split_position(text, current_pos, end_pos)
            
            # Если не нашли хорошее место и часть слишком мала, принудительно разбиваем
            if len(part_text) < 10:  # Слишком малая часть
                part_text = text[current_pos:current_pos + available_length]
        
        parts.append(part_text)
        current_pos += len(part_text)
    
    # Добавляем индикаторы частей если частей больше одной
    if len(parts) > 1:
        labeled_parts = []
        for i, part in enumerate(parts, 1):
            # Добавляем индикатор в конец каждой части
            indicator = f" ({i}/{len(parts)})"
            labeled_parts.append(part + indicator)
        return labeled_parts
    
    return parts


def _find_split_position(text: str, start_pos: int, max_end_pos: int) -> str:
    """
    Находит оптимальное место для разбиения текста с сохранением markdown.
    
    Приоритет разбиения:
    1. По двойному переводу строки (абзацы)
    2. По одиночному переводу строки
    3. По точке с пробелом (конец предложения)
    4. По запятой или другим знакам препинания
    5. По пробелу (между словами)
    6. Принудительное разбиение
    """
    search_text = text[start_pos:max_end_pos]
    
    # 1. Ищем двойной перенос строки (абзацы) - лучшее место для разбиения
    paragraph_matches = list(re.finditer(r'\n\s*\n', search_text))
    if paragraph_matches:
        last_match = paragraph_matches[-1]
        return search_text[:last_match.end()]
    
    # 2. Ищем одиночный перенос строки
    line_breaks = [m.start() for m in re.finditer(r'\n', search_text)]
    if line_breaks:
        return search_text[:line_breaks[-1] + 1]
    
    # 3. Ищем конец предложения (точка + пробел)
    sentence_ends = list(re.finditer(r'[.!?]\s+', search_text))
    if sentence_ends:
        last_sentence = sentence_ends[-1]
        return search_text[:last_sentence.end()]
    
    # 4. Ищем знаки препинания с пробелом
    punct_matches = list(re.finditer(r'[,;:]\s+', search_text))
    if punct_matches:
        last_punct = punct_matches[-1]
        return search_text[:last_punct.end()]
    
    # 5. Ищем последний пробел
    last_space = search_text.rfind(' ')
    if last_space > 0:
        return search_text[:last_space + 1]
    
    # 6. Принудительное разбиение по символам (крайний случай)
    logger.warning("Принудительное разбиение сообщения по символам - возможно нарушение markdown")
    return search_text


def _preserve_markdown_context(text_part: str) -> str:
    """
    Проверяет и исправляет markdown разметку в части сообщения.
    
    Отслеживает открытые markdown теги и добавляет закрывающие/открывающие
    теги в начале и конце частей при необходимости.
    """
    # Подсчитываем открытые markdown теги
    bold_count = text_part.count('**') % 2
    italic_count = text_part.count('*') % 2  # Не считая bold (**)
    code_count = text_part.count('`') % 2
    
    result = text_part
    
    # Если есть незакрытые теги, добавляем закрывающие
    if bold_count:
        result += '**'
    if italic_count and not bold_count:  # Избегаем конфликта с bold
        result += '*'
    if code_count:
        result += '`'
    
    return result


def is_message_too_long(text: str, max_length: int = 4096) -> bool:
    """
    Проверяет, превышает ли сообщение максимальную длину.
    
    Args:
        text: Текст для проверки
        max_length: Максимальная длина (по умолчанию 4096 для Telegram)
    
    Returns:
        True если сообщение слишком длинное
    """
    return len(text) > max_length


def get_message_length_info(text: str) -> dict:
    """
    Возвращает информацию о длине сообщения.
    
    Returns:
        Словарь с информацией о длине, превышении лимита и рекомендациях
    """
    length = len(text)
    too_long = is_message_too_long(text)
    
    return {
        'length': length,
        'too_long': too_long,
        'bytes_over_limit': max(0, length - 4096),
        'estimated_parts': max(1, (length + 4095) // 4096) if too_long else 1
    }


async def safe_edit_message_with_rate_limit(
    message: Message,
    text: str,
    parse_mode: Optional[str] = None,
    reply_markup: Optional[Any] = None,
    max_retries: int = 3
) -> bool:
    """
    Безопасное редактирование сообщения с rate limiting и обработкой flood control.
    
    Args:
        message: Объект сообщения для редактирования
        text: Новый текст сообщения
        parse_mode: Режим парсинга (None, 'Markdown', 'HTML')
        reply_markup: Клавиатура для сообщения
        max_retries: Максимальное количество повторных попыток
        
    Returns:
        True если сообщение успешно отредактировано, False в случае ошибки
    """
    from .rate_limiter import get_rate_limiter
    
    rate_limiter = get_rate_limiter()
    chat_id = message.chat.id
    
    for attempt in range(max_retries + 1):
        try:
            # Применяем rate limiting перед вызовом API
            await rate_limiter.wait_if_needed(chat_id, 'EditMessageText')
            
            # Проверяем длину сообщения и разбиваем при необходимости
            if is_message_too_long(text):
                logger.info(f"Разбиение длинного сообщения при редактировании: {len(text)} символов")
                parts = split_long_message(text)
                
                # Первую часть редактируем в исходном сообщении
                await message.edit_text(parts[0], parse_mode=parse_mode, reply_markup=reply_markup)
                
                # Последующие части отправляем как новые сообщения
                for part in parts[1:]:
                    await rate_limiter.wait_if_needed(chat_id, 'SendMessage')
                    await message.answer(part, parse_mode=parse_mode)
            else:
                # Обычное редактирование короткого сообщения
                await message.edit_text(text, parse_mode=parse_mode, reply_markup=reply_markup)
            
            # Сбрасываем счетчики ошибок после успешного выполнения
            rate_limiter.reset_flood_errors(chat_id, 'EditMessageText')
            
            logger.debug(f"Сообщение успешно отредактировано в чате {chat_id}")
            return True
            
        except TelegramRetryAfter as e:
            # Обрабатываем flood control ошибку
            retry_after = e.retry_after
            rate_limiter.mark_flood_error(chat_id, 'EditMessageText', retry_after)
            
            logger.warning(
                f"Flood control при редактировании сообщения в чате {chat_id}. "
                f"Retry after: {retry_after}s. Попытка {attempt + 1}/{max_retries + 1}"
            )
            
            if attempt < max_retries:
                # Ждем указанное время + небольшая дополнительная задержка
                wait_time = min(retry_after + 1, rate_limiter.settings.max_flood_delay)
                logger.info(f"Ожидание {wait_time}s перед повторной попыткой...")
                await asyncio.sleep(wait_time)
            else:
                logger.error(f"Превышен лимит попыток для редактирования сообщения в чате {chat_id}")
                return False
                
        except TelegramBadRequest as e:
            # Сообщение не может быть отредактировано (например, слишком старое)
            logger.warning(f"Сообщение не может быть отредактировано: {e}")
            
            # Пытаемся отправить новое сообщение вместо редактирования
            try:
                await safe_send_message_with_rate_limit(
                    message, text, parse_mode, reply_markup, max_retries=1
                )
                return True
            except Exception as fallback_error:
                logger.error(f"Fallback отправка тоже failed: {fallback_error}")
                return False
                
        except Exception as e:
            logger.error(f"Неожиданная ошибка при редактировании сообщения: {e}")
            if attempt < max_retries:
                await asyncio.sleep(1)  # Небольшая пауза перед повтором
            else:
                return False
    
    return False


async def safe_send_message_with_rate_limit(
    message: Message,
    text: str,
    parse_mode: Optional[str] = None,
    reply_markup: Optional[Any] = None,
    max_retries: int = 3
) -> Optional[Message]:
    """
    Безопасная отправка сообщения с rate limiting и обработкой flood control.
    
    Args:
        message: Исходное сообщение для получения chat_id
        text: Текст для отправки
        parse_mode: Режим парсинга (None, 'Markdown', 'HTML')
        reply_markup: Клавиатура для сообщения
        max_retries: Максимальное количество повторных попыток
        
    Returns:
        Отправленное сообщение или None в случае ошибки
    """
    from .rate_limiter import get_rate_limiter
    
    rate_limiter = get_rate_limiter()
    chat_id = message.chat.id
    
    for attempt in range(max_retries + 1):
        try:
            # Применяем rate limiting перед вызовом API
            await rate_limiter.wait_if_needed(chat_id, 'SendMessage')
            
            # Проверяем длину сообщения и разбиваем при необходимости
            if is_message_too_long(text):
                logger.info(f"Разбиение длинного сообщения при отправке: {len(text)} символов")
                parts = split_long_message(text)
                
                # Первую часть отправляем с клавиатурой
                first_msg = await message.answer(parts[0], parse_mode=parse_mode, reply_markup=reply_markup)
                
                # Последующие части отправляем без клавиатуры
                for part in parts[1:]:
                    await rate_limiter.wait_if_needed(chat_id, 'SendMessage')
                    await message.answer(part, parse_mode=parse_mode)
                
                return first_msg
            else:
                # Обычная отправка короткого сообщения
                sent_message = await message.answer(text, parse_mode=parse_mode, reply_markup=reply_markup)
                
                # Сбрасываем счетчики ошибок после успешного выполнения
                rate_limiter.reset_flood_errors(chat_id, 'SendMessage')
                
                logger.debug(f"Сообщение успешно отправлено в чат {chat_id}")
                return sent_message
            
        except TelegramRetryAfter as e:
            # Обрабатываем flood control ошибку
            retry_after = e.retry_after
            rate_limiter.mark_flood_error(chat_id, 'SendMessage', retry_after)
            
            logger.warning(
                f"Flood control при отправке сообщения в чат {chat_id}. "
                f"Retry after: {retry_after}s. Попытка {attempt + 1}/{max_retries + 1}"
            )
            
            if attempt < max_retries:
                # Ждем указанное время + небольшая дополнительная задержка
                wait_time = min(retry_after + 1, rate_limiter.settings.max_flood_delay)
                logger.info(f"Ожидание {wait_time}s перед повторной попыткой...")
                await asyncio.sleep(wait_time)
            else:
                logger.error(f"Превышен лимит попыток для отправки сообщения в чат {chat_id}")
                return None
                
        except Exception as e:
            logger.error(f"Неожиданная ошибка при отправке сообщения: {e}")
            if attempt < max_retries:
                await asyncio.sleep(1)  # Небольшая пауза перед повтором
            else:
                return None
    
    return None


async def safe_edit_or_send_message_with_rate_limit(
    message: Message,
    text: str,
    parse_mode: Optional[str] = None,
    reply_markup: Optional[Any] = None,
    max_retries: int = 3
) -> bool:
    """
    Универсальная функция для безопасного редактирования или отправки сообщения
    с rate limiting и обработкой flood control.
    
    Сначала пытается отредактировать сообщение, если не получается - отправляет новое.
    
    Args:
        message: Объект сообщения для редактирования или базы для отправки
        text: Текст сообщения
        parse_mode: Режим парсинга (None, 'Markdown', 'HTML')
        reply_markup: Клавиатура для сообщения
        max_retries: Максимальное количество повторных попыток
        
    Returns:
        True если операция выполнена успешно, False в случае ошибки
    """
    # Сначала пытаемся отредактировать
    edit_success = await safe_edit_message_with_rate_limit(
        message, text, parse_mode, reply_markup, max_retries
    )
    
    if edit_success:
        return True
    
    # Если редактирование не удалось, отправляем новое сообщение
    logger.info("Редактирование не удалось, отправляем новое сообщение")
    sent_message = await safe_send_message_with_rate_limit(
        message, text, parse_mode, reply_markup, max_retries
    )
    
    return sent_message is not None