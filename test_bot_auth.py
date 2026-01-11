#!/usr/bin/env python3
"""
Тестовый скрипт для проверки авторизации бота и системных промптов
"""
import asyncio
import sys
import os
sys.path.insert(0, '/workspaces/MIT')

from apps.bot.src.services.mitai_api import mitai_api_service
from apps.api.src.domain.models import User
from tortoise import Tortoise

async def test_bot_auth():
    """Тестируем авторизацию бота и получение системных промптов"""
    
    # Инициализация БД
    await Tortoise.init(
        db_url="postgres://mitai:mitai@postgres:5432/mitai",
        modules={"models": ["apps.api.src.domain.models"]}
    )
    await Tortoise.generate_schemas()
    
    try:
        # Найдем любого пользователя с токеном
        user = await User.filter(token__isnull=False).first()
        
        if not user:
            print("❌ Пользователи с токенами не найдены в БД")
            return
            
        print(f"✅ Найден пользователь ID: {user.id}, TG ID: {user.tg_id}")
        print(f"   Токен: {user.token[:20]}...")
        
        # Тестируем получение JWT токена
        try:
            jwt_token = await mitai_api_service.get_jwt_token(user)
            print(f"✅ JWT токен получен: {jwt_token[:50]}...")
        except Exception as e:
            print(f"❌ Ошибка получения JWT токена: {e}")
            return
            
        # Тестируем генерацию текста с авторизацией
        test_messages = [
            {"role": "system", "content": "Ты - полезный помощник."},
            {"role": "user", "content": "Привет! Как дела?"}
        ]
        
        try:
            print("\n🧪 Тестируем генерацию текста с авторизацией...")
            response = await mitai_api_service.generate_text_with_history(
                messages=test_messages,
                user=user,
                model="openai/gpt-4o"
            )
            
            print(f"✅ Ответ получен: {response[:100]}...")
            print("\n🎉 Авторизация работает! Системные промпты должны передаваться корректно.")
            
        except Exception as e:
            print(f"❌ Ошибка генерации текста: {e}")
            
    except Exception as e:
        print(f"❌ Ошибка тестирования: {e}")
    
    finally:
        await Tortoise.close_connections()

if __name__ == "__main__":
    asyncio.run(test_bot_auth())