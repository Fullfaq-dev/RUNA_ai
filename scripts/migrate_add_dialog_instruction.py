#!/usr/bin/env python3
"""
Миграция: Добавление поля instruction в таблицу dialogs.

Добавляет столбец instruction (TEXT NULL) для хранения пользовательских
инструкций на уровне диалога вместо глобального уровня пользователя.
"""
import asyncio
import os
import sys
from pathlib import Path

# Добавляем корень проекта в PYTHONPATH
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tortoise import Tortoise
from apps.api.src.config.database import TORTOISE_ORM


async def migrate():
    """Выполняет миграцию базы данных"""
    print("🔄 Начало миграции: добавление поля instruction в таблицу dialogs")
    
    # Инициализируем подключение к БД
    await Tortoise.init(config=TORTOISE_ORM)
    
    # Получаем подключение к БД
    conn = Tortoise.get_connection("default")
    
    try:
        # Проверяем, существует ли уже столбец
        check_query = """
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name='dialogs' AND column_name='instruction';
        """
        result = await conn.execute_query_dict(check_query)
        
        if result:
            print("✅ Столбец 'instruction' уже существует в таблице 'dialogs'")
            print("   Миграция не требуется")
            return
        
        # Добавляем новый столбец
        print("📝 Добавляем столбец 'instruction' в таблицу 'dialogs'...")
        alter_query = """
        ALTER TABLE dialogs 
        ADD COLUMN instruction TEXT NULL;
        """
        await conn.execute_query(alter_query)
        
        print("✅ Столбец 'instruction' успешно добавлен")
        print("📊 Статистика:")
        
        # Проверяем количество диалогов
        count_query = "SELECT COUNT(*) as total FROM dialogs;"
        count_result = await conn.execute_query_dict(count_query)
        total_dialogs = count_result[0]['total'] if count_result else 0
        
        print(f"   - Всего диалогов в БД: {total_dialogs}")
        print(f"   - Все существующие диалоги будут иметь instruction = NULL")
        print(f"   - Новые диалоги будут копировать инструкцию из user.text_instruction")
        
    except Exception as e:
        print(f"❌ Ошибка при выполнении миграции: {e}")
        raise
    finally:
        await Tortoise.close_connections()
    
    print("✅ Миграция завершена успешно!")


if __name__ == "__main__":
    asyncio.run(migrate())

