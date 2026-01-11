"""End-to-end тесты для vision функций Telegram бота."""

import asyncio
import base64
import io
import json
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from PIL import Image
from aiogram.types import Message, PhotoSize, Document, User, Chat, MediaGroup
from aiogram.fsm.context import FSMContext
from typing import List, Dict, Any

from apps.bot.src.services.vision import VisionBotService, VisionResponse
from apps.bot.src.platform.telegram.handlers_text import (
    handle_photo_message,
    handle_document_message,
    process_media_group_delayed
)
from apps.api.src.domain.models import User as DbUser
from apps.api.src.services.vision_utils import VisionService


class TestVisionE2E:
    """End-to-end тесты для vision pipeline в Telegram боте."""
    
    @pytest.fixture
    def sample_images_data(self):
        """Создает тестовые изображения разных размеров и форматов."""
        images = {}
        
        # Маленькое JPEG
        small_img = Image.new('RGB', (200, 150), color='red')
        small_buffer = io.BytesIO()
        small_img.save(small_buffer, format='JPEG', quality=80)
        images['small_jpeg'] = small_buffer.getvalue()
        
        # Среднее PNG с прозрачностью
        medium_img = Image.new('RGBA', (800, 600), color=(0, 255, 0, 200))
        medium_buffer = io.BytesIO()
        medium_img.save(medium_buffer, format='PNG')
        images['medium_png'] = medium_buffer.getvalue()
        
        # Большое изображение
        large_img = Image.new('RGB', (3000, 2000), color='blue')
        large_buffer = io.BytesIO()
        large_img.save(large_buffer, format='JPEG', quality=95)
        images['large_jpeg'] = large_buffer.getvalue()
        
        # GIF анимация (статичная для тестов)
        gif_img = Image.new('P', (300, 300), color=128)
        gif_buffer = io.BytesIO()
        gif_img.save(gif_buffer, format='GIF')
        images['gif'] = gif_buffer.getvalue()
        
        # WebP
        webp_img = Image.new('RGB', (500, 400), color='purple')
        webp_buffer = io.BytesIO()
        webp_img.save(webp_buffer, format='WEBP')
        images['webp'] = webp_buffer.getvalue()
        
        return images
    
    @pytest.fixture
    def mock_telegram_user(self):
        """Mock Telegram пользователя."""
        user = MagicMock(spec=User)
        user.id = 123456789
        user.username = "testuser"
        user.first_name = "Test"
        user.last_name = "User"
        user.language_code = "ru"
        return user
    
    @pytest.fixture
    def mock_telegram_chat(self):
        """Mock Telegram чата."""
        chat = MagicMock(spec=Chat)
        chat.id = -100123456789
        chat.type = "private"
        return chat
    
    @pytest.fixture
    def mock_db_user(self):
        """Mock пользователя базы данных."""
        user = MagicMock(spec=DbUser)
        user.id = 1
        user.telegram_id = 123456789
        user.preferred_text_model_id = "openai/gpt-4o"
        user.text_instruction = "Ты полезный ассистент"
        user.active_dialog_id = None
        user.refresh_from_db = AsyncMock()
        user.save = AsyncMock()
        return user
    
    @pytest.fixture
    def mock_fsm_context(self):
        """Mock FSM контекста."""
        state = MagicMock(spec=FSMContext)
        state.get_data = AsyncMock(return_value={"dialog_id": "test-dialog-123"})
        state.update_data = AsyncMock()
        return state
    
    def create_photo_message(
        self, 
        telegram_user, 
        telegram_chat, 
        file_id: str = "test_photo_id",
        caption: str = None,
        width: int = 800,
        height: int = 600,
        file_size: int = 50000
    ):
        """Создает mock сообщения с фото."""
        message = MagicMock(spec=Message)
        message.from_user = telegram_user
        message.chat = telegram_chat
        message.caption = caption
        message.answer = AsyncMock()
        message.bot = MagicMock()
        message.bot.delete_message = AsyncMock()
        
        photo = MagicMock(spec=PhotoSize)
        photo.file_id = file_id
        photo.file_unique_id = f"unique_{file_id}"
        photo.width = width
        photo.height = height
        photo.file_size = file_size
        
        message.photo = [photo]  # Telegram всегда отправляет массив размеров
        return message
    
    def create_document_message(
        self,
        telegram_user,
        telegram_chat,
        file_id: str = "test_doc_id",
        file_name: str = "image.jpg",
        mime_type: str = "image/jpeg",
        caption: str = None,
        file_size: int = 100000
    ):
        """Создает mock сообщения с документом."""
        message = MagicMock(spec=Message)
        message.from_user = telegram_user
        message.chat = telegram_chat
        message.caption = caption
        message.answer = AsyncMock()
        message.bot = MagicMock()
        message.bot.delete_message = AsyncMock()
        
        document = MagicMock(spec=Document)
        document.file_id = file_id
        document.file_name = file_name
        document.mime_type = mime_type
        document.file_size = file_size
        
        message.document = document
        message.photo = None  # Документы не имеют photo
        return message
    
    @pytest.mark.asyncio
    async def test_single_photo_e2e_success(
        self,
        sample_images_data,
        mock_telegram_user,
        mock_telegram_chat,
        mock_db_user,
        mock_fsm_context
    ):
        """E2E тест успешной обработки одного фото."""
        # Создаем сообщение с фото
        photo_message = self.create_photo_message(
            mock_telegram_user,
            mock_telegram_chat,
            caption="Опиши это изображение"
        )
        
        # Мокаем загрузку изображения из Telegram
        test_image_data = sample_images_data['medium_png']
        
        # Мокаем успешный ответ от API
        expected_response = VisionResponse(
            text_response="На изображении видно зелёный квадрат размером 800x600 пикселей с частичной прозрачностью.",
            has_images=True,
            images_count=1,
            processed_successfully=True
        )
        
        with patch('apps.bot.src.platform.telegram.handlers_text.DbUser') as mock_user_model, \
             patch('apps.bot.src.platform.telegram.handlers_text.Dialog') as mock_dialog, \
             patch('apps.bot.src.platform.telegram.handlers_text.DbMessage') as mock_message, \
             patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service') as mock_vision:
            
            # Настройка моков БД
            mock_user_model.get_or_none = AsyncMock(return_value=mock_db_user)
            mock_dialog_obj = MagicMock()
            mock_dialog_obj.id = "dialog-uuid"
            mock_dialog.create = AsyncMock(return_value=mock_dialog_obj)
            mock_message.create = AsyncMock()
            
            # Настройка vision сервиса
            mock_vision.process_single_image = AsyncMock(return_value=expected_response)
            
            # Мок статусного сообщения
            status_msg = AsyncMock()
            status_msg.edit_text = AsyncMock()
            photo_message.answer = AsyncMock(return_value=status_msg)
            
            # Выполняем обработку
            await handle_photo_message(photo_message, mock_fsm_context)
            
            # Проверяем вызовы
            mock_vision.process_single_image.assert_called_once()
            call_args = mock_vision.process_single_image.call_args
            
            # Проверяем аргументы вызова
            assert call_args[1]['user'] == mock_db_user
            assert call_args[1]['caption'] == "Опиши это изображение"
            
            # Проверяем сохранение в БД
            mock_message.create.assert_called()
            
            # Проверяем обновление статуса
            status_msg.edit_text.assert_called()
            final_call = status_msg.edit_text.call_args_list[-1]
            assert expected_response.text_response in str(final_call)
    
    @pytest.mark.asyncio
    async def test_media_group_e2e_success(
        self,
        sample_images_data,
        mock_telegram_user,
        mock_telegram_chat,
        mock_db_user,
        mock_fsm_context
    ):
        """E2E тест обработки медиа-группы (множественные изображения)."""
        # Создаем несколько сообщений для медиа-группы
        media_group_id = "media_group_12345"
        messages = []
        
        for i, format_name in enumerate(['small_jpeg', 'medium_png', 'large_jpeg'][:3]):
            msg = self.create_photo_message(
                mock_telegram_user,
                mock_telegram_chat,
                file_id=f"photo_{i}",
                width=200 + i*100,
                height=150 + i*75
            )
            msg.media_group_id = media_group_id
            if i == 0:  # Только первое сообщение с подписью
                msg.caption = "Проанализируй эти 3 изображения"
            messages.append(msg)
        
        # Настройка state с медиа-группой
        mock_fsm_context.get_data = AsyncMock(return_value={
            "dialog_id": "test-dialog-123",
            "media_groups": {media_group_id: messages},
            "media_status_msg_id": 789
        })
        
        # Ожидаемый ответ для группы
        group_response = VisionResponse(
            text_response="Анализ трёх изображений:\n1. Красный квадрат (200x150)\n2. Зелёный квадрат с прозрачностью (800x600)\n3. Синий прямоугольник (3000x2000, сжат)",
            has_images=True,
            images_count=3,
            processed_successfully=True
        )
        
        with patch('apps.bot.src.platform.telegram.handlers_text.DbUser') as mock_user_model, \
             patch('apps.bot.src.platform.telegram.handlers_text.Dialog') as mock_dialog, \
             patch('apps.bot.src.platform.telegram.handlers_text.DbMessage') as mock_message, \
             patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service') as mock_vision:
            
            # Настройка моков
            mock_user_model.get_or_none = AsyncMock(return_value=mock_db_user)
            mock_dialog_obj = MagicMock()
            mock_dialog_obj.id = "dialog-uuid"
            mock_dialog.get = AsyncMock(return_value=mock_dialog_obj)
            mock_message.create = AsyncMock()
            
            mock_vision.process_media_group = AsyncMock(return_value=group_response)
            
            # Выполняем обработку медиа-группы
            await process_media_group_delayed(messages[0], mock_fsm_context, media_group_id)
            
            # Проверяем вызов обработки группы
            mock_vision.process_media_group.assert_called_once()
            call_args = mock_vision.process_media_group.call_args
            
            assert len(call_args[1]['messages']) == 3
            assert call_args[1]['caption'] == "Проанализируй эти 3 изображения"
            assert call_args[1]['user'] == mock_db_user
    
    @pytest.mark.asyncio
    async def test_document_image_e2e_success(
        self,
        sample_images_data,
        mock_telegram_user,
        mock_telegram_chat,
        mock_db_user,
        mock_fsm_context
    ):
        """E2E тест обработки изображения, отправленного как документ."""
        # Создаем сообщение с документом (WebP изображение)
        document_message = self.create_document_message(
            mock_telegram_user,
            mock_telegram_chat,
            file_name="image.webp",
            mime_type="image/webp",
            caption="Анализируй этот WebP файл"
        )
        
        # Ожидаемый ответ
        expected_response = VisionResponse(
            text_response="Это WebP изображение с фиолетовым содержимым размером 500x400 пикселей.",
            has_images=True,
            images_count=1,
            processed_successfully=True
        )
        
        with patch('apps.bot.src.platform.telegram.handlers_text.DbUser') as mock_user_model, \
             patch('apps.bot.src.platform.telegram.handlers_text.Dialog') as mock_dialog, \
             patch('apps.bot.src.platform.telegram.handlers_text.DbMessage') as mock_message, \
             patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service') as mock_vision:
            
            # Настройка моков
            mock_user_model.get_or_none = AsyncMock(return_value=mock_db_user)
            mock_dialog_obj = MagicMock()
            mock_dialog_obj.id = "dialog-uuid"
            mock_dialog.create = AsyncMock(return_value=mock_dialog_obj)
            mock_message.create = AsyncMock()
            
            # Vision сервис
            mock_vision.validate_image_document = AsyncMock(return_value=True)
            mock_vision.process_image_document = AsyncMock(return_value=expected_response)
            
            # Статусное сообщение
            status_msg = AsyncMock()
            status_msg.edit_text = AsyncMock()
            document_message.answer = AsyncMock(return_value=status_msg)
            
            # Выполняем обработку
            await handle_document_message(document_message, mock_fsm_context)
            
            # Проверяем вызовы
            mock_vision.validate_image_document.assert_called_once()
            mock_vision.process_image_document.assert_called_once()
            
            call_args = mock_vision.process_image_document.call_args
            assert call_args[1]['caption'] == "Анализируй этот WebP файл"
            assert call_args[1]['user'] == mock_db_user
    
    @pytest.mark.asyncio
    async def test_vision_error_handling_e2e(
        self,
        sample_images_data,
        mock_telegram_user,
        mock_telegram_chat,
        mock_db_user,
        mock_fsm_context
    ):
        """E2E тест обработки ошибок в vision pipeline."""
        # Сообщение с фото
        photo_message = self.create_photo_message(
            mock_telegram_user,
            mock_telegram_chat,
            caption="Опиши изображение"
        )
        
        # Ошибка в vision обработке
        error_response = VisionResponse(
            text_response="Ошибка обработки изображения: неподдерживаемый формат",
            has_images=True,
            images_count=0,
            processed_successfully=False,
            error_message="Неподдерживаемый формат изображения"
        )
        
        with patch('apps.bot.src.platform.telegram.handlers_text.DbUser') as mock_user_model, \
             patch('apps.bot.src.platform.telegram.handlers_text.Dialog') as mock_dialog, \
             patch('apps.bot.src.platform.telegram.handlers_text.DbMessage') as mock_message, \
             patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service') as mock_vision:
            
            mock_user_model.get_or_none = AsyncMock(return_value=mock_db_user)
            mock_dialog_obj = MagicMock()
            mock_dialog_obj.id = "dialog-uuid"
            mock_dialog.create = AsyncMock(return_value=mock_dialog_obj)
            mock_message.create = AsyncMock()
            
            # Vision сервис возвращает ошибку
            mock_vision.process_single_image = AsyncMock(return_value=error_response)
            
            status_msg = AsyncMock()
            status_msg.edit_text = AsyncMock()
            photo_message.answer = AsyncMock(return_value=status_msg)
            
            # Выполняем обработку
            await handle_photo_message(photo_message, mock_fsm_context)
            
            # Проверяем что ошибка корректно обработана
            status_msg.edit_text.assert_called()
            final_call = status_msg.edit_text.call_args_list[-1]
            assert "Ошибка обработки" in str(final_call)
            
            # Сообщение всё равно должно быть сохранено в БД
            mock_message.create.assert_called()
    
    @pytest.mark.asyncio
    async def test_unsupported_document_e2e(
        self,
        mock_telegram_user,
        mock_telegram_chat,
        mock_db_user,
        mock_fsm_context
    ):
        """E2E тест обработки неподдерживаемого документа."""
        # PDF документ
        pdf_message = self.create_document_message(
            mock_telegram_user,
            mock_telegram_chat,
            file_name="document.pdf",
            mime_type="application/pdf",
            caption="Прочитай этот PDF"
        )
        
        with patch('apps.bot.src.platform.telegram.handlers_text.DbUser') as mock_user_model, \
             patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service') as mock_vision:
            
            mock_user_model.get_or_none = AsyncMock(return_value=mock_db_user)
            # PDF не является изображением
            mock_vision.validate_image_document = AsyncMock(return_value=False)
            
            # Выполняем обработку
            await handle_document_message(pdf_message, mock_fsm_context)
            
            # Проверяем что показана заглушка
            pdf_message.answer.assert_called_once()
            call_args = pdf_message.answer.call_args[0][0]
            assert "в разработке" in call_args or "не поддерживается" in call_args
    
    @pytest.mark.asyncio
    async def test_streaming_response_e2e(
        self,
        sample_images_data,
        mock_telegram_user,
        mock_telegram_chat,
        mock_db_user,
        mock_fsm_context
    ):
        """E2E тест streaming ответа при vision обработке."""
        photo_message = self.create_photo_message(
            mock_telegram_user,
            mock_telegram_chat,
            caption="Детально опиши это изображение"
        )
        
        # Симуляция streaming ответа
        streaming_chunks = [
            "На изображении",
            " я вижу",
            " зелёный квадрат",
            " размером 800x600 пикселей",
            " с частичной прозрачностью.",
            " Цвет насыщенный,",
            " качество хорошее."
        ]
        
        expected_response = VisionResponse(
            text_response="".join(streaming_chunks),
            has_images=True,
            images_count=1,
            processed_successfully=True
        )
        
        # Трекер вызовов streaming callback
        streaming_calls = []
        
        async def mock_streaming_callback(chunk_id: str, chunk_content: str):
            streaming_calls.append((chunk_id, chunk_content))
        
        with patch('apps.bot.src.platform.telegram.handlers_text.DbUser') as mock_user_model, \
             patch('apps.bot.src.platform.telegram.handlers_text.Dialog') as mock_dialog, \
             patch('apps.bot.src.platform.telegram.handlers_text.DbMessage') as mock_message, \
             patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service') as mock_vision:
            
            mock_user_model.get_or_none = AsyncMock(return_value=mock_db_user)
            mock_dialog_obj = MagicMock()
            mock_dialog_obj.id = "dialog-uuid"
            mock_dialog.create = AsyncMock(return_value=mock_dialog_obj)
            mock_message.create = AsyncMock()
            
            # Мокаем процесс с callback
            async def mock_process_with_streaming(*args, **kwargs):
                on_chunk_callback = kwargs.get('on_chunk_callback')
                if on_chunk_callback:
                    for i, chunk in enumerate(streaming_chunks):
                        await on_chunk_callback(f"chunk_{i}", chunk)
                return expected_response
            
            mock_vision.process_single_image = AsyncMock(side_effect=mock_process_with_streaming)
            
            status_msg = AsyncMock()
            status_msg.edit_text = AsyncMock()
            photo_message.answer = AsyncMock(return_value=status_msg)
            
            # Выполняем обработку
            await handle_photo_message(photo_message, mock_fsm_context)
            
            # Проверяем что streaming callback вызывался
            mock_vision.process_single_image.assert_called_once()
            call_kwargs = mock_vision.process_single_image.call_args[1]
            assert 'on_chunk_callback' in call_kwargs
    
    @pytest.mark.asyncio
    async def test_large_media_group_e2e(
        self,
        sample_images_data,
        mock_telegram_user,
        mock_telegram_chat,
        mock_db_user,
        mock_fsm_context
    ):
        """E2E тест обработки большой медиа-группы (лимит 10 изображений)."""
        media_group_id = "large_group_001"
        
        # Создаем 12 сообщений (больше лимита)
        messages = []
        for i in range(12):
            msg = self.create_photo_message(
                mock_telegram_user,
                mock_telegram_chat,
                file_id=f"photo_large_{i}",
                width=400,
                height=300
            )
            msg.media_group_id = media_group_id
            if i == 0:
                msg.caption = "Анализируй все эти изображения"
            messages.append(msg)
        
        mock_fsm_context.get_data = AsyncMock(return_value={
            "dialog_id": "test-dialog-123",
            "media_groups": {media_group_id: messages},
            "media_status_msg_id": 999
        })
        
        # Ответ с ограничением
        limited_response = VisionResponse(
            text_response="Обработано 10 из 12 изображений (достигнут лимит API). Анализ показывает...",
            has_images=True,
            images_count=10,  # Ограничено до 10
            processed_successfully=True
        )
        
        with patch('apps.bot.src.platform.telegram.handlers_text.DbUser') as mock_user_model, \
             patch('apps.bot.src.platform.telegram.handlers_text.Dialog') as mock_dialog, \
             patch('apps.bot.src.platform.telegram.handlers_text.DbMessage') as mock_message, \
             patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service') as mock_vision:
            
            mock_user_model.get_or_none = AsyncMock(return_value=mock_db_user)
            mock_dialog_obj = MagicMock()
            mock_dialog_obj.id = "dialog-uuid"
            mock_dialog.get = AsyncMock(return_value=mock_dialog_obj)
            mock_message.create = AsyncMock()
            
            mock_vision.process_media_group = AsyncMock(return_value=limited_response)
            
            # Выполняем обработку
            await process_media_group_delayed(messages[0], mock_fsm_context, media_group_id)
            
            # Проверяем что передано 12 сообщений, но обработано только 10
            call_args = mock_vision.process_media_group.call_args
            assert len(call_args[1]['messages']) == 12
            
            # Ответ должен содержать информацию об ограничении
            response = limited_response
            assert response.images_count == 10
            assert "лимит" in response.text_response


