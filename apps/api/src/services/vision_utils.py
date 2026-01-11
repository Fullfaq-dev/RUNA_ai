"""Утилиты для обработки изображений с поддержкой vision API."""

from __future__ import annotations

import asyncio
import base64
import io
import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple, Union

import aiohttp
from PIL import Image, ImageOps

from apps.api.src.config.s3 import ApiS3Settings
from apps.api.src.services.s3 import S3Client


logger = logging.getLogger(__name__)

# Константы для обработки изображений
MAX_IMAGE_SIZE_MB = 20  # Максимальный размер изображения в МБ
MAX_IMAGE_WIDTH = 2048  # Максимальная ширина для сжатия
MAX_IMAGE_HEIGHT = 2048  # Максимальная высота для сжатия
SUPPORTED_FORMATS = {'JPEG', 'PNG', 'GIF', 'WEBP', 'BMP'}
THUMBNAIL_MAX_WIDTH = 800
THUMBNAIL_MAX_HEIGHT = 800

# Магические байты для определения формата изображения
MAGIC_BYTES = {
    b'\xff\xd8\xff': 'JPEG',
    b'\x89PNG\r\n\x1a\n': 'PNG', 
    b'GIF87a': 'GIF',
    b'GIF89a': 'GIF',
    b'RIFF': 'WEBP',  # Нужна дополнительная проверка
    b'BM': 'BMP',
}


@dataclass
class ImageInfo:
    """Метаданные изображения."""
    width: int
    height: int
    format: str
    size_bytes: int
    mode: str
    has_transparency: bool


@dataclass
class ProcessedImage:
    """Результат обработки изображения."""
    data: bytes
    format: str
    size_bytes: int
    width: int
    height: int
    was_compressed: bool = False
    original_size_bytes: Optional[int] = None


class VisionError(Exception):
    """Базовая ошибка для vision утилит."""
    pass


class ImageFormatError(VisionError):
    """Ошибка неподдерживаемого формата изображения."""
    pass


class ImageSizeError(VisionError):
    """Ошибка размера изображения."""
    pass


class TelegramError(VisionError):
    """Ошибка при работе с Telegram API."""
    pass


def extract_base64_from_data_url(data_url: str) -> str:
    """
    Извлекает base64 данные из data URL.
    
    Args:
        data_url: URL вида 'data:image/jpeg;base64,/9j/4AAQSkZJRgABA...'
        
    Returns:
        Строка base64 без префикса
        
    Raises:
        ValueError: Если URL имеет неверный формат
    """
    logger.debug(f"Извлечение base64 из data URL, длина: {len(data_url)}")
    
    match = re.match(r'^data:image/[^;]+;base64,(.+)', data_url)
    if not match:
        raise ValueError("Неверный формат data URL")
    
    base64_data = match.group(1)
    logger.debug(f"Извлечен base64, длина: {len(base64_data)}")
    return base64_data


def detect_image_format(image_data: bytes) -> str:
    """
    Определяет формат изображения по магическим байтам.
    
    Args:
        image_data: Бинарные данные изображения
        
    Returns:
        Формат изображения (JPEG, PNG, GIF, WEBP, BMP)
        
    Raises:
        ImageFormatError: Если формат не поддерживается
    """
    if len(image_data) < 12:
        raise ImageFormatError("Слишком мало данных для определения формата")
    
    # Проверяем магические байты
    for magic_bytes, format_name in MAGIC_BYTES.items():
        if image_data.startswith(magic_bytes):
            # Дополнительная проверка для WEBP
            if format_name == 'WEBP' and b'WEBP' not in image_data[:12]:
                continue
            logger.debug(f"Обнаружен формат: {format_name}")
            return format_name
    
    # Пытаемся определить через Pillow как fallback
    try:
        with Image.open(io.BytesIO(image_data)) as img:
            format_name = img.format
            if format_name in SUPPORTED_FORMATS:
                logger.debug(f"Формат определен через Pillow: {format_name}")
                return format_name
    except Exception as e:
        logger.warning(f"Ошибка определения формата через Pillow: {e}")
    
    raise ImageFormatError("Неподдерживаемый формат изображения")


