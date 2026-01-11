#!/usr/bin/env python3
"""
Скрипт миграции для обновления ID моделей в базе данных.
Обновляет старые названия моделей на новые, соответствующие Puter API.
"""

import asyncio
import sys
from pathlib import Path

# Добавляем путь к корню проекта
sys.path.insert(0, str(Path(__file__).parent.parent))

from tortoise import Tortoise
from apps.api.src.domain.models import User
from apps.api.src.config.tortoise import TORTOISE_ORM


# Маппинг старых ID на новые
MODEL_ID_MIGRATION = {
    # GPT модели
    "gpt-o4-mini": "o4-mini",
    "gpt-4-1": "gpt-4.1",
    "gpt-4-1-mini": "gpt-4.1-mini",
    "gpt-4o-images": "gpt-4o",
    "gpt-4o-internet-file": "gpt-4o",  # Нет такой модели, используем gpt-4o
    
    # Gemini модели
    "gemini-2-5-pro-new": "gemini-2.5-pro",
    "gemini-2-5-flash": "gemini-2.5-flash",
    
    # Claude модели
    "claude-3-5-sonnet-new": "claude-3-5-sonnet-latest",
    "claude-3-5-haiku": "claude-3-haiku-20240307",
    "claude-opus-3": "claude-opus-4-20250514",
    
    # Bot модели
    "claude-3.5-sonnet": "claude-3-5-sonnet-latest",
    "claude-3.5-haiku": "claude-3-haiku-20240307",
    "claude-3-opus": "claude-opus-4-20250514",
}


async def migrate_model_ids():
    """Обновляет ID моделей в базе данных."""
    print("🔄 Начало миграции ID моделей...")
    
    # Инициализация Tortoise ORM
    await Tortoise.init(config=TORTOISE_ORM)
    
    try:
        # Получаем всех пользователей
        users = await User.all()
        
        updated_count = 0
        default_set_count = 0
        total_count = len(users)
        
        print(f"📊 Найдено пользователей: {total_count}")
        
        for user in users:
            changed = False
            
            # Если модель в списке для миграции - обновляем
            if user.preferred_text_model_id and user.preferred_text_model_id in MODEL_ID_MIGRATION:
                old_id = user.preferred_text_model_id
                new_id = MODEL_ID_MIGRATION[old_id]
                
                print(f"  ✏️  Пользователь {user.id}: '{old_id}' → '{new_id}'")
                
                user.preferred_text_model_id = new_id
                changed = True
                updated_count += 1
            
            # Если модель не установлена - ставим дефолт gpt-5
            elif not user.preferred_text_model_id:
                print(f"  ➕ Пользователь {user.id}: установка дефолта 'gpt-5'")
                user.preferred_text_model_id = "gpt-5"
                changed = True
                default_set_count += 1
            
            if changed:
                await user.save()
        
        print(f"\n✅ Миграция завершена!")
        print(f"   Обновлено ID моделей: {updated_count}")
        print(f"   Установлено дефолтных значений: {default_set_count}")
        print(f"   Всего пользователей: {total_count}")
        
    except Exception as e:
        print(f"\n❌ Ошибка миграции: {e}")
        raise
    finally:
        await Tortoise.close_connections()


if __name__ == "__main__":
    try:
        asyncio.run(migrate_model_ids())
    except KeyboardInterrupt:
        print("\n⚠️  Миграция прервана пользователем")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        sys.exit(1)

