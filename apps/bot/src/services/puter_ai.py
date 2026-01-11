"""Сервис для работы с Puter AI через PuterClient."""
from __future__ import annotations

import asyncio
import os
from typing import Optional

from puter_client import PuterClient


class PuterAIService:
    """Сервис для генерации текста через Puter AI."""
    
    # Доступные модели (соответствуют Puter API)
    AVAILABLE_MODELS = [
        # GPT-5 серия
        "gpt-5",
        "gpt-5-mini",
        "gpt-5-nano",
        
        # GPT-4.1 серия
        "gpt-4.1",
        "gpt-4.1-mini",
        
        # GPT-4 серия
        "gpt-4o",
        "gpt-4o-mini",
        "o4-mini",
        
        # Gemini
        "openrouter:google/gemini-2.5-pro",
        "openrouter:google/gemini-2.5-flash-preview-09-2025",
        "gemini-2.0-flash",
        
        # Claude 4
        "claude-opus-4-1",
        "claude-opus-4-20250514",
        "claude-sonnet-4",
        
        # Claude 3.5
        "claude-3-5-sonnet-latest",
        "claude-3-5-sonnet-20241022",
        
        # Claude 3
        "claude-3-haiku-20240307",
    ]
    
    def __init__(self):
        """Инициализация сервиса."""
        self.client: Optional[PuterClient] = None
        self._lock = asyncio.Lock()
    
    def _ensure_client(self) -> PuterClient:
        """Проверяет наличие клиента и создает при необходимости."""
        if self.client is None:
            api_key = os.getenv("PUTER_API_KEY")
            if not api_key:
                raise ValueError(
                    "PUTER_API_KEY не найден в переменных окружения. "
                    "Добавьте его в .env файл."
                )
            self.client = PuterClient()
        return self.client
    
    async def generate_text(
        self,
        prompt: str,
        model: str = "claude-3-5-sonnet-latest",
        max_retries: int = 2
    ) -> str:
        """
        Генерирует текст используя указанную модель.
        
        Args:
            prompt: Текстовый запрос к модели
            model: Название модели (по умолчанию claude-3.5-sonnet)
            max_retries: Количество повторных попыток при ошибке
        
        Returns:
            Сгенерированный текст
        
        Raises:
            ValueError: Если модель не поддерживается
            Exception: При ошибке генерации после всех попыток
        """
        if model not in self.AVAILABLE_MODELS:
            raise ValueError(
                f"Модель '{model}' не поддерживается. "
                f"Доступные модели: {', '.join(self.AVAILABLE_MODELS)}"
            )
        
        async with self._lock:
            client = self._ensure_client()
            
            last_error = None
            for attempt in range(max_retries + 1):
                try:
                    response = await client.chat(
                        model=model,
                        prompt=prompt
                    )
                    return response
                
                except Exception as e:
                    last_error = e
                    if attempt < max_retries:
                        # Ждем перед повторной попыткой
                        await asyncio.sleep(1 * (attempt + 1))
                        continue
                    else:
                        # Последняя попытка не удалась
                        raise Exception(
                            f"Не удалось сгенерировать текст после {max_retries + 1} попыток: {str(e)}"
                        ) from last_error
    
    async def generate_text_with_history(
        self,
        messages: list[dict[str, str]],
        model: str = "gpt-5",
        max_retries: int = 2
    ) -> str:
        """
        Генерирует текст с учётом истории сообщений.
        
        Args:
            messages: Список сообщений [{"role": "user", "content": "..."}]
            model: Название модели
            max_retries: Количество повторных попыток при ошибке
        
        Returns:
            Сгенерированный текст
        
        Raises:
            ValueError: Если модель не поддерживается
            Exception: При ошибке генерации после всех попыток
        """
        if model not in self.AVAILABLE_MODELS:
            raise ValueError(
                f"Модель '{model}' не поддерживается. "
                f"Доступные модели: {', '.join(self.AVAILABLE_MODELS)}"
            )
        
        async with self._lock:
            client = self._ensure_client()
            
            last_error = None
            for attempt in range(max_retries + 1):
                try:
                    # Используем chat_completion с историей
                    result = []
                    async for chunk in client.chat_completion(
                        model=model,
                        messages=messages,
                        stream=False
                    ):
                        result.append(chunk)
                    
                    return "".join(result)
                
                except Exception as e:
                    last_error = e
                    if attempt < max_retries:
                        # Ждем перед повторной попыткой
                        await asyncio.sleep(1 * (attempt + 1))
                        continue
                    else:
                        # Последняя попытка не удалась
                        raise Exception(
                            f"Не удалось сгенерировать текст после {max_retries + 1} попыток: {str(e)}"
                        ) from last_error
    
    async def generate_image(
        self,
        prompt: str,
        model: str = "black-forest-labs/FLUX.1-schnell",
        size: str = "1024x1024",
        **kwargs
    ) -> bytes:
        """
        Генерация изображения через Puter AI.
        
        Args:
            prompt: Текстовое описание изображения
            model: Модель FLUX для генерации
            size: Размер изображения (например, "1024x1024")
            **kwargs: Дополнительные параметры
            
        Returns:
            Байты изображения (PNG)
        """
        async with self._lock:
            client = self._ensure_client()
            return await client.txt2img(
                prompt=prompt,
                model=model,
                size=size,
                **kwargs
            )
    
    @classmethod
    def get_model_display_name(cls, model: str) -> str:
        """Возвращает читаемое название модели."""
        model_names = {
            "gpt-5": "GPT-5",
            "gpt-5-mini": "GPT-5 Mini",
            "gpt-5-nano": "GPT-5 Nano",
            "gpt-4.1": "GPT-4.1",
            "gpt-4.1-mini": "GPT-4.1 Mini",
            "gpt-4o": "GPT-4o",
            "gpt-4o-mini": "GPT-4o Mini",
            "o4-mini": "o4 Mini",
            "openrouter:google/gemini-2.5-pro": "Gemini 2.5 Pro",
            "openrouter:google/gemini-2.5-flash-preview-09-2025": "Gemini 2.5 Flash",
            "gemini-2.0-flash": "Gemini 2.0 Flash",
            "claude-opus-4-1": "Claude Opus 4.1",
            "claude-opus-4-20250514": "Claude Opus 4",
            "claude-sonnet-4": "Claude Sonnet 4",
            "claude-3-5-sonnet-latest": "Claude 3.5 Sonnet",
            "claude-3-5-sonnet-20241022": "Claude 3.5 Sonnet (2024-10)",
            "claude-3-haiku-20240307": "Claude 3 Haiku",
        }
        return model_names.get(model, model)
    
    # FLUX model display names
    FLUX_MODEL_NAMES = {
        "flux-schnell": "FLUX.1 Schnell",
        "flux-pro": "FLUX.1 PRO",
        "flux-1.1-pro": "FLUX.1.1 PRO",
        "flux-1.1-pro-ultra": "FLUX.1.1 PRO Ultra",
        "flux-kontext-pro": "FLUX Kontext Pro",
        "flux-kontext-max": "FLUX Kontext Max",
        "flux-kontext-multi": "FLUX Kontext Multi",
    }
    
    @classmethod
    def get_flux_model_display_name(cls, model_id: str) -> str:
        """Возвращает читаемое название FLUX модели."""
        return cls.FLUX_MODEL_NAMES.get(model_id, model_id)


# Глобальный экземпляр сервиса
puter_ai_service = PuterAIService()

