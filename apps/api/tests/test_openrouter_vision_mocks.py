"""Мок-тесты для OpenRouter API с поддержкой vision функций."""

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from typing import List, Dict, Any

from apps.api.src.domain.providers.openrouter import OpenRouterTextProvider


class MockOpenRouterResponses:
    """Класс с мокированными ответами от OpenRouter API."""
    
    @staticmethod
    def get_vision_success_response():
        """Успешный ответ на vision запрос."""
        return {
            "id": "cmpl-test-vision-123",
            "object": "chat.completion",
            "created": 1699999999,
            "model": "openai/gpt-4o",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": "На изображении я вижу красивый пейзаж с горами на заднем плане. В центре изображения расположено озеро с кристально чистой водой. Цвета очень насыщенные - голубое небо, зелёная растительность и белые облака."
                    },
                    "finish_reason": "stop"
                }
            ],
            "usage": {
                "prompt_tokens": 1150,
                "completion_tokens": 89,
                "total_tokens": 1239
            }
        }
    
    @staticmethod
    def get_vision_streaming_chunks():
        """Chunks для streaming ответа на vision запрос."""
        return [
            '{"choices": [{"index": 0, "delta": {"role": "assistant"}}]}',
            '{"choices": [{"index": 0, "delta": {"content": "На изображении"}}]}',
            '{"choices": [{"index": 0, "delta": {"content": " я вижу"}}]}',
            '{"choices": [{"index": 0, "delta": {"content": " красивый пейзаж"}}]}',
            '{"choices": [{"index": 0, "delta": {"content": " с горами."}}]}',
            '{"choices": [{"index": 0, "delta": {"content": " Очень красиво!"}}]}',
            '[DONE]'
        ]
    
    @staticmethod
    def get_vision_error_response():
        """Ответ с ошибкой vision обработки."""
        return {
            "error": {
                "message": "Vision processing failed: Invalid image format or size too large",
                "type": "vision_error",
                "param": "messages[0].content[1].image_url.url",
                "code": "vision_processing_error"
            }
        }
    
    @staticmethod
    def get_model_not_support_vision_response():
        """Ответ когда модель не поддерживает vision."""
        return {
            "error": {
                "message": "This model does not support image inputs",
                "type": "invalid_request_error",
                "param": "messages",
                "code": "unsupported_feature"
            }
        }
    
    @staticmethod  
    def get_rate_limit_response():
        """Ответ при превышении лимитов."""
        return {
            "error": {
                "message": "Rate limit exceeded. You have exceeded your rate limit. Please wait before making another request.",
                "type": "rate_limit_error",  
                "param": None,
                "code": "rate_limit_exceeded"
            }
        }
    
    @staticmethod
    def get_multimodal_success_response():
        """Успешный ответ на запрос с множественными изображениями."""
        return {
            "id": "cmpl-test-multimodal-456", 
            "object": "chat.completion",
            "created": 1699999999,
            "model": "openai/gpt-4o",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": "Анализируя представленные 3 изображения, я вижу:\n\n1. Первое изображение: Красный квадрат на белом фоне\n2. Второе изображение: Зелёный круг с градиентом\n3. Третье изображение: Синий треугольник с текстурой\n\nВсе изображения имеют геометрическую форму и яркие цвета. Стиль минималистичный."
                    },
                    "finish_reason": "stop"
                }
            ],
            "usage": {
                "prompt_tokens": 2240,
                "completion_tokens": 156,
                "total_tokens": 2396
            }
        }


