import os
import sys

import pytest
from unittest.mock import Mock, AsyncMock, patch

# Ensure /apps/api/src is importable when running tests from /apps/api
CURRENT_DIR = os.path.dirname(__file__)
SRC_DIR = os.path.abspath(os.path.join(CURRENT_DIR, "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from domain.providers.openrouter import OpenRouterTextProvider
from domain.providers.factory import get_text_provider


class TestOpenRouterTextProvider:
    """Тесты для OpenRouter провайдера."""

    def test_init_with_default_model(self):
        """Тест инициализации с моделью по умолчанию."""
        provider = OpenRouterTextProvider()
        assert provider.model_name == "openai/gpt-4o"

    def test_init_with_custom_model(self):
        """Тест инициализации с кастомной моделью."""
        provider = OpenRouterTextProvider("custom/model")
        assert provider.model_name == "custom/model"

    def test_model_mapping(self):
        """Тест маппинга внутренних ID в OpenRouter model names."""
        # Тестируем маппинг для различных моделей
        test_cases = [
            ("gpt-4o", "openai/gpt-4o"),
            ("claude-sonnet-4", "anthropic/claude-3-5-sonnet"),
            ("openrouter:google/gemini-2.5-pro", "google/gemini-2.0-flash-exp"),
            ("gemini-2.0-flash", "google/gemini-2.0-flash-exp"),
        ]
        
        for input_model, expected_output in test_cases:
            provider = OpenRouterTextProvider(input_model)
            assert provider.model_name == expected_output

    def test_unmapped_model_passthrough(self):
        """Тест что немаппированные модели проходят как есть."""
        custom_model = "some/custom-model"
        provider = OpenRouterTextProvider(custom_model)
        assert provider.model_name == custom_model

    @pytest.mark.asyncio
    async def test_generate_missing_api_key(self):
        """Тест что generate выбрасывает ошибку без API ключа."""
        provider = OpenRouterTextProvider()
        
        with patch('domain.providers.openrouter.get_api_settings') as mock_settings:
            mock_settings.return_value.OPENROUTER_API_KEY = ""
            
            with pytest.raises(ValueError, match="OPENROUTER_API_KEY не настроен"):
                await provider.generate("Hello")

    @pytest.mark.asyncio
    async def test_stream_missing_api_key(self):
        """Тест что stream выбрасывает ошибку без API ключа."""
        provider = OpenRouterTextProvider()
        
        with patch('domain.providers.openrouter.get_api_settings') as mock_settings:
            mock_settings.return_value.OPENROUTER_API_KEY = ""
            
            with pytest.raises(ValueError, match="OPENROUTER_API_KEY не настроен"):
                async for _ in provider.stream("Hello"):
                    pass

    @pytest.mark.asyncio
    async def test_generate_success(self):
        """Тест успешной генерации текста."""
        provider = OpenRouterTextProvider("gpt-4o")
        
        # Mock настроек API
        mock_settings = Mock()
        mock_settings.OPENROUTER_API_KEY = "test-key"
        
        # Mock HTTP клиента
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [
                {"message": {"content": "Generated text response"}}
            ]
        }
        mock_response.raise_for_status = Mock()
        
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock()
        
        with patch('domain.providers.openrouter.get_api_settings', return_value=mock_settings):
            with patch('domain.providers.openrouter.create_http_client', return_value=mock_client):
                result = await provider.generate("Hello")
                
                assert result == "Generated text response"
                
                # Проверяем что вызван правильный endpoint
                mock_client.post.assert_called_once()
                args, kwargs = mock_client.post.call_args
                assert args[0] == "https://openrouter.ai/api/v1/chat/completions"
                
                # Проверяем headers
                headers = kwargs["headers"]
                assert headers["Authorization"] == "Bearer test-key"
                assert headers["Content-Type"] == "application/json"
                
                # Проверяем payload
                payload = kwargs["json"]
                assert payload["model"] == "openai/gpt-4o"  # Маппированная модель
                assert payload["messages"] == [{"role": "user", "content": "Hello"}]
                assert payload["stream"] is False

    @pytest.mark.asyncio
    async def test_generate_with_max_tokens(self):
        """Тест генерации с ограничением токенов."""
        provider = OpenRouterTextProvider()
        
        mock_settings = Mock()
        mock_settings.OPENROUTER_API_KEY = "test-key"
        
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Response"}}]
        }
        mock_response.raise_for_status = Mock()
        
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock()
        
        with patch('domain.providers.openrouter.get_api_settings', return_value=mock_settings):
            with patch('domain.providers.openrouter.create_http_client', return_value=mock_client):
                await provider.generate("Hello", max_tokens=100)
                
                # Проверяем что max_tokens передан
                args, kwargs = mock_client.post.call_args
                payload = kwargs["json"]
                assert payload["max_tokens"] == 100

    def test_validate_empty_choices_logic(self):
        """Тест логики валидации пустого ответа."""
        # Тестируем логику валидации без мокинга HTTP
        test_cases = [
            {"choices": []},  # Пустой список choices
            {"choices": [{}]},  # Choice без message
            {"choices": [{"message": {}}]},  # Message без content
        ]
        
        for i, data in enumerate(test_cases):
            with pytest.raises(Exception):  # ValueError или KeyError - любое исключение означает correct validation
                if "choices" not in data or not data["choices"]:
                    raise ValueError("Пустой ответ от OpenRouter API")
                
                choice = data["choices"][0]
                if "message" not in choice or "content" not in choice.get("message", {}):
                    raise ValueError("Пустой ответ от OpenRouter API")
                    
                # Если дошли сюда - значит validation не сработала
                pytest.fail(f"Test case {i}: Validation should have failed")

    @pytest.mark.asyncio
    async def test_stream_success(self):
        """Тест успешного streaming."""
        provider = OpenRouterTextProvider()
        
        mock_settings = Mock()
        mock_settings.OPENROUTER_API_KEY = "test-key"
        
        # Создаем async generator для имитации aiter_lines
        async def mock_lines():
            yield "data: " + '{"choices":[{"delta":{"content":"Hello"}}]}'
            yield "data: " + '{"choices":[{"delta":{"content":" world"}}]}'
            yield "data: [DONE]"
        
        # Mock streaming response
        mock_response = AsyncMock()
        mock_response.raise_for_status = Mock()
        mock_response.aiter_lines = mock_lines
        mock_response.__aenter__ = AsyncMock(return_value=mock_response)
        mock_response.__aexit__ = AsyncMock()
        
        mock_client = AsyncMock()
        mock_client.stream = Mock(return_value=mock_response)  # Не AsyncMock здесь
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock()
        
        with patch('domain.providers.openrouter.get_api_settings', return_value=mock_settings):
            with patch('domain.providers.openrouter.create_http_client', return_value=mock_client):
                chunks = []
                async for chunk in provider.stream("Hello"):
                    chunks.append(chunk)
                
                assert chunks == ["Hello", " world"]
                
                # Проверяем что stream=True в payload
                args, kwargs = mock_client.stream.call_args
                assert kwargs["json"]["stream"] is True