def validate_image_size(image_data: bytes, max_size_mb: int = MAX_IMAGE_SIZE_MB) -> None:
    """
    Проверяет размер изображения.
    
    Args:
        image_data: Бинарные данные изображения
        max_size_mb: Максимальный размер в МБ
        
    Raises:
        ImageSizeError: Если размер превышает лимит
    """
    size_mb = len(image_data) / (1024 * 1024)
    
    if size_mb > max_size_mb:
        raise ImageSizeError(
            f"Размер изображения {size_mb:.2f} МБ превышает лимит {max_size_mb} МБ"
        )
    
    logger.debug(f"Размер изображения: {size_mb:.2f} МБ (в пределах лимита)")


def create_image_thumbnail(
    image_data: bytes, 
    max_width: int = THUMBNAIL_MAX_WIDTH, 
    max_height: int = THUMBNAIL_MAX_HEIGHT
) -> bytes:
    """
    Создает превью изображения.
    
    Args:
        image_data: Исходные данные изображения
        max_width: Максимальная ширина превью
        max_height: Максимальная высота превью
        
    Returns:
        Данные превью в формате JPEG
        
    Raises:
        VisionError: При ошибке создания превью
    """
    logger.debug(f"Создание превью {max_width}x{max_height}")
    
    try:
        with Image.open(io.BytesIO(image_data)) as img:
            # Переводим в RGB если необходимо
            if img.mode in ('RGBA', 'LA', 'P'):
                # Создаем белый фон для прозрачных изображений
                background = Image.new('RGB', img.size, (255, 255, 255))
                if 'transparency' in img.info:
                    background.paste(img, mask=img.convert('RGBA'))
                else:
                    background.paste(img)
                img = background
            elif img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Создаем превью с сохранением пропорций
            img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
            
            # Сохраняем в буфер
            buffer = io.BytesIO()
            img.save(buffer, format='JPEG', quality=95, optimize=True)
            
            thumbnail_data = buffer.getvalue()
            logger.info(f"Создано превью: {img.width}x{img.height}, размер: {len(thumbnail_data)} байт")
            
            return thumbnail_data
            
    except Exception as e:
        logger.error(f"Ошибка создания превью: {e}")
        raise VisionError(f"Не удалось создать превью: {e}")