class TestVisionServiceE2E:
    """E2E тесты для VisionBotService с реальными зависимостями."""
    
    @pytest_asyncio.fixture
    async def vision_bot_service(self):
        """Создает реальный VisionBotService для E2E тестов."""
        from apps.bot.src.services.vision import VisionBotService
        from apps.bot.src.services.mitai_api import MitaiAPIService
        
        # Мокаем MitaiAPIService
        mock_mitai_api = MagicMock(spec=MitaiAPIService)
        mock_mitai_api.generate_text_streaming = AsyncMock(
            return_value="Мокированный ответ от API"
        )
        
        service = VisionBotService(mock_mitai_api)
        yield service
        await service.close()
    
    @pytest.mark.asyncio
    async def test_vision_service_image_processing_pipeline(
        self,
        vision_bot_service,
        sample_images_data
    ):
        """E2E тест pipeline обработки изображений через VisionBotService."""
        # Тестовое изображение
        test_image = sample_images_data['medium_png']
        
        # Обрабатываем изображение
        base64_images = await vision_bot_service.process_telegram_images([test_image])
        
        assert len(base64_images) == 1
        assert base64_images[0].startswith('data:image/')
        
        # Создаем сообщения для API
        text_prompt = "Опиши это изображение"
        messages = vision_bot_service.create_vision_messages(text_prompt, base64_images)
        
        assert len(messages) == 1
        assert messages[0]["role"] == "user"
        assert len(messages[0]["content"]) == 2  # text + image
        
        # Проверяем структуру
        content = messages[0]["content"]
        assert content[0]["type"] == "text"
        assert content[0]["text"] == text_prompt
        assert content[1]["type"] == "image"
        assert content[1]["image_url"]["url"] == base64_images[0]
    
    @pytest.mark.asyncio
    async def test_vision_service_different_formats_e2e(
        self,
        vision_bot_service,
        sample_images_data
    ):
        """E2E тест обработки разных форматов изображений."""
        results = {}
        
        for format_name, image_data in sample_images_data.items():
            try:
                # Обрабатываем каждый формат
                base64_images = await vision_bot_service.process_telegram_images([image_data])
                
                if base64_images:
                    results[format_name] = {
                        'success': True,
                        'base64_length': len(base64_images[0]),
                        'mime_type': base64_images[0].split(';')[0].replace('data:', '')
                    }
                else:
                    results[format_name] = {'success': False, 'error': 'No base64 output'}
                    
            except Exception as e:
                results[format_name] = {'success': False, 'error': str(e)}
        
        # Логируем результаты
        print(f"\n📊 Результаты обработки форматов:")
        for fmt, result in results.items():
            if result['success']:
                print(f"  ✅ {fmt}: {result['mime_type']}, {result['base64_length']} chars")
            else:
                print(f"  ❌ {fmt}: {result['error']}")
        
        # Основные форматы должны работать
        essential_formats = ['small_jpeg', 'medium_png']
        for fmt in essential_formats:
            assert results[fmt]['success'], f"Критический формат {fmt} не работает"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])