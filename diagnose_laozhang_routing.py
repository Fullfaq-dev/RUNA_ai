#!/usr/bin/env python3
"""
Диагностический скрипт для проверки маршрутизации видео между Laozhang и Replicate.

Проверяет:
1. Какие модели направляются в Laozhang
2. Какие модели направляются в Replicate
3. Наличие LAO_API_KEY
4. Логику фильтрации в external_provider_poller.py
"""

import os
import sys

# Модели, которые ДОЛЖНЫ направляться в Laozhang
LAOZHANG_MODELS = ["sora-2-enhanced", "veo-3.1-fast-fl"]

# Все доступные модели
ALL_VIDEO_MODELS = [
    "veo-3",
    "openai/sora-2", 
    "sora-2-enhanced",
    "veo-3.1-fast-fl",
    "kwaivgi/kling-v2.1",
    "bytedance/seedance-1-pro-fast"
]

def check_env():
    """Проверка переменных окружения."""
    print("=" * 80)
    print("ПРОВЕРКА ПЕРЕМЕННЫХ ОКРУЖЕНИЯ")
    print("=" * 80)
    
    lao_key = os.getenv("LAO_API_KEY")
    if lao_key:
        print(f"✅ LAO_API_KEY установлен: {lao_key[:20]}...")
    else:
        print("❌ LAO_API_KEY НЕ УСТАНОВЛЕН!")
    
    replicate_key = os.getenv("REPLICATE_API_KEY")
    if replicate_key:
        print(f"✅ REPLICATE_API_KEY установлен: {replicate_key[:20]}...")
    else:
        print("❌ REPLICATE_API_KEY НЕ УСТАНОВЛЕН!")
    
    print()

def check_handlers_routing():
    """Проверка логики маршрутизации в handlers.py."""
    print("=" * 80)
    print("ПРОВЕРКА МАРШРУТИЗАЦИИ В handlers.py")
    print("=" * 80)
    
    handlers_file = "apps/bot/src/workers/handlers.py"
    
    try:
        with open(handlers_file, 'r') as f:
            content = f.read()
            
        # Ищем строку с проверкой model_id
        line_217_area = content[content.find("# Handle LaoZhang"):content.find("# Handle LaoZhang") + 500]
        
        print(f"Файл: {handlers_file}")
        print()
        
        # Проверяем правильность условия
        if 'if model_id == "sora-2-enhanced":' in content:
            print("❌ НАЙДЕНА ПРОБЛЕМА #1:")
            print('   Строка 217: if model_id == "sora-2-enhanced":')
            print(f"   ОШИБКА: Проверяется только sora-2-enhanced")
            print(f"   ДОЛЖНО БЫТЬ: if model_id in {LAOZHANG_MODELS}")
            print()
            print("   ПОСЛЕДСТВИЕ: Модель veo-3.1-fast-fl НЕ направляется в Laozhang!")
            print("   Вместо этого она идет в Replicate, что вызывает ошибки.")
            print()
        elif f'if model_id in {LAOZHANG_MODELS}:' in content or 'if model_id in ["sora-2-enhanced", "veo-3.1-fast-fl"]:' in content:
            print("✅ Маршрутизация в handlers.py корректна")
        else:
            print("⚠️  Не могу найти условие проверки model_id")
        
    except FileNotFoundError:
        print(f"❌ Файл {handlers_file} не найден")
    
    print()

def check_poller_filter():
    """Проверка фильтра в external_provider_poller.py."""
    print("=" * 80)
    print("ПРОВЕРКА ФИЛЬТРА В external_provider_poller.py")
    print("=" * 80)
    
    poller_file = "apps/bot/src/workers/external_provider_poller.py"
    
    try:
        with open(poller_file, 'r') as f:
            content = f.read()
            
        print(f"Файл: {poller_file}")
        print()
        
        # Проверяем фильтр active_predictions
        if 'model_id="sora-2-enhanced"' in content:
            print("❌ НАЙДЕНА ПРОБЛЕМА #2:")
            print('   Строка ~35: model_id="sora-2-enhanced"')
            print(f"   ОШИБКА: Фильтруется только sora-2-enhanced")
            print(f"   ДОЛЖНО БЫТЬ: model_id__in={LAOZHANG_MODELS}")
            print()
            print("   ПОСЛЕДСТВИЕ: Задачи veo-3.1-fast-fl НЕ отслеживаются!")
            print("   Их статус не обновляется, они застревают в 'starting'.")
            print()
        elif 'model_id__in=["sora-2-enhanced", "veo-3.1-fast-fl"]' in content:
            print("✅ Фильтр в external_provider_poller.py корректен")
        else:
            print("⚠️  Не могу найти фильтр model_id")
            
    except FileNotFoundError:
        print(f"❌ Файл {poller_file} не найден")
    
    print()

