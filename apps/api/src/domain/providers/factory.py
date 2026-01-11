from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from .base import TextProvider, ImageProvider, VideoProvider
from .fake import FakeTextProvider, FakeImageProvider, FakeVideoProvider
from .openrouter import OpenRouterTextProvider


class ProviderSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', case_sensitive=False, extra='ignore')

    PROVIDER_TEXT: str = Field(default='fake')
    PROVIDER_IMAGE: str = Field(default='fake')
    PROVIDER_VIDEO: str = Field(default='fake')

    # Feature flags: when False, non-fake providers are force-fallback to Fake*
    FEATURE_TEXT_ENABLED: bool = Field(default=False)
    FEATURE_IMAGE_ENABLED: bool = Field(default=False)
    FEATURE_VIDEO_ENABLED: bool = Field(default=False)


def _normalize(value: str | None) -> str:
    return (value or '').strip().lower()


def get_text_provider(kind: str | None = None, model_id: str | None = None, model_settings: dict | None = None) -> TextProvider:
    print("\n🏭 === DEBUG: PROVIDER FACTORY ===")
    print(f"🔧 Factory - Creating text provider")
    print(f"🎯 Kind: {kind}")
    print(f"🤖 Model ID: {model_id}")
    print(f"⚙️  Model settings received: {model_settings}")
    
    # Создаем fresh instance настроек для каждого вызова (важно для тестов)
    settings = ProviderSettings()
    resolved = _normalize(kind) or _normalize(settings.PROVIDER_TEXT)
    print(f"🔄 Resolved provider: {resolved}")
    print(f"🎛️  Feature enabled: {settings.FEATURE_TEXT_ENABLED}")
    
    if resolved == 'fake':
        print("🎭 Creating FakeTextProvider")
        print("🏭 === END DEBUG FACTORY ===\n")
        return FakeTextProvider()
    if not settings.FEATURE_TEXT_ENABLED:
        # real providers disabled → fallback to fake
        print("⚠️  Features disabled, fallback to FakeTextProvider")
        print("🏭 === END DEBUG FACTORY ===\n")
        return FakeTextProvider()
    
    # Поддерживаемые провайдеры
    final_model_id = model_id or "openai/gpt-4o"
    final_settings = model_settings or {}
    
    if resolved == 'openrouter':
        print(f"🌐 Creating OpenRouterTextProvider")
        print(f"   📋 Final model_id: {final_model_id}")
        print(f"   ⚙️  Final settings: {final_settings}")
        print("🏭 === END DEBUG FACTORY ===\n")
        return OpenRouterTextProvider(model_id=final_model_id, model_settings=final_settings)
    if resolved == 'openai':
        # OpenAI модели через OpenRouter provяinder
        print(f"🤖 Creating OpenRouterTextProvider (for OpenAI)")
        print(f"   📋 Final model_id: {final_model_id}")
        print(f"   ⚙️  Final settings: {final_settings}")
        print("🏭 === END DEBUG FACTORY ===\n")
        return OpenRouterTextProvider(model_id=final_model_id, model_settings=final_settings)
    
    raise ValueError(f"Unknown text provider kind: {resolved}")


def get_image_provider(kind: str | None = None) -> ImageProvider:
    settings = ProviderSettings()
    resolved = _normalize(kind) or _normalize(settings.PROVIDER_IMAGE)
    if resolved == 'fake':
        return FakeImageProvider()
    if not settings.FEATURE_IMAGE_ENABLED:
        return FakeImageProvider()
    raise ValueError(f"Unknown image provider kind: {resolved}")


def get_video_provider(kind: str | None = None) -> VideoProvider:
    settings = ProviderSettings()
    resolved = _normalize(kind) or _normalize(settings.PROVIDER_VIDEO)
    if resolved == 'fake':
        return FakeVideoProvider()
    if not settings.FEATURE_VIDEO_ENABLED:
        return FakeVideoProvider()
    raise ValueError(f"Unknown video provider kind: {resolved}")


# Backward compatibility - для случаев где используется прямой доступ к настройкам
provider_settings = ProviderSettings()
