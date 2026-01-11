#!/usr/bin/env python3
"""
Диагностика проблемы обновления статуса для veo-3.1-fast-enhanced.

Проверяет:
1. Фильтр моделей в поллере
2. Существующие задачи с veo-3.1-fast-enhanced
3. Логику получения статуса из LaoZhang API
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from tortoise import Tortoise
from apps.api.src.config.tortoise import get_tortoise_config
from apps.api.src.domain.models import MiniAppVideoPrediction


async def main():
    # Initialize database
    config = get_tortoise_config()
    await Tortoise.init(config=config)
    print("=" * 80)
    print("ДИАГНОСТИКА: Проблема обновления статуса veo-3.1-fast-enhanced")
    print("=" * 80)
    print()
    
    # ========================================================================
    # ПРОБЛЕМА 1: Фильтр в external_provider_poller.py (строки 33-36)
    # ========================================================================
    print("📋 ПРОБЛЕМА 1: Фильтр моделей в поллере")
    print("-" * 80)
    print()
    print("Файл: apps/bot/src/workers/external_provider_poller.py")
    print("Строки: 33-36")
    print()
    print("Текущий фильтр:")
    print('    model_id__in=["sora-2-enhanced", "veo-3.1-fast-fl"]')
    print()
    print("❌ ПРОБЛЕМА: Модель 'veo-3.1-fast-enhanced' НЕ включена в фильтр!")
    print()
    print("Это означает, что поллер НЕ опрашивает задачи с model_id='veo-3.1-fast-enhanced'")
    print("и поэтому статус никогда не обновляется из LaoZhang API.")
    print()
    
    # ========================================================================
    # ПРОБЛЕМА 2: Поиск существующих задач veo-3.1-fast-enhanced
    # ========================================================================
    print("=" * 80)
    print("📋 ПРОБЛЕМА 2: Существующие задачи с veo-3.1-fast-enhanced")
    print("-" * 80)
    print()
    
    # Find all predictions with veo-3.1-fast-enhanced
    veo_enhanced_predictions = await MiniAppVideoPrediction.filter(
        model_id="veo-3.1-fast-enhanced"
    ).all()
    
    print(f"Найдено {len(veo_enhanced_predictions)} задач с model_id='veo-3.1-fast-enhanced'")
    print()
    
    if veo_enhanced_predictions:
        print("Статусы задач:")
        status_counts = {}
        for pred in veo_enhanced_predictions:
            status_counts[pred.status] = status_counts.get(pred.status, 0) + 1
        
        for status, count in sorted(status_counts.items()):
            print(f"  - {status}: {count} задач")
        print()
        
        # Find stuck tasks
        stuck_predictions = await MiniAppVideoPrediction.filter(
            model_id="veo-3.1-fast-enhanced",
            status__in=["starting", "processing"]
        ).all()
        
        if stuck_predictions:
            print(f"⚠️  ЗАСТРЯВШИЕ ЗАДАЧИ: {len(stuck_predictions)} задач со статусом 'starting' или 'processing'")
            print()
            print("Примеры застрявших задач:")
            for i, pred in enumerate(stuck_predictions[:5], 1):
                print(f"  {i}. Prediction ID: {pred.prediction_id}")
                print(f"     Task ID: {pred.replicate_prediction_id}")
                print(f"     Статус: {pred.status}")
                print(f"     Прогресс: {pred.progress}%")
                print(f"     Создано: {pred.queued_at}")
                print()
        else:
            print("✅ Нет застрявших задач")
    else:
        print("ℹ️  Задач с veo-3.1-fast-enhanced не найдено")
    
    print()
    
    # ========================================================================
    # ПРОБЛЕМА 3: Что поллер ДОЛЖЕН опрашивать
    # ========================================================================
    print("=" * 80)
    print("📋 ПРОБЛЕМА 3: Задачи, которые поллер ПРОПУСКАЕТ")
    print("-" * 80)
    print()
    
    # Tasks that SHOULD be polled but are NOT
    should_be_polled = await MiniAppVideoPrediction.filter(
        model_id="veo-3.1-fast-enhanced",
        status__in=["starting", "processing"]
    ).all()
    
    # Tasks that ARE being polled (current filter)
    currently_polled = await MiniAppVideoPrediction.filter(
        status__in=["starting", "processing"],
        model_id__in=["sora-2-enhanced", "veo-3.1-fast-fl"]
    ).all()
    
    print(f"Задачи, которые ДОЛЖНЫ опрашиваться (veo-3.1-fast-enhanced): {len(should_be_polled)}")
    print(f"Задачи, которые ОПРАШИВАЮТСЯ (текущий фильтр): {len(currently_polled)}")
    print()
    
    if should_be_polled:
        print("❌ КРИТИЧНО: Есть задачи veo-3.1-fast-enhanced, которые НЕ опрашиваются!")
        print()
    
    # ========================================================================
    # ПРОБЛЕМА 4: Логика маппинга endpoint
    # ========================================================================
    print("=" * 80)
    print("📋 ПРОБЛЕМА 4: Проверка маппинга endpoint")
    print("-" * 80)
    print()
    
    if veo_enhanced_predictions:
        print("Проверка settings._resolved_endpoint для задач veo-3.1-fast-enhanced:")
        print()
        
        for i, pred in enumerate(veo_enhanced_predictions[:3], 1):
            settings = pred.settings or {}
            resolved_endpoint = settings.get('_resolved_endpoint')
            orientation = settings.get('orientation', 'unknown')
            mode = pred.mode
            
            print(f"  {i}. Prediction: {pred.prediction_id}")
            print(f"     mode: {mode}")
            print(f"     orientation: {orientation}")
            print(f"     _resolved_endpoint: {resolved_endpoint}")
            
            if not resolved_endpoint:
                print(f"     ⚠️  WARNING: _resolved_endpoint отсутствует!")
            else:
                print(f"     ✅ Endpoint резолвен")
            print()
    
    # ========================================================================
    # SUMMARY
    # ========================================================================
    print("=" * 80)
    print("📊 ИТОГОВЫЙ ОТЧЕТ")
    print("=" * 80)
    print()
    
    print("🔍 НАЙДЕННЫЕ ПРОБЛЕМЫ:")
    print()
    print("1. ❌ КРИТИЧНО: Фильтр в external_provider_poller.py НЕ включает 'veo-3.1-fast-enhanced'")
    print("   Файл: apps/bot/src/workers/external_provider_poller.py")
    print("   Строки: 33-36")
    print("   Текущий фильтр: model_id__in=['sora-2-enhanced', 'veo-3.1-fast-fl']")
    print("   Должен быть: model_id__in=['sora-2-enhanced', 'veo-3.1-fast-fl', 'veo-3.1-fast-enhanced']")
    print()
    
    if should_be_polled:
        print(f"2. ❌ КРИТИЧНО: {len(should_be_polled)} задач застряли и не обновляются")
        print("   Эти задачи остаются со статусом 'starting' навсегда")
        print()
    
    print("💡 РЕКОМЕНДУЕМОЕ ИСПРАВЛЕНИЕ:")
    print()
    print("В файле apps/bot/src/workers/external_provider_poller.py на строках 33-36:")
    print()
    print("БЫЛО:")
    print("    active_predictions = await MiniAppVideoPrediction.filter(")
    print("        status__in=['starting', 'processing'],")
    print("        model_id__in=['sora-2-enhanced', 'veo-3.1-fast-fl']")
    print("    ).all()")
    print()
    print("ДОЛЖНО БЫТЬ:")
    print("    active_predictions = await MiniAppVideoPrediction.filter(")
    print("        status__in=['starting', 'processing'],")
    print("        model_id__in=['sora-2-enhanced', 'veo-3.1-fast-fl', 'veo-3.1-fast-enhanced']")
    print("    ).all()")
    print()
    
    print("=" * 80)
    print()
    
    # Cleanup
    await Tortoise.close_connections()


if __name__ == "__main__":
    asyncio.run(main())