class VisionService:
    """Сервис для обработки изображений и работы с vision API."""
    
    def __init__(self, s3_client: Optional[S3Client] = None):
        """
        Инициализация сервиса.
        
        Args:
            s3_client: Клиент S3 для работы с хранилищем
        """
        self.s3_client = s3_client
        self.session = None
        logger.info("VisionService инициализирован")
    
    def _ensure_session(self):
        """Создает HTTP сессию если она еще не создана."""
        if self.session is None:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
        return self.session
    
    async def close(self):
        """Закрытие ресурсов сервиса."""
        if hasattr(self, 'session') and self.session is not None:
            await self.session.close()
    
    async def download_image_from_s3(self, s3_key: str) -> bytes:
        """
        Скачивает изображение из S3.
        
        Args:
            s3_key: Ключ файла в S3
            
        Returns:
            Бинарные данные изображения
            
        Raises:
            VisionError: При ошибке загрузки
        """
        if not self.s3_client:
            raise VisionError("S3 клиент не настроен")
        
        logger.debug(f"Загрузка изображения из S3: {s3_key}")
        
        try:
            # Получаем presigned URL для загрузки
            download_url = await self.s3_client.presign_get(s3_key, expires_in=300)
            
            # Загружаем файл
            session = self._ensure_session()
            async with session.get(download_url) as response:
                if response.status != 200:
                    raise VisionError(f"Ошибка загрузки из S3: HTTP {response.status}")
                
                image_data = await response.read()
                
            logger.info(f"Загружено из S3: {s3_key}, размер: {len(image_data)} байт")
            return image_data
            
        except Exception as e:
            logger.error(f"Ошибка загрузки из S3 {s3_key}: {e}")
            raise VisionError(f"Не удалось загрузить изображение из S3: {e}")
    
    def encode_image_to_base64(self, image_data: bytes) -> str:
        """
        Кодирует изображение в base64 data URL.
        
        Args:
            image_data: Бинарные данные изображения
            
        Returns:
            Base64 data URL вида 'data:image/jpeg;base64,/9j/4AAQSkZJRgABA...'
            
        Raises:
            VisionError: При ошибке кодирования
        """
        logger.debug(f"Кодирование изображения в base64, размер: {len(image_data)} байт")
        
        try:
            # Определяем формат
            image_format = detect_image_format(image_data)
            
            # Кодируем в base64
            base64_data = base64.b64encode(image_data).decode('utf-8')
            
            # Определяем MIME type
            mime_type = {
                'JPEG': 'image/jpeg',
                'PNG': 'image/png', 
                'GIF': 'image/gif',
                'WEBP': 'image/webp',
                'BMP': 'image/bmp'
            }.get(image_format, 'image/jpeg')
            
            data_url = f"data:{mime_type};base64,{base64_data}"
            logger.debug(f"Создан data URL, общая длина: {len(data_url)}")
            
            return data_url
            
        except Exception as e:
            logger.error(f"Ошибка кодирования в base64: {e}")
            raise VisionError(f"Не удалось закодировать изображение: {e}")
    
    def validate_image_format(self, image_data: bytes) -> bool:
        """
        Проверяет, поддерживается ли формат изображения.
        
        Args:
            image_data: Бинарные данные изображения
            
        Returns:
            True если формат поддерживается
            
        Raises:
            ImageFormatError: Если формат не поддерживается
        """
        try:
            format_name = detect_image_format(image_data)
            supported = format_name in SUPPORTED_FORMATS
            
            if not supported:
                raise ImageFormatError(f"Формат {format_name} не поддерживается")
            
            logger.debug(f"Формат {format_name} поддерживается")
            return True
            
        except ImageFormatError:
            raise
        except Exception as e:
            logger.error(f"Ошибка валидации формата: {e}")
            raise ImageFormatError(f"Не удалось проверить формат изображения: {e}")
    
    def compress_image_if_needed(
        self, 
        image_data: bytes, 
        max_size: int = MAX_IMAGE_SIZE_MB * 1024 * 1024
    ) -> ProcessedImage:
        """
        Сжимает изображение если его размер превышает лимит.
        
        Args:
            image_data: Исходные данные изображения
            max_size: Максимальный размер в байтах
            
        Returns:
            ProcessedImage с результатом обработки
            
        Raises:
            VisionError: При ошибке сжатия
        """
        original_size = len(image_data)
        logger.debug(f"Проверка необходимости сжатия, размер: {original_size} байт, лимит: {max_size} байт")
        
        if original_size <= max_size:
            # Сжатие не требуется
            try:
                img_info = self.get_image_info(image_data)
                return ProcessedImage(
                    data=image_data,
                    format=img_info.format,
                    size_bytes=original_size,
                    width=img_info.width,
                    height=img_info.height,
                    was_compressed=False
                )
            except Exception as e:
                logger.error(f"Ошибка получения информации об изображении: {e}")
                raise VisionError(f"Не удалось обработать изображение: {e}")
        
        # Нужно сжатие
        logger.info(f"Требуется сжатие изображения: {original_size} > {max_size}")
        
        try:
            with Image.open(io.BytesIO(image_data)) as img:
                original_format = img.format
                
                # Переводим в RGB если нужно для JPEG
                if img.mode in ('RGBA', 'LA', 'P') and original_format == 'JPEG':
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    if 'transparency' in img.info:
                        background.paste(img, mask=img.convert('RGBA'))
                    else:
                        background.paste(img)
                    img = background
                
                # Сжимаем размеры если слишком большие
                if img.width > MAX_IMAGE_WIDTH or img.height > MAX_IMAGE_HEIGHT:
                    img.thumbnail((MAX_IMAGE_WIDTH, MAX_IMAGE_HEIGHT), Image.Resampling.LANCZOS)
                    logger.debug(f"Размер изменен до: {img.width}x{img.height}")
                
                # Пробуем разные уровни качества
                for quality in [85, 75, 60, 45, 30]:
                    buffer = io.BytesIO()
                    save_format = original_format if original_format in ['JPEG', 'PNG', 'WEBP'] else 'JPEG'
                    
                    if save_format == 'JPEG':
                        img.save(buffer, format=save_format, quality=quality, optimize=True)
                    elif save_format == 'PNG':
                        img.save(buffer, format=save_format, optimize=True)
                    elif save_format == 'WEBP':
                        img.save(buffer, format=save_format, quality=quality, optimize=True)
                    else:
                        img.save(buffer, format='JPEG', quality=quality, optimize=True)
                        save_format = 'JPEG'
                    
                    compressed_data = buffer.getvalue()
                    
                    if len(compressed_data) <= max_size:
                        compression_ratio = (original_size - len(compressed_data)) / original_size * 100
                        logger.info(
                            f"Сжатие завершено: {original_size} -> {len(compressed_data)} байт "
                            f"({compression_ratio:.1f}% экономии), качество: {quality}"
                        )
                        
                        return ProcessedImage(
                            data=compressed_data,
                            format=save_format,
                            size_bytes=len(compressed_data),
                            width=img.width,
                            height=img.height,
                            was_compressed=True,
                            original_size_bytes=original_size
                        )
                
                # Если даже с минимальным качеством не получается
                final_data = buffer.getvalue()
                logger.warning(
                    f"Не удалось сжать до требуемого размера. "
                    f"Финальный размер: {len(final_data)} байт (лимит: {max_size})"
                )
                
                return ProcessedImage(
                    data=final_data,
                    format=save_format,
                    size_bytes=len(final_data),
                    width=img.width,
                    height=img.height,
                    was_compressed=True,
                    original_size_bytes=original_size
                )
                
        except Exception as e:
            logger.error(f"Ошибка сжатия изображения: {e}")
            raise VisionError(f"Не удалось сжать изображение: {e}")
    
    def get_image_info(self, image_data: bytes) -> ImageInfo:
        """
        Получает метаданные изображения.
        
        Args:
            image_data: Бинарные данные изображения
            
        Returns:
            ImageInfo с метаданными
            
        Raises:
            VisionError: При ошибке чтения изображения
        """
        logger.debug(f"Получение информации об изображении, размер: {len(image_data)} байт")
        
        try:
            with Image.open(io.BytesIO(image_data)) as img:
                # Проверяем наличие прозрачности
                has_transparency = (
                    img.mode in ('RGBA', 'LA') or
                    'transparency' in img.info or
                    (img.mode == 'P' and 'transparency' in img.info)
                )
                
                info = ImageInfo(
                    width=img.width,
                    height=img.height,
                    format=img.format,
                    size_bytes=len(image_data),
                    mode=img.mode,
                    has_transparency=has_transparency
                )
                
                logger.debug(
                    f"Информация об изображении: {info.width}x{info.height}, "
                    f"формат: {info.format}, режим: {info.mode}, "
                    f"прозрачность: {info.has_transparency}"
                )
                
                return info
                
        except Exception as e:
            logger.error(f"Ошибка получения информации об изображении: {e}")
            raise VisionError(f"Не удалось прочитать изображение: {e}")
    
    async def download_telegram_photo(self, bot_token: str, file_id: str) -> bytes:
        """
        Скачивает фото из Telegram.
        
        Args:
            bot_token: Токен бота Telegram
            file_id: ID файла в Telegram
            
        Returns:
            Бинарные данные изображения
            
        Raises:
            TelegramError: При ошибке загрузки
        """
        logger.debug(f"Загрузка фото из Telegram: {file_id}")
        
        try:
            # Получаем информацию о файле
            get_file_url = f"https://api.telegram.org/bot{bot_token}/getFile"
            session = self._ensure_session()
            async with session.post(get_file_url, json={"file_id": file_id}) as response:
                if response.status != 200:
                    raise TelegramError(f"Ошибка getFile: HTTP {response.status}")
                
                result = await response.json()
                if not result.get("ok"):
                    raise TelegramError(f"Telegram API ошибка: {result.get('description')}")
                
                file_path = result["result"]["file_path"]
            
            # Скачиваем файл
            download_url = f"https://api.telegram.org/file/bot{bot_token}/{file_path}"
            session = self._ensure_session()
            async with session.get(download_url) as response:
                if response.status != 200:
                    raise TelegramError(f"Ошибка загрузки файла: HTTP {response.status}")
                
                image_data = await response.read()
            
            logger.info(f"Загружено из Telegram: {file_id}, размер: {len(image_data)} байт")
            return image_data
            
        except TelegramError:
            raise
        except Exception as e:
            logger.error(f"Ошибка загрузки из Telegram {file_id}: {e}")
            raise TelegramError(f"Не удалось загрузить фото из Telegram: {e}")
    
    async def process_telegram_media_group(self, media_files: List[Dict[str, Any]]) -> List[bytes]:
        """
        Обрабатывает группу медиа файлов из Telegram.
        
        Args:
            media_files: Список словарей с данными медиа файлов
                        Каждый содержит: {"file_id": str, "bot_token": str}
            
        Returns:
            Список бинарных данных изображений
            
        Raises:
            TelegramError: При ошибке обработки
        """
        logger.info(f"Обработка группы медиа из Telegram: {len(media_files)} файлов")
        
        if not media_files:
            return []
        
        try:
            # Загружаем все файлы параллельно
            tasks = [
                self.download_telegram_photo(media["bot_token"], media["file_id"])
                for media in media_files
            ]
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Обрабатываем результаты
            images = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"Ошибка загрузки медиа {i}: {result}")
                    continue
                
                images.append(result)
            
            logger.info(f"Успешно обработано {len(images)} из {len(media_files)} медиа файлов")
            return images
            
        except Exception as e:
            logger.error(f"Ошибка обработки группы медиа: {e}")
            raise TelegramError(f"Не удалось обработать группу медиа: {e}")
    
    def convert_telegram_images_to_base64(self, images: List[bytes]) -> List[str]:
        """
        Конвертирует список изображений в base64 data URLs.
        
        Args:
            images: Список бинарных данных изображений
            
        Returns:
            Список base64 data URLs
            
        Raises:
            VisionError: При ошибке конвертации
        """
        logger.info(f"Конвертация {len(images)} изображений в base64")
        
        data_urls = []
        
        for i, image_data in enumerate(images):
            try:
                # Валидируем и при необходимости сжимаем
                self.validate_image_format(image_data)
                processed = self.compress_image_if_needed(image_data)
                
                # Кодируем в base64
                data_url = self.encode_image_to_base64(processed.data)
                data_urls.append(data_url)
                
                if processed.was_compressed:
                    logger.debug(f"Изображение {i} сжато: {processed.original_size_bytes} -> {processed.size_bytes} байт")
                
            except Exception as e:
                logger.error(f"Ошибка обработки изображения {i}: {e}")
                # Продолжаем обработку остальных изображений
                continue
        
        logger.info(f"Успешно конвертировано {len(data_urls)} изображений")
        return data_urls


