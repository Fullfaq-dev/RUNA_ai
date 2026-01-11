#!/usr/bin/env python3
"""
Тест для проверки, что рабочие модели по-прежнему функционируют корректно
"""

import sys
import os

# Добавляем путь к приложению
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps/api/src'))

try:
    from config.models import is_model_available, get_model_config, get_all_models
    
    print("🔧 === ТЕСТИРОВАНИЕ РАБОЧИХ МОДЕЛЕЙ ===\n")
    
    # Тест рабочих моделей из задачи
    working_models = [
        "anthropic/claude-opus-4.1",
        "google/gemini-2.5-pro"
    ]
    
    print("📋 Тест: Проверка рабочих моделей")
    all_good = True
    
    for model_id in working_models:
        is_available = is_model_available(model_id)
        config = get_model_config(model_id)
        
        status = "✅ ДОСТУПНА" if is_available else "❌ НЕ НАЙДЕНА"
        print(f"   {model_id}: {status}")
        
        if not is_available:
            all_good = False
        
        if config:
            print(f"      → Название: {config.name}")
            print(f"      → Провайдер: {config.provider}")
            print(f"      → Vision: {config.supports_vision}")
            print(f"      → Контекст: {config.context_length}")
        else:
            print(f"      ❌ Конфигурация не найдена")
            all_good = False
    
    print("\n🔍 Дополнительные проверки:")
    
    # Проверим несколько других популярных моделей
    additional_models = [
        "openai/gpt-5.1",
        "anthropic/claude-3.7-sonnet", 
        "qwen/qwen3-235b-a22b"
    ]
    
    for model_id in additional_models:
        is_available = is_model_available(model_id)
        status = "✅" if is_available else "❌"
        print(f"   {model_id}: {status}")
        if not is_available:
            all_good = False
    
    print("\n📊 Общая статистика:")
    all_models = get_all_models()
    available_count = len(all_models)
    
    # Проверим, что все модели из списка валидны
    validation_errors = 0
    for model in all_models:
        if not is_model_available(model.id):
            validation_errors += 1
            print(f"   ❌ ОШИБКА: Модель {model.id} не проходит валидацию!")
    
    print(f"   Всего моделей: {available_count}")
    print(f"   Ошибок валидации: {validation_errors}")
    
    print("\n🎯 === РЕЗУЛЬТАТ ПРОВЕРКИ ===")
    
    if all_good and validation_errors == 0:
        print("✅ ВСЕ РАБОЧИЕ МОДЕЛИ ФУНКЦИОНИРУЮТ КОРРЕКТНО!")
        print("   • Все указанные модели доступны")
        print("   • Валидация работает без ошибок")
        print("   • Конфигурация моделей корректна")
    else:
        print("❌ ОБНАРУЖЕНЫ ПРОБЛЕМЫ:")
        if not all_good:
            print("   • Некоторые модели недоступны")
        if validation_errors > 0:
            print(f"   • {validation_errors} ошибок валидации")
            
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    print("Проверьте, что файлы apps/api/src/config/models.py существуют")
except Exception as e:
    print(f"❌ Ошибка выполнения: {e}")
    import traceback
    traceback.print_exc()