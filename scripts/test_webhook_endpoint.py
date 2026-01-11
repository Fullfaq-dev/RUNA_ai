#!/usr/bin/env python3
"""Скрипт для проверки доступности webhook endpoint."""
import asyncio
import aiohttp
import sys


async def test_webhook(base_url: str = "https://mitaiapp.ru"):
    """Проверка доступности webhook endpoint.
    
    Args:
        base_url: Базовый URL API (без /api)
    """
    webhook_url = f"{base_url}/api/replicate/webhook/flux"
    
    print(f"🔍 Проверка webhook endpoint: {webhook_url}")
    
    # Тестовый payload
    test_payload = {
        "id": "test-prediction-id",
        "status": "succeeded",
        "output": ["https://example.com/test.png"]
    }
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                webhook_url,
                json=test_payload,
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                status = response.status
                body = await response.text()
                
                if status == 200:
                    print(f"✅ Webhook endpoint доступен")
                    print(f"   Response: {body}")
                    return True
                else:
                    print(f"❌ Webhook вернул статус {status}")
                    print(f"   Response: {body}")
                    return False
                    
    except aiohttp.ClientConnectorError as e:
        print(f"❌ Не удалось подключиться к {webhook_url}")
        print(f"   Ошибка: {e}")
        return False
    except asyncio.TimeoutError:
        print(f"❌ Timeout при подключении к {webhook_url}")
        return False
    except Exception as e:
        print(f"❌ Неожиданная ошибка: {e}")
        return False


if __name__ == "__main__":
    base_url = sys.argv[1] if len(sys.argv) > 1 else "https://mitaiapp.ru"
    result = asyncio.run(test_webhook(base_url))
    sys.exit(0 if result else 1)