class TestOpenRouterVisionMocks:
    """Тесты OpenRouter провайдера с мокированными ответами."""
    
    @pytest.fixture
    def mock_provider(self):
        """Создает OpenRouter провайдер с мокированным HTTP клиентом."""
        return OpenRouterTextProvider("openai/gpt-4o")
    
    @pytest.fixture
    def sample_vision_messages(self):
        """Пример vision сообщений для тестирования."""
        return [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": "Опиши это изображение подробно"
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEAYABgAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQFxQYGBcUFhYaHSUfGhsjHBYWICwgIyYnKSopGR8tMC0oMCUoKSj/2wBDAQcHBwoIChMKChMoGhYaKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCj/wAARCAAyADIDASIAAhEBAxEB/8QAGwAAAwEBAQEBAAAAAAAAAAAAAAECAwQGBwX/xAAoEAACAgEDAwMEAwEBAAAAAAAAAQIRAwQSITEFQVEiYXGBoZGx8P/EABgBAQEBAQEAAAAAAAAAAAAAAAABAgME/8QAGhEBAQEBAQEBAAAAAAAAAAAAAAERIQISMf/aAAwDAQACEQMRAD8A+4gAAAK7hQUAAUFBQAFAAAUFBQUABQUFAAUFBQAFBQUABQUFBQAFBQUABQUFBQAH//Z"
                        }
                    }
                ]
            }
        ]
    
    @pytest.fixture
    def sample_multimodal_messages(self):
        """Пример сообщений с множественными изображениями."""
        return [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Сравни эти 3 изображения"},
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,dGVzdF9pbWFnZV8x"}},
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64,dGVzdF9pbWFnZV8y"}},
                    {"type": "image_url", "image_url": {"url": "data:image/webp;base64,dGVzdF9pbWFnZV8z"}}
                ]
            }
        ]
    
    @pytest.mark.asyncio
    async def test_vision_request_success_mock(
        self,
        mock_provider,
        sample_vision_messages
    ):
        """Тест успешного vision запроса с мокированным ответом."""
        mock_response = MockOpenRouterResponses.get_vision_success_response()
        
        with patch('apps.api.src.lib.http_client.create_http_client') as mock_http:
            # Настройка мока
            mock_client = AsyncMock()
            mock_http.return_value.__aenter__.return_value = mock_client
            mock_client.post.return_value.json.return_value = mock_response
            mock_client.post.return_value.status_code = 200
            mock_client.post.return_value.raise_for_status = MagicMock()
            
            # Выполняем тест (не streaming)
            result = await mock_provider.generate("Опиши изображение")
            
            # Проверяем результат
            expected_content = mock_response["choices"][0]["message"]["content"]
            assert result == expected_content
            assert "пейзаж с горами" in result
            
            # Проверяем что HTTP клиент был вызван правильно
            mock_client.post.assert_called_once()
            call_args = mock_client.post.call_args
            assert "chat/completions" in call_args[0][0]
    
    @pytest.mark.asyncio
    async def test_vision_streaming_success_mock(
        self,
        mock_provider,
        sample_vision_messages
    ):
        """Тест успешного streaming vision запроса."""
        streaming_chunks = MockOpenRouterResponses.get_vision_streaming_chunks()
        
        with patch('apps.api.src.lib.http_client.create_http_client') as mock_http:
            # Настройка streaming mock
            mock_client = AsyncMock()
            mock_http.return_value.__aenter__.return_value = mock_client
            
            # Мок для streaming response
            mock_response = AsyncMock()
            mock_response.status = 200
            mock_response.raise_for_status = MagicMock()
            
            # Мок для aiter_lines - возвращает chunks с data: префиксом
            async def mock_aiter_lines():
                for chunk in streaming_chunks:
                    if chunk == '[DONE]':
                        yield "data: [DONE]"
                    else:
                        yield f"data: {chunk}"
            
            mock_response.aiter_lines = mock_aiter_lines
            mock_client.stream.return_value.__aenter__.return_value = mock_response
            
            # Выполняем streaming
            result_chunks = []
            async for chunk in mock_provider.stream_messages(sample_vision_messages):
                result_chunks.append(chunk)
            
            # Проверяем результат
            full_response = "".join(result_chunks)
            assert "На изображении" in full_response
            assert "красивый пейзаж" in full_response
            assert "горами" in full_response
            assert len(result_chunks) > 1  # Несколько chunks
    
    @pytest.mark.asyncio
    async def test_vision_error_handling_mock(
        self,
        mock_provider,
        sample_vision_messages
    ):
        """Тест обработки ошибок vision API."""
        error_response = MockOpenRouterResponses.get_vision_error_response()
        
        with patch('apps.api.src.lib.http_client.create_http_client') as mock_http:
            mock_client = AsyncMock()
            mock_http.return_value.__aenter__.return_value = mock_client
            
            # Настройка ошибки
            from httpx import HTTPStatusError, Response, Request
            
            mock_response = MagicMock()
            mock_response.status_code = 400
            mock_response.json.return_value = error_response
            mock_response.raise_for_status.side_effect = HTTPStatusError(
                "400", 
                request=MagicMock(spec=Request),
                response=mock_response
            )
            mock_client.post.return_value = mock_response
            
            # Проверяем что ошибка правильно обрабатывается
            with pytest.raises((HTTPStatusError, Exception)):
                await mock_provider.generate("Test with error")
    
    @pytest.mark.asyncio 
    async def test_multimodal_request_mock(
        self,
        mock_provider,
        sample_multimodal_messages
    ):
        """Тест запроса с множественными изображениями."""
        mock_response = MockOpenRouterResponses.get_multimodal_success_response()
        
        with patch('apps.api.src.lib.http_client.create_http_client') as mock_http:
            mock_client = AsyncMock()
            mock_http.return_value.__aenter__.return_value = mock_client
            
            # Mock для streaming multimodal response
            mock_stream_response = AsyncMock()
            mock_stream_response.status = 200
            mock_stream_response.raise_for_status = MagicMock()
            
            # Конвертируем обычный ответ в streaming chunks
            content = mock_response["choices"][0]["message"]["content"]
            words = content.split()
            streaming_chunks = [f'{{"choices": [{{"index": 0, "delta": {{"content": "{word} "}}}}]}}' for word in words]
            streaming_chunks.append('[DONE]')
            
            async def mock_multimodal_aiter_lines():
                for chunk in streaming_chunks:
                    if chunk == '[DONE]':
                        yield "data: [DONE]" 
                    else:
                        yield f"data: {chunk}"
            
            mock_stream_response.aiter_lines = mock_multimodal_aiter_lines
            mock_client.stream.return_value.__aenter__.return_value = mock_stream_response
            
            # Выполняем multimodal streaming
            result_chunks = []
            async for chunk in mock_provider.stream_messages(sample_multimodal_messages):
                result_chunks.append(chunk)
            
            full_response = "".join(result_chunks)
            
            # Проверяем что в ответе есть анализ всех изображений
            assert "3 изображения" in full_response
            assert "Первое изображение" in full_response
            assert "геометрическую" in full_response
    
    def test_vision_message_processing_mock(
        self,
        mock_provider,
        sample_vision_messages,
        sample_multimodal_messages
    ):
        """Тест обработки vision сообщений без HTTP запросов."""
        # Тест одного изображения
        processed_single, metadata_single = mock_provider._process_multimodal_messages(sample_vision_messages)
        
        assert metadata_single["has_multimodal"] is True
        assert metadata_single["image_count"] == 1
        assert len(processed_single) == 1
        assert len(processed_single[0]["content"]) == 2  # text + 1 image
        
        # Тест множественных изображений
        processed_multi, metadata_multi = mock_provider._process_multimodal_messages(sample_multimodal_messages)
        
        assert metadata_multi["has_multimodal"] is True
        assert metadata_multi["image_count"] == 3
        assert len(processed_multi[0]["content"]) == 4  # text + 3 images
        
        # Тест валидации
        validation_single = mock_provider._validate_vision_content(metadata_single)
        assert validation_single["valid"] is True
        
        validation_multi = mock_provider._validate_vision_content(metadata_multi)
        assert validation_multi["valid"] is True
    
    def test_vision_fallback_mock(
        self,
        mock_provider,
        sample_vision_messages
    ):
        """Тест fallback на текстовый режим."""
        # Тестируем fallback функцию
        text_only = mock_provider._fallback_to_text_only(sample_vision_messages)
        
        assert len(text_only) == 1
        assert text_only[0]["role"] == "user"
        assert text_only[0]["content"] == "Опиши это изображение подробно"
        
        # Проверяем что изображения исключены
        assert "image_url" not in str(text_only)
    
    @pytest.mark.asyncio
    async def test_rate_limit_handling_mock(
        self,
        mock_provider,
        sample_vision_messages
    ):
        """Тест обработки rate limit ошибок."""
        rate_limit_response = MockOpenRouterResponses.get_rate_limit_response() 
        
        with patch('apps.api.src.lib.http_client.create_http_client') as mock_http:
            mock_client = AsyncMock()
            mock_http.return_value.__aenter__.return_value = mock_client
            
            # Настройка rate limit ошибки
            from httpx import HTTPStatusError
            
            mock_response = MagicMock() 
            mock_response.status_code = 429
            mock_response.json.return_value = rate_limit_response
            mock_response.raise_for_status.side_effect = HTTPStatusError(
                "429",
                request=MagicMock(),
                response=mock_response
            )
            mock_client.post.return_value = mock_response
            
            # Проверяем обработку rate limit
            with pytest.raises(HTTPStatusError):
                await mock_provider.generate("Test rate limit")
    
    def test_vision_content_validation_edge_cases_mock(self, mock_provider):
        """Тест валидации edge cases для vision контента."""
        # Тест слишком много изображений
        too_many_images_messages = [
            {
                "role": "user",
                "content": [{"type": "text", "text": "Тест"}] + 
                          [{"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,test{i}"}} 
                           for i in range(15)]  # 15 изображений > лимита 10
            }
        ]
        
        processed, metadata = mock_provider._process_multimodal_messages(too_many_images_messages)
        validation = mock_provider._validate_vision_content(metadata)
        
        assert validation["valid"] is False
        assert "Too many images" in validation["error"]
        
        # Тест пустого контента
        empty_messages = [{"role": "user", "content": []}]
        processed_empty, metadata_empty = mock_provider._process_multimodal_messages(empty_messages)
        
        assert metadata_empty["has_multimodal"] is False
        assert metadata_empty["image_count"] == 0


