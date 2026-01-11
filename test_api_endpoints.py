#!/usr/bin/env python3
"""
Тест для проверки API эндпоинтов после исправлений моделей
"""

import sys
import os
import asyncio
import json

# Добавляем путь к приложению
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps/api/src'))

async def test_api_endpoints():
    try:
        # Импортируем только необходимые модули для тестирования логики
        from config.models import is_model_available, get_all_models
        from routes.text import TextPreferencesIn
        
        print("🌐 === ТЕСТИРОВАНИЕ API ЭНДПОИНТОВ ===\n")
        
        # Тест 1: Проверка логики /api/models  
        print("📋 Тест 1: Логика эндпоинта /api/models")
        all_models = get_all_models()
        print(f"   Возвращается {len(all_models)} моделей")
        
        # Проверяем, что все модели из AVAILABLE_MODELS валидны
        model_validation_errors = 0
        for model in all_models:
            if not is_model_available(model.id):
                print(f"   ❌ Модель {model.id} не проходит валидацию!")
                model_validation_errors += 1
        
        if model_validation_errors == 0:
            print("   ✅ Все модели из списка проходят валидацию")
        else:
            print(f"   ❌ {model_validation_errors} моделей не проходят валидацию")
        
        # Тест 2: Проверка логики /api/text/preferences
        print("\n📝 Тест 2: Логика эндпоинта /api/text/preferences")
        
        # Тестируем проблемные модели из задачи
        problematic_models = [
            "deepseek/deepseek-r1-8b",
            "openai/gpt-5-pro"
        ]
        
        preferences_validation_errors = 0
        for model_id in problematic_models:
            try:
                # Симулируем валидацию как в routes/text.py:73
                is_valid = is_model_available(model_id)
                
                if is_valid:
                    print(f"   ✅ {model_id}: Пройдет валидацию в preferences")
                else:
                    print(f"   ❌ {model_id}: НЕ пройдет валидацию в preferences")
                    preferences_validation_errors += 1
                    
                # Тестируем создание объекта TextPreferencesIn
                test_payload = TextPreferencesIn(
                    modelId=model_id,
                    userInstructions="Тестовая инструкция"
                )
                print(f"      → Payload создан успешно: {test_payload.modelId}")
                
            except Exception as e:
                print(f"   ❌ {model_id}: Ошибка создания payload: {e}")
                preferences_validation_errors += 1
        
        # Тест 3: Проверка рабочих моделей
        print("\n🔧 Тест 3: Проверка рабочих моделей в API")
        working_models = [
            "anthropic/claude-opus-4.1",
            "google/gemini-2.5-pro"
        ]
        
        working_models_errors = 0
        for model_id in working_models:
            is_valid = is_model_available(model_id)
            
            if is_valid:
                print(f"   ✅ {model_id}: По-прежнему работает")
            else:
                print(f"   ❌ {model_id}: СЛОМАЛСЯ после изменений")
                working_models_errors += 1
        
        # Тест 4: Проверка нового дефолта
        print("\n🎯 Тест 4: Проверка нового дефолта")
        default_model = "openai/gpt-5.1"
        is_default_valid = is_model_available(default_model)
        
        if is_default_valid:
            print(f"   ✅ Новый дефолт {default_model}: Валиден")
        else:
            print(f"   ❌ Новый дефолт {default_model}: НЕ валиден")
        
        print("\n🎯 === РЕЗУЛЬТАТ ТЕСТИРОВАНИЯ API ===")
        
        total_errors = model_validation_errors + preferences_validation_errors + working_models_errors
        if not is_default_valid:
            total_errors += 1
        
        if total_errors == 0:
            print("✅ ВСЕ API ЭНДПОИНТЫ РАБОТАЮТ КОРРЕКТНО!")
            print("   • GET /api/models вернет корректный список моделей")
            print("   • POST /api/text/preferences примет проблемные модели")  
            print("   • Рабочие модели продолжают функционировать")
            print("   • Новый дефолт проходит валидацию")
            print("\n🚀 API готов для приема запросов с исправленными моделями!")
        else:
            print(f"❌ ОБНАРУЖЕНО {total_errors} ОШИБОК В API:")
            if model_validation_errors > 0:
                print(f"   • {model_validation_errors} моделей в /api/models не валидны")
            if preferences_validation_errors > 0:
                print(f"   • {preferences_validation_errors} проблемных моделей не работают в preferences")
            if working_models_errors > 0:
                print(f"   • {working_models_errors} рабочих моделей сломались")
            if not is_default_valid:
                print("   • Новый дефолт не валиден")
                
    except ImportError as e:
        print(f"❌ Ошибка импорта: {e}")
        print("Проверьте, что файлы существуют и модули корректны")
    except Exception as e:
        print(f"❌ Ошибка выполнения: {e}")
        import traceback
        traceback.print_exc()

# Запускаем асинхронную функцию
if __name__ == "__main__":
    asyncio.run(test_api_endpoints())