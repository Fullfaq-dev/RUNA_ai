"""Интеграционные тесты для vision функций со всеми компонентами системы."""

import asyncio
import base64
import io
import json
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from PIL import Image
from typing import List, Dict, Any

from apps.api.src.services.vision_utils import (
    VisionService,
    create_vision_service,
    process_image_for_vision_api
)
from apps.api.src.domain.providers.openrouter import OpenRouterTextProvider
from apps.api.src.domain.providers.factory import create_text_provider
from apps.api.src.domain.models import User
from apps.api.src.config.models import get_models_config
from apps.api.src.lib.http_client import create_http_client


class TestVisionIntegration:
    """Тесты для полного integration pipeline: API → OpenRouter → vision модели."""
    
    @pytest.fixture
    def sample_images(self):
        """Создает набор тестовых изображений разных форматов."""
        images = {}
        
        # JPEG изображение
        jpeg_img = Image.new('RGB', (800, 600), color='red')
        jpeg_buffer = io.BytesIO()
        jpeg_img.save(jpeg_buffer, format='JPEG', quality=85)
        images['jpeg'] = jpeg_buffer.getvalue()
        
        # PNG изображение с прозрачностью
        png_img = Image.new('RGBA', (600, 400), color=(0, 255, 0, 128))
        png_buffer = io.BytesIO()
        png_img.save(png_buffer, format='PNG')
        images['png'] = png_buffer.getvalue()
        
        # Большое изображение для тестирования сжатия
        large_img = Image.new('RGB', (4000, 3000), color='blue')
        large_buffer = io.BytesIO()
        large_img.save(large_buffer, format='JPEG', quality=100)
        images['large'] = large_buffer.getvalue()
        
        return images
    
    @pytest.fixture
    def sample_base64_images(self, sample_images):
        """Конвертирует изображения в base64 data URLs."""
        base64_images = []
        
        for format_name, image_data in sample_images.items():
            # Определяем MIME тип
            if format_name == 'jpeg':
                mime_type = 'image/jpeg'
            elif format_name == 'png':
                mime_type = 'image/png'
            else:
                mime_type = 'image/jpeg'
            
            # Кодируем в base64
            b64_data = base64.b64encode(image_data).decode('utf-8')
            data_url = f"data:{mime_type};base64,{b64_data}"
            base64_images.append(data_url)
        
        return base64_images
    
    @pytest.fixture
    def mock_user(self):
        """Создает mock пользователя."""
        user = MagicMock(spec=User)
        user.id = 1
        user.preferred_text_model_id = "openai/gpt-4o"
        user.text_instruction = "Ты - полезный ассистент"
        user.telegram_id = 123456789
        return user
    
    @pytest.fixture
    def vision_models(self):
        """Список vision моделей для тестирования."""
        return [
            "openai/gpt-4o",
            "openai/gpt-4o-mini", 
            "anthropic/claude-3-5-sonnet",
            "anthropic/claude-3-5-haiku",
            "google/gemini-2.0-flash-thinking",
            "google/gemini-pro-vision",
            "x-ai/grok-vision-beta",
            "meta-llama/llama-3.2-90b-vision-instruct",
            "meta-llama/llama-3.2-11b-vision-instruct"
        ]
    
    @pytest_asyncio.fixture
    async def vision_service(self):
        """Создает VisionService для тестов."""
        service = create_vision_service()
        yield service
        await service.close()
    
    @pytest.mark.asyncio
    async def test_single_image_processing_full_pipeline(
        self, 
        vision_service, 
        sample_images, 
        sample_base64_images,
        mock_user
    ):
        """Тест обработки одного изображения через полный pipeline."""
        # Обрабатываем изображение через VisionService
        jpeg_data = sample_images['jpeg']
        processed_result = await process_image_for_vision_api(
            jpeg_data,
            create_thumbnail=True
        )
        
        # Проверяем результат обработки
        assert 'base64_url' in processed_result
        assert 'info' in processed_result
        assert 'thumbnail_base64' in processed_result
        assert 'was_compressed' in processed_result
        
        # Создаем multimodal сообщение
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "Опиши это изображение детально"
                    },
                    {
                        "type": "image_url", 
                        "image_url": {
                            "url": processed_result['base64_url']
                        }
                    }
                ]
            }
        ]
        
        # Мокаем HTTP ответ от OpenRouter
        mock_response_data = {
            "choices": [{
                "delta": {
                    "content": "Это красное изображение размером 800x600 пикселей."
                }
            }]
        }
        
        with patch('apps.api.src.lib.http_client.create_http_client') as mock_http:
            mock_client = AsyncMock()
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.aiter_lines = AsyncMock(return_value=[
                "data: " + json.dumps(mock_response_data),
                "data: [DONE]"
            ])
            
            mock_client.stream.return_value.__aenter__.return_value = mock_response
            mock_http.return_value.__aenter__.return_value = mock_client
            
            # Создаем провайдер и тестируем
            provider = OpenRouterTextProvider("openai/gpt-4o")
            
            result_chunks = []
            async for chunk in provider.stream_messages(messages):
                result_chunks.append(chunk)
            
            # Проверяем результат
            assert len(result_chunks) > 0
            full_response = "".join(result_chunks)
            assert "красное изображение" in full_response
    
    @pytest.mark.asyncio
    async def test_multiple_images_processing(
        self,
        vision_service,
        sample_base64_images,
        mock_user
    ):
        """Тест обработки множественных изображений."""
        # Создаем multimodal сообщение с несколькими изображениями
        content = [
            {
                "type": "text", 
                "text": "Сравни эти изображения и опиши различия"
            }
        ]
        
        # Добавляем до 3 изображений (не все, чтобы не перегружать)
        for img_url in sample_base64_images[:3]:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": img_url
                }
            })
        
        messages = [{"role": "user", "content": content}]
        
        # Тестируем обработку через OpenRouter provider
        provider = OpenRouterTextProvider("openai/gpt-4o")
        
        # Проверяем обработку multimodal сообщений
        processed_messages, metadata = provider._process_multimodal_messages(messages)
        
        assert metadata['has_multimodal'] is True
        assert metadata['image_count'] == 3
        assert len(processed_messages) == 1
        assert len(processed_messages[0]['content']) == 4  # 1 text + 3 images
        
        # Проверяем валидацию
        validation = provider._validate_vision_content(metadata)
        assert validation['valid'] is True
        assert validation['error'] is None
    
    @pytest.mark.asyncio
    async def test_vision_models_compatibility(
        self,
        vision_models,
        sample_base64_images,
        mock_user
    ):
        """Тест совместимости с разными vision моделями."""
        # Используем только первое изображение для быстрого тестирования
        test_image = sample_base64_images[0]
        
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Что на этом изображении?"},
                    {"type": "image_url", "image_url": {"url": test_image}}
                ]
            }
        ]
        
        successful_models = []
        failed_models = []
        
        for model_id in vision_models:
            try:
                provider = OpenRouterTextProvider(model_id)
                
                # Проверяем обработку сообщений
                processed_messages, metadata = provider._process_multimodal_messages(messages)
                
                # Проверяем базовые требования
                assert metadata['has_multimodal'] is True
                assert metadata['image_count'] == 1
                
                validation = provider._validate_vision_content(metadata)
                assert validation['valid'] is True
                
                successful_models.append(model_id)
                
            except Exception as e:
                failed_models.append((model_id, str(e)))
        
        # Логируем результаты
        print(f"\n✅ Успешно протестированы модели ({len(successful_models)}):")
        for model in successful_models:
            print(f"  - {model}")
        
        if failed_models:
            print(f"\n❌ Неудачные модели ({len(failed_models)}):")
            for model, error in failed_models:
                print(f"  - {model}: {error}")
        
        # Проверяем что хотя бы основные модели работают
        essential_models = ["openai/gpt-4o", "anthropic/claude-3-5-sonnet"]
        for model in essential_models:
            assert model in successful_models, f"Критическая модель {model} не работает"
    
    @pytest.mark.asyncio
    async def test_image_formats_support(
        self,
        sample_images,
        vision_service
    ):
        """Тест поддержки разных форматов изображений."""
        supported_formats = []
        unsupported_formats = []
        
        for format_name, image_data in sample_images.items():
            try:
                # Проверяем валидацию формата
                vision_service.validate_image_format(image_data)
                
                # Проверяем обработку
                processed = vision_service.compress_image_if_needed(image_data)
                
                # Проверяем кодирование
                base64_url = vision_service.encode_image_to_base64(processed.data)
                
                assert base64_url.startswith('data:image/')
                supported_formats.append(format_name)
                
            except Exception as e:
                unsupported_formats.append((format_name, str(e)))
        
        print(f"\n✅ Поддерживаемые форматы: {supported_formats}")
        if unsupported_formats:
            print(f"\n❌ Неподдерживаемые: {unsupported_formats}")
        
        # Базовые форматы должны работать
        assert 'jpeg' in supported_formats
        assert 'png' in supported_formats
    
    @pytest.mark.asyncio
    async def test_large_image_compression(
        self,
        sample_images,
        vision_service
    ):
        """Тест сжатия больших изображений."""
        large_image = sample_images['large']
        original_size = len(large_image)
        
        # Устанавливаем лимит меньше размера изображения
        max_size = original_size // 3  # Треть от исходного размера
        
        # Обрабатываем с принудительным сжатием
        processed = vision_service.compress_image_if_needed(large_image, max_size)
        
        # Проверяем что сжатие произошло
        assert processed.was_compressed is True
        assert processed.size_bytes <= max_size
        assert processed.original_size_bytes == original_size
        
        # Проверяем что изображение все еще валидно
        info = vision_service.get_image_info(processed.data)
        assert info.width > 0
        assert info.height > 0
        
        print(f"✅ Сжатие: {original_size} → {processed.size_bytes} байт "
              f"({100 - (processed.size_bytes * 100 // original_size)}% экономии)")
    
    @pytest.mark.asyncio
    async def test_error_handling_and_fallback(
        self,
        sample_base64_images
    ):
        """Тест обработки ошибок и fallback на текстовый режим."""
        # Создаем сообщение с изображением
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Опиши изображение"},
                    {"type": "image_url", "image_url": {"url": sample_base64_images[0]}}
                ]
            }
        ]
        
        provider = OpenRouterTextProvider("openai/gpt-4o")
        
        # Тестируем fallback на текстовый режим
        text_only_messages = provider._fallback_to_text_only(messages)
        
        assert len(text_only_messages) == 1
        assert text_only_messages[0]['role'] == 'user'
        assert text_only_messages[0]['content'] == 'Опиши изображение'
        
        # Тестируем обработку некорректных изображений
        invalid_messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Тест"},
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,invalid"}}
                ]
            }
        ]
        
        processed, metadata = provider._process_multimodal_messages(invalid_messages)
        
        # Изображение должно быть пропущено из-за ошибки
        assert metadata['image_count'] == 0
        assert len(processed[0]['content']) == 1  # Только текст
    
    @pytest.mark.asyncio
    async def test_memory_usage_optimization(
        self,
        sample_base64_images
    ):
        """Тест оптимизации использования памяти при обработке изображений."""
        provider = OpenRouterTextProvider("openai/gpt-4o")
        
        # Тестируем кэширование изображений
        test_image = sample_base64_images[0]
        
        # Первая обработка
        result1 = provider._lazy_process_image(test_image, 0)
        assert result1 is not None
        
        # Вторая обработка того же изображения (должна использовать кэш)
        result2 = provider._lazy_process_image(test_image, 1)
        assert result2 is not None
        
        # Проверяем что результаты идентичны (из кэша)
        assert result1['image_url']['url'] == result2['image_url']['url']
        
        # Проверяем размер кэша
        cache_size = len(provider._processed_images_cache)
        assert cache_size > 0
        print(f"✅ Кэш изображений: {cache_size} элементов")


