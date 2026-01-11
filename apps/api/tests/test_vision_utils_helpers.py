"""Utility функции и помощники для тестирования vision функций."""

import base64
import io
import random
import string
from typing import List, Dict, Any, Optional, Union
from PIL import Image, ImageDraw, ImageFont
from unittest.mock import MagicMock, AsyncMock
from aiogram.types import PhotoSize, Document, User, Chat, Message


class TestImageGenerator:
    """Генератор тестовых изображений для vision тестов."""
    
    @staticmethod
    def create_solid_color_image(
        width: int = 800,
        height: int = 600,
        color: Union[str, tuple] = 'red',
        format: str = 'JPEG',
        quality: int = 85
    ) -> bytes:
        """
        Создает изображение с фоном одного цвета.
        
        Args:
            width: Ширина изображения
            height: Высота изображения  
            color: Цвет фона (название или RGB tuple)
            format: Формат изображения (JPEG, PNG, WEBP, etc.)
            quality: Качество для JPEG (1-100)
            
        Returns:
            bytes: Бинарные данные изображения
        """
        img = Image.new('RGB', (width, height), color=color)
        buffer = io.BytesIO()
        
        if format.upper() == 'JPEG':
            img.save(buffer, format=format, quality=quality, optimize=True)
        else:
            img.save(buffer, format=format)
            
        return buffer.getvalue()
    
    @staticmethod
    def create_gradient_image(
        width: int = 800,
        height: int = 600,
        start_color: tuple = (255, 0, 0),
        end_color: tuple = (0, 0, 255),
        format: str = 'PNG'
    ) -> bytes:
        """Создает изображение с градиентом."""
        img = Image.new('RGB', (width, height))
        draw = ImageDraw.Draw(img)
        
        for y in range(height):
            ratio = y / height
            r = int(start_color[0] * (1 - ratio) + end_color[0] * ratio)
            g = int(start_color[1] * (1 - ratio) + end_color[1] * ratio)
            b = int(start_color[2] * (1 - ratio) + end_color[2] * ratio)
            
            draw.line([(0, y), (width, y)], fill=(r, g, b))
        
        buffer = io.BytesIO()
        img.save(buffer, format=format)
        return buffer.getvalue()
    
    @staticmethod
    def create_text_image(
        text: str = "Test Image",
        width: int = 800,
        height: int = 600,
        bg_color: tuple = (255, 255, 255),
        text_color: tuple = (0, 0, 0),
        font_size: int = 48,
        format: str = 'PNG'
    ) -> bytes:
        """Создает изображение с текстом."""
        img = Image.new('RGB', (width, height), color=bg_color)
        draw = ImageDraw.Draw(img)
        
        # Пытаемся использовать системный шрифт, fallback на default
        try:
            font = ImageFont.truetype("arial.ttf", font_size)
        except (OSError, IOError):
            try:
                font = ImageFont.load_default()
            except:
                font = None
        
        # Центрируем текст
        if font:
            bbox = draw.textbbox((0, 0), text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
        else:
            # Приблизительные размеры для default font
            text_width = len(text) * 6
            text_height = 11
        
        x = (width - text_width) // 2
        y = (height - text_height) // 2
        
        draw.text((x, y), text, fill=text_color, font=font)
        
        buffer = io.BytesIO()
        img.save(buffer, format=format)
        return buffer.getvalue()
    
    @staticmethod
    def create_geometric_shapes_image(
        width: int = 800,
        height: int = 600,
        shapes_count: int = 5,
        format: str = 'PNG'
    ) -> bytes:
        """Создает изображение с геометрическими фигурами."""
        img = Image.new('RGB', (width, height), color='white')
        draw = ImageDraw.Draw(img)
        
        colors = ['red', 'green', 'blue', 'yellow', 'purple', 'orange', 'cyan', 'pink']
        
        for _ in range(shapes_count):
            color = random.choice(colors)
            shape_type = random.choice(['rectangle', 'ellipse', 'polygon'])
            
            x1 = random.randint(0, width // 2)
            y1 = random.randint(0, height // 2)
            x2 = random.randint(x1 + 50, width)
            y2 = random.randint(y1 + 50, height)
            
            if shape_type == 'rectangle':
                draw.rectangle([x1, y1, x2, y2], fill=color, outline='black')
            elif shape_type == 'ellipse':
                draw.ellipse([x1, y1, x2, y2], fill=color, outline='black')
            elif shape_type == 'polygon':
                # Треугольник
                points = [(x1, y2), ((x1+x2)//2, y1), (x2, y2)]
                draw.polygon(points, fill=color, outline='black')
        
        buffer = io.BytesIO()
        img.save(buffer, format=format)
        return buffer.getvalue()
    
    @staticmethod
    def create_transparent_image(
        width: int = 400,
        height: int = 400,
        format: str = 'PNG'
    ) -> bytes:
        """Создает изображение с прозрачностью."""
        img = Image.new('RGBA', (width, height), color=(0, 0, 0, 0))  # Прозрачный фон
        draw = ImageDraw.Draw(img)
        
        # Рисуем полупрозрачный круг
        center_x, center_y = width // 2, height // 2
        radius = min(width, height) // 3
        
        draw.ellipse(
            [center_x - radius, center_y - radius, center_x + radius, center_y + radius],
            fill=(255, 0, 0, 128),  # Полупрозрачный красный
            outline=(255, 0, 0, 255)  # Непрозрачная граница
        )
        
        buffer = io.BytesIO()
        img.save(buffer, format=format)
        return buffer.getvalue()
    
    @classmethod
    def create_test_image_set(cls) -> Dict[str, bytes]:
        """Создает набор разнообразных тестовых изображений."""
        return {
            'small_red_jpeg': cls.create_solid_color_image(200, 150, 'red', 'JPEG', 80),
            'medium_blue_png': cls.create_solid_color_image(800, 600, 'blue', 'PNG'),
            'large_green_jpeg': cls.create_solid_color_image(2048, 1536, 'green', 'JPEG', 95),
            'gradient_rainbow': cls.create_gradient_image(600, 400, (255, 0, 0), (128, 0, 255)),
            'text_sample': cls.create_text_image("Vision Test", 512, 384),
            'shapes_colorful': cls.create_geometric_shapes_image(640, 480, 8),
            'transparent_circle': cls.create_transparent_image(300, 300),
            'webp_compressed': cls.create_solid_color_image(1024, 768, 'purple', 'WEBP')
        }


class Base64ImageHelper:
    """Помощник для работы с base64 изображениями."""
    
    @staticmethod
    def encode_image_to_data_url(image_data: bytes, mime_type: str = "image/jpeg") -> str:
        """
        Конвертирует бинарные данные изображения в data URL.
        
        Args:
            image_data: Бинарные данные
            mime_type: MIME тип (image/jpeg, image/png, etc.)
            
        Returns:
            str: Data URL вида 'data:image/jpeg;base64,/9j/4AAQ...'
        """
        b64_data = base64.b64encode(image_data).decode('utf-8')
        return f"data:{mime_type};base64,{b64_data}"
    
    @staticmethod
    def decode_data_url(data_url: str) -> tuple[bytes, str]:
        """
        Декодирует data URL обратно в бинарные данные.
        
        Args:
            data_url: Data URL строка
            
        Returns:
            tuple: (image_data, mime_type)
        """
        if not data_url.startswith('data:'):
            raise ValueError("Неверный формат data URL")
        
        header, b64_data = data_url.split(',', 1)
        mime_type = header.split(';')[0].replace('data:', '')
        image_data = base64.b64decode(b64_data)
        
        return image_data, mime_type
    
    @staticmethod
    def create_invalid_base64_urls() -> List[str]:
        """Создает набор невалидных base64 URL для негативных тестов."""
        return [
            "data:image/jpeg;base64,invalid_base64_data",
            "data:image/png;base64,",
            "not_a_data_url",
            "data:text/plain;base64,dGVzdA==",  # Не изображение
            "data:image/jpeg;base64,12345",  # Слишком короткие данные
            "data:image/unknown;base64,dGVzdA==",  # Неизвестный формат
        ]
    
    @classmethod
    def create_test_base64_images(cls) -> Dict[str, str]:
        """Создает набор тестовых base64 изображений."""
        test_images = TestImageGenerator.create_test_image_set()
        base64_images = {}
        
        mime_mapping = {
            'jpeg': 'image/jpeg',
            'jpg': 'image/jpeg', 
            'png': 'image/png',
            'webp': 'image/webp',
            'gif': 'image/gif'
        }
        
        for name, image_data in test_images.items():
            # Определяем MIME тип по названию
            format_hint = name.split('_')[-1] if '_' in name else 'jpeg'
            mime_type = mime_mapping.get(format_hint, 'image/jpeg')
            
            base64_url = cls.encode_image_to_data_url(image_data, mime_type)
            base64_images[name] = base64_url
        
        return base64_images


class TelegramMockFactory:
    """Фабрика для создания mock объектов Telegram API."""
    
    @staticmethod
    def create_mock_user(
        user_id: int = 123456789,
        username: str = "testuser",
        first_name: str = "Test",
        last_name: str = "User"
    ) -> User:
        """Создает mock Telegram пользователя."""
        user = MagicMock(spec=User)
        user.id = user_id
        user.username = username
        user.first_name = first_name
        user.last_name = last_name
        user.language_code = "ru"
        user.is_bot = False
        return user
    
    @staticmethod
    def create_mock_chat(chat_id: int = -100123456789, chat_type: str = "private") -> Chat:
        """Создает mock Telegram чата."""
        chat = MagicMock(spec=Chat)
        chat.id = chat_id
        chat.type = chat_type
        chat.title = "Test Chat" if chat_type != "private" else None
        return chat
    
    @staticmethod
    def create_mock_photo(
        file_id: str = "test_photo_123",
        width: int = 800,
        height: int = 600,
        file_size: int = 50000
    ) -> PhotoSize:
        """Создает mock объект PhotoSize."""
        photo = MagicMock(spec=PhotoSize)
        photo.file_id = file_id
        photo.file_unique_id = f"unique_{file_id}"
        photo.width = width
        photo.height = height
        photo.file_size = file_size
        return photo
    
    @staticmethod
    def create_mock_document(
        file_id: str = "test_doc_123",
        file_name: str = "image.jpg",
        mime_type: str = "image/jpeg",
        file_size: int = 100000
    ) -> Document:
        """Создает mock объект Document."""
        doc = MagicMock(spec=Document)
        doc.file_id = file_id
        doc.file_name = file_name
        doc.mime_type = mime_type
        doc.file_size = file_size
        return doc
    
    @staticmethod
    def create_mock_photo_message(
        user: User = None,
        chat: Chat = None,
        photos: List[PhotoSize] = None,
        caption: str = None,
        media_group_id: str = None
    ) -> Message:
        """Создает mock сообщения с фото."""
        if user is None:
            user = TelegramMockFactory.create_mock_user()
        if chat is None:
            chat = TelegramMockFactory.create_mock_chat()
        if photos is None:
            photos = [TelegramMockFactory.create_mock_photo()]
        
        message = MagicMock(spec=Message)
        message.from_user = user
        message.chat = chat
        message.photo = photos
        message.caption = caption
        message.media_group_id = media_group_id
        message.document = None
        message.answer = AsyncMock()
        message.bot = MagicMock()
        message.bot.delete_message = AsyncMock()
        
        return message
    
    @staticmethod
    def create_mock_document_message(
        user: User = None,
        chat: Chat = None,
        document: Document = None,
        caption: str = None
    ) -> Message:
        """Создает mock сообщения с документом."""
        if user is None:
            user = TelegramMockFactory.create_mock_user()
        if chat is None:
            chat = TelegramMockFactory.create_mock_chat()
        if document is None:
            document = TelegramMockFactory.create_mock_document()
        
        message = MagicMock(spec=Message)
        message.from_user = user
        message.chat = chat
        message.document = document
        message.caption = caption
        message.photo = None
        message.answer = AsyncMock()
        message.bot = MagicMock()
        message.bot.delete_message = AsyncMock()
        
        return message
    
    @classmethod
    def create_media_group_messages(
        cls,
        count: int = 3,
        media_group_id: str = "test_group_123",
        user: User = None,
        chat: Chat = None
    ) -> List[Message]:
        """Создает группу mock сообщений для media group."""
        if user is None:
            user = cls.create_mock_user()
        if chat is None:
            chat = cls.create_mock_chat()
        
        messages = []
        for i in range(count):
            photo = cls.create_mock_photo(f"photo_{i}", 800 + i*100, 600 + i*50)
            message = cls.create_mock_photo_message(
                user=user,
                chat=chat,
                photos=[photo],
                caption="Test media group" if i == 0 else None,  # Только первое с caption
                media_group_id=media_group_id
            )
            messages.append(message)
        
        return messages


class VisionTestDataFactory:
    """Фабрика для создания тестовых данных vision запросов."""
    
    @staticmethod
    def create_single_image_messages(
        text_prompt: str = "Опиши это изображение",
        image_url: str = None
    ) -> List[Dict[str, Any]]:
        """Создает сообщения с одним изображением."""
        if image_url is None:
            # Создаем простое тестовое изображение
            test_image = TestImageGenerator.create_solid_color_image(200, 200, 'red')
            image_url = Base64ImageHelper.encode_image_to_data_url(test_image)
        
        return [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": text_prompt},
                    {"type": "image_url", "image_url": {"url": image_url}}
                ]
            }
        ]
    
    @staticmethod
    def create_multiple_images_messages(
        text_prompt: str = "Сравни эти изображения",
        image_count: int = 3
    ) -> List[Dict[str, Any]]:
        """Создает сообщения с множественными изображениями."""
        content = [{"type": "text", "text": text_prompt}]
        
        colors = ['red', 'green', 'blue', 'yellow', 'purple']
        for i in range(image_count):
            color = colors[i % len(colors)]
            test_image = TestImageGenerator.create_solid_color_image(200, 200, color)
            image_url = Base64ImageHelper.encode_image_to_data_url(test_image)
            
            content.append({
                "type": "image_url",
                "image_url": {"url": image_url}
            })
        
        return [{"role": "user", "content": content}]
    
    @staticmethod
    def create_conversation_with_images(
        history_length: int = 3
    ) -> List[Dict[str, Any]]:
        """Создает диалог с изображениями."""
        messages = []
        
        # Системное сообщение
        messages.append({
            "role": "system",
            "content": "Ты - эксперт по анализу изображений."
        })
        
        for i in range(history_length):
            # Пользовательское сообщение с изображением
            test_image = TestImageGenerator.create_geometric_shapes_image(400, 300)
            image_url = Base64ImageHelper.encode_image_to_data_url(test_image)
            
            messages.append({
                "role": "user",
                "content": [
                    {"type": "text", "text": f"Что на изображении номер {i+1}?"},
                    {"type": "image_url", "image_url": {"url": image_url}}
                ]
            })
            
            # Ответ ассистента
            messages.append({
                "role": "assistant",
                "content": f"На изображении {i+1} я вижу различные геометрические фигуры разных цветов."
            })
        
        return messages
    
    @staticmethod
    def create_edge_case_messages() -> Dict[str, List[Dict[str, Any]]]:
        """Создает edge case сообщения для тестирования."""
        test_image = TestImageGenerator.create_solid_color_image(100, 100, 'black')
        valid_image_url = Base64ImageHelper.encode_image_to_data_url(test_image)
        
        return {
            "empty_content": [{"role": "user", "content": []}],
            
            "only_text": [{"role": "user", "content": [{"type": "text", "text": "Только текст"}]}],
            
            "only_images": [
                {
                    "role": "user", 
                    "content": [{"type": "image_url", "image_url": {"url": valid_image_url}}]
                }
            ],
            
            "invalid_image_url": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Тест"},
                        {"type": "image_url", "image_url": {"url": "invalid_url"}}
                    ]
                }
            ],
            
            "too_many_images": [
                {
                    "role": "user",
                    "content": [{"type": "text", "text": "Много изображений"}] + 
                              [{"type": "image_url", "image_url": {"url": valid_image_url}} for _ in range(15)]
                }
            ],
            
            "mixed_content_types": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Текст 1"},
                        {"type": "image_url", "image_url": {"url": valid_image_url}},
                        {"type": "text", "text": "Текст 2"},
                        {"type": "unknown_type", "data": "unknown"}
                    ]
                }
            ]
        }