def create_vision_service(s3_settings: Optional[ApiS3Settings] = None) -> VisionService:
    """
    Создает настроенный экземпляр VisionService.
    
    Args:
        s3_settings: Настройки S3, если нужна интеграция с хранилищем
        
    Returns:
        Настроенный VisionService
    """
    s3_client = None
    
    if s3_settings:
        s3_client = S3Client(
            endpoint_url=s3_settings.S3_ENDPOINT_URL,
            region_name=s3_settings.get_region(),
            access_key_id=s3_settings.S3_ACCESS_KEY_ID,
            secret_access_key=s3_settings.S3_SECRET_ACCESS_KEY,
            bucket=s3_settings.get_bucket() or "default",
            public_url=s3_settings.S3_PUBLIC_URL
        )
    
    return VisionService(s3_client=s3_client)


# Вспомогательные функции для быстрого использования

async def process_image_for_vision_api(
    image_data: bytes,
    max_size_mb: int = MAX_IMAGE_SIZE_MB,
    create_thumbnail: bool = False
) -> Dict[str, Any]:
    """
    Быстрая обработка изображения для vision API.
    
    Args:
        image_data: Исходные данные изображения
        max_size_mb: Максимальный размер в МБ
        create_thumbnail: Создавать ли превью
        
    Returns:
        Словарь с обработанными данными:
        {
            "base64_url": str,
            "info": ImageInfo,
            "thumbnail_base64": str (optional),
            "was_compressed": bool
        }
    """
    service = VisionService()
    
    try:
        # Валидируем формат
        service.validate_image_format(image_data)
        
        # Получаем информацию
        info = service.get_image_info(image_data)
        
        # Сжимаем если нужно
        processed = service.compress_image_if_needed(
            image_data, 
            max_size_mb * 1024 * 1024
        )
        
        # Кодируем в base64
        base64_url = service.encode_image_to_base64(processed.data)
        
        result = {
            "base64_url": base64_url,
            "info": info,
            "was_compressed": processed.was_compressed
        }
        
        # Создаем превью если нужно
        if create_thumbnail:
            thumbnail_data = create_image_thumbnail(processed.data)
            thumbnail_base64 = base64.b64encode(thumbnail_data).decode('utf-8')
            result["thumbnail_base64"] = f"data:image/jpeg;base64,{thumbnail_base64}"
        
        return result
        
    finally:
        await service.close()


__all__ = [
    'VisionService',
    'ImageInfo', 
    'ProcessedImage',
    'VisionError',
    'ImageFormatError', 
    'ImageSizeError',
    'TelegramError',
    'create_vision_service',
    'process_image_for_vision_api',
    'extract_base64_from_data_url',
    'detect_image_format',
    'validate_image_size',
    'create_image_thumbnail'
]