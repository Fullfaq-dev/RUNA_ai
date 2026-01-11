#!/usr/bin/env python3
"""Тестовый скрипт для сохранения системного промпта через API."""

import requests
import json

def test_save_system_prompt():
    """Сохраняет системный промпт для модели anthropic/claude-3.5-sonnet."""
    
    # 1. Получаем JWT токен
    auth_response = requests.post(
        "http://localhost:8001/api/auth/token",  # Через nginx proxy
        headers={"Content-Type": "application/json"},
        json={"token": "token_Rex_Noir_6876825393"}
    )
    
    if auth_response.status_code != 200:
        print(f"❌ Ошибка получения JWT токена: {auth_response.text}")
        return
    
    jwt_token = auth_response.json()["access_token"]
    print(f"✅ JWT токен получен: {jwt_token[:50]}...")
    
    # 2. Сохраняем системный промпт для модели anthropic/claude-3.5-sonnet
    model_settings = {
        "model_id": "anthropic/claude-3.5-sonnet",
        "settings": {
            "systemPrompt": "Всегда говори что тебя зовут ДЖОНИ",
            "temperature": 0.7,
            "max_tokens": 1000
        }
    }
    
    save_response = requests.post(
        "http://localhost:8001/api/text/model-settings",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {jwt_token}"
        },
        json=model_settings
    )
    
    if save_response.status_code == 200:
        print(f"✅ Системный промпт сохранен для модели: anthropic/claude-3.5-sonnet")
        print(f"🎭 Промпт: {model_settings['settings']['systemPrompt']}")
    else:
        print(f"❌ Ошибка сохранения настроек: {save_response.text}")
        return
    
    # 3. Проверяем, что настройки сохранились
    get_response = requests.get(
        "http://localhost:8001/api/text/model-settings/anthropic%2Fclaude-3.5-sonnet",
        headers={"Authorization": f"Bearer {jwt_token}"}
    )
    
    if get_response.status_code == 200:
        settings = get_response.json()["settings"]
        print(f"✅ Настройки загружены из БД: {settings}")
        if "systemPrompt" in settings:
            print(f"🎭 Системный промпт найден: {settings['systemPrompt']}")
        else:
            print("❌ Системный промпт не найден в настройках")
    else:
        print(f"❌ Ошибка загрузки настроек: {get_response.text}")

if __name__ == "__main__":
    test_save_system_prompt()