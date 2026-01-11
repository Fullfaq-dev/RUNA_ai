"""Сервис для обработки изображений в Telegram боте через Vision API."""
from __future__ import annotations

import asyncio
import logging
from typing import List, Optional, Dict, Any, Callable, Awaitable
from dataclasses import dataclass

from aiogram import Bot
from aiogram.types import Message, PhotoSize
from aiogram.exceptions import TelegramRetryAfter, TelegramBadRequest
from apps.api.src.services.vision_utils import VisionService, create_vision_service
from apps.api.src.config.s3 import ApiS3Settings
from apps.api.src.domain.models import User
from ..config.settings import settings
from .mitai_api import MitaiAPIService
from ..utils.typing_utils import TypingManager


logger = logging.getLogger(__name__)

# Константы для валидации Vision ответов
MIN_VISION_RESPONSE_LENGTH = 50
MAX_VISION_RESPONSE_LENGTH = 4000

# Улучшенные промпты для Vision
DEFAULT_SINGLE_IMAGE_PROMPT = """Проанализируй это изображение детально и предоставь развернутое описание. Обрати внимание на:

🔍 **Основное содержание**: Что изображено, основные объекты, люди, места
📏 **Визуальные характеристики**: Композиция, цвета, освещение, стиль
📝 **Детали и контекст**: Важные детали, атмосфера, возможное назначение
💭 **Интерпретация**: Что может означать это изображение, эмоциональная окраска

Предоставь информативный анализ длиной не менее 150 символов."""

DEFAULT_MULTIPLE_IMAGES_PROMPT = """Проанализируй эту коллекцию из {count} изображений и предоставь комплексный анализ:

🎯 **Общая тема**: Что объединяет эти изображения
🔗 **Связи и различия**: Как изображения соотносятся друг с другом
📊 **Сравнительный анализ**: Основные сходства и различия
🎨 **Визуальный стиль**: Общие характеристики композиции, цвета, стиля
📖 **Последовательность**: Есть ли логическая связь или история
💡 **Выводы**: Общее впечатление и возможная цель коллекции

Предоставь подробный анализ длиной не менее 200 символов для каждого аспекта."""

DEFAULT_DOCUMENT_IMAGE_PROMPT = """Проанализируй это изображение из файла {filename} и предоставь детальное описание:

📄 **Тип содержимого**: Что представляет собой изображение (документ, диаграмма, фото и т.д.)
🔍 **Содержание**: Подробное описание всех элементов
📝 **Текстовая информация**: Если есть текст, опиши его содержание
🎯 **Назначение**: Предполагаемое использование изображения
⚙️ **Техническая информация**: Качество, формат, особенности

Предоставь исчерпывающий анализ длиной не менее 150 символов."""


@dataclass
class TelegramImageInfo:
    """Информация об изображении из Telegram."""
    file_id: str
    width: int
    height: int
    file_size: int
    file_unique_id: str


@dataclass
class VisionResponse:
    """Результат обработки vision запроса."""
    text_response: str
    has_images: bool
    images_count: int
    processed_successfully: bool
    error_message: Optional[str] = None
    is_flood_control_error: bool = False
    retry_after: Optional[int] = None