class TestVisionAPIEndpoints:
    """Тесты для интеграции с API endpoints."""
    
    @pytest.fixture
    def mock_request_data(self, sample_base64_images):
        """Мок данных для API запроса."""
        return {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Анализируй это изображение"},
                        {"type": "image_url", "image_url": {"url": sample_base64_images[0]}}
                    ]
                }
            ],
            "model": "openai/gpt-4o",
            "stream": True
        }
    
    @pytest.mark.asyncio
    async def test_text_stream_endpoint_with_images(
        self,
        mock_request_data,
        mock_user
    ):
        """Тест streaming endpoint с изображениями."""
        from apps.api.src.routes.text_stream import stream_text_generation
        
        # Мокаем зависимости
        with patch('apps.api.src.routes.text_stream.create_text_provider') as mock_provider_factory, \
             patch('apps.api.src.routes.text_stream.User') as mock_user_model:
            
            # Настройка моков
            mock_provider = AsyncMock()
            mock_provider.stream_messages = AsyncMock()
            mock_provider.stream_messages.return_value = iter(["Анализ", " изображения", " завершен"])
            mock_provider_factory.return_value = mock_provider
            
            mock_user_model.get.return_value = mock_user
            
            # Мок request
            mock_request = MagicMock()
            mock_request.json.return_value = mock_request_data
            
            # Выполняем тест (в реальности это должно быть через HTTP клиент)
            # Здесь мы тестируем только логику без HTTP слоя
            provider = mock_provider_factory.return_value
            
            chunks = []
            async for chunk in provider.stream_messages.return_value:
                chunks.append(chunk)
            
            assert len(chunks) == 3
            assert "".join(chunks) == "Анализ изображения завершен"
            
            # Проверяем что провайдер был вызван с правильными параметрами
            provider.stream_messages.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_vision_request_validation(
        self,
        sample_base64_images
    ):
        """Тест валидации vision запросов."""
        # Тест валидного запроса
        valid_request = {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Описание"},
                        {"type": "image_url", "image_url": {"url": sample_base64_images[0]}}
                    ]
                }
            ]
        }
        
        provider = OpenRouterTextProvider("openai/gpt-4o")
        processed, metadata = provider._process_multimodal_messages(valid_request["messages"])
        validation = provider._validate_vision_content(metadata)
        
        assert validation["valid"] is True
        
        # Тест запроса с слишком большим количеством изображений
        too_many_images = {
            "messages": [
                {
                    "role": "user",
                    "content": [{"type": "text", "text": "Много изображений"}] + 
                              [{"type": "image_url", "image_url": {"url": sample_base64_images[0]}} for _ in range(15)]
                }
            ]
        }
        
        processed, metadata = provider._process_multimodal_messages(too_many_images["messages"])
        validation = provider._validate_vision_content(metadata)
        
        assert validation["valid"] is False
        assert "Too many images" in validation["error"]


