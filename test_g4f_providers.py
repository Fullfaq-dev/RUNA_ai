#!/usr/bin/env python3
"""
Тестирование различных моделей через Puter.js API.
Проверяет доступность моделей из нашего списка TEXT_MODELS.
"""

import asyncio
import time
from dotenv import load_dotenv
from puter_client import PuterClient

# Загружаем переменные окружения из .env файла
load_dotenv()


async def test_model(client: PuterClient, model_name: str, test_prompt: str = "Привет! Ответь одним словом: работаешь?") -> dict:
    """Тестирует одну модель и возвращает результат."""
    print(f"\n{'='*60}")
    print(f"Тестируем модель: {model_name}")
    print(f"{'='*60}")
    
    try:
        start_time = time.time()
        response = await client.chat(
            model=model_name,
            prompt=test_prompt
        )
        elapsed = time.time() - start_time
        
        print(f"✅ УСПЕХ ({elapsed:.2f}s)")
        print(f"Ответ: {response[:200]}...")  # первые 200 символов
        
        return {
            "model": model_name,
            "status": "success",
            "response": response,
            "time": elapsed
        }
        
    except Exception as e:
        print(f"❌ ОШИБКА: {type(e).__name__}")
        print(f"Детали: {str(e)[:200]}")
        
        return {
            "model": model_name,
            "status": "failed",
            "error": str(e),
            "error_type": type(e).__name__
        }


async def main():
    """Основная функция для тестирования моделей."""
    print("🚀 Запуск тестирования моделей через Puter.js API")
    print("=" * 60)
    
    try:
        client = PuterClient()
    except ValueError as e:
        print(f"❌ Ошибка инициализации: {e}")
        print("💡 Убедитесь, что PUTER_API_KEY установлен в .env файле")
        return
    
    # Модели из нашего API (apps/api/src/routes/text.py)
    models_to_test = [
        # GPT-5 серия
        # "gpt-5", отключена из-за ограничений API
        "gpt-5-mini",
        "gpt-5-nano",
        
        # GPT-o4
        # "o4-mini", отключена из-за ограничений API
        
        # GPT-4.1 серия
        # "gpt-4.1", отключена из-за ограничений API
        # "gpt-4.1-mini", отключена из-за ограничений API
        
        # GPT-4o серия
        # "gpt-image",  # для gpt-4o-images
        # "gpt-4o",  # отключена из-за ограничений API
        # "gpt-4o-mini",
        # "gpt-4-turbo",
        
        # Gemini 2.5
        # "gemini-2.5-pro",
        # "gemini-2.5-flash",
        
        # Claude 4
				# "claude-sonnet-4-5-20250929",
        "claude-opus-4-1",
        "claude-sonnet-4",
        
        # Claude 3.5
        "claude-3.5-sonnet",
        "claude-3.5-haiku",
        
        # Claude 3
        "claude-3-opus",
    ]
    
    results = []
    
    for model in models_to_test:
        result = await test_model(client, model)
        results.append(result)
        await asyncio.sleep(1)  # пауза между запросами
    
    # Вывод итогов
    print("\n" + "=" * 60)
    print("📊 ИТОГИ ТЕСТИРОВАНИЯ")
    print("=" * 60)
    
    successful = [r for r in results if r["status"] == "success"]
    failed = [r for r in results if r["status"] == "failed"]
    
    print(f"\n✅ Работающих моделей: {len(successful)}")
    for r in successful:
        print(f"   - {r['model']} ({r['time']:.2f}s)")
    
    print(f"\n❌ Неработающих моделей: {len(failed)}")
    for r in failed:
        print(f"   - {r['model']}: {r['error_type']}")
    
    # Группировка ошибок
    print(f"\n🔍 АНАЛИЗ ОШИБОК:")
    error_types = {}
    for r in failed:
        err_type = r.get("error_type", "Unknown")
        if err_type not in error_types:
            error_types[err_type] = []
        error_types[err_type].append(r["model"])
    
    for err_type, models in error_types.items():
        print(f"\n{err_type}:")
        for model in models:
            print(f"   - {model}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n⚠️ Тестирование прервано пользователем")
    except Exception as e:
        print(f"\n\n💥 Критическая ошибка: {e}")

