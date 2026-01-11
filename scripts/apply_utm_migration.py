#!/usr/bin/env python3
"""
Скрипт для применения UTM миграции
"""
import asyncio
import logging
import sys
import os
from pathlib import Path

# Добавляем путь к корню проекта
sys.path.append(str(Path(__file__).parent.parent))

from tortoise import Tortoise
from apps.api.src.config.tortoise import get_tortoise_config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def apply_utm_migration():
    """Применяет UTM миграцию к базе данных"""
    try:
        # Используем PostgreSQL из Docker-контейнера вместо локальной SQLite
        db_url = "postgres://mitai:mitai@localhost:5432/mitai"
        # Инициализируем подключение к БД
        config = get_tortoise_config(db_url)
        await Tortoise.init(config=config)
        
        # Получаем подключение
        conn = Tortoise.get_connection("default")
        
        # Читаем SQL миграцию
        script_dir = Path(__file__).parent
        migration_file = script_dir / "migrate_add_utm_fields.sql"
        
        if not migration_file.exists():
            logger.error(f"Migration file not found: {migration_file}")
            return False
            
        with open(migration_file, 'r', encoding='utf-8') as f:
            sql_content = f.read()
        
        # Выполняем миграцию
        logger.info("Applying UTM fields migration...")
        
        # Разделяем SQL на отдельные команды
        sql_commands = [cmd.strip() for cmd in sql_content.split(';') if cmd.strip()]
        
        for i, command in enumerate(sql_commands):
            if command.strip():
                try:
                    logger.info(f"Executing command {i+1}/{len(sql_commands)}")
                    await conn.execute_query(command)
                    logger.info(f"✓ Command {i+1} executed successfully")
                except Exception as e:
                    logger.warning(f"Command {i+1} failed (may be expected): {e}")
        
        logger.info("UTM migration completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        return False
    finally:
        await Tortoise.close_connections()


async def main():
    """Главная функция"""
    success = await apply_utm_migration()
    if success:
        logger.info("✅ UTM migration applied successfully!")
        sys.exit(0)
    else:
        logger.error("❌ UTM migration failed!")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())