class VisionBotService:
    """Сервис для обработки изображений в Telegram боте."""
    
    def __init__(self, mitai_api: MitaiAPIService):
        """
        Инициализация сервиса.
        
        Args:
            mitai_api: Сервис для работы с MITAI API
        """
        self.mitai_api = mitai_api
        self.vision_service: Optional[VisionService] = None
        self._init_vision_service()
        self._flood_control_delays: Dict[int, float] = {}  # chat_id -> delay
        logger.info("VisionBotService инициализирован")
    
    def _init_vision_service(self):
        """Инициализация VisionService с настройками S3."""
        try:
            # Создаем настройки S3 из конфигурации бота
            s3_settings = None
            if hasattr(settings, 'S3_ENDPOINT_URL') and settings.S3_ENDPOINT_URL:
                s3_settings = ApiS3Settings()
                s3_settings.S3_ENDPOINT_URL = settings.S3_ENDPOINT_URL
                s3_settings.S3_ACCESS_KEY_ID = getattr(settings, 'S3_ACCESS_KEY_ID', '')
                s3_settings.S3_SECRET_ACCESS_KEY = getattr(settings, 'S3_SECRET_ACCESS_KEY', '')
                s3_settings.S3_BUCKET = getattr(settings, 'S3_BUCKET', 'uploads')
                s3_settings.S3_REGION = getattr(settings, 'S3_REGION', 'us-east-1')
            
            self.vision_service = create_vision_service(s3_settings)
            logger.info("VisionService создан с настройками S3")
        except Exception as e:
            logger.error(f"Ошибка инициализации VisionService: {e}")
            self.vision_service = VisionService()  # Fallback без S3
    
    async def download_telegram_photo(self, message: Message, photo_size: PhotoSize) -> bytes:
        """
        Скачивает фото из Telegram.
        
        Args:
            message: Сообщение с фото
            photo_size: Размер фото для скачивания
            
        Returns:
            Бинарные данные изображения
            
        Raises:
            Exception: При ошибке загрузки
        """
        try:
            if not self.vision_service:
                raise Exception("VisionService не инициализирован")
            
            bot_token = settings.TELEGRAM_TOKEN
            file_id = photo_size.file_id
            
            logger.info(f"Скачивание фото из Telegram: {file_id}")
            image_data = await self.vision_service.download_telegram_photo(bot_token, file_id)
            
            logger.info(f"Фото загружено: {len(image_data)} байт")
            return image_data
            
        except Exception as e:
            logger.error(f"Ошибка скачивания фото {file_id}: {e}")
            raise
    
    async def process_telegram_images(self, images_data: List[bytes]) -> List[str]:
        """
        Обрабатывает список изображений и конвертирует в base64 data URLs.
        
        Args:
            images_data: Список бинарных данных изображений
            
        Returns:
            Список base64 data URLs
            
        Raises:
            Exception: При ошибке обработки
        """
        try:
            if not self.vision_service:
                raise Exception("VisionService не инициализирован")
            
            logger.info(f"Обработка {len(images_data)} изображений")
            data_urls = self.vision_service.convert_telegram_images_to_base64(images_data)
            
            logger.info(f"Обработано {len(data_urls)} изображений в base64")
            return data_urls
            
        except Exception as e:
            logger.error(f"Ошибка обработки изображений: {e}")
            raise
    
    def create_vision_messages(self, text_prompt: str, base64_images: List[str]) -> List[Dict[str, Any]]:
        """
        Создает массив сообщений для vision API в формате OpenAI.
        
        Args:
            text_prompt: Текстовый запрос
            base64_images: Список base64 data URLs
            
        Returns:
            Массив сообщений для API
        """
        content = []
        
        # Добавляем текстовую часть
        if text_prompt:
            content.append({
                "type": "text",
                "text": text_prompt
            })
        
        # Добавляем изображения
        for img_base64 in base64_images:
            content.append({
                "type": "image",
                "image_url": {
                    "url": img_base64
                }
            })
        
        return [
            {
                "role": "user",
                "content": content
            }
        ]
    
    async def _safe_api_call_with_flood_control(
        self,
        api_call_func: Callable[..., Awaitable[str]],
        chat_id: int,
        *args,
        max_retries: int = 3,
        base_delay: float = 5.0,
        **kwargs
    ) -> str:
        """
        Безопасный вызов API с обработкой flood control ошибок.
        
        Args:
            api_call_func: Функция для вызова API
            chat_id: ID чата для отслеживания задержек
            *args: Аргументы для функции API
            max_retries: Максимальное количество повторных попыток
            base_delay: Базовая задержка между попытками
            **kwargs: Дополнительные аргументы для функции API
            
        Returns:
            Результат вызова API
            
        Raises:
            Exception: После исчерпания всех попыток
        """
        last_exception = None
        
        for attempt in range(max_retries + 1):
            try:
                # Проверяем, нужно ли ждать из-за предыдущих flood control ошибок
                if chat_id in self._flood_control_delays:
                    delay = self._flood_control_delays[chat_id]
                    if delay > 0:
                        logger.info(f"Ожидание {delay:.1f}s из-за предыдущего flood control в чате {chat_id}")
                        await asyncio.sleep(delay)
                        # Уменьшаем задержку для следующего раза
                        self._flood_control_delays[chat_id] = max(0, delay - base_delay)
                
                # Выполняем API вызов
                result = await api_call_func(*args, **kwargs)
                
                # Успешный вызов - очищаем задержки
                if chat_id in self._flood_control_delays:
                    del self._flood_control_delays[chat_id]
                
                return result
                
            except TelegramRetryAfter as e:
                retry_after = e.retry_after
                last_exception = e
                
                logger.warning(
                    f"Flood control в vision API для чата {chat_id}. "
                    f"Retry after: {retry_after}s. Попытка {attempt + 1}/{max_retries + 1}"
                )
                
                # Сохраняем задержку для будущих вызовов
                self._flood_control_delays[chat_id] = retry_after + base_delay
                
                if attempt < max_retries:
                    # Ждем указанное время + дополнительная задержка
                    wait_time = retry_after + (attempt + 1) * base_delay  # Экспоненциальный backoff
                    logger.info(f"Ожидание {wait_time}s перед повторной попыткой...")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"Превышен лимит попыток для vision API в чате {chat_id}")
                    
            except Exception as e:
                last_exception = e
                logger.error(f"Неожиданная ошибка в vision API: {e}")
                
                if attempt < max_retries:
                    wait_time = base_delay * (attempt + 1)  # Простой backoff
                    await asyncio.sleep(wait_time)
                else:
                    break
        
        # Если дошли сюда, значит все попытки исчерпаны
        raise last_exception or Exception("Неизвестная ошибка в vision API")
    
    def _validate_and_enhance_vision_response(self, response_text: str, prompt_type: str = "default") -> str:
        """
        Валидирует ответ vision API и при необходимости улучшает его.
        
        Args:
            response_text: Исходный ответ от API
            prompt_type: Тип промпта для контекста
            
        Returns:
            Валидированный и при необходимости дополненный ответ
        """
        if not response_text or not response_text.strip():
            return "⚠️ AI не смог проанализировать изображение. Попробуйте с другим изображением или повторите запрос."
        
        cleaned_response = response_text.strip()
        
        # Проверяем минимальную длину
        if len(cleaned_response) < MIN_VISION_RESPONSE_LENGTH:
            logger.warning(f"Vision ответ слишком короткий: {len(cleaned_response)} символов (минимум {MIN_VISION_RESPONSE_LENGTH})")
            
            # Дополняем короткий ответ
            enhanced_response = f"""🔍 **Анализ изображения:**

{cleaned_response}

⚠️ *Примечание: Ответ был краток. Для более детального анализа попробуйте переформулировать вопрос или загрузить изображение лучшего качества.*"""
            
            return enhanced_response
        
        # Проверяем максимальную длину (логируем, но не обрезаем - отправка разобьет на части)
        if len(cleaned_response) > MAX_VISION_RESPONSE_LENGTH:
            logger.info(f"Vision ответ длинный: {len(cleaned_response)} символов (будет разбит при отправке)")
        
        return cleaned_response

    def _create_flood_control_response(self, retry_after: int, images_count: int = 0) -> VisionResponse:
        """Создает VisionResponse для flood control ошибки."""
        return VisionResponse(
            text_response=(
                f"⏳ Ограничение скорости API. Повторите запрос через {retry_after} секунд.\n\n"
                f"Telegram ограничивает частоту запросов для предотвращения спама. "
                f"Это нормальная защитная мера."
            ),
            has_images=images_count > 0,
            images_count=images_count,
            processed_successfully=False,
            error_message=f"Flood control: retry after {retry_after}s",
            is_flood_control_error=True,
            retry_after=retry_after
        )
    
    async def process_single_image(
        self,
        message: Message,
        user: User,
        caption: Optional[str] = None,
        on_chunk_callback: Optional[Callable[[str, str], Awaitable[None]]] = None,
        bot: Optional[Bot] = None
    ) -> VisionResponse:
        """
        Обрабатывает одно изображение из Telegram сообщения.
        
        Args:
            message: Сообщение с изображением
            user: Пользователь для API
            caption: Текстовая подпись к изображению
            on_chunk_callback: Callback для streaming ответа
            bot: Bot объект для typing статуса (опционально)
            
        Returns:
            VisionResponse с результатом обработки
        """
        # Создаем TypingManager если передан bot
        typing_manager = None
        if bot and hasattr(message, 'chat'):
            try:
                typing_manager = TypingManager(bot, message.chat.id)
                await typing_manager.start_typing()
            except Exception as e:
                logger.warning(f"Не удалось запустить typing для single image: {e}")
        
        try:
            if not message.photo:
                return VisionResponse(
                    text_response="Изображение не найдено в сообщении",
                    has_images=False,
                    images_count=0,
                    processed_successfully=False,
                    error_message="Отсутствует фото в сообщении"
                )
            
            # Берем самое большое фото
            largest_photo = message.photo[-1]
            
            # Скачиваем изображение
            image_data = await self.download_telegram_photo(message, largest_photo)
            
            # Обрабатываем в base64
            base64_images = await self.process_telegram_images([image_data])
            
            if not base64_images:
                return VisionResponse(
                    text_response="Не удалось обработать изображение",
                    has_images=True,
                    images_count=0,
                    processed_successfully=False,
                    error_message="Ошибка конвертации изображения"
                )
            
            # Формируем запрос с улучшенным промптом
            text_prompt = caption or DEFAULT_SINGLE_IMAGE_PROMPT
            messages = self.create_vision_messages(text_prompt, base64_images)
            
            # Получаем модель пользователя
            model = user.preferred_text_model_id or "openai/gpt-4o"
            
            # Отправляем в API с streaming и flood control
            try:
                chat_id = message.chat.id if hasattr(message, 'chat') else 0
                response_text = await self._safe_api_call_with_flood_control(
                    self.mitai_api.generate_text_streaming,
                    chat_id,
                    messages=messages,
                    user=user,
                    model=model,
                    on_chunk_callback=on_chunk_callback
                )
                
                # Валидируем и улучшаем ответ
                validated_response = self._validate_and_enhance_vision_response(
                    response_text, "single_image"
                )
                
                return VisionResponse(
                    text_response=validated_response,
                    has_images=True,
                    images_count=1,
                    processed_successfully=True
                )
                
            except TelegramRetryAfter as e:
                logger.warning(f"Flood control в process_single_image: {e}")
                return self._create_flood_control_response(e.retry_after, 1)
            
        except Exception as e:
            logger.error(f"Ошибка обработки изображения: {e}")
            
            # Проверяем, является ли это flood control ошибкой
            if "retry after" in str(e).lower() or "too many requests" in str(e).lower():
                # Пытаемся извлечь время ожидания из сообщения
                import re
                match = re.search(r'retry after (\d+)', str(e).lower())
                retry_after = int(match.group(1)) if match else 60
                return self._create_flood_control_response(retry_after, 1)
            
            return VisionResponse(
                text_response=f"Ошибка обработки изображения: {str(e)}",
                has_images=True,
                images_count=0,
                processed_successfully=False,
                error_message=str(e)
            )
        finally:
            # Останавливаем typing
            if typing_manager:
                try:
                    await typing_manager.stop_typing()
                except Exception as e:
                    logger.debug(f"Ошибка остановки typing в single image: {e}")
    
    async def process_media_group(
        self,
        messages: List[Message],
        user: User,
        caption: Optional[str] = None,
        on_chunk_callback: Optional[Callable[[str, str], Awaitable[None]]] = None,
        bot: Optional[Bot] = None
    ) -> VisionResponse:
        """
        Обрабатывает группу медиа-файлов (до 10 изображений).
        
        Args:
            messages: Список сообщений с изображениями
            user: Пользователь для API
            caption: Общая подпись для группы
            on_chunk_callback: Callback для streaming ответа
            bot: Bot объект для typing статуса (опционально)
            
        Returns:
            VisionResponse с результатом обработки
        """
        # Создаем TypingManager если передан bot
        typing_manager = None
        if bot and messages and hasattr(messages[0], 'chat'):
            try:
                typing_manager = TypingManager(bot, messages[0].chat.id)
                await typing_manager.start_typing()
            except Exception as e:
                logger.warning(f"Не удалось запустить typing для media group: {e}")
        
        try:
            images_data = []
            processed_count = 0
            
            # Собираем все изображения из сообщений
            for msg in messages:
                if msg.photo:
                    try:
                        largest_photo = msg.photo[-1]
                        image_data = await self.download_telegram_photo(msg, largest_photo)
                        images_data.append(image_data)
                        processed_count += 1
                        
                        if processed_count >= 10:  # Лимит API
                            logger.warning("Достигнут лимит в 10 изображений, остальные пропущены")
                            break
                    except Exception as e:
                        logger.error(f"Ошибка загрузки изображения из группы: {e}")
                        continue
            
            if not images_data:
                return VisionResponse(
                    text_response="Не удалось загрузить изображения из группы",
                    has_images=True,
                    images_count=0,
                    processed_successfully=False,
                    error_message="Не найдено обрабатываемых изображений"
                )
            
            # Обрабатываем все изображения
            base64_images = await self.process_telegram_images(images_data)
            
            if not base64_images:
                return VisionResponse(
                    text_response="Не удалось обработать изображения из группы",
                    has_images=True,
                    images_count=len(images_data),
                    processed_successfully=False,
                    error_message="Ошибка конвертации изображений"
                )
            
            # Формируем запрос с улучшенным промптом для множественных изображений
            text_prompt = caption or DEFAULT_MULTIPLE_IMAGES_PROMPT.format(count=len(base64_images))
            vision_messages = self.create_vision_messages(text_prompt, base64_images)
            
            # Получаем модель пользователя
            model = user.preferred_text_model_id or "openai/gpt-4o"
            
            # Отправляем в API с streaming и flood control
            try:
                # Используем chat_id первого сообщения для координации flood control
                chat_id = messages[0].chat.id if messages and hasattr(messages[0], 'chat') else 0
                response_text = await self._safe_api_call_with_flood_control(
                    self.mitai_api.generate_text_streaming,
                    chat_id,
                    messages=vision_messages,
                    user=user,
                    model=model,
                    on_chunk_callback=on_chunk_callback
                )
                
                # Валидируем и улучшаем ответ
                validated_response = self._validate_and_enhance_vision_response(
                    response_text, "multiple_images"
                )
                
                return VisionResponse(
                    text_response=validated_response,
                    has_images=True,
                    images_count=len(base64_images),
                    processed_successfully=True
                )
                
            except TelegramRetryAfter as e:
                logger.warning(f"Flood control в process_media_group: {e}")
                return self._create_flood_control_response(e.retry_after, len(base64_images))
            
        except Exception as e:
            logger.error(f"Ошибка обработки медиа-группы: {e}")
            
            # Проверяем, является ли это flood control ошибкой
            if "retry after" in str(e).lower() or "too many requests" in str(e).lower():
                # Пытаемся извлечь время ожидания из сообщения
                import re
                match = re.search(r'retry after (\d+)', str(e).lower())
                retry_after = int(match.group(1)) if match else 60
                return self._create_flood_control_response(retry_after, len(messages))
            
            return VisionResponse(
                text_response=f"Ошибка обработки группы изображений: {str(e)}",
                has_images=True,
                images_count=len(messages),
                processed_successfully=False,
                error_message=str(e)
            )
        finally:
            # Останавливаем typing
            if typing_manager:
                try:
                    await typing_manager.stop_typing()
                except Exception as e:
                    logger.debug(f"Ошибка остановки typing в media group: {e}")
    
    async def validate_image_document(self, message: Message) -> bool:
        """
        Проверяет, является ли документ изображением.
        
        Args:
            message: Сообщение с документом
            
        Returns:
            True если документ является поддерживаемым изображением
        """
        try:
            if not message.document:
                return False
            
            # Проверяем MIME тип
            mime_type = message.document.mime_type
            if not mime_type:
                return False
            
            supported_mime_types = {
                "image/jpeg", 
                "image/png", 
                "image/gif", 
                "image/webp", 
                "image/bmp"
            }
            
            return mime_type.lower() in supported_mime_types
            
        except Exception as e:
            logger.error(f"Ошибка валидации документа: {e}")
            return False
    
    async def process_image_document(
        self,
        message: Message,
        user: User,
        caption: Optional[str] = None,
        on_chunk_callback: Optional[Callable[[str, str], Awaitable[None]]] = None,
        bot: Optional[Bot] = None
    ) -> VisionResponse:
        """
        Обрабатывает изображение, отправленное как документ.
        
        Args:
            message: Сообщение с документом
            user: Пользователь для API
            caption: Текстовая подпись
            on_chunk_callback: Callback для streaming ответа
            bot: Bot объект для typing статуса (опционально)
            
        Returns:
            VisionResponse с результатом обработки
        """
        # Создаем TypingManager если передан bot
        typing_manager = None
        if bot and hasattr(message, 'chat'):
            try:
                typing_manager = TypingManager(bot, message.chat.id)
                await typing_manager.start_typing()
            except Exception as e:
                logger.warning(f"Не удалось запустить typing для image document: {e}")
        
        try:
            if not message.document or not await self.validate_image_document(message):
                return VisionResponse(
                    text_response="Документ не является поддерживаемым изображением",
                    has_images=False,
                    images_count=0,
                    processed_successfully=False,
                    error_message="Неподдерживаемый тип документа"
                )
            
            # Скачиваем документ через Telegram API
            bot_token = settings.TELEGRAM_TOKEN
            image_data = await self.vision_service.download_telegram_photo(bot_token, message.document.file_id)
            
            # Обрабатываем в base64
            base64_images = await self.process_telegram_images([image_data])
            
            if not base64_images:
                return VisionResponse(
                    text_response="Не удалось обработать изображение из документа",
                    has_images=True,
                    images_count=0,
                    processed_successfully=False,
                    error_message="Ошибка конвертации документа"
                )
            
            # Формируем запрос с улучшенным промптом для документа
            doc_name = message.document.file_name or "изображение"
            text_prompt = caption or DEFAULT_DOCUMENT_IMAGE_PROMPT.format(filename=doc_name)
            vision_messages = self.create_vision_messages(text_prompt, base64_images)
            
            # Получаем модель пользователя
            model = user.preferred_text_model_id or "openai/gpt-4o"
            
            # Отправляем в API с streaming и flood control
            try:
                chat_id = message.chat.id if hasattr(message, 'chat') else 0
                response_text = await self._safe_api_call_with_flood_control(
                    self.mitai_api.generate_text_streaming,
                    chat_id,
                    messages=vision_messages,
                    user=user,
                    model=model,
                    on_chunk_callback=on_chunk_callback
                )
                
                # Валидируем и улучшаем ответ
                validated_response = self._validate_and_enhance_vision_response(
                    response_text, "document_image"
                )
                
                return VisionResponse(
                    text_response=validated_response,
                    has_images=True,
                    images_count=1,
                    processed_successfully=True
                )
                
            except TelegramRetryAfter as e:
                logger.warning(f"Flood control в process_image_document: {e}")
                return self._create_flood_control_response(e.retry_after, 1)
            
        except Exception as e:
            logger.error(f"Ошибка обработки изображения из документа: {e}")
            
            # Проверяем, является ли это flood control ошибкой
            if "retry after" in str(e).lower() or "too many requests" in str(e).lower():
                # Пытаемся извлечь время ожидания из сообщения
                import re
                match = re.search(r'retry after (\d+)', str(e).lower())
                retry_after = int(match.group(1)) if match else 60
                return self._create_flood_control_response(retry_after, 1)
            
            return VisionResponse(
                text_response=f"Ошибка обработки документа: {str(e)}",
                has_images=True,
                images_count=0,
                processed_successfully=False,
                error_message=str(e)
            )
        finally:
            # Останавливаем typing
            if typing_manager:
                try:
                    await typing_manager.stop_typing()
                except Exception as e:
                    logger.debug(f"Ошибка остановки typing в image document: {e}")
    
    async def close(self):
        """Закрытие ресурсов сервиса."""
        if self.vision_service:
            await self.vision_service.close()


# Глобальный экземпляр сервиса
# Создается с существующим mitai_api_service
from .mitai_api import mitai_api_service
vision_bot_service = VisionBotService(mitai_api_service)