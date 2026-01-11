#!/usr/bin/env python3
"""Тест прямого запроса к API для отладки 422 ошибки."""

import asyncio
import httpx
import json

async def test_vision_api_request():
    """Тестируем прямой запрос к API с изображением."""
    
    # Создаем тестовый запрос как от бота
    test_request = {
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text", 
                        "text": "Опиши это изображение"
                    },
                    {
                        "type": "image",  # Тип как от бота
                        "image_url": {
                            "url": "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEAAA..."  # Короткий тест
                        }
                    }
                ]
            }
        ],
        "model_id": "openai/gpt-4o"
    }
    
    print("🧪 === TESTING DIRECT API REQUEST ===")
    print(f"📥 Request: {json.dumps(test_request, indent=2)[:500]}...")
    
    # Сначала нужно получить токен авторизации
    auth_payload = {"token": "debug_test_token"}
    
    base_url = "http://localhost:8000"
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            print(f"👤 Getting auth token...")
            
            # Получаем JWT токен (может не сработать без правильного токена)
            try:
                auth_response = await client.post(
                    f"{base_url}/api/auth/token",
                    json=auth_payload
                )
                print(f"   Auth status: {auth_response.status_code}")
                
                if auth_response.status_code == 200:
                    auth_data = auth_response.json()
                    jwt_token = auth_data.get("access_token")
                    headers = {"Authorization": f"Bearer {jwt_token}"}
                    print(f"   ✅ Got JWT token")
                else:
                    print(f"   ❌ Auth failed: {auth_response.text}")
                    headers = {}
                    
            except Exception as e:
                print(f"   ⚠️ Auth error (proceeding without token): {e}")
                headers = {}
                
            print(f"🔍 Testing debug endpoint...")
            
            # Тестируем debug endpoint
            debug_response = await client.post(
                f"{base_url}/api/text/generate/stream/debug",
                headers=headers,
                json=test_request
            )
            
            print(f"📊 Debug response status: {debug_response.status_code}")
            print(f"📄 Debug response: {debug_response.text[:500]}...")
            
            if debug_response.status_code != 200:
                print(f"❌ Debug endpoint failed!")
                return
            
            print(f"🎯 Testing main endpoint...")
            
            # Тестируем основной endpoint
            main_response = await client.post(
                f"{base_url}/api/text/generate/stream",
                headers=headers,
                json=test_request
            )
            
            print(f"📊 Main response status: {main_response.status_code}")
            print(f"📄 Main response: {main_response.text[:500]}...")
            
            if main_response.status_code == 422:
                print(f"❌ CONFIRMED: 422 error on main endpoint")
                print(f"💾 Response details: {main_response.text}")
            else:
                print(f"✅ Main endpoint works!")
                
    except Exception as e:
        print(f"❌ Request failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_vision_api_request())