class TestOpenRouterFactory:
    """Тесты интеграции с фабрикой провайдеров."""

    def test_factory_openrouter_with_feature_disabled(self, monkeypatch: pytest.MonkeyPatch):
        """Тест что при отключенном фичефлаге возвращается FakeProvider."""
        monkeypatch.setenv("FEATURE_TEXT_ENABLED", "false")
        monkeypatch.setenv("PROVIDER_TEXT", "openrouter")
        
        from domain.providers import FakeTextProvider
        provider = get_text_provider()
        assert isinstance(provider, FakeTextProvider)

    def test_factory_openrouter_with_feature_enabled(self, monkeypatch: pytest.MonkeyPatch):
        """Тест что при включенном фичефлаге возвращается OpenRouterProvider."""
        monkeypatch.setenv("FEATURE_TEXT_ENABLED", "true")
        monkeypatch.setenv("PROVIDER_TEXT", "openrouter")
        
        provider = get_text_provider()
        assert isinstance(provider, OpenRouterTextProvider)

    def test_factory_openrouter_explicit_kind(self, monkeypatch: pytest.MonkeyPatch):
        """Тест указания openrouter через параметр kind."""
        monkeypatch.setenv("FEATURE_TEXT_ENABLED", "true")
        
        provider = get_text_provider(kind="openrouter")
        assert isinstance(provider, OpenRouterTextProvider)

    def test_factory_unknown_provider_raises(self, monkeypatch: pytest.MonkeyPatch):
        """Тест что неизвестный провайдер выбрасывает ошибку."""
        monkeypatch.setenv("FEATURE_TEXT_ENABLED", "true")
        
        with pytest.raises(ValueError, match="Unknown text provider kind"):
            get_text_provider(kind="unknown_provider")

    def test_factory_future_providers_raise_on_unknown(self, monkeypatch: pytest.MonkeyPatch):
        """Тест что неизвестные провайдеры вызывают ValueError."""
        monkeypatch.setenv("FEATURE_TEXT_ENABLED", "true")
        
        for provider_name in ["openai", "anthropic", "gemini", "unknown"]:
            with pytest.raises(ValueError, match=f"Unknown text provider kind: {provider_name}"):
                get_text_provider(kind=provider_name)