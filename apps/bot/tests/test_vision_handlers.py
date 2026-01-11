"""Тесты для vision handlers Telegram бота."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from aiogram.types import Message, PhotoSize, Document, User
from aiogram.fsm.context import FSMContext

from apps.bot.src.platform.telegram.handlers_text import (
    handle_photo_message,
    handle_document_message,
    process_media_group_delayed
)
from apps.bot.src.services.vision import VisionResponse


class TestVisionHandlers:
    """Тесты для обработчиков vision запросов."""
    
    @pytest.fixture
    def mock_message(self):
        """Создает mock объект Message."""
        message = MagicMock(spec=Message)
        message.from_user = MagicMock(spec=User)
        message.from_user.id = 123
        message.from_user.username = "testuser"
        message.from_user.first_name = "Test"
        message.from_user.last_name = "User"
        message.chat.id = 456
        message.caption = "Тестовый запрос"
        message.answer = AsyncMock()
        message.bot.delete_message = AsyncMock()
        return message
    
    @pytest.fixture
    def mock_state(self):
        """Создает mock объект FSMContext."""
        state = MagicMock(spec=FSMContext)
        state.get_data = AsyncMock(return_value={"dialog_id": "test-dialog-id"})
        state.update_data = AsyncMock()
        return state
    
    @pytest.fixture
    def mock_photo_message(self, mock_message):
        """Создает mock для сообщения с фото."""
        photo = MagicMock(spec=PhotoSize)
        photo.file_id = "test_photo_id"
        photo.file_unique_id = "unique_photo_id"
        photo.width = 1024
        photo.height = 768
        photo.file_size = 50000
        
        mock_message.photo = [photo]
        return mock_message
    
    @pytest.fixture
    def mock_document_message(self, mock_message):
        """Создает mock для сообщения с документом."""
        document = MagicMock(spec=Document)
        document.file_id = "test_document_id"
        document.file_name = "test_image.jpg"
        document.mime_type = "image/jpeg"
        document.file_size = 100000
        
        mock_message.document = document
        return mock_message
    
    @pytest.fixture
    def mock_vision_response_success(self):
        """Успешный ответ от vision сервиса."""
        return VisionResponse(
            text_response="Это изображение показывает красивый пейзаж с горами.",
            has_images=True,
            images_count=1,
            processed_successfully=True
        )
    
    @pytest.fixture
    def mock_vision_response_error(self):
        """Ответ с ошибкой от vision сервиса."""
        return VisionResponse(
            text_response="Ошибка обработки",
            has_images=True,
            images_count=0,
            processed_successfully=False,
            error_message="Неподдерживаемый формат изображения"
        )
    
    @patch('apps.bot.src.platform.telegram.handlers_text.DbUser')
    @patch('apps.bot.src.platform.telegram.handlers_text.Dialog')
    @patch('apps.bot.src.platform.telegram.handlers_text.DbMessage')
    @patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service')
    async def test_handle_photo_message_success(
        self, 
        mock_vision_service, 
        mock_db_message, 
        mock_dialog, 
        mock_db_user,
        mock_photo_message,
        mock_state,
        mock_vision_response_success
    ):
        """Тест успешной обработки фото."""
        # Настройка моков
        mock_user = MagicMock()
        mock_user.id = 1
        mock_user.preferred_text_model_id = "openai/gpt-4o"
        mock_user.text_instruction = None
        mock_user.active_dialog_id = None
        mock_user.refresh_from_db = AsyncMock()
        mock_user.save = AsyncMock()
        
        mock_db_user.get_or_none = AsyncMock(return_value=mock_user)
        
        mock_dialog_obj = MagicMock()
        mock_dialog_obj.id = "dialog-uuid"
        mock_dialog.create = AsyncMock(return_value=mock_dialog_obj)
        mock_dialog.get = AsyncMock(return_value=mock_dialog_obj)
        
        mock_db_message.create = AsyncMock()
        
        mock_vision_service.process_single_image = AsyncMock(return_value=mock_vision_response_success)
        
        # Создаем mock для status_msg
        status_msg = AsyncMock()
        status_msg.edit_text = AsyncMock()
        mock_photo_message.answer = AsyncMock(return_value=status_msg)
        
        # Выполняем тест
        await handle_photo_message(mock_photo_message, mock_state)
        
        # Проверяем вызовы
        mock_vision_service.process_single_image.assert_called_once()
        mock_db_message.create.assert_called()
        assert status_msg.edit_text.call_count >= 1  # Финальное обновление
    
    @patch('apps.bot.src.platform.telegram.handlers_text.DbUser')
    @patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service')
    async def test_handle_document_message_not_image(
        self,
        mock_vision_service,
        mock_db_user,
        mock_document_message,
        mock_state
    ):
        """Тест обработки документа, который не является изображением."""
        # Настройка моков
        mock_user = MagicMock()
        mock_db_user.get_or_none = AsyncMock(return_value=mock_user)
        mock_vision_service.validate_image_document = AsyncMock(return_value=False)
        
        # Изменяем документ на не-изображение
        mock_document_message.document.mime_type = "application/pdf"
        mock_document_message.document.file_name = "document.pdf"
        
        # Выполняем тест
        await handle_document_message(mock_document_message, mock_state)
        
        # Проверяем что показана заглушка
        mock_document_message.answer.assert_called_once()
        call_args = mock_document_message.answer.call_args[0][0]
        assert "в разработке" in call_args
    
    @patch('apps.bot.src.platform.telegram.handlers_text.DbUser')
    @patch('apps.bot.src.platform.telegram.handlers_text.Dialog')
    @patch('apps.bot.src.platform.telegram.handlers_text.DbMessage')
    @patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service')
    async def test_handle_document_message_image_success(
        self,
        mock_vision_service,
        mock_db_message,
        mock_dialog,
        mock_db_user,
        mock_document_message,
        mock_state,
        mock_vision_response_success
    ):
        """Тест успешной обработки документа-изображения."""
        # Настройка моков (аналогично тесту фото)
        mock_user = MagicMock()
        mock_user.id = 1
        mock_user.preferred_text_model_id = "openai/gpt-4o"
        mock_user.text_instruction = None
        mock_user.active_dialog_id = None
        mock_user.refresh_from_db = AsyncMock()
        mock_user.save = AsyncMock()
        
        mock_db_user.get_or_none = AsyncMock(return_value=mock_user)
        
        mock_dialog_obj = MagicMock()
        mock_dialog_obj.id = "dialog-uuid"
        mock_dialog.create = AsyncMock(return_value=mock_dialog_obj)
        mock_dialog.get = AsyncMock(return_value=mock_dialog_obj)
        
        mock_db_message.create = AsyncMock()
        
        mock_vision_service.validate_image_document = AsyncMock(return_value=True)
        mock_vision_service.process_image_document = AsyncMock(return_value=mock_vision_response_success)
        
        status_msg = AsyncMock()
        status_msg.edit_text = AsyncMock()
        mock_document_message.answer = AsyncMock(return_value=status_msg)
        
        # Выполняем тест
        await handle_document_message(mock_document_message, mock_state)
        
        # Проверяем вызовы
        mock_vision_service.validate_image_document.assert_called_once()
        mock_vision_service.process_image_document.assert_called_once()
        mock_db_message.create.assert_called()
    
    @patch('apps.bot.src.platform.telegram.handlers_text.DbUser')
    @patch('apps.bot.src.platform.telegram.handlers_text.Dialog')  
    @patch('apps.bot.src.platform.telegram.handlers_text.DbMessage')
    @patch('apps.bot.src.platform.telegram.handlers_text.vision_bot_service')
    async def test_process_media_group_success(
        self,
        mock_vision_service,
        mock_db_message,
        mock_dialog,
        mock_db_user,
        mock_photo_message,
        mock_state,
        mock_vision_response_success
    ):
        """Тест успешной обработки медиа-группы."""
        # Настройка моков
        mock_user = MagicMock()
        mock_user.id = 1
        mock_user.preferred_text_model_id = "openai/gpt-4o"
        mock_user.text_instruction = None
        mock_user.active_dialog_id = None
        mock_user.refresh_from_db = AsyncMock()
        mock_user.save = AsyncMock()
        
        mock_db_user.get_or_none = AsyncMock(return_value=mock_user)
        
        mock_dialog_obj = MagicMock()
        mock_dialog_obj.id = "dialog-uuid"
        mock_dialog.create = AsyncMock(return_value=mock_dialog_obj)
        mock_dialog.get = AsyncMock(return_value=mock_dialog_obj)
        
        mock_db_message.create = AsyncMock()
        
        # Создаем vision response для группы
        group_response = VisionResponse(
            text_response="Анализ группы из 3 изображений...",
            has_images=True,
            images_count=3,
            processed_successfully=True
        )
        mock_vision_service.process_media_group = AsyncMock(return_value=group_response)
        
        # Настройка state с медиа-группой
        media_group_id = "test_group_123"
        media_messages = [mock_photo_message, mock_photo_message, mock_photo_message]
        mock_state.get_data = AsyncMock(return_value={
            "dialog_id": "test-dialog-id",
            "media_groups": {media_group_id: media_messages},
            "media_status_msg_id": 789
        })
        
        # Выполняем тест
        await process_media_group_delayed(mock_photo_message, mock_state, media_group_id)
        
        # Проверяем вызовы
        mock_vision_service.process_media_group.assert_called_once()
        call_args = mock_vision_service.process_media_group.call_args[1]
        assert len(call_args["messages"]) == 3
        mock_db_message.create.assert_called()


class TestVisionService:
    """Тесты для VisionBotService."""
    
    @patch('apps.bot.src.services.vision.create_vision_service')
    def test_vision_service_initialization(self, mock_create_vision):
        """Тест инициализации VisionBotService."""
        from apps.bot.src.services.vision import VisionBotService
        from apps.bot.src.services.mitai_api import MitaiAPIService
        
        mock_mitai_api = MagicMock(spec=MitaiAPIService)
        mock_vision_service = MagicMock()
        mock_create_vision.return_value = mock_vision_service
        
        service = VisionBotService(mock_mitai_api)
        
        assert service.mitai_api == mock_mitai_api
        assert service.vision_service == mock_vision_service
        mock_create_vision.assert_called_once()
    
    def test_create_vision_messages_text_and_images(self):
        """Тест создания сообщений для vision API."""
        from apps.bot.src.services.vision import VisionBotService
        from apps.bot.src.services.mitai_api import MitaiAPIService
        
        mock_mitai_api = MagicMock(spec=MitaiAPIService)
        service = VisionBotService(mock_mitai_api)
        
        text_prompt = "Опиши эти изображения"
        base64_images = [
            "data:image/jpeg;base64,/9j/4AAQSkZJRgABA...",
            "data:image/png;base64,iVBORw0KGgoAAAANSUhE..."
        ]
        
        messages = service.create_vision_messages(text_prompt, base64_images)
        
        assert len(messages) == 1
        assert messages[0]["role"] == "user"
        assert len(messages[0]["content"]) == 3  # 1 text + 2 images
        
        # Проверяем структуру контента
        content = messages[0]["content"]
        assert content[0]["type"] == "text"
        assert content[0]["text"] == text_prompt
        assert content[1]["type"] == "image"
        assert content[1]["image_url"]["url"] == base64_images[0]
        assert content[2]["type"] == "image"
        assert content[2]["image_url"]["url"] == base64_images[1]