class VisionPerformanceProfiler:
    """Профайлер для измерения производительности vision операций."""
    
    def __init__(self):
        self.measurements = {}
    
    def measure_time(self, operation_name: str):
        """Декоратор для измерения времени выполнения."""
        def decorator(func):
            async def async_wrapper(*args, **kwargs):
                import time
                start_time = time.time()
                
                try:
                    result = await func(*args, **kwargs)
                    success = True
                except Exception as e:
                    result = e
                    success = False
                
                end_time = time.time()
                execution_time = end_time - start_time
                
                if operation_name not in self.measurements:
                    self.measurements[operation_name] = []
                
                self.measurements[operation_name].append({
                    'time': execution_time,
                    'success': success,
                    'args_count': len(args),
                    'kwargs_count': len(kwargs)
                })
                
                if not success:
                    raise result
                
                return result
            
            def sync_wrapper(*args, **kwargs):
                import time
                start_time = time.time()
                
                try:
                    result = func(*args, **kwargs)
                    success = True
                except Exception as e:
                    result = e
                    success = False
                
                end_time = time.time()
                execution_time = end_time - start_time
                
                if operation_name not in self.measurements:
                    self.measurements[operation_name] = []
                
                self.measurements[operation_name].append({
                    'time': execution_time,
                    'success': success,
                    'args_count': len(args),
                    'kwargs_count': len(kwargs)
                })
                
                if not success:
                    raise result
                
                return result
            
            # Определяем, async функция или нет
            import asyncio
            if asyncio.iscoroutinefunction(func):
                return async_wrapper
            else:
                return sync_wrapper
        
        return decorator
    
    def get_statistics(self, operation_name: str = None) -> Dict[str, Any]:
        """Получает статистику измерений."""
        if operation_name:
            if operation_name not in self.measurements:
                return {}
            
            measurements = self.measurements[operation_name]
        else:
            # Объединяем все измерения
            measurements = []
            for op_measurements in self.measurements.values():
                measurements.extend(op_measurements)
        
        if not measurements:
            return {}
        
        successful = [m for m in measurements if m['success']]
        failed = [m for m in measurements if not m['success']]
        
        times = [m['time'] for m in successful]
        
        stats = {
            'total_operations': len(measurements),
            'successful': len(successful),
            'failed': len(failed),
            'success_rate': len(successful) / len(measurements) * 100,
        }
        
        if times:
            stats.update({
                'avg_time': sum(times) / len(times),
                'min_time': min(times),
                'max_time': max(times),
                'total_time': sum(times)
            })
        
        return stats
    
    def reset_measurements(self, operation_name: str = None):
        """Сбрасывает измерения."""
        if operation_name:
            self.measurements.pop(operation_name, None)
        else:
            self.measurements.clear()
    
    def print_report(self):
        """Выводит отчет о производительности."""
        print("\n📊 Отчет о производительности Vision операций:")
        print("=" * 60)
        
        for operation_name in sorted(self.measurements.keys()):
            stats = self.get_statistics(operation_name)
            
            print(f"\n🔧 {operation_name}:")
            print(f"  Всего операций: {stats['total_operations']}")
            print(f"  Успешных: {stats['successful']} ({stats['success_rate']:.1f}%)")
            print(f"  Неудачных: {stats['failed']}")
            
            if 'avg_time' in stats:
                print(f"  Среднее время: {stats['avg_time']:.3f}s")
                print(f"  Минимальное: {stats['min_time']:.3f}s")
                print(f"  Максимальное: {stats['max_time']:.3f}s")
                print(f"  Общее время: {stats['total_time']:.3f}s")


# Удобные алиасы для быстрого использования
create_test_image = TestImageGenerator.create_solid_color_image
create_base64_image = Base64ImageHelper.encode_image_to_data_url
create_mock_photo_message = TelegramMockFactory.create_mock_photo_message
create_vision_messages = VisionTestDataFactory.create_single_image_messages

# Экспорт основных классов
__all__ = [
    'TestImageGenerator',
    'Base64ImageHelper', 
    'TelegramMockFactory',
    'VisionTestDataFactory',
    'VisionPerformanceProfiler',
    'create_test_image',
    'create_base64_image',
    'create_mock_photo_message',
    'create_vision_messages'
]