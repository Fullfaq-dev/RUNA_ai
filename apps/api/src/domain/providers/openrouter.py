from __future__ import annotations

import json
import logging
import base64
from typing import AsyncIterator, List, Dict, Any, Union, Optional

from apps.api.src.config.api import get_api_settings
from apps.api.src.config.models import get_model_config
from apps.api.src.lib.http_client import create_http_client
from .base import TextProvider

logger = logging.getLogger(__name__)


class OpenRouterTextProvider(TextProvider):
    """OpenRouter API provider для текстовых моделей с поддержкой streaming."""
    
    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(self, model_id: str = "openai/gpt-4o", model_settings: dict = None):
        """
        Инициализирует провайдер с указанной моделью и настройками.
        model_id должен быть в формате OpenRouter (например, "openai/gpt-4o").
        model_settings: словарь с параметрами генерации (temperature, top_p, etc.)
        """
        self.model_name = model_id
        self.model_settings = model_settings or {}
        
        # Кэш для оптимизации производительности
        self._image_validation_cache = {}  # Кэш результатов валидации изображений
        self._processed_images_cache = {}  # Кэш обработанных изображений
        
        logger.warning(f"🔥 INIT OpenRouterTextProvider - model_id: {model_id}, settings: {model_settings}")

    def _get_generation_parameters(self) -> dict:
        """Возвращает параметры генерации для OpenRouter API."""
        print("\n🎛️ === DEBUG: GENERATION PARAMETERS ===")
        print(f"⚙️  Provider - Processing model settings")
        print(f"📥 Raw model_settings: {self.model_settings}")
        
        params = {}
        
        # Маппинг наших параметров в параметры OpenRouter API
        if 'temperature' in self.model_settings:
            val = self.model_settings['temperature']
            params['temperature'] = val
            print(f"   🌡️  temperature: {val}")
            
        if 'topP' in self.model_settings:
            val = self.model_settings['topP']
            params['top_p'] = val
            print(f"   🎯 top_p: {val}")
            
        if 'topK' in self.model_settings and self.model_settings['topK'] > 0:
            val = self.model_settings['topK']
            params['top_k'] = val
            print(f"   🔢 top_k: {val}")
            
        if 'frequencyPenalty' in self.model_settings:
            val = self.model_settings['frequencyPenalty']
            params['frequency_penalty'] = val
            print(f"   📊 frequency_penalty: {val}")
            
        if 'presencePenalty' in self.model_settings:
            val = self.model_settings['presencePenalty']
            params['presence_penalty'] = val
            print(f"   👁️  presence_penalty: {val}")
            
        if 'repetitionPenalty' in self.model_settings and self.model_settings['repetitionPenalty'] != 1.0:
            val = self.model_settings['repetitionPenalty']
            params['repetition_penalty'] = val
            print(f"   🔄 repetition_penalty: {val}")
            
        if 'minP' in self.model_settings and self.model_settings['minP'] > 0:
            val = self.model_settings['minP']
            params['min_p'] = val
            print(f"   📉 min_p: {val}")
            
        if 'topA' in self.model_settings and self.model_settings['topA'] > 0:
            val = self.model_settings['topA']
            params['top_a'] = val
            print(f"   📈 top_a: {val}")
            
        if 'seed' in self.model_settings and self.model_settings['seed'] is not None:
            val = self.model_settings['seed']
            params['seed'] = val
            print(f"   🌱 seed: {val}")
            
        # Системный промт
        if 'systemPrompt' in self.model_settings and self.model_settings['systemPrompt']:
            val = self.model_settings['systemPrompt']
            params['_system_prompt'] = val
            print(f"   📝 system_prompt: \"{val[:50]}{'...' if len(val) > 50 else ''}\"")
            
        print(f"📤 Final parameters for OpenRouter: {params}")
        print("🎛️ === END DEBUG PARAMETERS ===\n")
        return params

    def _get_image_hash(self, image_url: str) -> str:
        """
        Создает хэш изображения для кэширования.
        
        Args:
            image_url: Data URL изображения
            
        Returns:
            str: MD5 хэш изображения для использования как ключ кэша
        """
        import hashlib
        
        try:
            # Извлекаем данные изображения из data URL
            if not image_url.startswith("data:image/"):
                return ""
            
            header, data = image_url.split(',', 1)
            # Создаем хэш на основе данных изображения
            image_hash = hashlib.md5(data.encode()).hexdigest()
            return image_hash
        except Exception:
            return ""

    def _lazy_process_image(self, image_url: str, image_index: int) -> Optional[Dict[str, Any]]:
        """
        Ленивая обработка одного изображения с кэшированием.
        
        Args:
            image_url: Data URL изображения
            image_index: Индекс изображения для логирования
            
        Returns:
            Optional[Dict]: Обработанное изображение в OpenRouter формате или None при ошибке
        """
        # Проверяем кэш
        image_hash = self._get_image_hash(image_url)
        if image_hash and image_hash in self._processed_images_cache:
            logger.info(f"   📦 Using cached image [{image_index}]: {image_hash[:8]}...")
            return self._processed_images_cache[image_hash]
        
        try:
            # Валидация формата
            if not image_url.startswith("data:image/"):
                logger.warning(f"   [{image_index}] Invalid image URL format")
                return None
            
            # Обработка изображения
            header, data = image_url.split(',', 1)
            mime_part = header.split(';')[0]
            image_format = mime_part.split('/')[1].lower()
            
            # Быстрая проверка размера без полной декодировки
            estimated_size = len(data) * 3 // 4  # Приблизительный размер base64
            max_size = 20 * 1024 * 1024  # 20MB
            
            if estimated_size > max_size:
                logger.warning(f"   [{image_index}] Image too large (estimated): {estimated_size} bytes")
                return None
            
            # Полная декодировка только для точного размера
            image_data = base64.b64decode(data)
            image_size = len(image_data)
            
            if image_size > max_size:
                logger.warning(f"   [{image_index}] Image too large: {image_size} bytes")
                return None
            
            # Создаем результат
            processed_image = {
                "type": "image_url",
                "image_url": {
                    "url": image_url,
                    "detail": "high"
                },
                "_metadata": {
                    "format": image_format,
                    "size": image_size,
                    "hash": image_hash
                }
            }
            
            # Кэшируем результат
            if image_hash:
                # Ограничиваем размер кэша (максимум 100 изображений)
                if len(self._processed_images_cache) >= 100:
                    # Удаляем самый старый элемент (простая стратегия)
                    oldest_key = next(iter(self._processed_images_cache))
                    del self._processed_images_cache[oldest_key]
                    
                self._processed_images_cache[image_hash] = processed_image
                logger.info(f"   💾 Cached image [{image_index}]: {image_format}, {image_size} bytes")
            
            return processed_image
            
        except Exception as e:
            logger.error(f"   [{image_index}] Image processing error: {e}")
            return None

    def _process_multimodal_messages(self, messages: List[Dict[str, Any]]) -> tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Обрабатывает сообщения с изображениями в формат OpenRouter API.
        
        Args:
            messages: Список сообщений из API
            
        Returns:
            tuple: (обработанные сообщения, metadata с информацией об изображениях)
        """
        processed_messages = []
        image_count = 0
        total_image_size = 0
        has_multimodal = False
        
        logger.info(f"🖼️ Processing multimodal messages: {len(messages)} messages")
        
        for i, message in enumerate(messages):
            role = message.get("role", "user")
            content = message.get("content")
            
            if isinstance(content, str):
                # Простое текстовое сообщение
                processed_messages.append({
                    "role": role,
                    "content": content
                })
                logger.debug(f"   [{i}] Text message: {len(content)} chars")
                
            elif isinstance(content, list):
                # Мультимодальное сообщение
                has_multimodal = True
                openrouter_content = []
                
                for j, content_item in enumerate(content):
                    if isinstance(content_item, dict):
                        content_type = content_item.get("type")
                        
                        if content_type == "text":
                            # Текстовый элемент
                            text = content_item.get("text", "")
                            openrouter_content.append({
                                "type": "text",
                                "text": text
                            })
                            logger.debug(f"   [{i}][{j}] Text element: {len(text)} chars")
                            
                        elif content_type == "image_url":
                            # Изображение - используем ленивую обработку
                            image_url_data = content_item.get("image_url", {})
                            image_url = image_url_data.get("url", "")
                            
                            # Ленивая обработка изображения с кэшированием
                            processed_image = self._lazy_process_image(image_url, f"{i}-{j}")
                            
                            if processed_image:
                                # Извлекаем metadata для статистики
                                metadata = processed_image.get("_metadata", {})
                                image_size = metadata.get("size", 0)
                                image_format = metadata.get("format", "unknown")
                                
                                # Обновляем статистику
                                image_count += 1
                                total_image_size += image_size
                                
                                # Добавляем обработанное изображение (без metadata)
                                clean_image = {
                                    "type": processed_image["type"],
                                    "image_url": processed_image["image_url"]
                                }
                                openrouter_content.append(clean_image)
                                
                                logger.info(f"   [{i}][{j}] Image added: {image_format}, {image_size} bytes")
                            else:
                                logger.warning(f"   [{i}][{j}] Image skipped due to processing error")
                                continue
                
                processed_messages.append({
                    "role": role,
                    "content": openrouter_content
                })
                
            else:
                logger.warning(f"   [{i}] Unknown content type: {type(content)}")
                # Fallback на строковое представление
                processed_messages.append({
                    "role": role,
                    "content": str(content) if content else ""
                })
        
        metadata = {
            "has_multimodal": has_multimodal,
            "image_count": image_count,
            "total_image_size": total_image_size,
            "avg_image_size": total_image_size // image_count if image_count > 0 else 0
        }
        
        logger.info(f"🖼️ Multimodal processing complete: {image_count} images, {total_image_size} bytes total")
        
        return processed_messages, metadata

    def _validate_vision_content(self, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Валидация vision контента перед отправкой.
        
        Args:
            metadata: Metadata об изображениях из _process_multimodal_messages
            
        Returns:
            dict: Результат валидации {"valid": bool, "error": str или None}
        """
        if not metadata["has_multimodal"]:
            return {"valid": True, "error": None}
        
        image_count = metadata["image_count"]
        total_size = metadata["total_image_size"]
        
        # Проверка лимитов
        max_images = 10  # OpenRouter лимит
        max_total_size = 100 * 1024 * 1024  # 100MB общий лимит
        
        if image_count > max_images:
            return {
                "valid": False,
                "error": f"Too many images: {image_count} (max: {max_images})"
            }
        
        if total_size > max_total_size:
            return {
                "valid": False,
                "error": f"Images too large: {total_size} bytes (max: {max_total_size} bytes)"
            }
        
        logger.info(f"✅ Vision content validation passed: {image_count} images, {total_size} bytes")
        return {"valid": True, "error": None}

    def _fallback_to_text_only(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Создает текстовую версию сообщений, исключая изображения.
        
        Args:
            messages: Исходные сообщения с возможным multimodal контентом
            
        Returns:
            Список сообщений только с текстом
        """
        text_only_messages = []
        
        for message in messages:
            role = message.get("role", "user")
            content = message.get("content")
            
            if isinstance(content, str):
                # Уже текстовое сообщение
                text_only_messages.append(message)
                
            elif isinstance(content, list):
                # Извлекаем только текстовые части
                text_parts = []
                for content_item in content:
                    if isinstance(content_item, dict) and content_item.get("type") == "text":
                        text_parts.append(content_item.get("text", ""))
                
                if text_parts:
                    combined_text = " ".join(text_parts).strip()
                    if combined_text:
                        text_only_messages.append({
                            "role": role,
                            "content": combined_text
                        })
                else:
                    # Если нет текстовых частей, добавляем заглушку
                    text_only_messages.append({
                        "role": role,
                        "content": "[Сообщение содержало изображения]"
                    })
            else:
                # Fallback для других типов контента
                text_only_messages.append({
                    "role": role,
                    "content": str(content) if content else ""
                })
        
        logger.info(f"🔄 Fallback: converted {len(messages)} messages to {len(text_only_messages)} text-only messages")
        return text_only_messages

    def _test_text_compatibility(self):
        """
        Простая проверка обратной совместимости с текстовыми запросами.
        Этот метод можно использовать для отладки.
        """
        # Тест 1: Простое текстовое сообщение
        test_messages_1 = [
            {"role": "user", "content": "Привет, как дела?"}
        ]
        
        processed_1, metadata_1 = self._process_multimodal_messages(test_messages_1)
        
        # Проверяем, что структура не изменилась
        assert len(processed_1) == 1
        assert processed_1[0]["role"] == "user"
        assert processed_1[0]["content"] == "Привет, как дела?"
        assert metadata_1["has_multimodal"] == False
        assert metadata_1["image_count"] == 0
        
        # Тест 2: Системное сообщение + пользовательское
        test_messages_2 = [
            {"role": "system", "content": "Ты - полезный ассистент"},
            {"role": "user", "content": "Расскажи анекдот"}
        ]
        
        processed_2, metadata_2 = self._process_multimodal_messages(test_messages_2)
        
        # Проверяем сохранение системного сообщения
        assert len(processed_2) == 2
        assert processed_2[0]["role"] == "system"
        assert processed_2[1]["role"] == "user"
        assert metadata_2["has_multimodal"] == False
        
        # Тест 3: Fallback для некорректных типов контента
        test_messages_3 = [
            {"role": "user", "content": None},
            {"role": "assistant", "content": 123}
        ]
        
        processed_3, metadata_3 = self._process_multimodal_messages(test_messages_3)
        
        # Проверяем, что некорректные типы обрабатываются
        assert len(processed_3) == 2
        assert processed_3[0]["content"] == ""  # None -> ""
        assert processed_3[1]["content"] == "123"  # 123 -> "123"
        
        logger.info("✅ Text compatibility tests passed - все текстовые запросы обрабатываются корректно")
        return True

    def _process_system_message(self, messages: List[Dict[str, Any]], system_prompt: str = None) -> List[Dict[str, Any]]:
        """
        Обрабатывает system messages с учетом поддержки модели.
        
        Args:
            messages: Список исходных сообщений
            system_prompt: Дополнительный system prompt из настроек
            
        Returns:
            List[Dict]: Обработанные сообщения
        """
        # Получаем конфигурацию модели
        model_config = get_model_config(self.model_name)
        supports_system = model_config.supports_system_role if model_config else True
        
        # Если модель поддерживает system role
        if supports_system:
            processed_messages = []
            
            # Добавляем system prompt из настроек, если есть
            if system_prompt:
                processed_messages.append({"role": "system", "content": system_prompt})
            
            # Копируем остальные сообщения
            for msg in messages:
                processed_messages.append(msg)
                
            logger.info(f"✅ Model {self.model_name} supports system role - using standard format")
            return processed_messages
        
        # Если модель НЕ поддерживает system role
        logger.warning(f"⚠️ Model {self.model_name} does not support system role - merging with user message")
        
        processed_messages = []
        system_parts = []
        
        # Собираем все system messages
        if system_prompt:
            system_parts.append(system_prompt)
            
        for msg in messages:
            if msg.get("role") == "system":
                system_parts.append(msg.get("content", ""))
            else:
                processed_messages.append(msg)
        
        # Если есть system части, объединяем с первым user message
        if system_parts and processed_messages:
            combined_system = "\n\n".join(system_parts)
            first_user_msg = None
            
            # Находим первое user сообщение
            for i, msg in enumerate(processed_messages):
                if msg.get("role") == "user":
                    first_user_msg = processed_messages[i]
                    break
            
            if first_user_msg:
                # Объединяем system с user content
                if isinstance(first_user_msg["content"], str):
                    new_content = f"{combined_system}\n\n{first_user_msg['content']}"
                    first_user_msg["content"] = new_content
                elif isinstance(first_user_msg["content"], list):
                    # Для multimodal - добавляем system как первый текстовый элемент
                    first_user_msg["content"].insert(0, {"type": "text", "text": combined_system})
                
                logger.info(f"⚠️ Merged system prompt with first user message for model {self.model_name}")
        
        return processed_messages

    async def generate(self, prompt: str, max_tokens: int | None = None) -> str:
        """Генерирует текст без streaming."""
        settings = get_api_settings()
        if not settings.OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY не настроен")
        
        async with create_http_client("openrouter") as client:
            headers = {
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://mitai.app",
                "X-Title": "MITAI Bot",
            }
            
            # Формируем сообщения с учетом системного промта
            generation_params = self._get_generation_parameters()
            system_prompt = generation_params.get('_system_prompt')
            
            base_messages = [{"role": "user", "content": prompt}]
            messages = self._process_system_message(base_messages, system_prompt)

            payload = {
                "model": self.model_name,
                "messages": messages,
                "stream": False,
            }
            
            if max_tokens:
                payload["max_tokens"] = max_tokens
            
            # Добавляем параметры генерации
            print(f"\n📦 === DEBUG: NON-STREAM PAYLOAD BUILDING ===")
            print(f"🔧 Adding generation parameters to payload")
            for key, value in generation_params.items():
                if key != '_system_prompt':  # Исключаем служебные поля
                    payload[key] = value
                    print(f"   ✅ Added {key}: {value}")
                    
            print(f"📤 FINAL NON-STREAM PAYLOAD: {payload}")
            print(f"📦 === END PAYLOAD BUILDING ===\n")
            logger.warning(f"🔥 NON-STREAM PAYLOAD: {payload}")
                
            response = await client.post(
                f"{self.BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
            )
            
            response.raise_for_status()
            data = response.json()
            
            if "choices" not in data or not data["choices"]:
                raise ValueError("Пустой ответ от OpenRouter API")
            
            choice = data["choices"][0]
            if "message" not in choice or "content" not in choice.get("message", {}):
                raise ValueError("Пустой ответ от OpenRouter API")
                
            return choice["message"]["content"]

    async def stream(self, prompt: str, max_tokens: int | None = None) -> AsyncIterator[str]:
        """Генерирует текст с streaming."""
        settings = get_api_settings()
        if not settings.OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY не настроен")
        
        logger.warning(f"🔥 STREAM START - Модель: {self.model_name}")
        
        async with create_http_client("openrouter") as client:
            headers = {
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://mitai.app",
                "X-Title": "MITAI Bot",
            }
            
            # Формируем сообщения с учетом системного промта
            generation_params = self._get_generation_parameters()
            system_prompt = generation_params.get('_system_prompt')
            
            base_messages = [{"role": "user", "content": prompt}]
            messages = self._process_system_message(base_messages, system_prompt)

            payload = {
                "model": self.model_name,
                "messages": messages,
                "stream": True,
            }
            
            if max_tokens:
                payload["max_tokens"] = max_tokens
                
            # Добавляем параметры генерации
            print(f"\n🌊 === DEBUG: STREAM PAYLOAD BUILDING ===")
            print(f"🔧 Adding generation parameters to payload")
            for key, value in generation_params.items():
                if key != '_system_prompt':  # Исключаем служебные поля
                    payload[key] = value
                    print(f"   ✅ Added {key}: {value}")
                    
            print(f"📤 FINAL STREAM PAYLOAD: {payload}")
            print(f"🌊 === END PAYLOAD BUILDING ===\n")
            logger.warning(f"🔥 STREAM PAYLOAD: {payload}")
                
            async with client.stream(
                "POST",
                f"{self.BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
            ) as response:
                response.raise_for_status()
                
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                        
                    if line.startswith("data: "):
                        data_str = line[6:]  # Убираем "data: "
                        
                        if data_str.strip() == "[DONE]":
                            break
                            
                        try:
                            chunk = json.loads(data_str)
                            if "choices" in chunk and chunk["choices"]:
                                delta = chunk["choices"][0].get("delta", {})
                                if "content" in delta:
                                    content = delta["content"]
                                    if content:
                                        yield content
                        except json.JSONDecodeError:
                            # Пропускаем неверные JSON строки
                            continue

    async def stream_messages(self, messages: list, max_tokens: int | None = None) -> AsyncIterator[str]:
        """Генерирует текст с streaming, принимая массив сообщений с поддержкой multimodal контента."""
        settings = get_api_settings()
        if not settings.OPENROUTER_API_KEY:
            raise ValueError("OPENROUTER_API_KEY не настроен")
        
        logger.warning(f"🔥 STREAM MESSAGES - Модель: {self.model_name}")
        
        try:
            # Обрабатываем multimodal сообщения
            processed_messages, vision_metadata = self._process_multimodal_messages(messages)
            
            # Валидируем vision контент
            validation_result = self._validate_vision_content(vision_metadata)
            if not validation_result["valid"]:
                logger.error(f"❌ Vision validation failed: {validation_result['error']}")
                # Fallback: попробуем обработать только текстовые части
                logger.info("🔄 Falling back to text-only mode...")
                processed_messages = self._fallback_to_text_only(messages)
                vision_metadata = {"has_multimodal": False, "image_count": 0}
            
            # Определяем max_tokens для vision задач
            if vision_metadata["has_multimodal"] and not max_tokens:
                max_tokens = 4000  # Увеличиваем для vision задач
                logger.info(f"🖼️ Vision task detected, increasing max_tokens to {max_tokens}")
            
            async with create_http_client("openrouter") as client:
                headers = {
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://mitai.app",
                    "X-Title": "MITAI Bot",
                }
                
                # Формируем сообщения с учетом системного промта
                generation_params = self._get_generation_parameters()
                system_prompt = generation_params.get('_system_prompt')
                
                # Обрабатываем system messages с учетом поддержки модели
                api_messages = self._process_system_message(processed_messages, system_prompt)

                payload = {
                    "model": self.model_name,
                    "messages": api_messages,
                    "stream": True,
                }
                
                if max_tokens:
                    payload["max_tokens"] = max_tokens
                    
                # Добавляем параметры генерации
                print(f"\n🌊 === DEBUG: MULTIMODAL STREAM MESSAGES PAYLOAD ===")
                print(f"🖼️ Vision metadata: {vision_metadata}")
                for key, value in generation_params.items():
                    if key != '_system_prompt':
                        payload[key] = value
                        print(f"   ✅ Added {key}: {value}")
                        
                print(f"📤 FINAL MULTIMODAL PAYLOAD: {payload}")
                logger.warning(f"🔥 MULTIMODAL STREAM MESSAGES PAYLOAD: {payload}")
                    
                async with client.stream(
                    "POST",
                    f"{self.BASE_URL}/chat/completions",
                    headers=headers,
                    json=payload,
                ) as response:
                    response.raise_for_status()
                    
                    # Логируем успешную отправку vision запроса
                    if vision_metadata["has_multimodal"]:
                        logger.info(f"✅ Multimodal request sent successfully: {vision_metadata['image_count']} images")
                    
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                            
                        if line.startswith("data: "):
                            data_str = line[6:]
                            
                            if data_str.strip() == "[DONE]":
                                break
                                
                            try:
                                chunk = json.loads(data_str)
                                if "choices" in chunk and chunk["choices"]:
                                    delta = chunk["choices"][0].get("delta", {})
                                    if "content" in delta:
                                        content_chunk = delta["content"]
                                        if content_chunk:
                                            yield content_chunk
                            except json.JSONDecodeError:
                                continue
        
        except Exception as e:
            logger.error(f"❌ Multimodal streaming error: {e}")
            
            # Vision error handling - fallback to text-only
            if "vision" in str(e).lower() or "image" in str(e).lower():
                logger.info("🔄 Vision error detected, falling back to text-only mode...")
                try:
                    text_only_messages = self._fallback_to_text_only(messages)
                    # Рекурсивно вызываем себя с текстовыми сообщениями
                    async for text_chunk in self._stream_text_only_fallback(text_only_messages, max_tokens):
                        yield text_chunk
                    return
                except Exception as fallback_error:
                    logger.error(f"❌ Fallback also failed: {fallback_error}")
            
            # Если это не vision ошибка или fallback не удался
            raise e

    async def _stream_text_only_fallback(self, messages: List[Dict[str, Any]], max_tokens: Optional[int]) -> AsyncIterator[str]:
        """
        Fallback streaming для текстовых сообщений без multimodal обработки.
        """
        settings = get_api_settings()
        
        async with create_http_client("openrouter") as client:
            headers = {
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://mitai.app",
                "X-Title": "MITAI Bot",
            }
            
            # Простая обработка без multimodal
            generation_params = self._get_generation_parameters()
            system_prompt = generation_params.get('_system_prompt')
            
            # Обрабатываем system messages с учетом поддержки модели
            api_messages = self._process_system_message(messages, system_prompt)

            payload = {
                "model": self.model_name,
                "messages": api_messages,
                "stream": True,
            }
            
            if max_tokens:
                payload["max_tokens"] = max_tokens
                
            # Добавляем параметры генерации
            for key, value in generation_params.items():
                if key != '_system_prompt':
                    payload[key] = value
                    
            logger.warning(f"🔄 FALLBACK TEXT-ONLY PAYLOAD: {payload}")
                
            async with client.stream(
                "POST",
                f"{self.BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
            ) as response:
                response.raise_for_status()
                
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                        
                    if line.startswith("data: "):
                        data_str = line[6:]
                        
                        if data_str.strip() == "[DONE]":
                            break
                            
                        try:
                            chunk = json.loads(data_str)
                            if "choices" in chunk and chunk["choices"]:
                                delta = chunk["choices"][0].get("delta", {})
                                if "content" in delta:
                                    content_chunk = delta["content"]
                                    if content_chunk:
                                        yield content_chunk
                        except json.JSONDecodeError:
                            continue