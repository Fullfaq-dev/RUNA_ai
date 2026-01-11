#!/usr/bin/env python3
"""
Клиент для работы с Puter.js API.
Поддерживает различные языковые модели через единый интерфейс.
"""

import os
import json
import asyncio
import base64
import mimetypes
from pathlib import Path
from typing import List, Dict, Optional, AsyncGenerator, Union
import aiohttp
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

class PuterClient:
    """Клиент для взаимодействия с Puter.js API."""
    
    API_ENDPOINT = "https://api.puter.com/drivers/call"
    
    # Маппинг моделей на драйверы
    MODEL_DRIVERS = {
        # OpenAI модели
        "gpt-4o": "openai-completion",
        "gpt-4o-mini": "openai-completion",
        "gpt-4-turbo": "openai-completion",
        "gpt-4": "openai-completion",
        "gpt-3.5-turbo": "openai-completion",
        "o1": "openai-completion",
        "o1-mini": "openai-completion",
        "o1-pro": "openai-completion",
        "o3": "openai-completion",
        "o3-mini": "openai-completion",
        "o4-mini": "openai-completion",
        "gpt-4.1": "openai-completion",
        "gpt-4.1-mini": "openai-completion",
        "gpt-4.1-nano": "openai-completion",
        "gpt-5": "openai-completion",
        "gpt-5-mini": "openai-completion",
        "gpt-5-nano": "openai-completion",
        
        # Claude модели
        "claude-3-opus": "claude",
        "claude-3-sonnet": "claude",
        "claude-3-haiku": "claude",
        "claude-3-haiku-20240307": "claude",
        "claude-3-5-sonnet": "claude",
        "claude-3-5-sonnet-latest": "claude",
        "claude-3-5-sonnet-20241022": "claude",
        "claude-3-5-haiku": "claude",
        "claude-3-7-sonnet": "claude",
        "claude-opus-4-1": "claude",
        "claude-opus-4-20250514": "claude",
        "claude-sonnet-4": "claude",
        "claude-4-opus": "claude",
        "claude-4-sonnet": "claude",
        
        # Gemini модели
        "gemini-pro": "gemini",
        "gemini-1.5-flash": "gemini",
        "gemini-1.5-pro": "gemini",
        "gemini-2.0-flash": "gemini",
        "gemini-2.5-pro": "gemini",
        "gemini-2.5-flash": "gemini",
        "gemini-2.5-flash-thinking": "gemini",
        
        # Mistral модели
        "mistral-small": "mistral",
        "mistral-medium": "mistral",
        "mistral-large": "mistral",
        "mistral-7b": "mistral",
        "mixtral-8x7b": "mistral",
        
        # DeepSeek модели
        "deepseek-v3": "deepseek",
        "deepseek-chat": "deepseek",
        "deepseek-coder": "deepseek",
        
        # Grok модели
        "grok-2": "xai",
        "grok-3": "xai",
        "grok-beta": "xai",
    }
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Инициализация клиента.
        
        Args:
            api_key: API ключ Puter.js. Если не указан, берётся из PUTER_API_KEY env.
        """
        self.api_key = os.getenv("PUTER_API_KEY")
        if not self.api_key:
            raise ValueError(
                "API ключ не найден. Укажите api_key или установите PUTER_API_KEY в окружении."
            )
    
    def _get_driver_for_model(self, model: str) -> str:
        """Определяет драйвер для указанной модели."""
        # Прямое совпадение
        if model in self.MODEL_DRIVERS:
            return self.MODEL_DRIVERS[model]
        
        # Определение по ключевым словам
        model_lower = model.lower()
        
        # OpenAI модели (GPT, o-series)
        if any(x in model_lower for x in ["gpt", "o1", "o3", "o4", "chatgpt"]):
            return "openai-completion"
        
        # Claude модели (Anthropic)
        elif "claude" in model_lower:
            return "claude"
        
        # Gemini модели (Google)
        elif "gemini" in model_lower:
            return "gemini"
        
        # Mistral модели
        elif any(x in model_lower for x in ["mistral", "mixtral", "pixtral", "codestral", "ministral"]):
            return "mistral"
        
        # DeepSeek модели
        elif "deepseek" in model_lower:
            return "deepseek"
        
        # Grok модели (xAI)
        elif "grok" in model_lower:
            return "xai"
        
        # По умолчанию используем OpenAI
        return "openai-completion"
    
    def _get_headers(self) -> Dict[str, str]:
        """Формирует заголовки для запроса."""
        return {
            "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "content-type": "text/plain;actually=json",
            "accept": "*/*",
            "origin": "https://docs.puter.com",
            "referer": "https://docs.puter.com/",
        }
    
    @staticmethod
    def _file_to_base64(file_path: Union[str, Path]) -> tuple[str, str]:
        """
        Конвертирует файл в base64.
        
        Returns:
            tuple: (base64_data, mime_type)
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"Файл не найден: {file_path}")
        
        # Определяем MIME type
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if not mime_type:
            mime_type = "application/octet-stream"
        
        # Читаем и конвертируем в base64
        with open(file_path, "rb") as f:
            file_data = f.read()
            base64_data = base64.b64encode(file_data).decode("utf-8")
        
        return base64_data, mime_type
    
    @staticmethod
    def prepare_file_content(
        file_path: Optional[Union[str, Path]] = None,
        file_url: Optional[str] = None,
        file_data: Optional[str] = None,
        mime_type: Optional[str] = None
    ) -> Dict:
        """
        Подготавливает файл для отправки в сообщении (формат Puter.js API).
        
        Args:
            file_path: Путь к локальному файлу
            file_url: URL файла (для изображений)
            file_data: Base64 данные файла
            mime_type: MIME type (определяется автоматически для file_path)
        
        Returns:
            Dict с данными файла в формате Puter.js API
        """
        if file_path:
            # Локальный файл - конвертируем в base64 data URI
            base64_data, detected_mime = PuterClient._file_to_base64(file_path)
            mime_type = mime_type or detected_mime
            
            # Для всех файлов используем image_url с data URI
            return {
                "type": "image_url",
                "image_url": {
                    "url": f"data:{mime_type};base64,{base64_data}"
                }
            }
        
        elif file_url:
            # URL файла (работает для изображений)
            return {
                "type": "image_url",
                "image_url": {"url": file_url}
            }
        
        elif file_data:
            # Base64 данные
            mime_type = mime_type or "image/jpeg"
            return {
                "type": "image_url",
                "image_url": {
                    "url": f"data:{mime_type};base64,{file_data}"
                }
            }
        
        raise ValueError("Необходимо указать file_path, file_url или file_data")
    
    async def chat_completion(
        self,
        model: str,
        messages: List[Dict[str, str]],
        stream: bool = False,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        web_search: bool = False,
        files: Optional[List[Dict]] = None,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """
        Выполняет chat completion запрос.
        
        Args:
            model: Название модели из списка доступных (например, "gpt-4o", "claude-sonnet-4")
            messages: Список сообщений [{"role": "user", "content": "..."}]
            stream: Использовать ли streaming
            temperature: Температура генерации (0.0-2.0)
            max_tokens: Максимальное количество токенов
            web_search: Зарезервировано (не используется)
            files: Список файлов [{"file_path": "path"} или {"file_url": "url"}]
            **kwargs: Дополнительные параметры
            
        Yields:
            Части ответа (если stream=True) или полный ответ (если stream=False)
        
        Модели с поддержкой файлов и изображений:
            
            OpenAI (изображения):
            - gpt-4o, gpt-4o-mini
            - gpt-5, gpt-5-mini, gpt-5-nano
            
            Claude (изображения, PDF, DOCX):
            - claude-sonnet-4, claude-opus-4-1
            - claude-sonnet-4-5-20250929
            - claude-3-5-sonnet-20241022
            - claude-3-7-sonnet-20250219
            
            Gemini (изображения, видео, аудио):
            - gemini-2.0-flash
            - gemini-1.5-flash
        
        Пример с файлами:
            files = [
                {"file_path": "document.pdf"},
                {"file_url": "https://example.com/image.jpg"},
                {"file_data": "base64...", "mime_type": "image/png"}
            ]
        """
        driver = self._get_driver_for_model(model)
        
        # Обработка файлов - добавляем к последнему сообщению пользователя
        if files and len(files) > 0:
            # Копируем messages чтобы не изменять оригинал
            messages = [msg.copy() for msg in messages]
            
            # Ищем последнее сообщение от пользователя
            for i in range(len(messages) - 1, -1, -1):
                if messages[i].get("role") == "user":
                    current_content = messages[i].get("content", "")
                    
                    # Преобразуем content в массив если это строка
                    if isinstance(current_content, str):
                        content_parts = [{"type": "text", "text": current_content}]
                    else:
                        content_parts = current_content if isinstance(current_content, list) else []
                    
                    # Добавляем файлы
                    for file_info in files:
                        file_content = self.prepare_file_content(**file_info)
                        content_parts.append(file_content)
                    
                    messages[i]["content"] = content_parts
                    break
        
        json_data = {
            "interface": "puter-chat-completion",
            "driver": driver,
            "method": "complete",
            "test_mode": False,
            "auth_token": self.api_key,
            "args": {
                "messages": messages,
                "model": model,
                "stream": stream,
            }
        }
        
        # Добавляем web_search если включен
        if web_search:
            json_data["args"]["web_search"] = True
        
        # Добавляем temperature только если указан явно
        if temperature is not None:
            json_data["args"]["temperature"] = temperature
        
        # Добавляем max_tokens если указан
        if max_tokens:
            json_data["args"]["max_tokens"] = max_tokens
        
        # Добавляем остальные параметры
        for key, value in kwargs.items():
            if value is not None:
                json_data["args"][key] = value
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.API_ENDPOINT,
                headers=self._get_headers(),
                json=json_data,
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"Ошибка API ({response.status}): {error_text}")
                
                content_type = response.headers.get("content-type", "")
                
                # NDJSON формат (newline-delimited JSON) - проверяем ПЕРВЫМ
                if "application/x-ndjson" in content_type or "ndjson" in content_type:
                    async for line in response.content:
                        line_str = line.decode("utf-8").strip()
                        
                        if not line_str:
                            continue
                        
                        try:
                            chunk = json.loads(line_str)
                            
                            if "error" in chunk:
                                raise Exception(f"Ошибка streaming: {chunk['error']}")
                            
                            # Формат {"type":"text","text":"..."}
                            if chunk.get("type") == "text":
                                text = chunk.get("text", "")
                                if text:
                                    yield text
                        except json.JSONDecodeError:
                            continue
                
                # Non-streaming ответ
                elif "application/json" in content_type:
                    result = await response.json()
                    
                    # DEBUG
                    print(f"\nDEBUG: Non-streaming response keys: {list(result.keys())}")
                    
                    if "error" in result:
                        raise Exception(f"Ошибка API: {result['error']}")
                    
                    # Извлекаем контент из ответа
                    if "choices" in result:
                        choice = result["choices"][0]
                        message = choice.get("message", {})
                        content = message.get("content", "")
                        print(f"DEBUG: Content type: {type(content)}, value preview: {str(content)[:100]}")
                        
                        # Если content - список, обрабатываем как multimodal ответ
                        if isinstance(content, list):
                            for item in content:
                                if isinstance(item, dict) and item.get("type") == "text":
                                    yield item.get("text", "")
                        else:
                            yield content
                    elif "result" in result:
                        choice = result["result"]
                        message = choice.get("message", {})
                        content = message.get("content", "")
                        print(f"DEBUG: Result content type: {type(content)}, value preview: {str(content)[:100]}")
                        
                        # Если content - список, обрабатываем как multimodal ответ
                        if isinstance(content, list):
                            for item in content:
                                if isinstance(item, dict) and item.get("type") == "text":
                                    yield item.get("text", "")
                        else:
                            yield content
                    else:
                        print(f"DEBUG: Unknown format, full result: {result}")
                        yield str(result)
                
                # Streaming ответ
                elif "text/event-stream" in content_type:
                    async for line in response.content:
                        line_str = line.decode("utf-8").strip()
                        
                        if not line_str or line_str.startswith(":"):
                            continue
                        
                        # Попытка парсить как JSON объект (формат Puter.js)
                        try:
                            chunk = json.loads(line_str)
                            
                            if "error" in chunk:
                                raise Exception(f"Ошибка streaming: {chunk['error']}")
                            
                            # Формат {"type":"text","text":"..."}
                            if chunk.get("type") == "text":
                                text = chunk.get("text", "")
                                if text:
                                    yield text
                            
                            # Стандартный формат OpenAI
                            elif "choices" in chunk:
                                choices = chunk.get("choices", [])
                                if choices:
                                    delta = choices[0].get("delta", {})
                                    content = delta.get("content", "")
                                    if content:
                                        yield content
                        
                        except json.JSONDecodeError:
                            # SSE формат с "data: " префиксом
                            if line_str.startswith("data: "):
                                data = line_str[6:]
                                
                                if data == "[DONE]":
                                    break
                                
                                try:
                                    chunk = json.loads(data)
                                    
                                    if "error" in chunk:
                                        raise Exception(f"Ошибка streaming: {chunk['error']}")
                                    
                                    choices = chunk.get("choices", [])
                                    if choices:
                                        delta = choices[0].get("delta", {})
                                        content = delta.get("content", "")
                                        if content:
                                            yield content
                                except json.JSONDecodeError:
                                    continue
                
                else:
                    # Fallback - просто возвращаем текст
                    text = await response.text()
                    yield text
    
    async def txt2img(
        self,
        prompt: str,
        model: str = "gpt-image-1",
        quality: str = "standard",
        size: str = "1024x1024",
        **kwargs
    ) -> bytes:
        """
        Генерация изображения из текста.
        
        Args:
            prompt: Текстовое описание изображения
            model: Модель для генерации (gpt-image-1, gpt-5, dall-e-3, flux, etc)
            quality: Качество изображения ("low", "standard", "high")
            size: Размер изображения (например, "1024x1024", "512x512")
            **kwargs: Дополнительные параметры
            
        Returns:
            Байты изображения (PNG/JPEG)
        """
        # Определяем драйвер для генерации изображений
        if "gpt-image" in model or "dall-e" in model or model.startswith("gpt-"):
            driver = "openai-image-generation"
        elif "flux" in model.lower():
            driver = "flux-image-generation"
        else:
            driver = "openai-image-generation"  # fallback
        
        json_data = {
            "interface": "puter-image-generation",
            "driver": driver,
            "method": "generate",
            "test_mode": False,
            "auth_token": self.api_key,
            "args": {
                "prompt": prompt,
                "model": model,
                "quality": quality,
            }
        }
        
        # Добавляем size если указан
        if size:
            json_data["args"]["size"] = size
        
        # Добавляем дополнительные параметры
        for key, value in kwargs.items():
            if value is not None:
                json_data["args"][key] = value
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.API_ENDPOINT,
                headers=self._get_headers(),
                json=json_data
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise Exception(f"Ошибка генерации изображения ({response.status}): {error_text}")
                
                content_type = response.headers.get("content-type", "")
                
                # Если вернулось изображение
                if "image" in content_type:
                    return await response.read()
                
                # Если вернулся JSON с URL или base64
                elif "application/json" in content_type:
                    result = await response.json()
                    
                    print(f"\nDEBUG: txt2img response: {result}")
                    
                    if "error" in result:
                        raise Exception(f"Ошибка API: {result['error']}")
                    
                    # Проверяем разные форматы ответа
                    if "image" in result:
                        image_data = result["image"]
                        if isinstance(image_data, str):
                            # Base64 данные
                            if image_data.startswith("data:image"):
                                # Убираем data URI префикс
                                image_data = image_data.split(",", 1)[1]
                            return base64.b64decode(image_data)
                        return image_data
                    
                    elif "url" in result:
                        # Скачиваем изображение по URL
                        async with session.get(result["url"]) as img_response:
                            return await img_response.read()
                    
                    elif "result" in result and "image" in result["result"]:
                        image_data = result["result"]["image"]
                        if isinstance(image_data, str):
                            if image_data.startswith("data:image"):
                                image_data = image_data.split(",", 1)[1]
                            return base64.b64decode(image_data)
                        return image_data
                    
                    else:
                        raise Exception(f"Неизвестный формат ответа: {result}")
                
                else:
                    # Fallback - возвращаем как есть
                    return await response.read()
    
    async def chat(
        self,
        model: str,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str:
        """
        Простой метод для однократного запроса.
        
        Args:
            model: Название модели
            prompt: Текст запроса
            system_prompt: Системный промпт (опционально)
            **kwargs: Дополнительные параметры
            
        Returns:
            Полный ответ модели
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        result = []
        async for chunk in self.chat_completion(model, messages, stream=False, **kwargs):
            # Chunk может быть строкой или dict
            if isinstance(chunk, str):
                result.append(chunk)
            elif isinstance(chunk, dict):
                # Если пришел dict, извлекаем текст
                if 'text' in chunk:
                    result.append(chunk['text'])
                else:
                    result.append(str(chunk))
            else:
                result.append(str(chunk))
        
        return "".join(result)


# Пример использования
async def main():
    """Примеры использования клиента."""
    client = PuterClient()
    
    # Пример 1: Обычный запрос (streaming)
    print("=" * 60)
    print("🔹 Тест 1: Обычный текстовый запрос (gpt-4o-mini)")
    print("=" * 60)
    print("Ответ: ", end="", flush=True)
    messages = [{"role": "user", "content": "Расскажи короткую шутку про программистов"}]
    
    async for chunk in client.chat_completion(
        model="gpt-4o-mini",
        messages=messages,
        stream=True
    ):
        print(chunk, end="", flush=True)
    print("\n")
    
    # Пример 2: Reasoning модель
    print("=" * 60)
    print("🔹 Тест 2: Reasoning модель (o1-mini)")
    print("=" * 60)
    print("Ответ: ", end="", flush=True)
    messages = [{"role": "user", "content": "Реши задачу: У фермера есть 17 овец. Все, кроме 9, умерли. Сколько осталось?"}]
    
    async for chunk in client.chat_completion(
        model="o1-mini",
        messages=messages,
        stream=True
    ):
        print(chunk, end="", flush=True)
    print("\n")
    
    # Пример 3: Запрос с изображением (по URL)
    print("=" * 60)
    print("🔹 Тест 3: Анализ изображения (gpt-4o)")
    print("=" * 60)
    print("Ответ: ", end="", flush=True)
    messages = [{"role": "user", "content": "Что изображено на этой картинке? Ответь кратко."}]
    files = [
        {"file_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3a/Cat03.jpg/400px-Cat03.jpg"}
    ]
    
    async for chunk in client.chat_completion(
        model="gpt-5-nano",
        messages=messages,
        files=files,
        stream=True
    ):
        print(chunk, end="", flush=True)
    print("\n")
    
    # Пример 4: Простой метод chat() без streaming
    print("=" * 60)
    print("🔹 Тест 4: Простой метод chat() (claude-sonnet-4)")
    print("=" * 60)
    response = await client.chat(
        model="claude-sonnet-4",
        prompt="Объясни за 30 секунд, что такое квантовая физика"
    )
    print(f"Ответ: {response}\n")
    
    # Пример 5: Gemini модель
    print("=" * 60)
    print("🔹 Тест 5: Google Gemini (gemini-2.0-flash)")
    print("=" * 60)
    print("Ответ: ", end="", flush=True)
    async for chunk in client.chat_completion(
        model="gemini-2.0-flash",
        messages=[{"role": "user", "content": "Напиши хокку про программирование"}],
        stream=True
    ):
        print(chunk, end="", flush=True)
    print("\n")
    
    # Пример 6: Генерация изображения через gpt-5
    print("=" * 60)
    print("🔹 Тест 6: Генерация изображения (gpt-5)")
    print("=" * 60)
    try:
        image_data = await client.txt2img(
            prompt="a cat playing piano, digital art",
            model="gpt-5",
            quality="standard",
            size="512x512"
        )
        
        # Сохраняем изображение
        filename = "generated_gpt5.png"
        with open(filename, "wb") as f:
            f.write(image_data)
        print(f"✅ Изображение сохранено: {filename} ({len(image_data)} bytes)\n")
    except Exception as e:
        print(f"❌ Ошибка: {e}\n")
    
    # Пример 7: Генерация изображения через gpt-image-1
    print("=" * 60)
    print("🔹 Тест 7: Генерация изображения (gpt-image-1)")
    print("=" * 60)
    try:
        image_data = await client.txt2img(
            prompt="a cat playing piano, realistic photo",
            model="gpt-image-1",
            quality="low",
            size="512x512"
        )
        
        # Сохраняем изображение
        filename = "generated_gpt_image.png"
        with open(filename, "wb") as f:
            f.write(image_data)
        print(f"✅ Изображение сохранено: {filename} ({len(image_data)} bytes)\n")
    except Exception as e:
        print(f"❌ Ошибка: {e}\n")
    
    # Пример 8: Работа с локальным файлом
    # (раскомментируйте если есть локальный файл)
    # print("=" * 60)
    # print("🔹 Тест 8: Анализ локального файла")
    # print("=" * 60)
    # messages = [{"role": "user", "content": "Опиши содержание этого документа"}]
    # files = [{"file_path": "./document.pdf"}]
    # 
    # async for chunk in client.chat_completion(
    #     model="gpt-4o",
    #     messages=messages,
    #     files=files,
    #     stream=True
    # ):
    #     print(chunk, end="", flush=True)
    # print("\n")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n⚠️ Прервано пользователем")
    except Exception as e:
        print(f"\n\n❌ Ошибка: {e}")