class TestVisionMemoryIntegration:
    """Тесты для интеграции vision с системой памяти."""
    
    @pytest.mark.asyncio
    async def test_vision_context_preservation(
        self,
        sample_base64_images,
        mock_user
    ):
        """Тест сохранения контекста при vision запросах."""
        # Мокаем memory service
        with patch('apps.api.src.services.memory.MemoryService') as mock_memory:
            mock_memory_instance = AsyncMock()
            mock_memory.return_value = mock_memory_instance
            
            # Создаем последовательность сообщений с изображениями
            messages = [
                {
                    "role": "user", 
                    "content": [
                        {"type": "text", "text": "Что на этом изображении?"},
                        {"type": "image_url", "image_url": {"url": sample_base64_images[0]}}
                    ]
                },
                {
                    "role": "assistant",
                    "content": "Я вижу красное изображение размером 800x600 пикселей."
                },
                {
                    "role": "user",
                    "content": "А что общего у него с предыдущим изображением?"
                }
            ]
            
            provider = OpenRouterTextProvider("openai/gpt-4o")
            
            # Обрабатываем сообщения
            processed, metadata = provider._process_multimodal_messages(messages)
            
            # Проверяем что контекст сохранен
            assert len(processed) == 3
            assert processed[1]["role"] == "assistant"
            assert processed[1]["content"] == "Я вижу красное изображение размером 800x600 пикселей."
            
            # Последнее сообщение должно быть текстовым (ссылка на "предыдущее изображение")
            assert processed[2]["role"] == "user"
            assert "предыдущим изображением" in processed[2]["content"]


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])