class TestOpenRouterVisionModelsSupport:
    """Тесты поддержки vision в разных моделях OpenRouter."""
    
    @pytest.fixture
    def vision_models_list(self):
        """Список vision моделей для тестирования."""
        return [
            "openai/gpt-4o",
            "openai/gpt-4o-mini",
            "anthropic/claude-3-5-sonnet",
            "anthropic/claude-3-5-haiku", 
            "google/gemini-2.0-flash-thinking",
            "google/gemini-pro-vision",
            "x-ai/grok-vision-beta",
            "meta-llama/llama-3.2-90b-vision-instruct"
        ]
    
    @pytest.fixture
    def text_only_models_list(self):
        """Список моделей без vision поддержки."""
        return [
            "openai/gpt-3.5-turbo",
            "anthropic/claude-3-haiku",
            "meta-llama/llama-3-70b-instruct"
        ]
    
    def test_vision_models_configuration_mock(
        self,
        vision_models_list,
        text_only_models_list
    ):
        """Мок-тест конфигурации vision моделей."""
        sample_vision_message = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Тест"},
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,test"}}
                ]
            }
        ]
        
        # Тест vision моделей
        for model_id in vision_models_list:
            provider = OpenRouterTextProvider(model_id)
            
            # Должны правильно обрабатывать multimodal контент
            processed, metadata = provider._process_multimodal_messages(sample_vision_message)
            validation = provider._validate_vision_content(metadata)
            
            assert metadata["has_multimodal"] is True
            assert validation["valid"] is True
            
        # Тест что fallback работает для text-only моделей
        for model_id in text_only_models_list:
            provider = OpenRouterTextProvider(model_id)
            
            # Те же сообщения должны обрабатываться (но с fallback)
            text_only = provider._fallback_to_text_only(sample_vision_message)
            
            assert len(text_only) == 1
            assert "image" not in str(text_only[0]["content"]).lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])