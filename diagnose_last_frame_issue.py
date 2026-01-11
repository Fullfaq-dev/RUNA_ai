"""
Диагностика проблемы: Seedance → Продолжить → Sora-2-enhanced зависает

Проверяем 5 возможных источников проблемы:
1. Отсутствие параметра end_image в конфигурации sora-2-enhanced
2. Неправильная обработка end_image в miniapp_video.py
3. Не передача end_image_url в handlers.py для LaoZhang моделей
4. Проблема с форматом параметров в laozhang_video.py
5. Отличия в обработке между Replicate и LaoZhang моделями
"""

import json

print("=" * 80)
print("ДИАГНОСТИКА: Seedance → Продолжить → Sora-2-enhanced")
print("=" * 80)

# ============================================================================
# ИСТОЧНИК 1: Проверка конфигурации модели sora-2-enhanced
# ============================================================================
print("\n[1] Проверка конфигурации sora-2-enhanced в videoModels.ts")
print("-" * 80)

sora_2_enhanced_params = {
    "prompt": {"label": "Промпт", "type": "text", "required": True, "hidden": True},
    "size": {"label": "Разрешение", "type": "select", "options": ["1280x720", "720x1280"]},
    "seconds": {"label": "Длительность", "type": "select", "options": ["10", "15"]},
    "input_reference": {
        "label": "Референс",
        "type": "image",
        "requiredForModes": ["img2video"],
        "visibleInModes": ["img2video"]
    }
}

print("Параметры sora-2-enhanced:")
print(json.dumps(sora_2_enhanced_params, indent=2, ensure_ascii=False))
print("\n❌ ПРОБЛЕМА 1: Отсутствует параметр 'end_image' или 'end_reference'")
print("   Seedance использует 'image', но нет поддержки конечного кадра!")

# ============================================================================
# ИСТОЧНИК 2: Проверка логики в handlers.py
# ============================================================================
print("\n[2] Анализ обработки LaoZhang моделей в handlers.py")
print("-" * 80)

print("Код в handlers.py для LaoZhang (строки 217-258):")
print("""
if model_id in ["sora-2-enhanced", "veo-3.1-fast-fl", "veo-3.1-fast-enhanced"]:
    # Resolve input image URL
    input_image_url = None
    if input_image_s3_key:
        input_image_url = await s3.presign_get(input_image_s3_key, expires_s=3600)
    
    # Create task
    task_id = await lao_service.create_video_task(
        prompt=prompt,
        settings=video_settings,
        mode=mode,
        input_image_url=input_image_url,  # ✓ Передаётся
        model_id=model_id
        # ❌ end_image_url НЕ передаётся!
    )
""")

print("\n❌ ПРОБЛЕМА 2: В handlers.py НЕ извлекается 'end_image' из video_settings")
print("   и НЕ передаётся параметр 'end_image_url' в create_video_task()")

# ============================================================================
# ИСТОЧНИК 3: Сравнение с обработкой Replicate моделей
# ============================================================================
print("\n[3] Сравнение с обработкой Replicate моделей")
print("-" * 80)

print("Для Replicate моделей (строки 299-312 в handlers.py):")
print("""
# Process image parameters (resolve S3 keys if needed)
image_params = ["end_image", "start_image", "image", "input_reference"]
for param in image_params:
    if video_settings.get(param):
        value = video_settings[param]
        if isinstance(value, str) and not value.startswith("http"):
            value = await s3.presign_get(value, expires_s=3600)  # ✓ Резолвится!
        input_params[param] = value
""")

print("\n✓ Для Replicate: end_image извлекается и резолвится")
print("❌ Для LaoZhang: end_image НЕ обрабатывается!")

# ============================================================================
# ИСТОЧНИК 4: Проверка сигнатуры laozhang_video.py
# ============================================================================
print("\n[4] Проверка laozhang_video.py")
print("-" * 80)

print("Сигнатура create_video_task (строки 30-37):")
print("""
async def create_video_task(
    self,
    prompt: str,
    settings: Dict[str, Any],
    mode: str = "txt2video",
    input_image_url: Optional[str] = None,
    model_id: str = "sora-2-enhanced",
    end_image_url: Optional[str] = None  # ✓ Параметр ЕСТЬ!
) -> str:
""")

print("\nОбработка end_image_url (строки 108-114):")
print("""
if end_image_url:
    logger.info(f"Adding end image: {end_image_url}")
    async with session.get(end_image_url) as end_img_resp:
        if end_img_resp.status != 200:
            raise ValueError(f"Failed to download end image: {end_img_resp.status}")
        end_image_data = await end_img_resp.read()
    form_data.add_field('end_reference', end_image_data, filename='end.jpg')
""")

