#!/usr/bin/env python3
"""Тест для диагностики Pydantic валидации multimodal запросов."""

import json
import sys
import traceback
from typing import Dict, List, Union, Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator

# Копируем точно такие же модели из API
class ImageContent(BaseModel):
    """Модель для изображений с base64 данными - поддерживает оба формата."""
    type: Literal["image", "image_url"] = "image_url"  # Принимаем оба типа
    image_url: Dict[str, str] = Field(..., description="Словарь с URL изображения")

class TextContent(BaseModel):
    """Модель для текстового контента."""
    type: Literal["text"] = "text"
    text: str = Field(..., description="Текстовое содержимое")

class ChatMessage(BaseModel):
    """Обновленная модель сообщения с поддержкой мультимодального контента."""
    role: Literal["user", "assistant", "system"] = Field(..., description="Роль отправителя")
    content: Union[str, List[Union[TextContent, ImageContent]]] = Field(
        ...,
        description="Содержимое сообщения: строка или список элементов контента"
    )

class StreamTextRequest(BaseModel):
    """
    Запрос для потоковой генерации текста с поддержкой мультимодального контента.
    """
    model_config = {"protected_namespaces": ()}
    
    # Поддерживаем три формата для обратной совместимости
    prompt: Optional[str] = Field(None, description="Простой текстовый промпт (legacy формат)")
    messages: Optional[Union[List[Dict[str, str]], List[ChatMessage]]] = Field(
        None,
        description="Список сообщений в старом или новом формате"
    )
    model_id: str = Field(default="openai/gpt-4o", description="ID модели для генерации")
    max_tokens: Optional[int] = Field(None, description="Максимальное количество токенов в ответе")

def test_vision_request():
    """Тестируем запрос от бота с изображением."""
    
    # Пример запроса, который отправляет бот (как в vision.py:161-166)
    test_request = {
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text", 
                        "text": "Опиши это изображение детально"
                    },
                    {
                        "type": "image",  # БОТ ОТПРАВЛЯЕТ ТИП "image"
                        "image_url": {
                            "url": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEAAA..."
                        }
                    }
                ]
            }
        ],
        "model_id": "openai/gpt-4o"
    }
    
    print("🔍 Testing Pydantic validation...")
    print(f"📥 Request: {json.dumps(test_request, indent=2)[:500]}...")
    
    try:
        # Пробуем валидировать
        validated_request = StreamTextRequest(**test_request)
        print("✅ SUCCESS: Validation passed!")
        print(f"📤 Validated messages count: {len(validated_request.messages)}")
        
        # Проверяем структуру первого сообщения
        if validated_request.messages:
            first_msg = validated_request.messages[0]
            print(f"📨 First message role: {first_msg.role}")
            print(f"📨 Content type: {type(first_msg.content)}")
            
            if isinstance(first_msg.content, list):
                print(f"📨 Content items: {len(first_msg.content)}")
                for i, item in enumerate(first_msg.content):
                    print(f"  [{i}] Type: {type(item)}, Item: {item}")
                    if hasattr(item, 'type'):
                        print(f"      Item.type: {item.type}")
        
        return True
        
    except Exception as e:
        print(f"❌ VALIDATION FAILED!")
        print(f"❌ Error: {e}")
        print(f"❌ Error type: {type(e)}")
        
        try:
            # Детальная диагностика ошибки
            if hasattr(e, 'errors'):
                print(f"❌ Validation errors: {e.errors()}")
        except:
            pass
            
        print("❌ Full traceback:")
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🧪 === PYDANTIC VALIDATION DEBUG TEST ===")
    success = test_vision_request()
    
    if success:
        print("\n✅ Test PASSED - validation works correctly")
        sys.exit(0)
    else:
        print("\n❌ Test FAILED - validation has issues")
        sys.exit(1)