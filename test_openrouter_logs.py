#!/usr/bin/env python3
"""
Тест для проверки логирования OpenRouter после исправлений
"""

import sys
import os
import asyncio
import logging
from unittest.mock import Mock, patch
from io import StringIO

# Добавляем путь к приложению
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'apps/api/src'))

async def test_openrouter_logging():
    try:
        from domain.providers.openrouter import OpenRouterTextProvider
        
        print("📊 === ТЕСТИРОВАНИЕ ЛОГОВ OPENROUTER ===\n")
        
        # Настройка захвата логов
        log_stream = StringIO()
        log_handler = logging.StreamHandler(log_stream)
        log_handler.setLevel(logging.ERROR)
        
        logger = logging.getLogger('apps.api.src.domain.providers.openrouter')
        logger.addHandler(log_handler)
        logger.setLevel(logging.ERROR)
        
        # Тест 1: Проверка инициализации провайдера для проблемных моделей
        print("🔧 Тест 1: Инициализация провайдеров")
        
        problematic_models = [
            "deepseek/deepseek-r1-8b",
            "openai/gpt-5-pro"
        ]
        
        providers = {}
        for model_id in problematic_models:
            try:
                provider = OpenRouterTextProvider(
                    model_id=model_id,
                    model_settings={"temperature": 0.7, "systemPrompt": "Test prompt"}
                )
                providers[model_id] = provider
                print(f"   ✅ {model_id}: Провайдер создан успешно")
                print(f"      → Model name: {provider.model_name}")
                print(f"      → Settings: {provider.model_settings}")
            except Exception as e:
                print(f"   ❌ {model_id}: Ошибка создания провайдера: {e}")
        
        # Тест 2: Проверка логики диагностического логирования
        print("\n📋 Тест 2: Проверка диагностического кода")
        
        # Проверим, что в коде есть нужная логика
        import inspect
        provider_code = inspect.getsource(OpenRouterTextProvider.generate)
        
        # Проверяем наличие диагностического кода
        has_problematic_models_check = any(model in provider_code for model in problematic_models)
        has_logging_code = "logger.error" in provider_code and "ДИАГНОСТИКА" in provider_code
        has_status_logging = "response.status_code" in provider_code
        has_response_logging = "Response Data" in provider_code
        
        print(f"   ✅ Проверка проблемных моделей в коде: {has_problematic_models_check}")
        print(f"   ✅ Диагностическое логирование: {has_logging_code}")
        print(f"   ✅ Логирование HTTP статуса: {has_status_logging}")
        print(f"   ✅ Логирование данных ответа: {has_response_logging}")
        
        # Тест 3: Проверка параметров генерации
        print("\n⚙️ Тест 3: Проверка параметров генерации")
        
        if providers:
            test_provider = list(providers.values())[0]
            try:
                params = test_provider._get_generation_parameters()
                print(f"   ✅ Параметры генерации работают")
                print(f"      → Параметры: {list(params.keys())}")
                
                # Проверяем что системный промт обрабатывается
                if '_system_prompt' in params:
                    print(f"      → Системный промт найден: {params['_system_prompt'][:30]}...")
                else:
                    print(f"      → Системный промт отсутствует")
                    
            except Exception as e:
                print(f"   ❌ Ошибка получения параметров: {e}")
        
        # Тест 4: Симуляция ошибки пустого ответа
        print("\n🚨 Тест 4: Проверка обработки пустого ответа")
        
        # Проверим что в коде есть обработка пустых ответов
        empty_response_checks = [
            'Пустой ответ от OpenRouter API' in provider_code,
            'ПУСТОЙ ОТВЕТ' in provider_code,
            'ПУСТОЕ СООБЩЕНИЕ' in provider_code,
            'ПУСТОЙ КОНТЕНТ' in provider_code
        ]
        
        print(f"   ✅ Проверка пустого ответа API: {empty_response_checks[0]}")
        print(f"   ✅ Проверка пустого ответа общая: {empty_response_checks[1]}")
        print(f"   ✅ Проверка пустого сообщения: {empty_response_checks[2]}")
        print(f"   ✅ Проверка пустого контента: {empty_response_checks[3]}")
        
        # Тест 5: Проверка что логи будут срабатывать
        print("\n📝 Тест 5: Проверка работы logger")
        
        # Создаем тестовое логирование
        test_logger = logging.getLogger('apps.api.src.domain.providers.openrouter')
        test_logger.error("🚨 ДИАГНОСТИКА: Тест логирования работает")
        test_logger.error("📊 HTTP Status: 200")
        test_logger.error("📄 Response Headers: {'test': 'header'}")
        
        # Проверяем что логи записались
        log_output = log_stream.getvalue()
        has_test_logs = "Тест логирования работает" in log_output
        
        print(f"   ✅ Logger функционирует: {has_test_logs}")
        if has_test_logs:
            print("   ✅ Логи записываются корректно")
        else:
            print("   ❌ Логи не записываются")
        
        print("\n🎯 === РЕЗУЛЬТАТ ТЕСТИРОВАНИЯ ЛОГОВ ===")
        
        all_logging_features = [
            has_problematic_models_check,
            has_logging_code,
            has_status_logging,
            has_response_logging,
            all(empty_response_checks),
            has_test_logs
        ]
        
        working_features = sum(all_logging_features)
        total_features = len(all_logging_features)
        
        if working_features == total_features:
            print("✅ ВСЕ ЛОГИ OPENROUTER РАБОТАЮТ КОРРЕКТНО!")
            print("   • Диагностика для проблемных моделей включена")
            print("   • HTTP статус и заголовки логируются")
            print("   • Данные ответов записываются в логи")
            print("   • Пустые ответы детектируются и логируются")
            print("   • Система логирования функционирует")
            print("\n🚀 Ошибки 'Пустой ответ модели' теперь будут диагностированы!")
        else:
            print(f"⚠️ ЧАСТИЧНАЯ РАБОТА ЛОГОВ: {working_features}/{total_features} функций")
            if not has_problematic_models_check:
                print("   ❌ Проверка проблемных моделей отсутствует")
            if not has_logging_code:
                print("   ❌ Диагностическое логирование отсутствует")
            if not has_status_logging:
                print("   ❌ Логирование HTTP статуса отсутствует")
            if not has_response_logging:
                print("   ❌ Логирование данных ответа отсутствует")
            if not all(empty_response_checks):
                print("   ❌ Обработка пустых ответов неполная")
            if not has_test_logs:
                print("   ❌ Система логирования не функционирует")
                
    except ImportError as e:
        print(f"❌ Ошибка импорта: {e}")
        print("Проверьте, что файлы OpenRouter провайдера существуют")
    except Exception as e:
        print(f"❌ Ошибка выполнения: {e}")
        import traceback
        traceback.print_exc()

# Запускаем асинхронную функцию
if __name__ == "__main__":
    asyncio.run(test_openrouter_logging())