print("\n✓ laozhang_video.py поддерживает end_image_url")
print("✓ Правильно добавляет 'end_reference' в form_data")
print("❌ НО параметр НЕ передаётся из handlers.py!")

# ============================================================================
# ИСТОЧНИК 5: Анализ сценариев
# ============================================================================
print("\n[5] Анализ рабочих vs нерабочих сценариев")
print("-" * 80)

scenarios = {
    "Sora-2-enhanced: картинка → видео": {
        "работает": True,
        "причина": "input_image передаётся корректно",
        "end_image": False
    },
    "Seedance → Продолжить → Seedance": {
        "работает": True,
        "причина": "Replicate обрабатывает end_image из settings",
        "end_image": True
    },
    "Sora-2-enhanced → Продолжить → Seedance": {
        "работает": True,
        "причина": "Replicate обрабатывает end_image из settings",
        "end_image": True
    },
    "Seedance → Продолжить → Sora-2-enhanced": {
        "работает": False,
        "причина": "LaoZhang НЕ обрабатывает end_image из settings",
        "end_image": True
    }
}

for scenario, details in scenarios.items():
    status = "✓ РАБОТАЕТ" if details["работает"] else "❌ НЕ РАБОТАЕТ"
    print(f"\n{status}: {scenario}")
    print(f"  - Требуется end_image: {details['end_image']}")
    print(f"  - Причина: {details['причина']}")

# ============================================================================
# ИТОГОВЫЙ ДИАГНОЗ
# ============================================================================
print("\n" + "=" * 80)
print("ИТОГОВЫЙ ДИАГНОЗ")
print("=" * 80)

print("""
КОРНЕВАЯ ПРИЧИНА:
┌─────────────────────────────────────────────────────────────────────────┐
│ В handlers.py (строки 217-258) при обработке LaoZhang моделей           │
│ (sora-2-enhanced, veo-3.1-*) НЕ извлекается параметр 'end_image'        │
│ из video_settings и НЕ передаётся как end_image_url в                   │
│ lao_service.create_video_task()                                         │
│                                                                          │
│ Для Replicate моделей (строки 299-312) параметр 'end_image'             │
│ корректно извлекается из settings и резолвится из S3.                   │
│                                                                          │
│ Поэтому:                                                                 │
│ ✓ Seedance → Seedance работает (Replicate → Replicate)                  │
│ ✓ Sora → Seedance работает (LaoZhang → Replicate)                       │
│ ❌ Seedance → Sora НЕ работает (Replicate → LaoZhang, нет end_image)    │
└─────────────────────────────────────────────────────────────────────────┘

РЕШЕНИЕ:
1. В handlers.py перед вызовом lao_service.create_video_task():
   - Извлечь end_image из video_settings
   - Если это S3 ключ, резолвить через s3.presign_get()
   - Передать как параметр end_image_url

2. Опционально: Добавить параметр 'end_image' в конфигурацию 
   sora-2-enhanced в videoModels.ts (для UI)

КОД ФИКСА (handlers.py, после строки 226):

    # Resolve input image URL if needed
    input_image_url = None
    if input_image_s3_key:
        input_image_url = await s3.presign_get(input_image_s3_key, expires_s=3600)
    
    # ✓ ДОБАВИТЬ: Resolve end_image if present in settings
    end_image_url = None
    if video_settings.get('end_image'):
        end_image_value = video_settings['end_image']
        # Check if it's an S3 key (not already a URL)
        if isinstance(end_image_value, str) and not end_image_value.startswith('http'):
            try:
                end_image_url = await s3.presign_get(end_image_value, expires_s=3600)
                logger.info(f"Resolved end_image S3 key: {end_image_value} -> {end_image_url}")
            except Exception as e:
                logger.error(f"Failed to resolve end_image S3 key: {e}")
        else:
            end_image_url = end_image_value
    
    # Create task
    task_id = await lao_service.create_video_task(
        prompt=prompt,
        settings=video_settings,
        mode=mode,
        input_image_url=input_image_url,
        model_id=model_id,
        end_image_url=end_image_url  # ✓ ДОБАВИТЬ этот параметр
    )
""")

print("\n" + "=" * 80)
print("ДИАГНОСТИКА ЗАВЕРШЕНА")
print("=" * 80)
