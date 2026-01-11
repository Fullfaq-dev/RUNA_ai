#!/usr/bin/env python3
"""
Тест для проверки исправлений конфликта конфигурационных систем моделей ИИ
"""

import sys
import os

# Добавляем путь к приложению
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps/api/src'))

try:
    from config.models import is_model_available, get_model_config, get_all_models
    
    print("🧪 === ТЕСТИРОВАНИЕ ИСПРАВЛЕНИЙ МОДЕЛЕЙ ===\n")
    
    # Тест 1: Проверка новых моделей из задачи
    test_models = [
        "deepseek/deepseek-r1-8b",
        "openai/gpt-5-pro", 
        "openai/gpt-5.1"  # новый дефолт
    ]
    
    print("📋 Тест 1: Валидация проблемных моделей")
    for model_id in test_models:
        is_available = is_model_available(model_id)
        config = get_model_config(model_id)
        
        status = "✅ ДОСТУПНА" if is_available else "❌ НЕ НАЙДЕНА"
        print(f"   {model_id}: {status}")
        
        if config:
            print(f"      → Название: {config.name}")
            print(f"      → Провайдер: {config.provider}")
    
    print("\n📊 Тест 2: Общая статистика моделей")
    all_models = get_all_models()
    print(f"   Всего моделей в AVAILABLE_MODELS: {len(all_models)}")
    
    vision_models = [m for m in all_models if m.supports_vision]
    print(f"   Моделей с поддержкой vision: {len(vision_models)}")
    
    recommended_models = [m for m in all_models if m.is_recommended]
    print(f"   Рекомендованных моделей: {len(recommended_models)}")
    
    print("\n🔍 Тест 3: Проверка инфраструктуры")
    
    # Проверим, что новый дефолт валиден
    default_model = "openai/gpt-5.1"
    is_default_valid = is_model_available(default_model)
    print(f"   Новый дефолт '{default_model}': {'✅ ВАЛИДЕН' if is_default_valid else '❌ НЕВАЛИДЕН'}")
    
    print("\n🎯 === РЕЗУЛЬТАТ ТЕСТИРОВАНИЯ ===")
    
    # Основные требования из задачи
    deepseek_ok = is_model_available("deepseek/deepseek-r1-8b")
    gpt5pro_ok = is_model_available("openai/gpt-5-pro")
    default_ok = is_model_available("openai/gpt-5.1")
    
    if deepseek_ok and gpt5pro_ok and default_ok:
        print("✅ ВСЕ ИСПРАВЛЕНИЯ РАБОТАЮТ КОРРЕКТНО!")
        print("   • deepseek/deepseek-r1-8b проходит валидацию")
        print("   • openai/gpt-5-pro проходит валидацию") 
        print("   • Новый дефолт openai/gpt-5.1 валиден")
        print("\n🚀 Модели теперь будут отправляться в OpenRouter без отклонения!")
    else:
        print("❌ ОБНАРУЖЕНЫ ПРОБЛЕМЫ:")
        if not deepseek_ok:
            print("   • deepseek/deepseek-r1-8b НЕ проходит валидацию")
        if not gpt5pro_ok:
            print("   • openai/gpt-5-pro НЕ проходит валидацию")
        if not default_ok:
            print("   • Дефолт openai/gpt-5.1 НЕ валиден")
            
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    print("Проверьте, что файлы apps/api/src/config/models.py существуют")
except Exception as e:
    print(f"❌ Ошибка выполнения: {e}")
    import traceback
    traceback.print_exc()