def analyze_error_chain():
    """Анализ цепочки ошибок."""
    print("=" * 80)
    print("АНАЛИЗ ЦЕПОЧКИ ОШИБОК")
    print("=" * 80)
    
    print("СЦЕНАРИЙ: Пользователь пытается сгенерировать видео с veo-3.1-fast-fl")
    print()
    print("Шаг 1: POST /api/miniapp/video/generate")
    print("   ✅ Запрос принят")
    print("   ✅ Создана запись MiniAppVideoPrediction в БД")
    print("   ✅ Опубликовано сообщение в RabbitMQ")
    print()
    
    print("Шаг 2: Worker обрабатывает сообщение (handlers.py:handle_miniapp_video_generation)")
    print("   ❌ ПРОБЛЕМА: Условие на строке 217:")
    print('      if model_id == "sora-2-enhanced":')
    print("   ❌ veo-3.1-fast-fl НЕ проходит эту проверку")
    print("   ❌ Код переходит к Replicate маршрутизации (строка 264)")
    print()
    
    print("Шаг 3: Попытка создать Replicate prediction для veo-3.1-fast-fl")
    print("   ❌ Replicate НЕ поддерживает veo-3.1-fast-fl")
    print("   ❌ Replicate API возвращает ошибку")
    print("   ❌ Генерируется исключение в строке 375-380")
    print()
    
    print("Шаг 4: Обработка ошибки")
    print("   ✅ Вызывается handle_miniapp_error()")
    print("   ✅ Статус prediction -> 'failed'")
    print("   ❌ РЕЗУЛЬТАТ: 500 Internal Server Error для пользователя")
    print()
    
    print("=" * 80)
    print()

def check_rate_limiting():
    """Проверка потенциальных проблем с rate limiting."""
    print("=" * 80)
    print("АНАЛИЗ ОШИБОК 429 TOO MANY REQUESTS")
    print("=" * 80)
    
    print("Источники ошибок 429:")
    print()
    print("1. Rate Limiting в miniapp_video.py (строки 96-105):")
    print("   - Максимум 3 активных генерации на пользователя")
    print("   - Проверяется количество записей со статусом 'queued' или 'processing'")
    print()
    
    print("2. ПОТЕНЦИАЛЬНАЯ ПРОБЛЕМА:")
    print("   Если задачи veo-3.1-fast-fl:")
    print("   - Не обрабатываются (из-за проблемы #1)")
    print("   - Застревают в статусе 'starting' или 'processing'")
    print("   - НЕ завершаются (из-за проблемы #2 - poller их не отслеживает)")
    print()
    print("   То они НАКАПЛИВАЮТСЯ и блокируют новые запросы!")
    print()
    print("3. Внешние API (Replicate/Laozhang):")
    print("   - Могут иметь свои rate limits")
    print("   - Логи могут показывать 429 от этих сервисов")
    print()

def print_fix_recommendations():
    """Рекомендации по исправлению."""
    print("=" * 80)
    print("РЕКОМЕНДАЦИИ ПО ИСПРАВЛЕНИЮ")
    print("=" * 80)
    
    print()
    print("ИСПРАВЛЕНИЕ #1: apps/bot/src/workers/handlers.py, строка 217")
    print("-" * 80)
    print("БЫЛО:")
    print('    if model_id == "sora-2-enhanced":')
    print()
    print("ДОЛЖНО БЫТЬ:")
    print('    if model_id in ["sora-2-enhanced", "veo-3.1-fast-fl"]:')
    print()
    
    print()
    print("ИСПРАВЛЕНИЕ #2: apps/bot/src/workers/external_provider_poller.py, строка 33-36")
    print("-" * 80)
    print("БЫЛО:")
    print('    active_predictions = await MiniAppVideoPrediction.filter(')
    print('        status__in=["starting", "processing"],')
    print('        model_id="sora-2-enhanced"')
    print('    ).all()')
    print()
    print("ДОЛЖНО БЫТЬ:")
    print('    active_predictions = await MiniAppVideoPrediction.filter(')
    print('        status__in=["starting", "processing"],')
    print('        model_id__in=["sora-2-enhanced", "veo-3.1-fast-fl"]')
    print('    ).all()')
    print()
    
    print()
    print("ДОПОЛНИТЕЛЬНАЯ ПРОВЕРКА: LAO_API_KEY")
    print("-" * 80)
    print("Убедитесь, что переменная LAO_API_KEY установлена в .env:")
    print("LAO_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxx")
    print()

def main():
    """Главная функция диагностики."""
    print()
    print("╔" + "=" * 78 + "╗")
    print("║" + " " * 20 + "ДИАГНОСТИКА ПРОБЛЕМЫ LAOZHANG" + " " * 29 + "║")
    print("╚" + "=" * 78 + "╝")
    print()
    
    check_env()
    check_handlers_routing()
    check_poller_filter()
    analyze_error_chain()
    check_rate_limiting()
    print_fix_recommendations()
    
    print("=" * 80)
    print("ИТОГОВЫЙ ДИАГНОЗ")
    print("=" * 80)
    print()
    print("🔴 КРИТИЧЕСКАЯ ПРОБЛЕМА #1:")
    print("   Файл: apps/bot/src/workers/handlers.py, строка 217")
    print("   Модель veo-3.1-fast-fl не направляется в Laozhang")
    print("   Вместо этого идет в Replicate, который её не поддерживает")
    print("   РЕЗУЛЬТАТ: 500 Internal Server Error")
    print()
    print("🔴 КРИТИЧЕСКАЯ ПРОБЛЕМА #2:")
    print("   Файл: apps/bot/src/workers/external_provider_poller.py, строка 33-36")
    print("   Задачи veo-3.1-fast-fl не отслеживаются поллером")
    print("   РЕЗУЛЬТАТ: Застревают в 'starting', блокируют новые запросы")
    print()
    print("🟡 ПОСЛЕДСТВИЕ:")
    print("   Ошибки 429 Too Many Requests из-за накопления незавершенных задач")
    print()
    print("✅ РЕШЕНИЕ:")
    print("   Исправить 2 строки кода (см. рекомендации выше)")
    print()
    print("=" * 80)

if __name__ == "__main__":
    main()