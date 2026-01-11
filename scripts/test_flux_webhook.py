#!/usr/bin/env python3
"""Тестовый скрипт для проверки Replicate FLUX 1.1 Pro с webhook."""
import os
import sys
import replicate
import time


def test_flux_with_webhook():
    """Создает prediction с webhook и выводит детали."""
    
    # Получаем API key
    api_key = os.environ.get("REPLICATE_API_KEY")
    if not api_key:
        print("❌ REPLICATE_API_KEY не установлен")
        print("Установите: export REPLICATE_API_KEY=your_key")
        sys.exit(1)
    
    # Webhook URL
    webhook_url = "https://mitaiapp.ru/api/replicate/webhook/flux"
    
    print("=" * 60)
    print("🧪 Тестирование FLUX 1.1 Pro с webhook")
    print("=" * 60)
    print(f"API Key: {api_key[:8]}...{api_key[-4:]}")
    print(f"Webhook URL: {webhook_url}")
    print()
    
    # Создаем клиент
    client = replicate.Client(api_token=api_key)
    
    # Параметры для генерации
    model = "black-forest-labs/flux-1.1-pro"
    prompt = "A beautiful sunset over mountains, vibrant colors, realistic"
    
    print(f"📝 Создание prediction:")
    print(f"  Model: {model}")
    print(f"  Prompt: {prompt}")
    print(f"  Aspect ratio: 1:1")
    print()
    
    try:
        # Создаем prediction с webhook
        prediction = client.predictions.create(
            model=model,
            input={
                "prompt": prompt,
                "aspect_ratio": "1:1",
            },
            webhook=webhook_url,
            webhook_events_filter=["start", "output", "logs", "completed"]
        )
        
        print("✅ Prediction создан успешно!")
        print()
        print(f"📊 Детали prediction:")
        print(f"  ID: {prediction.id}")
        print(f"  Status: {prediction.status}")
        print(f"  Created at: {prediction.created_at}")
        
        # Выводим URLs если есть
        if hasattr(prediction, 'urls'):
            print(f"\n🔗 URLs:")
            urls = prediction.urls
            if isinstance(urls, dict):
                for key, value in urls.items():
                    print(f"  {key}: {value}")
            else:
                print(f"  {urls}")
        
        print()
        print("=" * 60)
        print("📋 Что делать дальше:")
        print("=" * 60)
        print("1. Зайдите на https://replicate.com/predictions")
        print(f"2. Найдите prediction: {prediction.id}")
        print("3. Проверьте:")
        print("   - Webhook URL правильный")
        print("   - Были ли попытки отправить webhook")
        print("   - Какой статус у webhook запросов")
        print()
        print("4. Или следите за логами API:")
        print("   docker compose logs -f api | grep webhook")
        print()
        print("5. Проверьте БД через 30-60 секунд:")
        print(f"   docker compose exec postgres psql -U mitai -d mitai -c \"SELECT prediction_id, status, completed_at FROM flux_predictions WHERE prediction_id='{prediction.id}';\"")
        print()
        
        # Ждем немного и проверяем статус
        print("⏳ Ожидание 10 секунд перед проверкой статуса...")
        time.sleep(10)
        
        # Получаем обновленный статус
        updated_prediction = client.predictions.get(prediction.id)
        print(f"📊 Обновленный статус: {updated_prediction.status}")
        
        if updated_prediction.status == "succeeded" and updated_prediction.output:
            print(f"✅ Генерация завершена!")
            print(f"🖼️  Output: {updated_prediction.output}")
        elif updated_prediction.status == "failed":
            print(f"❌ Генерация провалилась")
            if hasattr(updated_prediction, 'error'):
                print(f"   Error: {updated_prediction.error}")
        else:
            print(f"⏳ Генерация в процессе: {updated_prediction.status}")
            print(f"   Следите за логами API для webhook событий")
        
        return True
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_flux_with_webhook()
    sys.exit(0 if success else 1)

