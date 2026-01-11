"""Сервис для работы с MITAI API."""
from __future__ import annotations

import httpx
from typing import Optional
from apps.api.src.domain.models import User


class MitaiAPIService:
    """Сервис для генерации текста через MITAI API."""
    
    # Доступные модели (соответствуют нашему API)
    AVAILABLE_MODELS = [
        # OpenAI модели через OpenRouter
        "gpt-4o",
        "gpt-4o-mini", 
        "gpt-4.1",
        "gpt-4.1-mini",
        "o4-mini",
        "openai/gpt-5",  # GPT-5 через OpenRouter
        
        # Gemini модели через OpenRouter
        "openrouter:google/gemini-2.5-pro",
        "openrouter:google/gemini-2.5-flash-preview-09-2025",
        "gemini-2.0-flash",
        
        # Claude модели через OpenRouter
        "claude-opus-4-1",
        "claude-opus-4-20250514",
        "claude-sonnet-4",
        "claude-3-5-sonnet-latest",
        "claude-3-haiku-20240307",
    ]
    
    def __init__(self, api_base_url: str = "http://localhost:8000"):
        """Инициализация сервиса."""
        self.api_base_url = api_base_url.rstrip("/")
    
    async def get_jwt_token(self, user: User) -> str:
        """Получает JWT токен для пользователя через API авторизации."""
        if not user.token:
            raise ValueError("У пользователя отсутствует токен авторизации")
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.api_base_url}/api/auth/token",
                headers={"Content-Type": "application/json"},
                json={"token": user.token},
                timeout=10.0
            )
            response.raise_for_status()
            result = response.json()
            return result["access_token"]
    
    async def generate_text_streaming(
        self,
        messages: list[dict[str, str]],
        user: User,
        model: str = "openai/gpt-5",
        on_chunk_callback=None,
        max_retries: int = 2
    ) -> str:
        """
        Генерирует текст с real-time streaming через callback.
        
        Args:
            messages: Список сообщений [{"role": "user", "content": "..."}]
            model: Название модели
            on_chunk_callback: Async функция для обработки каждого chunk'а
            max_retries: Количество повторных попыток при ошибке
        
        Returns:
            Полный сгенерированный текст
        """
        # Доверяем модели, выбранной пользователем через API
        # API сам валидирует модели через OpenRouter
        
        # Передаем messages напрямую в API
        # API сам обработает system prompt из настроек пользователя и добавит его к messages
        print(f"📨 Sending {len(messages)} messages to API")
        for msg in messages:
            print(f"   {msg.get('role', 'unknown')}: {msg.get('content', '')[:50]}...")
        
        # Получаем JWT токен для авторизации
        jwt_token = await self.get_jwt_token(user)
        
        last_error = None
        for attempt in range(max_retries + 1):
            try:
                async with httpx.AsyncClient() as client:
                    async with client.stream(
                        "POST",
                        f"{self.api_base_url}/api/text/generate/stream",
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": f"Bearer {jwt_token}"
                        },
                        json={
                            "messages": messages,
                            "model_id": model
                        },
                        timeout=60.0
                    ) as response:
                        response.raise_for_status()
                        
                        full_text = ""
                        async for line in response.aiter_lines():
                            if line.startswith("data: "):
                                data_str = line[6:]
                                try:
                                    import json
                                    data = json.loads(data_str)
                                    if data.get("type") == "chunk" and "text" in data:
                                        chunk_text = data["text"]
                                        full_text += chunk_text
                                        
                                        # Вызываем callback для real-time обновления
                                        if on_chunk_callback:
                                            try:
                                                await on_chunk_callback(chunk_text, full_text)
                                            except Exception as cb_error:
                                                print(f"❌ Ошибка в callback: {cb_error}")
                                    elif data.get("type") == "error":
                                        raise ValueError(f"Ошибка генерации: {data.get('error', 'Неизвестная ошибка')}")
                                    elif data.get("type") == "end":
                                        break
                                except json.JSONDecodeError:
                                    continue
                        
                        # Проверяем, не является ли ответ JSON объектом
                        if full_text.startswith("{") and full_text.endswith("}"):
                            try:
                                parsed_response = json.loads(full_text)
                                if "assistant_response" in parsed_response:
                                    full_text = parsed_response["assistant_response"]
                                    print(f"🔧 Извлечён текст из JSON response: {full_text[:100]}...")
                            except json.JSONDecodeError:
                                print(f"⚠️ Ответ выглядит как JSON, но не парсится: {full_text[:100]}...")
                        
                        return full_text if full_text else "Пустой ответ от модели"
            
            except Exception as e:
                last_error = e
                
                # Не повторяем запросы при rate limiting (429) и других HTTP ошибках клиента (4xx)
                if hasattr(e, 'response') and e.response is not None:
                    status_code = e.response.status_code
                    if 400 <= status_code < 500:
                        print(f"❌ HTTP {status_code} ошибка, не повторяем: {e}")
                        raise Exception(f"HTTP {status_code}: {str(e)}") from e
                
                if attempt < max_retries:
                    import asyncio
                    # Экспоненциальный backoff только для серверных ошибок
                    wait_time = (2 ** attempt) * 1  # 1s, 2s, 4s...
                    print(f"⏳ Повторная попытка {attempt + 1}/{max_retries} через {wait_time}s")
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    raise Exception(
                        f"Не удалось сгенерировать текст после {max_retries + 1} попыток: {str(e)}"
                    ) from last_error
    
    async def generate_text_with_history(
        self,
        messages: list[dict[str, str]],
        user: User,
        model: str = "openai/gpt-5",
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
        # Доверяем модели, выбранной пользователем через API
        # API сам валидирует модели через OpenRouter
        
        # Передаем messages напрямую в API
        # API сам обработает system prompt из настроек пользователя и добавит его к messages
        print(f"📨 Sending {len(messages)} messages to API")
        for msg in messages:
            print(f"   {msg.get('role', 'unknown')}: {msg.get('content', '')[:50]}...")
        
        # Получаем JWT токен для авторизации
        jwt_token = await self.get_jwt_token(user)
        
        last_error = None
        for attempt in range(max_retries + 1):
            try:
                async with httpx.AsyncClient() as client:
                    # Используем streaming endpoint
                    async with client.stream(
                        "POST",
                        f"{self.api_base_url}/api/text/generate/stream",
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": f"Bearer {jwt_token}"
                        },
                        json={
                            "messages": messages,
                            "model_id": model
                        },
                        timeout=60.0  # Увеличиваем таймаут для streaming
                    ) as response:
                        response.raise_for_status()
                        
                        full_text = ""
                        async for line in response.aiter_lines():
                            if line.startswith("data: "):
                                data_str = line[6:]  # Убираем "data: "
                                try:
                                    import json
                                    data = json.loads(data_str)
                                    if data.get("type") == "chunk" and "text" in data:
                                        full_text += data["text"]
                                    elif data.get("type") == "error":
                                        raise ValueError(f"Ошибка генерации: {data.get('error', 'Неизвестная ошибка')}")
                                    elif data.get("type") == "end":
                                        break
                                except json.JSONDecodeError:
                                    continue
                        
                        # Проверяем, не является ли ответ JSON объектом
                        if full_text.startswith("{") and full_text.endswith("}"):
                            try:
                                parsed_response = json.loads(full_text)
                                if "assistant_response" in parsed_response:
                                    full_text = parsed_response["assistant_response"]
                                    print(f"🔧 Извлечён текст из JSON response: {full_text[:100]}...")
                            except json.JSONDecodeError:
                                print(f"⚠️ Ответ выглядит как JSON, но не парсится: {full_text[:100]}...")
                        
                        return full_text if full_text else "Пустой ответ от модели"
            
            except Exception as e:
                last_error = e
                
                # Не повторяем запросы при rate limiting (429) и других HTTP ошибках клиента (4xx)
                if hasattr(e, 'response') and e.response is not None:
                    status_code = e.response.status_code
                    if 400 <= status_code < 500:
                        print(f"❌ HTTP {status_code} ошибка, не повторяем: {e}")
                        raise Exception(f"HTTP {status_code}: {str(e)}") from e
                
                if attempt < max_retries:
                    # Экспоненциальный backoff только для серверных ошибок
                    import asyncio
                    wait_time = (2 ** attempt) * 1  # 1s, 2s, 4s...
                    print(f"⏳ Повторная попытка {attempt + 1}/{max_retries} через {wait_time}s")
                    await asyncio.sleep(wait_time)
                    continue
                else:
                    # Последняя попытка не удалась
                    raise Exception(
                        f"Не удалось сгенерировать текст после {max_retries + 1} попыток: {str(e)}"
                    ) from last_error
    
    async def generate_dialog_title(self, dialog_id, user: User) -> dict:
        """
        Генерирует умное название для диалога через AI.
        
        Args:
            dialog_id: ID диалога
            user: Объект пользователя для авторизации
        
        Returns:
            dict с ключом 'title' или None при ошибке
        """
        try:
            # Получаем JWT токен для авторизации
            jwt_token = await self.get_jwt_token(user)
            
            async with httpx.AsyncClient() as client:
                response = await client.patch(
                    f"{self.api_base_url}/api/dialogs/{dialog_id}/generate-title",
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {jwt_token}"
                    },
                    timeout=30.0
                )
                response.raise_for_status()
                return response.json()
        except Exception as e:
            print(f"❌ Ошибка генерации названия диалога: {e}")
            return None
    
    @classmethod
    def get_model_display_name(cls, model: str) -> str:
        """Возвращает читаемое название модели."""
        model_names = {
            "gpt-4o": "GPT-4o",
            "gpt-4o-mini": "GPT-4o Mini",
            "gpt-4.1": "GPT-4.1",
            "gpt-4.1-mini": "GPT-4.1 Mini",
            "o4-mini": "o1 Mini",
            "openrouter:google/gemini-2.5-pro": "Gemini 2.5 Pro",
            "openrouter:google/gemini-2.5-flash-preview-09-2025": "Gemini 2.5 Flash",
            "gemini-2.0-flash": "Gemini 2.0 Flash",
            "claude-opus-4-1": "Claude Opus 4.1",
            "claude-opus-4-20250514": "Claude Opus 4",
            "claude-sonnet-4": "Claude Sonnet 4",
            "claude-3-5-sonnet-latest": "Claude 3.5 Sonnet",
            "claude-3-haiku-20240307": "Claude 3 Haiku",
            "openai/gpt-5": "GPT-5",
        }
        return model_names.get(model, model)


# Глобальный экземпляр сервиса
# В Docker используем DNS имя контейнера API
# ВАЖНО: Используем имя сервиса из docker-compose (api)
mitai_api_service = MitaiAPIService(api_base_url="http://api:8000")